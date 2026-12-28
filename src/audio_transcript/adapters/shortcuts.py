"""The only things the installer puts outside its folder, and their careful removal.

Every item is a small dictionary kept in the install record. Removal checks that the item
still is what the installer made; anything changed since then is left alone.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

from .process import hidden_process

BUNDLE_ID = "io.github.massimilianoc.sbobinai"
UNINSTALL_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
KEY_PREFIX = "SbobinAI-"


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def system_traces(home: Path | None = None) -> list[Path]:
    """What macOS itself keeps for an app with a web view, named after the bundle id."""
    if sys.platform != "darwin" and home is None:
        return []
    library = (home or Path.home()) / "Library"
    # The per-user cache folder, which ignores TMPDIR (confstr number of macOS). Its sibling T
    # holds empty folders of WebKit that macOS protects and clears itself: not listed here.
    cache = None if home else os.confstr(65538)
    names = []
    for bundle in (BUNDLE_ID, BUNDLE_ID + ".uninstall"):
        names += [
            library / "WebKit" / bundle,
            library / "Caches" / bundle,
            library / "HTTPStorages" / bundle,
            library / "HTTPStorages" / f"{bundle}.binarycookies",
            library / "Preferences" / f"{bundle}.plist",
            library / "Saved Application State" / f"{bundle}.savedState",
        ]
        if cache:
            names.append(Path(cache) / bundle)
            names += [
                Path(cache) / f"com.apple.WebKit.{part}+{bundle}"
                for part in ("GPU", "Networking", "WebContent")
            ]
    return names


def remove_system_traces(home: Path | None = None) -> list[str]:
    """Delete those folders; exact names only, and a link is never followed."""
    removed = []
    for path in system_traces(home):
        try:
            if path.is_symlink() or path.is_file():
                path.unlink()
            elif path.is_dir():
                shutil.rmtree(path)
            else:
                continue
            removed.append(str(path))
        except OSError:
            continue  # reported by the caller through what is still there
    return removed


# ------------------------------------------------------------------ create


def create_shortcuts(root: Path, version: str, size_bytes: int, about: dict) -> list[dict]:
    if sys.platform == "darwin":
        return _desktop_link(root / "SbobinAI.app", Path.home() / "Desktop")
    if sys.platform == "win32":
        return [*_windows_shortcuts(root), _registry_entry(root, version, size_bytes, about)]
    return []


def _desktop_link(target: Path, desktop: Path) -> list[dict]:
    link = desktop / "SbobinAI"
    if link.is_symlink() and Path(os.readlink(link)) == target:
        return [{"kind": "link", "path": str(link), "target": str(target)}]
    if link.exists() or link.is_symlink():
        raise OSError(f"{link} already exists and is something else")
    link.symlink_to(target, target_is_directory=True)
    return [{"kind": "link", "path": str(link), "target": str(target)}]


_SHORTCUT_SCRIPT = """
$ErrorActionPreference = 'Stop'
$shell = New-Object -ComObject WScript.Shell
$places = @([Environment]::GetFolderPath('Desktop'), [Environment]::GetFolderPath('Programs'))
foreach ($place in $places) {
    $path = Join-Path $place 'SbobinAI.lnk'
    if (Test-Path -LiteralPath $path) {
        if ($shell.CreateShortcut($path).TargetPath -ne $env:SBOBINAI_TARGET) { continue }
    }
    $link = $shell.CreateShortcut($path)
    $link.TargetPath = $env:SBOBINAI_TARGET
    $link.WorkingDirectory = Split-Path -Parent $env:SBOBINAI_TARGET
    $link.IconLocation = $env:SBOBINAI_ICON
    $link.Description = 'Private transcription on this computer'
    $link.Save()
    [Console]::Out.WriteLine($path)
}
"""


def _windows_shortcuts(root: Path) -> list[dict]:
    result = subprocess.run(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", _SHORTCUT_SCRIPT],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=60,
        env={
            **os.environ,
            "SBOBINAI_TARGET": str(root / "SbobinAI.exe"),
            "SBOBINAI_ICON": str(root / "program" / "sbobina.ico"),
        },
        **hidden_process(),
    )
    items = []
    for line in (result.stdout or "").splitlines():
        path = Path(line.strip())
        if path.suffix == ".lnk" and path.is_file():
            items.append({"kind": "file", "path": str(path), "sha256": _digest(path)})
    if not items:
        raise OSError("Windows did not create the shortcuts")
    return items


def _registry_entry(root: Path, version: str, size_bytes: int, about: dict) -> dict:
    import winreg

    name = KEY_PREFIX + hashlib.sha256(str(root).lower().encode()).hexdigest()[:8]
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, f"{UNINSTALL_KEY}\\{name}") as key:
        for label, value in (
            ("DisplayName", "SbobinAI"),
            ("DisplayVersion", version),
            ("Publisher", about["copyright"].split(maxsplit=2)[2]),
            ("Comments", f"{about['copyright']} · {about['license_name']}"),
            ("URLInfoAbout", about["project"]),
            ("DisplayIcon", str(root / "program" / "sbobina.ico")),
            ("InstallLocation", str(root)),
            ("UninstallString", f'"{root / "Uninstall SbobinAI.exe"}"'),
        ):
            winreg.SetValueEx(key, label, 0, winreg.REG_SZ, value)
        for label, number in (
            ("NoModify", 1),
            ("NoRepair", 1),
            ("EstimatedSize", min(size_bytes // 1024, 0xFFFFFFFF)),
        ):
            winreg.SetValueEx(key, label, 0, winreg.REG_DWORD, number)
    path = f"HKCU\\{UNINSTALL_KEY}\\{name}"
    return {"kind": "registry", "key": name, "path": path, "root": str(root)}


# ------------------------------------------------------------------ remove


def remove_outside(item: dict) -> str | None:
    """Remove one recorded item; return a sentence when something had to be left."""
    kind = item.get("kind")
    path = Path(str(item.get("path", "")))
    try:
        if kind == "link":
            if not path.is_symlink():
                return None
            target = Path(os.readlink(path))
            if str(target) != item.get("target") or target.name != "SbobinAI.app":
                return None  # it points somewhere else now: not ours any more
            path.unlink()
        elif kind == "file":
            if path.suffix != ".lnk" or path.is_symlink() or not path.is_file():
                return None
            if _digest(path) == item.get("sha256"):
                path.unlink()
        elif kind == "registry" and sys.platform == "win32":
            _remove_registry(str(item.get("key", "")), str(item.get("root", "")))
    except OSError as exc:
        return f"{path}: {exc.strerror or exc}"
    return None


def _remove_registry(name: str, root: str) -> None:
    import winreg

    if not name.startswith(KEY_PREFIX) or "\\" in name:
        return
    location = f"{UNINSTALL_KEY}\\{name}"
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, location) as key:
            if str(winreg.QueryValueEx(key, "InstallLocation")[0]) != root:
                return
    except FileNotFoundError:
        return
    winreg.DeleteKey(winreg.HKEY_CURRENT_USER, location)
