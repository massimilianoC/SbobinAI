"""Install and uninstall sessions, and the narrow bridge that shows them in a window."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable, Iterable
from dataclasses import dataclass, replace
from pathlib import Path

from .. import __version__, climan
from ..adapters import machine, shortcuts
from ..adapters.desktop_media import open_folder
from ..adapters.download import download_verified, sha256_file
from ..adapters.process import hidden_process
from ..application import agent_skills, installer, locations
from ..application import installation as ins
from ..application import resources as res
from . import acceptance, services
from .about import AboutBridge, facts, open_page
from .runtime import port_available

DELETE_WORD = "DELETE"


@dataclass(frozen=True)
class Program:
    """The running package: where it is, and which entries make up the program."""

    root: Path  # folder that holds the entries
    entries: tuple[tuple[str, str], ...]  # (name in the installation, path below root)
    resources: Path  # folder with python/ and, on macOS, ffmpeg/, below root
    python: Path  # console Python, relative to root
    app: str  # entry that opens the app

    def installed(self, root: Path) -> Program:
        return replace(self, root=root, entries=tuple((name, name) for name, _ in self.entries))


ENGINE_NAMES = {"cuda": "NVIDIA (CUDA)", "vulkan": "graphics (Vulkan)", "metal": "Metal"}

README = """SbobinAI - everything is in this folder.

data/input      recordings waiting to be transcribed
data/output     your transcripts
data/processed  recordings that are already transcribed
data/process    working files; needed to resume and reuse a transcription

engine, settings, cache and the program itself can be installed again at any time.
Use "Uninstall SbobinAI" to remove the program. It keeps the data folder unless you
ask for its removal separately. You can also move this whole folder somewhere else.
"""


def command_name() -> str:
    return "sbobinai.cmd" if os.name == "nt" else "sbobinai"


def write_command(program: Program) -> Path:
    """A console command beside the app, for a terminal and for AI agents."""
    path = program.root / command_name()
    if os.name == "nt":
        python = str(program.python).replace("/", "\\")
        code = (
            "import sys; from audio_transcript.desktop.packaged import main; "
            "sys.exit(main(['--cli', *sys.argv[1:]]))"
        )
        text = f'@"%~dp0{python}" -I -B -X utf8 -c "{code}" %*\r\n'
    else:
        text = (
            '#!/bin/sh\nhere=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)\n'
            'exec "$here/SbobinAI.app/Contents/MacOS/SbobinAI" --cli "$@"\n'
        )
    path.write_text(text, encoding="utf-8", newline="")
    path.chmod(0o755)
    return path


def skill_command(root: Path) -> str:
    return f'"{root / command_name()}"'


def install_program(program: Program, layout: ins.Layout) -> Program:
    """Copy the program into the folder (nothing to copy when it already runs from there)."""
    target = program.installed(layout.root)
    copying = program.root.resolve() != layout.root.resolve()
    if copying:
        if machine.own_processes(layout.root):
            raise RuntimeError("SbobinAI is open. Close it, then try again.")
        for name, source in program.entries:
            fresh, old = layout.temporary / f"new-{name}", layout.temporary / f"old-{name}"
            for leftover in (fresh, old):
                if leftover.is_dir() and not leftover.is_symlink():
                    shutil.rmtree(leftover)
                else:
                    leftover.unlink(missing_ok=True)
            origin = program.root / source
            if origin.is_dir():
                shutil.copytree(origin, fresh, symlinks=True)
            else:
                shutil.copy2(origin, fresh)
            destination = layout.root / name
            if destination.exists():
                try:
                    os.replace(destination, old)
                except OSError as exc:
                    raise RuntimeError("Close SbobinAI, then try again.") from exc
            os.replace(fresh, destination)
            if old.is_dir():
                shutil.rmtree(old, ignore_errors=True)
            else:
                old.unlink(missing_ok=True)
    readme = layout.root / "README.txt"
    readme.write_text(README, encoding="utf-8")
    files = [readme, write_command(target)]
    for name, _source in program.entries:
        path = layout.root / name
        files += ins.walk_files(path) if path.is_dir() else [path]
    names = tuple(name for name, _ in program.entries)
    ins.add_to_record(layout.root, files, replace_below=names, version=__version__)
    return target


def app_environment(layout: ins.Layout, program: Program) -> dict[str, str]:
    """Private tools first, every cache and temporary file inside the folder."""
    base = program.root / program.resources
    ffmpeg, _ = installer.media_tools(layout, base)
    python = program.root / program.python
    return {
        "PATH": machine.private_path([ffmpeg.parent, python.parent]),
        "TMPDIR": str(layout.temporary),
        "TEMP": str(layout.temporary),
        "TMP": str(layout.temporary),
        "XDG_CACHE_HOME": str(layout.cache / "xdg"),
        "LLAMA_CACHE": str(layout.cache / "llama"),
        "CUDA_CACHE_PATH": str(layout.cache / "cuda"),
        "ORT_DISABLE_TELEMETRY": "1",
        "PYTHONNOUSERSITE": "1",
        "PYTHONSAFEPATH": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "PYTHONUTF8": "1",
    }


def clean_environment() -> None:
    """Drop settings of other software that would change our Python or speech engine."""
    for name in list(os.environ):
        if name.startswith(("PYTHON", "DYLD_", "LD_", "LLAMA_ARG_", "VIRTUAL_ENV")):
            del os.environ[name]


def enter_environment(layout: ins.Layout, program: Program) -> None:
    layout.create_folders()
    os.environ.update(app_environment(layout, program))
    tempfile.tempdir = None  # read TMPDIR again


def packaged_config(layout: ins.Layout, program: Program) -> Path:
    template = (res.BUNDLED / "config.example.toml").read_text(encoding="utf-8")
    base = program.root / program.resources
    return installer.write_config(layout, res.load_manifest(), template, base)


# ------------------------------------------------------------------ installation


class InstallSession:
    """One installation, repair or resume. ``run`` blocks; ``view`` can be read meanwhile."""

    def __init__(self, program: Program, *, fetch=download_verified, hasher=sha256_file):
        self.program = program
        self.manifest = res.load_manifest()
        self._fetch, self._hasher = fetch, hasher
        self._lock = threading.Lock()
        self._downloads: installer.Downloads | None = None
        self._cancelled = threading.Event()
        self.license_accepted = False  # in this session; the folder may not exist yet
        self._reset()

    def _reset(self) -> None:
        self._cancelled.clear()
        self.phase = "idle"  # program | downloads | checks | done | failed | cancelled
        self.error = ""
        self.folder: Path | None = None
        self.shortcut = False
        self.warnings: list[str] = []
        self.agents: list[str] = []
        self.checks: dict[str, dict] = {}
        self.sample: dict | None = None
        self.engine_label = ""
        self._downloads = None

    def machine(self, folder: Path) -> tuple[installer.Machine, installer.Advice]:
        report = machine.inspect_machine(folder)
        return report, installer.advise(report)

    def items(self, folder: Path, profile: str, advice: installer.Advice) -> list[installer.Item]:
        if profile not in {installer.QUALITY, installer.LIGHT}:
            raise ValueError("Choose the Quality or the Light model")
        if advice.blocked:
            raise ValueError(advice.blocked)
        return installer.build_items(
            self.manifest,
            profile,
            res.current_platform(),
            advice.backends,
            ins.Layout(folder).engine,
        )

    def plan(self, folder: Path, profile: str) -> dict:
        state = ins.check_target(folder)
        report, advice = self.machine(folder)
        items = self.items(folder, profile, advice)
        needed = installer.required_bytes(items)
        return {
            "folder": str(folder),
            "state": state,
            "profile": profile,
            "items": [
                {
                    "label": item.label,
                    "bytes": item.bytes,
                    "license": item.license,
                    "source": item.resources[0].source,
                }
                for item in items
            ],
            "download_bytes": installer.remaining_bytes(items),
            "needed_bytes": needed,
            "free_bytes": report.free_bytes,
            "enough_space": report.free_bytes >= needed,
        }

    def cancel(self) -> None:
        self._cancelled.set()
        downloads = self._downloads
        if downloads is not None:
            downloads.cancel()

    def run(
        self,
        folder: Path,
        profile: str,
        *,
        make_shortcuts: bool = True,
        skills: bool = False,
    ) -> bool:
        self._reset()
        try:
            self._run(folder, profile, make_shortcuts)
            if skills:
                self._install_skills(folder)
            self.phase = "done"
            return True
        except installer.Cancelled:
            self.phase = "cancelled"
        except Exception as exc:
            self.error = str(exc) or type(exc).__name__
            self.phase = "failed"
        return False

    def _run(self, folder: Path, profile: str, make_shortcuts: bool) -> None:
        self.phase = "program"
        self.folder = folder
        plan = self.plan(folder, profile)
        if not plan["enough_space"]:
            raise RuntimeError("There is not enough free space in that folder")
        _report, advice = self.machine(folder)
        layout = ins.Layout(folder)
        if plan["state"] != "repair":
            locations.make_private(folder)
            ins.create_record(folder, __version__, res.current_platform())
        else:
            locations.make_private(folder)  # also one made by an earlier version
        ins.add_to_record(folder, complete=False)
        layout.create_folders()
        if self.license_accepted:
            acceptance.record(layout.settings)
        installed = install_program(self.program, layout)
        items = self.items(folder, profile, advice)
        settings = installer.read_settings(layout)
        settings = installer.write_settings(
            layout,
            profile=profile,
            fallback=list(advice.backends),
            port=installer.choose_port(settings, port_available),
        )
        if self._cancelled.is_set():
            raise installer.Cancelled
        self.phase = "downloads"
        self._downloads = installer.Downloads(layout, items, fetch=self._fetch, hasher=self._hasher)
        if self._cancelled.is_set():
            self._downloads.cancel()
        if not self._downloads.run():
            raise RuntimeError(
                "Some parts could not be downloaded. What is complete is kept: try again."
            )
        self.phase = "checks"
        enter_environment(layout, installed)
        order = list(advice.backends)

        def report(name: str, state: str, detail: str) -> None:
            with self._lock:
                self.checks[name] = {"state": state, "detail": detail}

        while True:
            outcome = services.check_services(
                packaged_config(layout, installed),
                layout,
                self.manifest,
                items,
                res.BUNDLED / "sample.wav",
                str(installed.root / installed.python),
                report,
            )
            if outcome["ok"]:
                break
            # A listed card is not proof: an old driver or card can stop the engine at its start.
            failed = outcome.get("failed_engine")
            if failed not in order[:-1]:
                raise RuntimeError("A check did not pass. Repair installs the damaged parts again.")
            order = order[order.index(failed) + 1 :]
            installer.write_settings(layout, fallback=order)
            self.warnings.append(
                f"The {ENGINE_NAMES.get(failed, failed)} engine did not work on this computer, so "
                "SbobinAI uses a slower one. Update the graphics driver, then open Install "
                "SbobinAI again to try it once more."
            )
        self.sample = outcome["sample"]
        selection = outcome["selection"]
        if selection.fallback_used:
            # Start with what works here instead of probing the other engines every time.
            installer.write_settings(layout, fallback=order[order.index(selection.backend) :])
            self.warnings.append(selection.warning)
        if make_shortcuts:
            try:
                items_outside = shortcuts.create_shortcuts(
                    folder, __version__, ins.tree_size(folder), facts()
                )
                ins.add_to_record(folder, outside=items_outside)
                self.shortcut = bool(items_outside)
            except (OSError, subprocess.SubprocessError) as exc:
                self.warnings.append(f"The desktop shortcut was not created: {exc}")
        ins.add_to_record(folder, complete=True)

    def _install_skills(self, folder: Path) -> None:
        """An extra: whatever happens here, the installation is complete."""
        command = skill_command(folder)
        for item in agent_skills.install(command, climan.skill_text(command)):
            if item["state"] == "installed":
                self.agents.append(item["agent"])
            else:
                self.warnings.append(f"{item['agent']} skill not installed: {item['detail']}.")

    def view(self) -> dict:
        with self._lock:
            checks = {name: dict(value) for name, value in self.checks.items()}
        downloads = self._downloads
        return {
            "phase": self.phase,
            "error": self.error,
            "warnings": [text for text in self.warnings if text],
            "folder": str(self.folder or ""),
            "data": str(ins.Layout(self.folder).data) if self.folder else "",
            "shortcut": self.shortcut,
            "agents": list(self.agents),
            "downloads": [item.view() for item in downloads.items] if downloads else [],
            "checks": [
                {"label": label, **checks.get(name, {"state": "waiting", "detail": ""})}
                for name, label in services.SERVICES
            ],
            "sample": self.sample,
        }


# ------------------------------------------------------------------ uninstall


def uninstall_plan(root: Path) -> ins.UninstallPlan:
    processes = [process.info["name"] or "program" for process in machine.own_processes(root)]
    traces = [
        {"kind": "trace", "path": str(path)}
        for path in shortcuts.system_traces()
        if path.exists() or path.is_symlink()
    ]
    traces += [
        {"kind": "trace", "path": str(place.file)}
        for place in agent_skills.installed(skill_command(root))
    ]
    record = ins.read_record(root)
    return ins.plan_uninstall(root, processes=processes, outside=[*record["outside"], *traces])


def run_uninstall(
    root: Path, *, delete_data: bool, storage: Iterable[Path] = ()
) -> ins.UninstallResult:
    """Stop our own processes, remove what was installed and schedule the last files."""
    ins.read_record(root)  # refuse before anything is stopped
    alive = machine.stop_processes(machine.own_processes(root))
    if alive:
        raise RuntimeError("A SbobinAI process did not stop. Close the app and try again.")
    windows = os.name == "nt"
    names = {"program", "SbobinAI.exe", "Uninstall SbobinAI.exe"} if windows else set()
    result = ins.uninstall(
        root,
        delete_data=delete_data,
        remove_outside=shortcuts.remove_outside,
        in_use=lambda path: path.relative_to(root).parts[0] in names,
    )
    agent_skills.remove(skill_command(root))
    shortcuts.remove_system_traces()
    if result.deferred and not result.failed:
        _schedule_cleanup(root, result.deferred, storage)
    return result


def _schedule_cleanup(root: Path, files: list[Path], storage: Iterable[Path]) -> None:
    # The launcher is the last program of ours to exit, so its file is the lock probe.
    files = sorted(files, key=lambda path: path.name != "Uninstall SbobinAI.exe")
    handle, name = tempfile.mkstemp(prefix="sbobinai-cleanup-", suffix=".cmd")
    with os.fdopen(handle, "w", encoding="utf-8", newline="") as stream:
        stream.write(ins.cleanup_script(root, files, storage))
    subprocess.Popen(
        ["cmd.exe", "/d", "/c", name],
        cwd=tempfile.gettempdir(),
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        **hidden_process(),
    )


# ------------------------------------------------------------------ window


class SetupBridge(AboutBridge):
    """What the setup page can ask for. Paths come from the native picker or the default."""

    def __init__(
        self,
        program: Program,
        mode: str = "install",
        root: Path | None = None,
        storage: Path | None = None,
        on_ready: Callable[[Path], None] | None = None,
    ):
        self._mode, self._root, self._storage = mode, root, storage
        self._session = InstallSession(program)
        self._folder = root or locations.default_folder()
        self._on_ready = on_ready
        self._worker: threading.Thread | None = None
        self._window = None
        self._removed = False

    def start(self) -> dict:
        if self._mode == "uninstall":
            return {"mode": "uninstall"}
        report, advice = self._session.machine(self._folder)
        # The model of an unfinished installation is not a choice: recommend again.
        finished = self._root and ins.read_record(self._root).get("complete") is True
        settings = installer.read_settings(ins.Layout(self._folder)) if finished else {}
        return {
            "mode": "repair" if self._root else "install",
            "system": report.system,
            "processor": report.processor,
            "memory_bytes": report.memory_bytes,
            "free_bytes": report.free_bytes,
            "graphics": [gpu.name for gpu in report.gpus],
            "blocked": advice.blocked,
            "recommended": advice.profile,
            "reason": advice.reason,
            "warnings": [
                *advice.warnings,
            ],
            **self._place(),
            "chosen": settings.get("profile"),
            "agents": [place.agent for place in agent_skills.places()],
            # Repair does not add what was refused at the installation.
            "agents_on": not finished or bool(agent_skills.installed(skill_command(self._folder))),
            "quality": installer.QUALITY,
            "light": installer.LIGHT,
        }

    def _license_needed(self) -> bool:
        """Never to uninstall. Before a new installation the answer waits in the session."""
        if self._mode == "uninstall" or self._session.license_accepted:
            return False
        return not acceptance.accepted(ins.Layout(self._folder).settings)

    def license_state(self) -> dict:
        return acceptance.view(self._license_needed())

    def accept_license(self, sha256: str) -> dict:
        acceptance.check_shown(sha256)
        self._session.license_accepted = True
        return {"accepted": True}

    def decline_license(self) -> dict:
        return self.quit()

    def choose_folder(self) -> dict:
        if self._window is None or self._root is not None:
            raise RuntimeError("The folder cannot be changed now")
        import webview

        chosen = self._window.create_file_dialog(webview.FileDialog.FOLDER)
        if chosen:
            folder = Path(chosen[0])
            folder = locations.chosen_folder(folder)
            ins.check_target(folder)
            locations.refuse_unsuitable(folder)
            self._folder = folder
        return self._place()

    def _place(self) -> dict:
        """The folder, where the user's files will be, and what to know about it."""
        data = ins.Layout(self._folder).data
        return {
            "folder": str(self._folder),
            "recordings": str(data / "input"),
            "transcripts": str(data / "output"),
            "private": os.name != "nt" or self._folder.is_relative_to(Path.home()),
            "folder_warnings": locations.warnings(self._folder),
        }

    def open_files(self) -> dict:
        folder = self._session.folder
        if folder is None:
            raise RuntimeError("The installation is not complete")
        open_folder(ins.Layout(folder).data)
        return {"opened": True}

    def plan(self, profile: str) -> dict:
        return self._session.plan(self._folder, profile)

    def open_source(self, address: str) -> dict:
        """Show the publisher of a part; only addresses from our own manifest."""
        if address not in {item.source for item in self._session.manifest.resources.values()}:
            raise ValueError("This address is not in the list of downloads")
        open_page(address)
        return {"opened": True}

    def install(
        self, profile: str, consent: bool, make_shortcuts: bool, skills: bool = False
    ) -> dict:
        if consent is not True:
            raise ValueError("Confirm the download first")
        if self._worker is not None and self._worker.is_alive():
            raise RuntimeError("The installation is already running")
        if self._root is None:
            locations.refuse_unsuitable(self._folder)
        if self._license_needed():
            raise acceptance.LicenseNotAccepted
        self._worker = threading.Thread(
            target=self._session.run,
            args=(self._folder, profile),
            kwargs={"make_shortcuts": make_shortcuts is True, "skills": skills is True},
            daemon=False,
        )
        self._worker.start()
        return {"started": True}

    def status(self) -> dict:
        return self._session.view()

    def cancel(self) -> dict:
        self._session.cancel()
        return {"cancelling": True}

    def open_app(self) -> dict:
        """Close setup only after the installed app says that its page is on the screen."""
        if self._session.phase != "done" or self._on_ready is None:
            raise RuntimeError("The installation is not complete")
        self._on_ready(self._folder)
        return self.quit()

    def uninstall_plan(self) -> dict:
        plan = uninstall_plan(self._uninstall_root())
        return {
            "folder": str(plan.root),
            "groups": [vars(group) for group in plan.groups],
            "data": vars(plan.data),
            "outside": [str(item.get("path", "")) for item in plan.outside],
            "processes": sorted(set(plan.processes)),
            "refused": list(plan.refused),
        }

    def uninstall(self, delete_data: bool, confirmation: str) -> dict:
        root = self._uninstall_root()
        if delete_data is True and confirmation != DELETE_WORD:
            raise ValueError(f"Type {DELETE_WORD} to confirm that your recordings will be deleted")
        storage = [self._storage] if self._storage else []
        result = run_uninstall(root, delete_data=delete_data is True, storage=storage)
        self._removed = not result.failed
        return {
            "ok": not result.failed,
            "removed_bytes": result.removed_bytes,
            "data_kept": result.data_kept and (root / ins.DATA).is_dir(),
            "folder": str(root),
            "kept": result.kept[:20],
            "failed": result.failed[:20],
            "finishing": bool(result.deferred),
        }

    def _uninstall_root(self) -> Path:
        if self._mode != "uninstall" or self._root is None:
            raise RuntimeError("Start the uninstaller of the installation you want to remove")
        return self._root

    def quit(self) -> dict:
        if self._window is not None:
            # A moment later, so the page receives this answer before it disappears.
            closing = threading.Timer(0.2, self._window.destroy)
            closing.daemon = True
            closing.start()
        return {"closing": True}

    def can_close(self) -> bool:
        """Closing the window stops the downloads; the next run resumes them."""
        self._session.cancel()
        return True

    def wait(self) -> None:
        if self._worker is not None:
            self._worker.join()


def print_json(value: object) -> None:
    print(json.dumps(value, ensure_ascii=False, indent=1), file=sys.stdout, flush=True)
