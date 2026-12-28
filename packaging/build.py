"""Assemble the desktop packages on macOS from pinned, verified parts.

    python3 packaging/build.py macos-arm64 [--output DIR] [--work DIR]
    python3 packaging/build.py windows-x64 [--output DIR] [--work DIR]

macOS: SbobinAI.app in a .dmg, signed ad hoc. Windows: a .zip (assembled, never run here).
Every download is checked against packaging/sources.json. Needs the Command Line Tools.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import plistlib
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))
from audio_transcript.desktop.about import LICENSE_FILES, facts, project_table  # noqa: E402

ABOUT = facts()
SOURCES = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
PYTHON = SOURCES["python_version"]
BUNDLE_ID = "io.github.massimilianoc.sbobinai"
MINIMUM_MACOS = "14.0"  # required by the onnxruntime wheel
# Parts of the standard library the app never uses.
UNUSED = ("test", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3", "pydoc_data")
UNUSED_FILES = re.compile(r"(_test|_ctypes_test|_tkinter|_xx|xxlimited|tcl|tk9|libtommath)", re.I)
UNUSED_NAMES = {"turtle.py"}


def run(*command, **options) -> None:
    subprocess.run([str(item) for item in command], check=True, **options)


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fetch(entry: dict, cache: Path) -> Path:
    path = cache / entry["file"]
    if not (path.is_file() and digest(path) == entry["sha256"]):
        partial = path.with_name(path.name + ".part")
        with urllib.request.urlopen(entry["url"], timeout=120) as source, partial.open("wb") as out:
            shutil.copyfileobj(source, out)
        if digest(partial) != entry["sha256"]:
            partial.unlink()
            raise SystemExit(f"SHA-256 mismatch: {entry['file']}")
        partial.replace(path)
    return path


def unpack_wheel(path: Path, site: Path) -> None:
    """Install a wheel by copying: scripts are not needed, only packages."""
    with zipfile.ZipFile(path) as wheel:
        for name in wheel.namelist():
            if name.endswith("/") or ".." in Path(name).parts:
                continue
            data = re.match(r"[^/]+\.data/([^/]+)/(.+)", name)
            if data is None:
                target = site / name
            elif data[1] in {"purelib", "platlib"}:
                target = site / data[2]
            else:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(wheel.read(name))


def unpack_proxy_tools(path: Path, site: Path) -> None:
    """The only dependency without a wheel: one pure Python module."""
    with tarfile.open(path) as archive:
        for member in archive.getmembers():
            parts = Path(member.name).parts
            if member.isfile() and parts[1:2] == ("proxy_tools",) and parts[-1].endswith(".py"):
                target = site / "proxy_tools" / parts[-1]
                target.parent.mkdir(exist_ok=True)
                target.write_bytes(archive.extractfile(member).read())
            elif member.isfile() and parts[1:] == ("PKG-INFO",):
                info = site / "proxy_tools-0.1.0.dist-info"
                info.mkdir(exist_ok=True)
                (info / "METADATA").write_bytes(archive.extractfile(member).read())


def slim(library: Path, extensions: Path) -> None:
    for name in UNUSED:
        shutil.rmtree(library / name, ignore_errors=True)
    for name in UNUSED_NAMES:
        (library / name).unlink(missing_ok=True)
    for folder in library.glob("config-*"):
        shutil.rmtree(folder)
    for path in extensions.iterdir():
        if path.is_file() and UNUSED_FILES.match(path.name):
            path.unlink()
    for name in ("pip", "setuptools"):
        for path in (library / "site-packages").glob(f"{name}*"):
            shutil.rmtree(path)


def install_app(site: Path) -> None:
    """The application, the pinned manifest, the config template and the test recording."""
    shutil.copytree(
        ROOT / "src" / "audio_transcript",
        site / "audio_transcript",
        ignore=shutil.ignore_patterns("__pycache__", ".DS_Store", ".shot-*"),
    )
    bundled = site / "audio_transcript" / "bundled"
    bundled.mkdir()
    for path in (
        ROOT / "config" / "resources.json",
        ROOT / "config" / "config.example.toml",
        ROOT / "docs" / "brand" / "sbobina.ico",
    ):
        shutil.copyfile(path, bundled / path.name)


def metadata(site: Path) -> None:
    """Package metadata from pyproject.toml: the app reads its license and author from here."""
    project = project_table()
    folder = site / f"sbobinai-{project['version']}.dist-info"
    (folder / "licenses").mkdir(parents=True)
    (folder / "METADATA").write_text(
        "Metadata-Version: 2.4\n"
        f"Name: {project['name']}\nVersion: {project['version']}\n"
        f"Summary: {project['description']}\nAuthor: {project['authors'][0]['name']}\n"
        f"License-Expression: {project['license']}\n"
        + "".join(f"License-File: {name}\n" for name in LICENSE_FILES)
        + "".join(f"Project-URL: {name}, {url}\n" for name, url in project["urls"].items()),
        encoding="utf-8",
    )
    for name in LICENSE_FILES:
        shutil.copyfile(ROOT / name, folder / "licenses" / name)


# Parts without a license text of their own in the wheels and in the Python build.
# The texts are in packaging/licenses, copied unchanged from their publishers.
EMBEDDED = {
    "bzip2": "bzip2, in Python: bzip2 license",
    "expat": "Expat, in Python: MIT",
    "libffi": "libffi, in Python: MIT",
    "liblzma": "XZ Utils (liblzma), in Python: public domain",
    "mpdecimal": "mpdecimal, in Python: BSD-2-Clause",
    "openssl-3": "OpenSSL 3, in Python: Apache-2.0",
    "sqlite": "SQLite, in Python: public domain",
    "zlib": "zlib, in Python: zlib license",
    "zlib-ng": "zlib-ng, in Python: zlib license",
    "zstd": "Zstandard, in Python: BSD-3-Clause",
    "werkzeug": "Werkzeug code in proxy_tools: BSD-3-Clause",
}
EMBEDDED_HERE = {
    "macos-arm64": {
        "libedit": "libedit, in Python: BSD-3-Clause",
        "libuuid": "libuuid, in Python: BSD-3-Clause",
        "ncurses": "ncurses, in Python: MIT-style (X11)",
    },
    "windows-x64": {
        "distlib": "Launchers (simple_launcher by Vinay Sajip, from distlib): PSF License",
        "webview2": "Microsoft WebView2 SDK 1.0.3856.49, in pywebview: BSD-3-Clause",
    },
}


def notices(site: Path, target: Path, platform_id: str) -> None:
    """Licenses of everything in the package, and where the source code is."""
    commit = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
    ).stdout.strip()
    lines = [
        f"SbobinAI {ABOUT['version']}, {ABOUT['copyright']}",
        f"License: {ABOUT['license_name']} ({', '.join(LICENSE_FILES)})",
        f"Source code of this build: {ABOUT['project']} commit {commit}",
        "",
        "Parts included in this package (license texts are in the named folders):",
        f"- Python {SOURCES[platform_id]['python']['file']}: PSF License, python/ folder",
    ]
    for info in sorted(site.glob("*.dist-info")):
        if info.name.startswith("sbobinai-"):
            continue
        fields = dict(
            line.split(": ", 1)
            for line in (info / "METADATA")
            .read_text(encoding="utf-8")
            .split("\n\n")[0]
            .splitlines()
            if re.match(r"(Name|Version|License|License-Expression): ", line)
        )
        name = fields.get("License-Expression") or fields.get("License") or "see its folder"
        lines.append(f"- {fields['Name']} {fields['Version']}: {name[:80]}, {info.name}")
    lines.append("- Lilita One and Nunito fonts: SIL Open Font License 1.1, desktop/assets")
    if platform_id == "macos-arm64":
        lines += [
            "- FFmpeg 8.1.4: LGPL 2.1 or later; LAME 3.100: LGPL 2.0. Both in ffmpeg/.",
            "  Built by packaging/build-ffmpeg-macos.sh from the unmodified sources:",
            *(
                f"  {item['url']} (SHA-256 {item['sha256']})"
                for item in SOURCES[platform_id]["sources"]
            ),
        ]
    if platform_id == "windows-x64":
        lines += [
            "- NumPy, modified: its private copy of msvcp140.dll is removed and its modules load",
            "  the file of the installed Microsoft Visual C++ runtime (packaging/build.py).",
            "- Microsoft Visual C++ runtime, unmodified files that are part of CPython",
            "  (vcruntime140.dll, vcruntime140_1.dll):",
            "  Copyright (c) Microsoft Corporation, Microsoft Visual Studio Distributable Code",
            "  terms, https://visualstudio.microsoft.com/license-terms/ and",
            "  https://aka.ms/vs/17/redistribution",
        ]
    embedded = EMBEDDED | EMBEDDED_HERE[platform_id]
    lines += [f"- {label}" for label in embedded.values()]
    lines += [
        "- Test recording: John F. Kennedy, 1961 inaugural address, public domain.",
        "",
        "Setup downloads the speech model, llama.cpp and speech detection from their",
        "publishers after your consent; their licenses are shown before the download.",
    ]
    target.mkdir(parents=True, exist_ok=True)
    for path in sorted([*site.rglob("*"), *target.parent.glob("ffmpeg/*")]):
        named = re.match(r"(licen[cs]e|copying|notice|thirdparty|ofl)", path.name, re.I)
        if named and path.is_file() and path.suffix not in {".py", ".pyc", ".html", ".js"}:
            if "sbobinai-" not in str(path.relative_to(target.parent)):
                name = path.relative_to(target.parent).as_posix()
                lines += ["", "=" * 72, name, "=" * 72, path.read_text("utf-8", "replace")]
    for name, label in embedded.items():
        content = (HERE / "licenses" / f"{name}.txt").read_text("utf-8")
        lines += ["", "=" * 72, label, "=" * 72, content]
    text = "\n".join(lines) + "\n"
    for folder in (target, site / "audio_transcript" / "bundled"):  # the app shows the second
        (folder / "THIRD-PARTY.txt").write_text(text, encoding="utf-8")
    for name in LICENSE_FILES:
        shutil.copyfile(ROOT / name, target / name)


def compile_python(interpreter: Path, folder: Path) -> None:
    """Precompiled files without machine paths; the app folder is never written at run time."""
    run(
        interpreter, "-I", "-m", "compileall", "-q", "-j", "0", "-s", folder,
        "--invalidation-mode", "unchecked-hash", folder, stdout=subprocess.DEVNULL,
    )  # fmt: skip


def version() -> str:
    text = (ROOT / "src" / "audio_transcript" / "__init__.py").read_text(encoding="utf-8")
    return re.search(r'__version__ = "([^"]+)"', text)[1]


def macos_bundle(app: Path, name: str, identifier: str, work: Path) -> None:
    (app / "Contents" / "MacOS").mkdir(parents=True)
    (app / "Contents" / "Resources").mkdir()
    shutil.copyfile(
        ROOT / "docs" / "brand" / "sbobina.icns", app / "Contents" / "Resources" / "sbobina.icns"
    )
    executable = app / "Contents" / "MacOS" / name
    run(
        "clang", "-O2", "-Wall", "-Werror", "-arch", "arm64",
        f"-mmacosx-version-min={MINIMUM_MACOS}", f'-DPYTHON_VERSION="{PYTHON}"',
        "-o", executable, HERE / "launcher-macos.c", cwd=work,
    )  # fmt: skip
    with (app / "Contents" / "Info.plist").open("wb") as stream:
        plistlib.dump(
            {
                "CFBundleName": name,
                "CFBundleDisplayName": name,
                "CFBundleIdentifier": identifier,
                "CFBundleExecutable": name,
                "CFBundleIconFile": "sbobina",
                "CFBundlePackageType": "APPL",
                "CFBundleShortVersionString": version(),
                "CFBundleVersion": version(),
                "NSHumanReadableCopyright": f"{ABOUT['copyright']}. {ABOUT['license_name']}",
                "LSMinimumSystemVersion": MINIMUM_MACOS,
                "LSArchitecturePriority": ["arm64"],
                "NSHighResolutionCapable": True,
                "LSApplicationCategoryType": "public.app-category.productivity",
            },
            stream,
        )


def build_macos(work: Path, cache: Path, parts: dict, output: Path) -> Path:
    stage = work / "dmg"
    app = stage / "SbobinAI.app"
    macos_bundle(app, "SbobinAI", BUNDLE_ID, work)
    inside = app / "Contents" / "Resources"
    with tarfile.open(parts["python"]) as archive:
        archive.extractall(inside, filter="tar")
    python = inside / "python"
    library = python / "lib" / f"python{PYTHON}"
    interpreter = python / "bin" / f"python{PYTHON}"
    slim(library, library / "lib-dynload")
    for path in python.joinpath("lib").iterdir():
        if path.name.startswith(("tcl", "tk", "itcl", "thread", "libtcl", "pkgconfig")):
            shutil.rmtree(path) if path.is_dir() else path.unlink()
    for name in ("include", "share"):
        shutil.rmtree(python / name, ignore_errors=True)
    for path in python.joinpath("bin").iterdir():
        if path.name != interpreter.name:
            path.unlink()
    site = library / "site-packages"
    fill_site(site, parts)
    ffmpeg = cache / "ffmpeg-macos-arm64"
    if not (ffmpeg / "ffprobe").is_file():
        run(HERE / "build-ffmpeg-macos.sh", cache, work / "ffmpeg-build", ffmpeg)
    shutil.copytree(ffmpeg, inside / "ffmpeg")
    notices(site, inside / "licenses", "macos-arm64")
    compile_python(interpreter, library)
    remover = inside / "Uninstall SbobinAI.app"
    macos_bundle(remover, "Uninstall SbobinAI", BUNDLE_ID + ".uninstall", work)
    for path in sorted(inside.rglob("*")):
        if path.is_file() and not path.is_symlink() and is_macho(path):
            run("codesign", "--force", "--sign", "-", path, stderr=subprocess.DEVNULL)
    for bundle in (remover, app):
        run("codesign", "--force", "--sign", "-", bundle)
        run("codesign", "--verify", "--strict", bundle)
    image = output / f"SbobinAI-{version()}-macos-arm64.dmg"
    image.unlink(missing_ok=True)
    run(
        "hdiutil", "create", "-quiet", "-volname", "SbobinAI", "-srcfolder", stage,
        "-fs", "HFS+", "-format", "ULFO", image,
    )  # fmt: skip
    return image


def is_macho(path: Path) -> bool:
    with path.open("rb") as stream:
        return stream.read(4) in {b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe"}


def fill_site(site: Path, parts: dict) -> None:
    for wheel in parts["wheels"]:
        unpack_wheel(wheel, site)
    unpack_proxy_tools(parts["proxy_tools"], site)
    install_app(site)
    metadata(site)
    shutil.copyfile(parts["sample"], site / "audio_transcript" / "bundled" / "sample.wav")


# Visual C++ runtime files that belong to CPython and to the NumPy wheel. The package adds
# none: setup asks the user for the redistributable from Microsoft (desktop/packaged.py).
RUNTIME_FILE = re.compile(
    r"(msvcp|msvcr|vcruntime|concrt|vcomp|vccorlib|mfc|ucrtbase|api-ms-)", re.I
)
RUNTIME_OF_OTHERS = re.compile(r"vcruntime140(_1)?\.dll")


def use_system_cpp_runtime(site: Path) -> list[str]:
    """Let NumPy load msvcp140.dll of the installed Visual C++ runtime, not a private copy.

    The wheel renames the file and its references; this restores the original name in place.
    """
    changed = []
    for library in sorted((site / "numpy.libs").glob("msvcp140-*.dll")):
        private = library.name.encode() + b"\0"
        system = b"msvcp140.dll\0".ljust(len(private), b"\0")
        for path in sorted(site.rglob("*")):
            if path.suffix.lower() in {".pyd", ".dll"} and path != library:
                data = path.read_bytes()
                if private in data:
                    path.write_bytes(data.replace(private, system))
                    changed.append(path.name)
        library.unlink()
    if not changed:
        raise SystemExit("NumPy no longer carries its own msvcp140.dll: review this step")
    return changed


def refuse_added_runtime(python: Path) -> None:
    for path in python.rglob("*.dll"):
        name = path.relative_to(python).as_posix()
        if RUNTIME_FILE.match(path.name) and not RUNTIME_OF_OTHERS.fullmatch(name):
            raise SystemExit(f"The package must not add a Microsoft runtime file: {name}")


def allow_downloaded_libraries(python: Path) -> None:
    """Let .NET load the window library when Windows marks the files as downloaded.

    Explorer copies the mark of a downloaded ZIP to every extracted file, and .NET Framework
    then refuses the libraries of pythonnet and WebView2. This is its documented setting.
    """
    text = (
        '<?xml version="1.0" encoding="utf-8"?>\n<configuration>\n  <runtime>\n'
        '    <loadFromRemoteSources enabled="true"/>\n  </runtime>\n</configuration>\n'
    )
    for name in ("python.exe", "pythonw.exe"):
        if not (python / name).is_file():
            raise SystemExit(f"{name} is missing from the private Python")
        (python / f"{name}.config").write_text(text, encoding="utf-8", newline="")


def windows_launcher(stub: bytes, arguments: str) -> bytes:
    """A small .exe that starts the private pythonw.exe beside it, wherever the folder is."""
    code = (
        "import sys\n"
        "from audio_transcript.desktop.packaged import main\n"
        f"sys.exit(main({arguments}))\n"
    )
    archive = io.BytesIO()
    with zipfile.ZipFile(archive, "w") as bundle:
        bundle.writestr(zipfile.ZipInfo("__main__.py", (2026, 1, 1, 0, 0, 0)), code)
    line = b"#!<launcher_dir>\\program\\python\\pythonw.exe -I -B -X utf8\n"
    return stub + line + archive.getvalue()


def build_windows(work: Path, cache: Path, parts: dict, output: Path) -> Path:
    top = work / "SbobinAI Setup"
    program = top / "program"
    program.mkdir(parents=True)
    with tarfile.open(parts["python"]) as archive:
        archive.extractall(program, filter="tar")
    python = program / "python"
    library = python / "Lib"
    stub = (library / "site-packages/pip/_vendor/distlib/w64.exe").read_bytes()
    slim(library, python / "DLLs")
    for name in ("include", "libs", "tcl", "Scripts", "share"):
        shutil.rmtree(python / name, ignore_errors=True)
    site = library / "site-packages"
    fill_site(site, parts)
    print("System C++ runtime for: " + ", ".join(use_system_cpp_runtime(site)))
    refuse_added_runtime(python)
    allow_downloaded_libraries(python)
    notices(site, program / "licenses", "windows-x64")
    # Compiled files do not depend on the system: use the same Python version for macOS.
    helper = work / "helper"
    with tarfile.open(parts["helper"]) as archive:
        archive.extractall(helper, filter="tar")
    compile_python(helper / "python" / "bin" / f"python{PYTHON}", library)
    shutil.copyfile(ROOT / "docs" / "brand" / "sbobina.ico", program / "sbobina.ico")
    app = windows_launcher(stub, "")
    (top / "Install SbobinAI.exe").write_bytes(app)
    (program / "SbobinAI.exe").write_bytes(app)
    (program / "Uninstall SbobinAI.exe").write_bytes(
        windows_launcher(stub, "['--uninstall', *sys.argv[1:]]")
    )
    (top / "READ ME FIRST.txt").write_text(
        "1. Extract this whole ZIP file (right click, Extract All).\r\n"
        "2. Open the extracted folder and double-click Install SbobinAI.\r\n"
        "   If the Microsoft Visual C++ runtime is missing or old, setup opens its page.\r\n"
        "3. If Windows shows a blue warning, choose More info, then Run anyway.\r\n"
        "   This preview is not signed yet.\r\n\r\n"
        f"{ABOUT['copyright']} - {ABOUT['license_name']} - {ABOUT['project']}\r\n",
        encoding="utf-8",
        newline="",
    )
    target = output / f"SbobinAI-{version()}-windows-x64.zip"
    target.unlink(missing_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for path in sorted(top.rglob("*")):
            if path.is_file():
                bundle.write(path, path.relative_to(work).as_posix())
    return target


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("platform", choices=("macos-arm64", "windows-x64"))
    parser.add_argument("--output", type=Path, default=ROOT / "dist")
    parser.add_argument("--work", type=Path, default=ROOT / "build" / "packaging")
    args = parser.parse_args()
    if sys.platform != "darwin":
        raise SystemExit("Run this on a Mac with the Command Line Tools")
    cache = args.work.resolve() / "downloads"
    work = args.work.resolve() / args.platform
    shutil.rmtree(work, ignore_errors=True)
    for folder in (cache, work, args.output):
        folder.mkdir(parents=True, exist_ok=True)
    chosen = SOURCES[args.platform]
    entries = [chosen["python"], *chosen["wheels"], *chosen.get("sources", []), *SOURCES["common"]]
    if args.platform != "macos-arm64":  # never twice: the downloads run in parallel
        entries.append(SOURCES["macos-arm64"]["python"])
    with ThreadPoolExecutor(6) as pool:
        files = dict(
            zip(
                [e["file"] for e in entries],
                pool.map(lambda e: fetch(e, cache), entries),
                strict=True,
            )
        )
    parts = {
        "python": files[chosen["python"]["file"]],
        "helper": files[SOURCES["macos-arm64"]["python"]["file"]],
        "wheels": [files[item["file"]] for item in chosen["wheels"]],
        "proxy_tools": files["proxy_tools-0.1.0.tar.gz"],
        "sample": files["jfk.wav"],
    }
    build = build_macos if args.platform == "macos-arm64" else build_windows
    package = build(work, cache, parts, args.output.resolve())
    print(f"{package}\n{package.stat().st_size / 1e6:.1f} MB\nSHA-256 {digest(package)}")


if __name__ == "__main__":
    os.umask(0o022)
    main()
