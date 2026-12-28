"""Entry point of the desktop package (SbobinAI.app, SbobinAI.exe and their uninstallers).

Outside an installation it opens the setup window; inside one it opens the app. The options
without a window exist for tests, agents and people who prefer a terminal; docs/installer.md
describes them.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from ..application import installation as ins
from ..application import installer, locations
from . import acceptance
from . import setup_bridge as setup
from .about import license_text
from .ending import end_process
from .runtime import port_available

ASSETS = Path(__file__).with_name("assets")
WEBVIEW2_PAGE = "https://developer.microsoft.com/microsoft-edge/webview2/consumer/"
VISUAL_CPP_PAGE = "https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist"


def find_program(executable: Path) -> setup.Program:
    """Locate the package around the private Python that is running."""
    if sys.platform == "darwin":
        app = executable.parents[4]  # SbobinAI.app/Contents/Resources/python/bin/python3
        inside = Path(app.name) / "Contents" / "Resources"
        remover = "Uninstall SbobinAI.app"
        copy = app.parent / remover  # installed beside the app; the download keeps it inside
        return setup.Program(
            root=app.parent,
            entries=(
                ("SbobinAI.app", app.name),
                (remover, remover if copy.is_dir() else str(inside / remover)),
            ),
            resources=Path("SbobinAI.app") / "Contents" / "Resources",
            python=Path("SbobinAI.app") / executable.relative_to(app),
            app="SbobinAI.app",
        )
    root = executable.parents[2]  # program/python/python.exe
    copied = (root / "Uninstall SbobinAI.exe").is_file()  # the download keeps both inside
    return setup.Program(
        root=root,
        entries=(
            ("program", "program"),
            *(
                (name, name if copied else f"program/{name}")
                for name in ("SbobinAI.exe", "Uninstall SbobinAI.exe")
            ),
        ),
        resources=Path("program"),
        python=Path("program") / "python" / "python.exe",
        app="SbobinAI.exe",
    )


START_SECONDS = 90  # a first start is slow while the system checks a new program


def start_signal(layout: ins.Layout, token: str) -> Path:
    if re.fullmatch(r"[0-9a-f]{32}", token) is None:
        raise ValueError("The start token is not valid")
    return layout.cache / f"started-{token}.json"


def launch_command(folder: Path, token: str) -> list[str]:
    if sys.platform == "darwin":
        app = str(folder / "SbobinAI.app")
        return ["/usr/bin/open", "-n", app, "--args", "--started", token]
    return [str(folder / "SbobinAI.exe"), "--started", token]


def open_installed(folder: Path, *, wait: float = START_SECONDS, command=launch_command) -> None:
    """Start the installed app and return once it reports that its page is displayed."""
    token = uuid.uuid4().hex
    signal = start_signal(ins.Layout(folder), token)
    process = subprocess.Popen(command(folder, token), cwd=folder)
    opener = sys.platform == "darwin"  # "open" ends at once; elsewhere this is the app itself
    deadline = time.monotonic() + wait
    try:
        while time.monotonic() < deadline:
            ended = process.poll()  # before the file, so that a last message is not missed
            if signal.is_file():
                answer = json.loads(signal.read_text(encoding="utf-8"))
                if answer.get("error"):
                    raise RuntimeError(f"SbobinAI could not start: {answer['error']}")
                return
            if ended is not None and (ended != 0 or not opener):
                raise RuntimeError(f"SbobinAI closed while starting (code {ended})")
            time.sleep(0.1)
        raise RuntimeError(f"SbobinAI did not answer within {wait:.0f} seconds")
    finally:
        signal.unlink(missing_ok=True)


def report_start(layout: ins.Layout, token: str | None, error: str | None = None) -> None:
    """Tell a waiting setup window how the start went; written whole, then renamed."""
    if not token:
        return
    signal = start_signal(layout, token)
    if signal.exists():
        return
    signal.parent.mkdir(parents=True, exist_ok=True)
    partial = signal.with_suffix(".tmp")
    partial.write_text(json.dumps({"error": error}), encoding="utf-8")
    partial.replace(signal)


def show_message(text: str) -> None:
    """A plain system message, for problems that prevent any window of ours."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.MessageBoxW(None, text, "SbobinAI", 0x40)
    elif sys.platform == "darwin":
        script = 'on run argv\ndisplay alert "SbobinAI" message (item 1 of argv)\nend run'
        subprocess.run(["/usr/bin/osascript", "-e", script, text], check=False)
    else:
        print(text, file=sys.stderr)


def web_view_ready() -> bool:
    from ..adapters.machine import webview2_version

    if sys.platform != "win32" or webview2_version():
        return True
    show_message(
        "Windows needs the Microsoft Edge WebView2 Runtime to show this app.\n"
        "Install it from the page that opens now, then start SbobinAI again."
    )
    os.startfile(WEBVIEW2_PAGE)
    return False


def visual_cpp_problem() -> str | None:
    """The speech engine and speech detection need this runtime; the package has no copy."""
    from ..adapters.machine import VISUAL_CPP_MINIMUM, visual_cpp_version

    if sys.platform != "win32":
        return None
    version = visual_cpp_version()
    if version is not None and version >= VISUAL_CPP_MINIMUM:
        return None
    needed = ".".join(map(str, VISUAL_CPP_MINIMUM))
    found = f"version {'.'.join(map(str, version))} is installed" if version else "it is missing"
    return (
        f"SbobinAI needs the Microsoft Visual C++ v14 Redistributable (X64), version {needed} "
        f"or later: {found}."
    )


def visual_cpp_ready() -> bool:
    problem = visual_cpp_problem()
    if problem is None:
        return True
    show_message(
        f"{problem}\nInstall the X64 version, free, from the Microsoft page that opens now, "
        "then start SbobinAI again."
    )
    os.startfile(VISUAL_CPP_PAGE)
    return False


def icon_path() -> str | None:
    name = "sbobina.ico" if sys.platform == "win32" else "sbobina-icon.png"
    for folder in (setup.res.BUNDLED, ASSETS):
        if (folder / name).is_file():
            return str(folder / name)
    return None


def setup_window(program: setup.Program, mode: str, root: Path | None) -> int:
    import webview

    if not web_view_ready() or (mode != "uninstall" and not visual_cpp_ready()):
        return 1
    storage = Path(tempfile.mkdtemp(prefix="sbobinai-setup-"))
    bridge = setup.SetupBridge(program, mode, root, storage, open_installed)
    window = webview.create_window(
        "Uninstall SbobinAI" if mode == "uninstall" else "Install SbobinAI",
        str(ASSETS / "setup.html"),
        js_api=bridge,
        width=900,
        height=720,
        min_size=(760, 620),
        background_color="#fff4dc",
    )
    bridge._window = window
    window.events.closing += bridge.can_close
    try:
        webview.start(storage_path=str(storage), icon=icon_path())
    finally:
        bridge.wait()
        shutil.rmtree(storage, ignore_errors=True)
        if bridge._removed:
            setup.shortcuts.remove_system_traces()
    return end_process(0)


def prepare_app(program: setup.Program, layout: ins.Layout) -> Path:
    """Environment, port and configuration of this start; returns the configuration."""
    setup.enter_environment(layout, program)
    os.chdir(layout.cache)
    settings = installer.read_settings(layout)
    engine = [
        process
        for process in setup.machine.own_processes(layout.root)
        if (process.info["name"] or "").lower().startswith("llama-server")
        and not setup.machine.has_living_parent(process)
    ]
    setup.machine.stop_processes(engine)  # left behind by a crash; it holds our port
    port = installer.choose_port(settings, port_available)
    if port != settings.get("port"):
        installer.write_settings(layout, port=port)
    return setup.packaged_config(layout, program)


def open_app(program: setup.Program, layout: ins.Layout, token: str | None = None) -> int:
    from .__main__ import open_window

    if not web_view_ready() or not visual_cpp_ready():
        return 1
    config = prepare_app(program, layout)
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(setup.shortcuts.BUNDLE_ID)
    return open_window(
        config,
        storage=layout.cache / "webview",
        icon=icon_path(),
        on_loaded=lambda: report_start(layout, token),
    )


# ------------------------------------------------------------------ without a window


def install_here(program: setup.Program, args) -> int:
    folder = (
        Path(args.folder).expanduser().absolute() if args.folder else locations.default_folder()
    )
    if not args.allow_temporary and not ins.is_installation(folder):
        locations.refuse_unsuitable(folder)
    session = setup.InstallSession(program)
    report, advice = session.machine(folder)
    profile = {"quality": installer.QUALITY, "light": installer.LIGHT}.get(
        args.model, advice.profile
    )
    plan = session.plan(folder, profile)
    print(f"{report.system}, {report.processor}, {report.memory_bytes / installer.GIB:.0f} GB")
    print(f"Recommended: {advice.profile} ({advice.reason})")
    for item in plan["items"]:
        print(f"  {item['bytes'] / 1e6:8.1f} MB  {item['label']}  [{item['license']}]")
    for warning in locations.warnings(folder):
        print(f"WARNING: {warning}")
    print(f"To download: {plan['download_bytes'] / 1e9:.2f} GB into {folder}")
    problem = visual_cpp_problem()
    if problem:
        print(f"{problem}\nInstall it from {VISUAL_CPP_PAGE}")
        if args.yes:
            print("Nothing was installed.")
            return 1
    if not args.yes:
        print("Nothing was installed. Add --yes to accept the download.")
        return 2
    if not args.accept_license and not acceptance.accepted(ins.Layout(folder).settings):
        name = setup.facts()["license_name"]
        print(f"Nothing was installed. Read the license ({name}): --show-license")
        print("Add --accept-license when the user of this computer accepts it.")
        return 2
    session.license_accepted = args.accept_license
    started = time.monotonic()
    ok = session.run(folder, profile, make_shortcuts=args.shortcuts, skills=args.agent_skills)
    view = session.view()
    for check in view["checks"]:
        print(f"  {check['state']:8} {check['label']}: {check['detail']}")
    for item in view["downloads"]:
        if item["error"]:
            print(f"  {item['state']:8} {item['label']}: {item['error']}")
    if view["agents"]:
        print(f"  skill    {', '.join(view['agents'])}")
    for warning in view["warnings"]:
        print(f"WARNING: {warning}")
    if view["sample"]:
        print(f"  sample   {view['sample']['text']}")
    print(f"{'Installed' if ok else 'Not installed'} in {time.monotonic() - started:.0f} s")
    if view["error"]:
        print(f"ERROR: {view['error']}", file=sys.stderr)
    return 0 if ok else 1


def uninstall_here(root: Path, args) -> int:
    plan = setup.uninstall_plan(root)
    print(f"Folder: {plan.root}")
    for group in plan.groups:
        print(f"  remove {group.bytes / 1e6:9.1f} MB  {group.files:5} files  {group.label}")
    for item in plan.outside:
        print(f"  remove {item.get('path')}")
    verb = "DELETE" if args.delete_data else "keep  "
    print(f"  {verb} {plan.data.bytes / 1e6:9.1f} MB  {plan.data.files:5} files  {plan.data.label}")
    if plan.processes:
        print(f"  stop   {', '.join(sorted(set(plan.processes)))}")
    if not args.yes:
        print("Nothing was removed. Add --yes to remove the items above.")
        return 2
    if args.delete_data and args.confirm != setup.DELETE_WORD:
        print(f"Add --confirm {setup.DELETE_WORD} to delete your recordings.", file=sys.stderr)
        return 2
    result = setup.run_uninstall(root, delete_data=args.delete_data)
    for name in result.kept:
        print(f"  left, not installed by SbobinAI: {name}")
    for problem in result.failed:
        print(f"  could not remove {problem}", file=sys.stderr)
    print(f"Removed {result.removed_bytes / 1e6:.1f} MB")
    return 1 if result.failed else 0


def parse(argv: list[str]):
    parser = argparse.ArgumentParser(prog="SbobinAI")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--install", action="store_true", help="install without a window")
    mode.add_argument("--uninstall", action="store_true", help="remove this installation")
    mode.add_argument("--repair", action="store_true", help="check and complete this installation")
    parser.add_argument("--no-window", action="store_true", help="with --uninstall or --repair")
    parser.add_argument("--folder", help="with --install: installation folder")
    parser.add_argument("--model", choices=("quality", "light"), help="with --install")
    parser.add_argument("--shortcuts", action="store_true", help="with --install")
    parser.add_argument(
        "--agent-skills", action="store_true", help="with --install: skill for the AI agents here"
    )
    parser.add_argument("--delete-data", action="store_true", help="with --uninstall --no-window")
    parser.add_argument("--confirm", help="word that confirms --delete-data")
    parser.add_argument("--started", help=argparse.SUPPRESS)
    parser.add_argument("--allow-temporary", action="store_true", help="with --install: for tests")
    parser.add_argument("--yes", action="store_true", help="accept the plan that was printed")
    parser.add_argument("--show-license", action="store_true", help="print the license and stop")
    parser.add_argument(
        "--accept-license", action="store_true", help="with --install or --repair: accept it"
    )
    args = parser.parse_args(argv)
    if args.no_window and not (args.install or args.uninstall or args.repair):
        parser.error("--no-window needs --install, --repair or --uninstall")
    return args


def absolute_files(arguments: list[str]) -> list[str]:
    """Paths typed by the user refer to their folder, not to the one of the app."""
    result, previous = [], ""
    for item in arguments:
        if previous in {"--file", "--prompt-file"}:
            item = os.path.abspath(item)
        elif item.startswith(("--file=", "--prompt-file=")):
            name, _, value = item.partition("=")
            item = f"{name}={os.path.abspath(value)}"
        result.append(item)
        previous = item
    return result


def run(argv: list[str], executable: Path) -> int:
    program = find_program(executable)
    installed = ins.is_installation(program.root)
    layout = ins.Layout(program.root)
    if argv and argv[0] == "--cli":  # any command of the sbobinai CLI, privately configured
        if not installed:
            raise RuntimeError("--cli needs an installation")
        from .. import cli
        from ..repl import TAKES_CONFIG

        rest = absolute_files(argv[1:])  # before the working folder changes
        config = prepare_app(program, layout)
        os.environ["SBOBINAI_COMMAND"] = str(program.root / setup.command_name())
        if rest and rest[0] in {"run", "watch", "doctor"}:
            problem = visual_cpp_problem()
            if problem:
                raise RuntimeError(f"{problem} Install it from {VISUAL_CPP_PAGE}")
            rest.append("--manage-server")
        if rest and rest[0] in TAKES_CONFIG and not any(x.startswith("--config") for x in rest):
            rest += ["--config", str(config)]
        return cli.main(rest)
    args = parse(argv)
    if args.show_license:
        print(license_text())
        return 0
    if args.install:
        return install_here(program, args)
    if args.uninstall:
        if not installed:
            raise RuntimeError("There is no SbobinAI installation beside this uninstaller.")
        os.chdir(tempfile.gettempdir())  # the folder itself must be removable
        if args.no_window:
            return uninstall_here(program.root, args)
        return setup_window(program, "uninstall", program.root)
    if args.repair and args.no_window:
        if not installed:
            raise RuntimeError("There is no SbobinAI installation to repair.")
        chosen = installer.read_settings(layout).get("profile")
        args.folder = str(program.root)
        args.model = args.model or {installer.QUALITY: "quality", installer.LIGHT: "light"}.get(
            chosen
        )
        return install_here(program, args)
    complete = installed and ins.read_record(program.root).get("complete") is True
    if complete and not args.repair:
        try:
            code = open_app(program, layout, args.started)
        except Exception as exc:
            report_start(layout, args.started, str(exc) or type(exc).__name__)
            raise
        if code:
            report_start(layout, args.started, "the window could not be shown")
        return end_process(code)
    return setup_window(program, "install", program.root if installed else None)


def main(argv: list[str] | None = None) -> int:
    argv = [item for item in (sys.argv[1:] if argv is None else argv) if item[:4] != "-psn"]
    setup.clean_environment()
    windowless = sys.stdout is None or sys.stderr is None  # pythonw.exe
    if windowless:
        sys.stdout = sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    executable = Path(sys.executable).resolve(strict=False)
    try:
        return run(argv, executable)
    except Exception as exc:
        text = str(exc) or type(exc).__name__
        if "--install" in argv or "--no-window" in argv or "--cli" in argv:
            print(f"ERROR: {text}", file=sys.stderr)
        else:
            show_message(text)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
