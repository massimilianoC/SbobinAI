#!/usr/bin/env python3
"""One entry point for Windows, macOS and Linux. Standard library only.

    python3 sbobinai.py               install what is missing, then transcribe (guided)
    python3 sbobinai.py install       only install and check; see --help
    python3 sbobinai.py desktop       open the desktop app
    python3 sbobinai.py run ...       any command of the sbobinai CLI, server included

Everything stays in this folder (.venv, models, config.local.toml, queue folders) and is
ignored by Git. This file must stay valid for old interpreters (macOS ships Python 3.9):
it only looks for a suitable Python and hands over to it.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV = ROOT / ".venv"
PYTHON = VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
STAMP = VENV / ".sbobinai-install"
CONFIG = ROOT / "config.local.toml"
FOLDERS = ("input", "output", "process", "processed")
MINIMUM = (3, 11)
# Commands that read the local configuration, and those that also need the model server.
WITH_CONFIG = {"run", "watch", "wizard", "doctor", "setup", "server-profile", "repl"}
WITH_SERVER = {"run", "watch", "wizard", "doctor"}
FFMPEG_HELP = {
    "win32": "powershell -ExecutionPolicy Bypass -File scripts\\install-ffmpeg.ps1",
    "darwin": "brew install ffmpeg      (Homebrew: https://brew.sh)",
}


class InstallError(Exception):
    pass


def call(args, **options) -> int:
    return subprocess.run([str(item) for item in args], cwd=str(ROOT), **options).returncode


def find_python():
    """Command prefix of a Python new enough for the application, or None."""
    if sys.version_info >= MINIMUM:
        return sys.executable
    for minor in range(14, MINIMUM[1] - 1, -1):
        found = shutil.which(f"python3.{minor}")
        if found:
            return found
    return None


def pip_install(extras: str) -> None:
    print(f"Installing the Python packages ({extras})...")
    command = [PYTHON, "-m", "pip", "install", "--quiet", "--disable-pip-version-check"]
    if call([*command, "-e", f".[{extras}]"]):
        raise InstallError("pip could not install the packages; see the messages above.")


def ensure_environment() -> None:
    wanted = hashlib.sha256((ROOT / "pyproject.toml").read_bytes()).hexdigest()
    if PYTHON.is_file() and STAMP.is_file() and STAMP.read_text() == wanted:
        return
    if not PYTHON.is_file():
        python, uv = find_python(), shutil.which("uv")
        if python:
            command = [python, "-m", "venv", VENV]
        elif uv:
            command = [uv, "venv", "--quiet", "--seed", "--python", "3.12", VENV]
        else:
            raise InstallError(
                f"Python {MINIMUM[0]}.{MINIMUM[1]} or newer is required (this is "
                f"{sys.version.split()[0]}). Install it from "
                "https://www.python.org/downloads/ and run this command again."
            )
        print("Creating the Python environment in .venv...")
        if call(command):
            raise InstallError("Could not create .venv; see the messages above.")
    pip_install("vad,monitor")
    STAMP.write_text(wanted)


def ensure_ffmpeg(assume_yes: bool) -> None:
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return
    brew = shutil.which("brew") if sys.platform == "darwin" else None
    if brew and (assume_yes or ask("FFmpeg is missing. Install it with Homebrew?")):
        if call([brew, "install", "ffmpeg"]) == 0 and shutil.which("ffmpeg"):
            return
    hint = FFMPEG_HELP.get(sys.platform, "sudo apt install ffmpeg      (or your package manager)")
    raise InstallError("FFmpeg is required. Install it, then run this again:\n  " + hint)


def ask(question: str) -> bool:
    try:
        return input(question + " [y/N] ").strip().lower() in {"y", "yes", "s", "si", "sì"}
    except EOFError:
        return False


def cli(*args) -> int:
    return call([PYTHON, "-m", "audio_transcript", *args])


def ensure_license(accept: bool) -> None:
    """Asked once, and again only when the text of the license changes."""
    command = [PYTHON, "-m", "audio_transcript.desktop.acceptance", "--folder", ROOT]
    if call([*command, *(["--accept"] if accept else [])]):
        raise InstallError("SbobinAI can be used only after accepting its license (LICENSE.md).")


def install(store=None, assume_yes: bool = False, accept_license: bool = False) -> None:
    """Idempotent: every step is skipped when already done."""
    ensure_environment()
    ensure_license(accept_license)
    ensure_ffmpeg(assume_yes)
    for name in FOLDERS:
        (ROOT / name).mkdir(exist_ok=True)
    if not CONFIG.is_file():
        folder = Path(store).expanduser().resolve() if store else ROOT / "models"
        if cli("init-config", "--store", folder, "--output", CONFIG):
            raise InstallError("Could not write config.local.toml.")
    elif store:
        print("config.local.toml already exists: --store ignored (edit [resources].store).")
    if cli("setup", "--config", CONFIG, *(["--yes"] if assume_yes else [])):
        raise InstallError("Models or runtime are not complete; run this again to resume.")


def install_command(argv) -> int:
    parser = argparse.ArgumentParser(
        prog="sbobinai.py install",
        description="Install everything into this folder, then check it with the real model.",
    )
    parser.add_argument("--store", help="folder for models and runtimes (default: ./models)")
    parser.add_argument("--yes", action="store_true", help="download without asking")
    parser.add_argument(
        "--accept-license", action="store_true", help="the user has read and accepts the license"
    )
    args = parser.parse_args(argv)
    install(args.store, args.yes, args.accept_license)
    status = cli("doctor", "--config", CONFIG, "--manage-server")
    if status == 0:
        print(f"\nReady. Put recordings in:\n  {ROOT / 'input'}\nthen run: sbobinai.py")
    return status


def forward(argv) -> int:
    """Pass a CLI command on, adding the local configuration and the model server."""
    ensure_environment()
    command, rest = argv[0], list(argv[1:])
    helping = "-h" in rest or "--help" in rest
    explicit = any(item == "--config" or item.startswith("--config=") for item in rest)
    if command in WITH_CONFIG and not helping:
        if not explicit and CONFIG.is_file():
            rest += ["--config", CONFIG]
            explicit = True
        if command in WITH_SERVER and explicit and "--manage-server" not in rest:
            rest.append("--manage-server")
    return cli(command, *rest)


def main(argv) -> int:
    # A double-clicked launcher may not have Homebrew on its PATH.
    if sys.platform == "darwin":
        os.environ["PATH"] += os.pathsep + "/opt/homebrew/bin" + os.pathsep + "/usr/local/bin"
    try:
        if argv and argv[0] in {"-h", "--help"}:
            print(__doc__)
            return 0
        if argv and argv[0] == "install":
            return install_command(argv[1:])
        if argv and argv[0] != "desktop":
            return forward(argv)
        install()
        if argv:
            if call([PYTHON, "-c", "import webview"], stderr=subprocess.DEVNULL):
                pip_install("vad,monitor,desktop")
            return call([PYTHON, "-m", "audio_transcript.desktop", *argv[1:]])
        return cli("wizard", "--config", CONFIG, "--manage-server")
    except InstallError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\nInterrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
