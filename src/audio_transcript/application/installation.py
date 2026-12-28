"""One-folder installation: layout, install record and uninstall.

Everything lives below one root folder::

    SbobinAI.app | program/ + SbobinAI.exe   the program with its private Python
    engine/                                  models, llama.cpp, speech detection, FFmpeg
    settings/                                settings.json and the generated config.toml
    cache/                                   logs, temporary files, web view data
    data/                                    the user's recordings, results and job state

``.sbobinai-install.json`` in the root is the install record. The uninstaller works only
on a folder that carries it, removes only recorded files and the folders the app owns
(``settings``, ``cache``), never follows a link, and keeps ``data`` unless told otherwise.
"""

from __future__ import annotations

import json
import os
import re
import stat
import threading
import uuid
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from ..fsutil import replace_with_retry

MARKER = ".sbobinai-install.json"
PRODUCT = "SbobinAI"
SCHEMA = 1
OWNED_TREES = ("cache", "settings")  # fixed here: a changed record cannot widen it
DATA = "data"
DATA_FOLDERS = ("input", "output", "process", "processed")
SYSTEM_LITTER = {".DS_Store", "desktop.ini", "Thumbs.db"}
_RECORD_LOCK = threading.Lock()


class InstallationError(RuntimeError):
    """The folder is not a usable installation, or an operation on it is refused."""


@dataclass(frozen=True)
class Layout:
    root: Path

    @property
    def marker(self) -> Path:
        return self.root / MARKER

    @property
    def engine(self) -> Path:
        return self.root / "engine"

    @property
    def settings(self) -> Path:
        return self.root / "settings"

    @property
    def settings_file(self) -> Path:
        return self.settings / "settings.json"

    @property
    def config(self) -> Path:
        return self.settings / "config.toml"

    @property
    def cache(self) -> Path:
        return self.root / "cache"

    @property
    def logs(self) -> Path:
        return self.cache / "logs"

    @property
    def temporary(self) -> Path:
        return self.cache / "tmp"

    @property
    def data(self) -> Path:
        return self.root / DATA

    def create_folders(self) -> None:
        for folder in (self.engine, self.settings, self.logs, self.temporary):
            folder.mkdir(parents=True, exist_ok=True)
        for name in DATA_FOLDERS:
            (self.data / name).mkdir(parents=True, exist_ok=True)


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_name(f"{path.name}.{os.getpid()}.part")
    partial.write_text(json.dumps(value, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    replace_with_retry(partial, path)


# ------------------------------------------------------------------ links and safe paths


def _is_junction(path: Path | os.DirEntry) -> bool:
    probe = getattr(path, "is_junction", None)  # Python 3.12; the package ships a newer one
    return bool(probe and probe())


def is_link(path: Path) -> bool:
    """True for a symbolic link or a Windows junction, without following it."""
    return path.is_symlink() or _is_junction(path)


def _entry_is_link(entry: os.DirEntry) -> bool:
    return entry.is_symlink() or _is_junction(entry)


def safe_relative(name: object) -> PurePosixPath | None:
    """A recorded path as a relative path below the root, or None when it is not one."""
    if not isinstance(name, str) or not name or "\\" in name or "\0" in name:
        return None
    if re.match(r"^[A-Za-z]:", name):
        return None
    pure = PurePosixPath(name)
    if pure.is_absolute() or not pure.parts or ".." in pure.parts:
        return None
    return pure


def _linked_parent(root: Path, relative: PurePosixPath) -> bool:
    """True when a folder between the root and the file is a link (it may lead outside)."""
    current = root
    for part in relative.parts[:-1]:
        current = current / part
        if is_link(current):
            return True
    return False


def walk_files(folder: Path) -> Iterator[Path]:
    """Every file and link below ``folder``; links are listed, never entered."""
    with os.scandir(folder) as entries:
        items = sorted(entries, key=lambda item: item.name)
    for entry in items:
        path = folder / entry.name
        if not _entry_is_link(entry) and entry.is_dir(follow_symlinks=False):
            yield from walk_files(path)
        else:
            yield path


def tree_size(folder: Path) -> int:
    if is_link(folder) or not folder.is_dir():
        return 0
    return sum(path.lstat().st_size for path in walk_files(folder))


def unfinished_folders(root: Path) -> list[Path]:
    """Folders of an interrupted unpacking; only setup uses such names."""
    found = []
    for name in ("runtimes", "tools"):
        folder = root / "engine" / name
        if folder.is_dir() and not folder.is_symlink():
            found += [
                path
                for path in folder.glob(".*.extract-*")
                if path.is_dir() and not path.is_symlink()
            ]
    return found


# ------------------------------------------------------------------ install record


def read_record(root: Path) -> dict:
    """The install record of ``root``; ``InstallationError`` when it is not ours."""
    marker = root / MARKER
    if is_link(root) or not root.is_dir():
        raise InstallationError(f"{root} is not a folder of its own")
    if is_link(marker) or not marker.is_file():
        raise InstallationError(f"{root} was not created by the SbobinAI installer")
    try:
        record = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise InstallationError(f"The install record of {root} is unreadable: {exc}") from exc
    if (
        not isinstance(record, dict)
        or record.get("product") != PRODUCT
        or record.get("schema") != SCHEMA
        or not isinstance(record.get("id"), str)
        or not isinstance(record.get("files"), list)
        or not isinstance(record.get("outside"), list)
    ):
        raise InstallationError(f"The install record of {root} is not valid")
    return record


def is_installation(root: Path) -> bool:
    try:
        read_record(root)
    except InstallationError:
        return False
    return True


def in_temporary_folder(root: Path, environ: dict | None = None) -> bool:
    """Whether the system may clear this folder by itself, for example at a restart."""
    environ = dict(os.environ) if environ is None else environ
    names = ["/tmp", "/private/tmp", "/var/tmp", "/private/var/tmp"]
    names += ["/var/folders", "/private/var/folders"]
    names += [environ[key] for key in ("TMPDIR", "TEMP", "TMP") if environ.get(key)]
    if environ.get("LOCALAPPDATA"):
        names.append(str(Path(environ["LOCALAPPDATA"]) / "Temp"))
    if environ.get("SYSTEMROOT"):
        names.append(str(Path(environ["SYSTEMROOT"]) / "Temp"))
    folders = {Path(root.anchor) / name for name in names}
    folders |= {folder.resolve() for folder in folders}
    return any(path.is_relative_to(folder) for path in (root, root.resolve()) for folder in folders)


def check_target(root: Path, home: Path | None = None) -> str:
    """Whether the installer may use this folder: ``new``, ``data`` (kept data) or ``repair``."""
    if not root.is_absolute():
        raise InstallationError("Choose a complete folder path")
    home = home or Path.home()
    protected = {Path(root.anchor), home, *home.parents}
    protected |= {home / name for name in ("Desktop", "Documents", "Downloads", "Library")}
    protected |= {Path("/Applications"), home / "Applications"}
    protected |= {home / "AppData" / "Local", home / "AppData" / "Local" / "Programs"}
    if root in protected:
        raise InstallationError("Choose a new folder for SbobinAI, not one with other files")
    if is_link(root):
        raise InstallationError("That folder is a link; choose the real folder")
    if not root.exists():
        return "new"
    if not root.is_dir():
        raise InstallationError("A file with that name exists; choose another folder")
    if (root / MARKER).exists() or is_link(root / MARKER):
        read_record(root)
        return "repair"
    names = {path.name for path in root.iterdir()} - SYSTEM_LITTER
    if not names:
        return "new"
    if names == {DATA} and not is_link(root / DATA) and (root / DATA / "input").is_dir():
        return "data"
    raise InstallationError("That folder already has other files; choose an empty or new folder")


def create_record(root: Path, version: str, platform_id: str) -> dict:
    record = {
        "schema": SCHEMA,
        "product": PRODUCT,
        "id": uuid.uuid4().hex,
        "version": version,
        "platform": platform_id,
        "created": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "files": [],
        "outside": [],
    }
    write_json(root / MARKER, record)
    return record


def add_to_record(
    root: Path,
    files: Iterable[Path] = (),
    outside: Iterable[dict] = (),
    *,
    replace_below: tuple[str, ...] = (),
    **values,
) -> None:
    """Record installed files (absolute paths below the root) and items outside it.

    ``replace_below`` first forgets the recorded files at or below those relative names.
    """
    with _RECORD_LOCK:
        record = read_record(root)
        kept = {
            name
            for name in record["files"]
            if not any(name == top or name.startswith(top + "/") for top in replace_below)
        }
        kept.update(path.relative_to(root).as_posix() for path in files)
        record["files"] = sorted(kept)
        for item in outside:
            if item not in record["outside"]:
                record["outside"].append(item)
        record.update(values)
        write_json(root / MARKER, record)


# ------------------------------------------------------------------ uninstall


@dataclass(frozen=True)
class Group:
    id: str
    label: str
    bytes: int
    files: int
    location: str


@dataclass(frozen=True)
class UninstallPlan:
    root: Path
    groups: tuple[Group, ...]  # removed by default
    data: Group  # kept by default
    outside: tuple[dict, ...]
    processes: tuple[str, ...]
    refused: tuple[str, ...]  # recorded names that are unsafe and will not be touched


@dataclass
class UninstallResult:
    removed_bytes: int = 0
    data_kept: bool = True
    kept: list[str] = field(default_factory=list)  # not recorded by the installer
    failed: list[str] = field(default_factory=list)
    deferred: list[Path] = field(default_factory=list)  # Windows: files in use by this process


def _recorded_files(root: Path, record: dict) -> tuple[list[Path], list[str]]:
    """Recorded files that exist and are safe to remove, and the refused names."""
    files, refused = [], []
    for name in record["files"]:
        relative = safe_relative(name)
        top = relative.parts[0].lower() if relative else ""
        if relative is None or top == DATA or _linked_parent(root, relative):
            refused.append(str(name))
            continue
        path = root.joinpath(*relative.parts)
        if is_link(path) or path.is_file():
            files.append(path)
    return files, refused


def _is_engine(root: Path, path: Path) -> bool:
    return path.relative_to(root).parts[0] == "engine"


def plan_uninstall(
    root: Path, *, processes: Iterable[str] = (), outside: Iterable[dict] | None = None
) -> UninstallPlan:
    record = read_record(root)
    files, refused = _recorded_files(root, record)
    models = [path for path in files if _is_engine(root, path)]
    program = [path for path in files if not _is_engine(root, path)]

    def group(gid: str, label: str, paths: list[Path], location: str) -> Group:
        return Group(gid, label, sum(p.lstat().st_size for p in paths), len(paths), location)

    owned = [
        path
        for name in OWNED_TREES
        if not is_link(root / name) and (root / name).is_dir()
        for path in walk_files(root / name)
    ]
    data = root / DATA
    data_files = list(walk_files(data)) if data.is_dir() and not is_link(data) else []
    return UninstallPlan(
        root=root,
        groups=(
            group("program", "Program and private Python", program, "."),
            group("engine", "Models, speech engine and media tools", models, "engine"),
            group("cache", "Settings, logs and temporary files", owned, "settings, cache"),
        ),
        data=group("data", "Your recordings and transcripts", data_files, DATA),
        outside=tuple(record["outside"] if outside is None else outside),
        processes=tuple(processes),
        refused=tuple(refused),
    )


def _remove_file(path: Path, result: UninstallResult) -> None:
    try:
        size = path.lstat().st_size
        if _is_junction(path):
            os.rmdir(path)  # removes the junction, not its target
        else:
            try:
                path.unlink()
            except PermissionError:
                if path.is_symlink():
                    raise
                path.chmod(stat.S_IWRITE | stat.S_IREAD)  # read-only file on Windows
                path.unlink()
        result.removed_bytes += size
    except FileNotFoundError:
        pass
    except OSError as exc:
        result.failed.append(f"{path}: {exc.strerror or exc}")


def _remove_tree(folder: Path, result: UninstallResult) -> None:
    """Remove a folder the app owns. A link is removed itself; its target is never touched."""
    if is_link(folder):
        _remove_file(folder, result)
        return
    if not folder.is_dir():
        return
    try:
        with os.scandir(folder) as entries:
            items = [
                (folder / e.name, _entry_is_link(e), e.is_dir(follow_symlinks=False))
                for e in entries
            ]
    except OSError as exc:
        result.failed.append(f"{folder}: {exc.strerror or exc}")
        return
    for path, link, directory in items:
        if directory and not link:
            _remove_tree(path, result)
        else:
            _remove_file(path, result)
    try:
        folder.rmdir()
    except OSError as exc:
        if not result.failed:
            result.failed.append(f"{folder}: {exc.strerror or exc}")


def _prune(root: Path, folders: Iterable[Path]) -> None:
    """Remove now-empty folders, deepest first; Finder and Explorer litter does not count."""
    for folder in sorted(set(folders), key=lambda path: len(path.parts), reverse=True):
        if folder == root or not folder.is_relative_to(root) or is_link(folder):
            continue
        _remove_if_empty(folder)


def _remove_if_empty(folder: Path) -> bool:
    try:
        names = {entry.name for entry in os.scandir(folder)}
        if names - SYSTEM_LITTER:
            return False
        for name in names:
            (folder / name).unlink()
        folder.rmdir()
        return True
    except OSError:
        return False


def recorded_parents(root: Path, files: Iterable[Path]) -> set[Path]:
    parents = set()
    for path in files:
        for parent in path.parents:
            if parent == root:
                break
            parents.add(parent)
    return parents


def uninstall(
    root: Path,
    *,
    delete_data: bool = False,
    remove_outside: Callable[[dict], str | None] = lambda item: None,
    in_use: Callable[[Path], bool] = lambda path: False,
) -> UninstallResult:
    """Remove the installation. The record goes last, so an incomplete run can be repeated.

    ``in_use`` marks files that this process still needs; they are returned in ``deferred``
    (with the record) and left for the clean-up that runs after it exits.
    """
    record = read_record(root)
    result = UninstallResult(data_kept=not delete_data)
    files, refused = _recorded_files(root, record)
    result.kept.extend(refused)
    for item in record["outside"]:
        problem = remove_outside(item) if isinstance(item, dict) else "not a valid entry"
        if problem:
            result.failed.append(problem)
    files.sort(key=lambda path: not _is_engine(root, path))  # engine first, program last
    for path in files:
        if in_use(path):
            result.deferred.append(path)
        else:
            _remove_file(path, result)
    unfinished = unfinished_folders(root)
    for folder in unfinished:
        _remove_tree(folder, result)
    # Also the folders of recorded files that are already gone, such as finished downloads.
    named = [
        root.joinpath(*relative.parts)
        for relative in map(safe_relative, record["files"])
        if relative and relative.parts[0].lower() != DATA and not _linked_parent(root, relative)
    ]
    folders = recorded_parents(root, [*named, *unfinished]) | {root / "engine"}
    for name in OWNED_TREES:
        _remove_tree(root / name, result)
    if delete_data:
        _remove_tree(root / DATA, result)
    _prune(root, folders)
    if result.failed:
        return result
    if result.deferred:
        result.deferred.append(root / MARKER)
    else:
        _remove_file(root / MARKER, result)
    deferred = set(result.deferred)
    if root.is_dir():
        for path in walk_files(root):
            name = path.relative_to(root).as_posix()
            if path in deferred or path.name in SYSTEM_LITTER or name.startswith(DATA + "/"):
                continue
            result.kept.append(name)
    if not deferred:
        _remove_if_empty(root)
    return result


def cleanup_script(root: Path, files: list[Path], extra_trees: Iterable[Path] = ()) -> str:
    """Windows batch file that deletes the last files once the uninstaller has exited.

    It names every file and uses plain ``rd`` (only empty folders) below the root, so it
    cannot remove anything that is not in the record. The first file is the lock probe.
    """

    def quoted(path: Path) -> str:
        return '"' + str(path).replace("%", "%%") + '"'

    probe = quoted(files[0])
    lines = [
        "@echo off",
        "chcp 65001 >nul",
        "set /a tries=0",
        ":wait",
        f"del /f /q {probe} >nul 2>&1",
        f"if not exist {probe} goto ready",
        "set /a tries+=1",
        "if %tries% geq 120 goto end",
        "ping -n 2 127.0.0.1 >nul",
        "goto wait",
        ":ready",
    ]
    lines += [f"del /f /q {quoted(path)} >nul 2>&1" for path in files[1:]]
    folders = sorted(recorded_parents(root, files), key=lambda p: len(p.parts), reverse=True)
    lines += [f"rd {quoted(folder)} >nul 2>&1" for folder in [*folders, root]]
    lines += [f"rd /s /q {quoted(folder)} >nul 2>&1" for folder in extra_trees]
    lines += [":end", '(goto) 2>nul & del "%~f0"']
    return "\r\n".join(lines) + "\r\n"
