"""Check every part of an installation with the real tools, ending in a real transcription."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time
import wave
from collections.abc import Callable
from pathlib import Path

from .. import cli
from ..adapters.download import sha256_file
from ..adapters.process import hidden_process
from ..application import installer
from ..application import resources as res
from ..application.backend_select import describe_runtime
from ..application.installation import Layout
from ..config import AppConfig, load_config

SERVICES = (
    ("media", "Media tools (FFmpeg)"),
    ("model", "Speech model"),
    ("speech", "Speech detection"),
    ("engine", "Speech engine"),
    ("sample", "Test transcription"),
)
SAMPLE_WORDS = {"country", "americans"}  # both are in the bundled public-domain sample
SAMPLE_TIMEOUT = 1200


def _media(config: AppConfig) -> str:
    for tool in (config.ffmpeg, config.ffprobe):
        if not Path(tool).is_file():
            raise RuntimeError(f"{Path(tool).name} is missing from the installation folder")
        result = cli._tool_check(Path(tool).name, tool)
        if not result["ok"]:
            raise RuntimeError(result["detail"])
    text = subprocess.run(
        [config.ffmpeg, "-hide_banner", "-version"],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=20,
        **hidden_process(),
    ).stdout
    return " ".join(text.split()[:3]) or "FFmpeg works"


def _model(config: AppConfig, manifest: res.Manifest, items: list[installer.Item]) -> str:
    for item in items:
        if item.archive:
            continue
        resource = item.resources[0]
        if not item.path.is_file():
            raise RuntimeError(f"{item.path.name} is missing")
        if item.path.stat().st_size != resource.size_bytes or (
            sha256_file(item.path) != resource.sha256
        ):
            raise RuntimeError(f"{item.path.name} is damaged")
    return "Files match their published SHA-256"


def _speech(config: AppConfig) -> str:
    detector = cli._make_detector(config)
    if detector is None:
        raise RuntimeError("Speech detection is not configured")
    detector.check()
    detector._load()
    return "Silero VAD loads"


def _sample(config_path: Path, layout: Layout, sample: Path, python: str) -> dict:
    """Run the same worker as the app on the sample, away from the user's folders."""
    layout.temporary.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="check-", dir=layout.temporary))
    try:
        for name in ("input", "output", "process", "processed"):
            (folder / name).mkdir()
        source = folder / "input" / sample.name
        shutil.copyfile(sample, source)
        request = {
            "config": str(config_path),
            "sources": [str(source)],
            "overrides": {
                "language": "auto",  # the default of the app; it must work with every model
                "prompt": None,
                "max_duration": None,
                "after_success": "keep-all",
                "output_formats": ["txt"],
                "archive_intermediate": False,
                "ui": "jsonl",
                **{
                    f"{name}_dir": str(folder / name)
                    for name in ("input", "output", "process", "processed")
                },
            },
        }
        started = time.monotonic()
        errors = folder / "stderr.log"
        with errors.open("w", encoding="utf-8") as stream:
            result = subprocess.run(
                [python, "-u", "-m", "audio_transcript.desktop.worker"],
                input=json.dumps(request),
                stdout=subprocess.PIPE,
                stderr=stream,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=SAMPLE_TIMEOUT,
                env={**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"},
                **hidden_process(),
            )
        elapsed = time.monotonic() - started
        runtime, final, inference = None, {}, None
        for line in result.stdout.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                continue
            data = event.get("data") or {}
            if event.get("type") == "run.started":
                runtime = data.get("runtime")
            elif event.get("type") == "stage.finished" and data.get("stage") == "inference":
                inference = data.get("seconds")
            elif event.get("type") == "result":
                final = event
        if final.get("ok") is not True:
            message = (final.get("error") or {}).get("message")
            tail = errors.read_text(encoding="utf-8", errors="replace")[-600:]
            raise RuntimeError(message or tail or f"The worker stopped (code {result.returncode})")
        text = " ".join(
            path.read_text(encoding="utf-8").strip()
            for path in (folder / "output").glob("*/*/transcript.txt")
        )
        words = {word.strip(".,;:!?\"'").lower() for word in text.split()}
        if not words >= SAMPLE_WORDS:
            raise RuntimeError(f"The test transcript is not the expected text: {text[:200]!r}")
        with wave.open(str(sample)) as audio:
            seconds = audio.getnframes() / audio.getframerate()
        return {
            "text": text,
            "seconds": round(elapsed, 1),
            "hour_minutes": round(60 * inference / seconds, 1) if inference else None,
            "runtime": runtime,
        }
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def check_services(
    config_path: Path,
    layout: Layout,
    manifest: res.Manifest,
    items: list[installer.Item],
    sample: Path,
    python: str,
    report: Callable[[str, str, str], None],
) -> dict:
    """Run every check; ``report(id, state, detail)`` with state running, ok or failed.

    ``failed_engine`` names the engine when only the test transcription failed.
    """
    config = load_config(config_path)
    outcome: dict = {"ok": True, "sample": None, "selection": None, "failed_engine": None}

    def engine() -> str:
        selection = cli._select_backend(config)
        outcome["selection"] = selection
        return (describe_runtime(selection.run_info()) or "").replace("Backend: ", "Uses ")

    def sample_text() -> str:
        outcome["sample"] = _sample(config_path, layout, sample, python)
        return f"Model server started and stopped; {outcome['sample']['seconds']} s in all"

    steps = {
        "media": lambda: _media(config),
        "model": lambda: _model(config, manifest, items),
        "speech": lambda: _speech(config),
        "engine": engine,
        "sample": sample_text,
    }
    for name, _label in SERVICES:
        if name == "sample" and not outcome["ok"]:
            report(name, "failed", "Not run, because an earlier check failed")
            continue
        report(name, "running", "")
        try:
            report(name, "ok", steps[name]())
        except Exception as exc:
            outcome["ok"] = False
            if name == "sample":  # reached only when every other check passed
                outcome["failed_engine"] = outcome["selection"].backend
            report(name, "failed", str(exc) or type(exc).__name__)
    return outcome
