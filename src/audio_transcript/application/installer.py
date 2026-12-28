"""Install logic of the desktop package: advice, download plan, parallel verified downloads.

Pure logic with injected transport: ``fetch`` has the signature of ``download_verified`` and
``hasher`` returns a SHA-256. Nothing here opens a window or decides without consent.
"""

from __future__ import annotations

import json
import re
import shutil
import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from . import resources as res
from .installation import Layout, add_to_record, unfinished_folders, write_json

QUALITY, LIGHT = "qwen3-asr-1.7b-q8", "qwen3-asr-0.6b-q8"
PARALLEL_DOWNLOADS = 4
RETRY_DELAYS = (2.0, 5.0, 15.0, 30.0)
SPACE_MARGIN = 1_000_000_000  # unpacking, logs and the first recordings
GIB = 1024**3
FIRST_PORT = 18288  # private range: the developer setup uses 8088
SUPPORTED = ("macos-arm64", "windows-x64")


@dataclass(frozen=True)
class Gpu:
    name: str
    kind: str  # apple | nvidia | amd | intel
    free_bytes: int | None  # free video memory, when the driver reports it


@dataclass(frozen=True)
class Machine:
    platform: str
    system: str
    processor: str
    cores: int
    memory_bytes: int
    free_bytes: int
    gpus: tuple[Gpu, ...] = ()


@dataclass(frozen=True)
class Advice:
    profile: str
    reason: str
    backends: tuple[str, ...]  # runtimes to install, best first
    warnings: tuple[str, ...] = ()
    blocked: str | None = None


def _integrated(gpu: Gpu) -> bool:
    name = gpu.name.lower()
    if gpu.kind == "intel":
        return "arc" not in name
    return gpu.kind == "amd" and re.search(r"radeon(\(tm\))?( \d+m)? graphics", name) is not None


def advise(machine: Machine) -> Advice:
    """Recommend a model and the speech engines for this computer, with the reason."""
    if machine.platform not in SUPPORTED:
        return Advice(LIGHT, "", (), blocked=f"This package does not support {machine.platform}.")
    memory = machine.memory_bytes / GIB
    warnings = []
    if 0 < memory < 7.5:
        warnings.append("This computer has less than 8 GB of memory: transcription may be slow.")
    if machine.platform == "macos-arm64":
        if memory >= 15:
            return Advice(
                QUALITY,
                "Apple graphics and enough memory for the more accurate model.",
                ("metal",),
                tuple(warnings),
            )
        return Advice(
            LIGHT, "It leaves memory free for your other apps.", ("metal",), tuple(warnings)
        )
    nvidia = [gpu for gpu in machine.gpus if gpu.kind == "nvidia"]
    if nvidia:
        free = max((gpu.free_bytes or 0) for gpu in nvidia)
        if free and free < 4 * GIB:
            warnings.append(
                f"Only {free / GIB:.1f} GB of graphics memory is free now; other programs use it."
            )
            return Advice(
                LIGHT,
                "It fits in the graphics memory that is free now.",
                ("cuda", "vulkan", "cpu"),
                tuple(warnings),
            )
        return Advice(
            QUALITY,
            "Your NVIDIA card can run the more accurate model.",
            ("cuda", "vulkan", "cpu"),
            (),
        )
    if any(not _integrated(gpu) for gpu in machine.gpus):
        return Advice(
            QUALITY,
            "Your graphics card should run the more accurate model.",
            ("vulkan", "cpu"),
            tuple(warnings),
        )
    backends = ("vulkan", "cpu") if machine.gpus else ("cpu",)
    return Advice(
        LIGHT,
        "Without a dedicated graphics card it is more than twice as fast.",
        backends,
        tuple(warnings),
    )


# ------------------------------------------------------------------ plan


@dataclass(frozen=True)
class Item:
    """One row of the plan: one file, or the archives of one folder."""

    id: str
    label: str
    resources: tuple[res.Resource, ...]
    path: Path

    @property
    def archive(self) -> bool:
        return self.resources[0].kind in {"runtime", "tool"}

    @property
    def bytes(self) -> int:
        return sum(resource.size_bytes for resource in self.resources)

    @property
    def license(self) -> str:
        return "; ".join(dict.fromkeys(resource.license for resource in self.resources))


_LABELS = {
    "model": "Speech model",
    "projector": "Audio encoder of the model",
    "vad": "Speech detection",
    "tool": "Media tools (FFmpeg)",
}
_BACKEND_LABELS = {
    "cuda": "Speech engine for NVIDIA cards",
    "metal": "Speech engine for Apple graphics",
    "vulkan": "Speech engine for graphics cards",
    "cpu": "Speech engine for the processor",
}


def build_items(
    manifest: res.Manifest, profile: str, platform_id: str, backends: tuple[str, ...], store: Path
) -> list[Item]:
    chosen = [manifest.resources[rid] for rid in res.get_profile(manifest, profile).resources]
    chosen += [item for item in manifest.resources.values() if item.kind == "tool"]
    folders: dict[str, list[res.Resource]] = {}
    items = []
    for resource in chosen:
        if "any" not in resource.platforms and platform_id not in resource.platforms:
            continue
        if resource.kind == "runtime":
            if resource.backend in backends:
                folders.setdefault(resource.destination, []).append(resource)
            continue
        items.append(
            Item(
                resource.id,
                _LABELS[resource.kind],
                (resource,),
                res.resource_path(store, resource),
            )
        )
    for group in folders.values():
        first = group[0]
        label = _BACKEND_LABELS[first.backend]
        items.append(Item(first.id, label, tuple(group), res.resource_path(store, first)))
    missing = set(backends) - {r.backend for group in folders.values() for r in group}
    if missing:
        raise ValueError(f"No runtime for {', '.join(sorted(missing))} on {platform_id}")
    return items


def archive_installed(item: Item) -> bool:
    data = res.read_runtime_manifest(item.path)
    companions = [resource.sha256 for resource in item.resources[1:]]
    return res.runtime_installed(item.path, item.resources[0]) and (
        (data or {}).get("companions", []) == companions
    )


def remaining_bytes(items: list[Item]) -> int:
    """Bytes still to download, by size only (hashes are checked while installing)."""
    total = 0
    for item in items:
        if item.archive:
            total += 0 if archive_installed(item) else item.bytes
        elif not item.path.is_file() or item.path.stat().st_size != item.bytes:
            part = item.path.with_name(item.path.name + ".part")
            total += item.bytes - min(item.bytes, part.stat().st_size if part.is_file() else 0)
    return total


def required_bytes(items: list[Item]) -> int:
    """Disk space for the rest of the work: archives exist twice while they are unpacked."""
    unpacked = sum(3 * item.bytes for item in items if item.archive and not archive_installed(item))
    return remaining_bytes(items) + unpacked + SPACE_MARGIN


# ------------------------------------------------------------------ download and install


class Cancelled(Exception):
    """The user stopped the installation; partial downloads stay for the next run."""


class ItemProgress:
    def __init__(self, item: Item):
        self.item = item
        self.state = "waiting"  # waiting | downloading | checking | unpacking | done | failed
        self.done = 0
        self.error = ""

    def view(self) -> dict:
        return {
            "id": self.item.id,
            "label": self.item.label,
            "state": self.state,
            "done": min(self.done, self.item.bytes),
            "bytes": self.item.bytes,
            "error": self.error,
        }


class Downloads:
    """Install the items below ``layout.engine``, at most four at a time.

    One failed item never discards the others. Running it again verifies what is there,
    replaces damaged files and resumes partial downloads.
    """

    def __init__(
        self,
        layout: Layout,
        items: list[Item],
        *,
        fetch: Callable[..., None],
        hasher: Callable[[Path], str],
        sleep: Callable[[float], None] = time.sleep,
        workers: int = PARALLEL_DOWNLOADS,
    ):
        self.layout = layout
        self.items = [ItemProgress(item) for item in items]
        self._fetch, self._hasher, self._sleep = fetch, hasher, sleep
        self._workers = max(1, min(workers, PARALLEL_DOWNLOADS))
        self._cancel = threading.Event()

    def cancel(self) -> None:
        self._cancel.set()

    def run(self) -> bool:
        """True when every item is installed and verified."""
        self._clear_unfinished()
        with ThreadPoolExecutor(self._workers) as pool:
            list(pool.map(self._install, self.items))
        if self._cancel.is_set():
            raise Cancelled
        return all(progress.state == "done" for progress in self.items)

    def _clear_unfinished(self) -> None:
        """Unpacking folders of an interrupted run; their names are used by nothing else."""
        for folder in unfinished_folders(self.layout.root):
            shutil.rmtree(folder, ignore_errors=True)

    def _install(self, progress: ItemProgress) -> None:
        try:
            if self._cancel.is_set():
                raise Cancelled
            if progress.item.archive:
                self._install_archive(progress)
            else:
                self._install_file(progress)
            progress.done = progress.item.bytes
            progress.state, progress.error = "done", ""
        except Cancelled:
            progress.state = "waiting"
        except Exception as exc:
            progress.state, progress.error = "failed", str(exc) or type(exc).__name__

    def _record(self, *files: Path) -> None:
        add_to_record(self.layout.root, files)

    def _install_file(self, progress: ItemProgress) -> None:
        resource, path = progress.item.resources[0], progress.item.path
        # Recorded first: an interrupted download must be removable too.
        self._record(path, path.with_name(path.name + ".part"), path.with_name(res.PROVENANCE_NAME))
        self._download(progress, resource, path, 0)
        res.write_provenance(path, resource)

    def _install_archive(self, progress: ItemProgress) -> None:
        item = progress.item
        if archive_installed(item):
            self._record_archive(item)
            return
        archives, offset = [], 0
        for resource in item.resources:
            archive = res.runtime_archive_path(self.layout.engine, resource)
            self._record(archive, archive.with_name(archive.name + ".part"))
            self._download(progress, resource, archive, offset)
            archives.append((archive, resource))
            offset += resource.size_bytes
        progress.state = "unpacking"
        if item.path.exists():
            shutil.rmtree(item.path)  # our own folder, incomplete or of another version
        res.extract_runtime_archive(*archives[0], item.path, companions=archives[1:])
        self._record_archive(item)
        for archive, _resource in archives:
            archive.unlink(missing_ok=True)

    def _record_archive(self, item: Item) -> None:
        names = (res.read_runtime_manifest(item.path) or {}).get("files", [])
        extra = (res.RUNTIME_MANIFEST_NAME, res.PROVENANCE_NAME)
        self._record(*(item.path / name for name in (*names, *extra)))

    def _download(
        self, progress: ItemProgress, resource: res.Resource, path: Path, offset: int
    ) -> None:
        if path.is_file():
            progress.state = "checking"
            if path.stat().st_size == resource.size_bytes and self._hasher(path) == resource.sha256:
                progress.done = offset + resource.size_bytes
                return
            path.unlink()

        def report(done: int, _total: int, _speed: float) -> None:
            if self._cancel.is_set():
                raise Cancelled
            progress.done = offset + done
            progress.state = "checking" if done >= resource.size_bytes else "downloading"

        for attempt in range(len(RETRY_DELAYS) + 1):
            if self._cancel.is_set():
                raise Cancelled
            progress.state = "downloading"
            try:
                self._fetch(
                    resource.url,
                    path,
                    sha256=resource.sha256,
                    size_bytes=resource.size_bytes,
                    progress=report,
                )
                break
            except Cancelled:
                raise
            except Exception as exc:
                if getattr(exc, "permanent", False) or attempt == len(RETRY_DELAYS):
                    raise
                progress.error = f"{exc} Trying again."
                self._sleep(RETRY_DELAYS[attempt])
        progress.error = ""


# ------------------------------------------------------------------ settings and config


def read_settings(layout: Layout) -> dict:
    try:
        data = json.loads(layout.settings_file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_settings(layout: Layout, **values) -> dict:
    settings = {**read_settings(layout), **values}
    write_json(layout.settings_file, settings)
    return settings


def media_tools(layout: Layout, program: Path) -> tuple[Path, Path]:
    """Private FFmpeg: inside the macOS app, downloaded into the engine folder on Windows."""
    suffix = ".exe" if (program / "python" / "python.exe").is_file() else ""
    inside = program / "ffmpeg"
    folder = inside if inside.is_dir() else layout.engine / "tools" / "ffmpeg" / "bin"
    return folder / f"ffmpeg{suffix}", folder / f"ffprobe{suffix}"


def write_config(layout: Layout, manifest: res.Manifest, template: str, program: Path) -> Path:
    """Generate ``config.toml`` for the place where the folder is now.

    It is written at every start, so the whole folder can be moved to another place.
    """
    settings = read_settings(layout)
    profile = res.get_profile(manifest, settings.get("profile"))
    port = int(settings.get("port") or FIRST_PORT)
    ffmpeg, ffprobe = media_tools(layout, program)
    text = res.render_config(template, manifest, profile, layout.engine)
    values: list[tuple[str, str, str | int | list[str]]] = [
        ("audio_transcript", "base_url", f"http://127.0.0.1:{port}"),
        ("audio_transcript", "ffmpeg", ffmpeg.as_posix()),
        ("audio_transcript", "ffprobe", ffprobe.as_posix()),
        *(
            ("audio_transcript", f"{name}_dir", (layout.data / name).as_posix())
            for name in ("input", "output", "process", "processed")
        ),
        ("server", "port", port),
    ]
    if settings.get("fallback"):
        values.append(("server", "fallback", list(settings["fallback"])))
    for section, key, value in values:
        text = res.set_key(text, section, key, value)
    header = "# Generated by SbobinAI at every start; edit settings.json instead.\n"
    layout.config.parent.mkdir(parents=True, exist_ok=True)
    layout.config.write_text(header + text, encoding="utf-8")
    return layout.config


def choose_port(settings: dict, available: Callable[[int], bool]) -> int:
    """Keep the recorded port (it is part of a job's identity) unless something else has it."""
    wanted = int(settings.get("port") or FIRST_PORT)
    candidates = [wanted, *range(FIRST_PORT, FIRST_PORT + 50)]
    for port in candidates:
        if available(port):
            return port
    raise RuntimeError("No free local port was found for the speech engine")
