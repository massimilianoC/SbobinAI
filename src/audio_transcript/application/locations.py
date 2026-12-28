"""Where the desktop package may be installed, and which folders need a refusal or a warning."""

from __future__ import annotations

import os
import re
import stat
import subprocess
import sys
from pathlib import Path

from ..adapters.process import hidden_process
from .installation import InstallationError, check_target, in_temporary_folder

NAME = "SbobinAI"
TEMPORARY = (
    "This is a temporary folder: the system may delete it, with your recordings, at a restart."
)
SYNCED = (
    "This folder may be copied to a cloud service such as iCloud or OneDrive, and your "
    "recordings with it. Choose another folder to keep them only on this computer."
)
SYNC_NAMES = ("onedrive", "dropbox", "google drive", "googledrive", "icloud", "cloudstorage")


def owned_by_user(folder: Path) -> bool:
    """Whether an existing folder belongs to this account (Windows profiles are private)."""
    return not hasattr(os, "getuid") or folder.lstat().st_uid == os.getuid()


def usable(folder: Path) -> bool:
    """Whether a default can be offered: free, or an installation or data of this user."""
    try:
        check_target(folder)
        return not folder.exists() or owned_by_user(folder)
    except (OSError, InstallationError):
        return False


def default_folder(
    platform: str = sys.platform,
    home: Path | None = None,
    applications: Path = Path("/Applications"),
    environ: dict | None = None,
) -> Path:
    home, environ = home or Path.home(), os.environ if environ is None else environ
    if platform == "win32":
        local = environ.get("LOCALAPPDATA") or str(home / "AppData" / "Local")
        old = Path(local) / "Programs" / NAME  # the hidden default of earlier versions
        if old.exists() and usable(old) and any(old.iterdir()):
            return old
        return home / NAME  # recordings and transcripts belong where the user can see them
    if platform != "darwin":
        return home / ".local" / "share" / NAME
    shared, own = applications / NAME, home / "Applications" / NAME
    # An installation that already exists is continued where it is.
    for folder in (shared, own):
        if folder.exists() and usable(folder) and any(folder.iterdir()):
            return folder
    return shared if os.access(applications, os.W_OK) and usable(shared) else own


def chosen_folder(picked: Path) -> Path:
    """The folder to use for one picked in the dialog: never loose files among other things."""
    try:
        if check_target(picked) in {"repair", "data"} or picked.name == NAME:
            return picked
    except InstallationError:
        pass
    return picked / NAME


def _existing(folder: Path) -> Path:
    while not folder.exists() and folder != folder.parent:
        folder = folder.parent
    return folder


def refuse_unsuitable(folder: Path) -> None:
    """Stop before anything is written to a folder that cannot keep the user's recordings."""
    if "AppTranslocation" in folder.parts:
        raise InstallationError("This is a temporary copy made by macOS. Choose another folder.")
    if in_temporary_folder(folder):
        raise InstallationError(f"{TEMPORARY} Choose a folder that stays.")
    base = _existing(folder)
    if hasattr(os, "statvfs") and os.statvfs(base).f_flag & os.ST_RDONLY:
        raise InstallationError("This is a disk image or a read-only disk. Choose another folder.")
    if not os.access(base, os.W_OK):
        raise InstallationError("You cannot write to that folder. Choose another one.")
    if folder.exists() and not owned_by_user(folder):
        raise InstallationError("That folder belongs to another account. Choose another one.")


def is_synced(folder: Path, home: Path | None = None, environ: dict | None = None) -> bool:
    home, environ = home or Path.home(), os.environ if environ is None else environ
    roots = [home / "Desktop", home / "Documents", home / "Library" / "Mobile Documents"]
    roots += [Path(value) for key, value in environ.items() if key.startswith("OneDrive") and value]
    if any(folder.is_relative_to(root) for root in roots):
        return True
    return any(part.lower().startswith(SYNC_NAMES) for part in folder.parts)


def warnings(folder: Path) -> list[str]:
    return [
        *([TEMPORARY] if in_temporary_folder(folder) else []),
        *([SYNCED] if is_synced(folder) else []),
    ]


def grant_to_user(folder: Path) -> None:
    """Windows: name the user in the rights of the folder.

    Python makes a 0o700 folder there for "the owner". Setup started as administrator makes
    Administrators the owner, and the app then could not open in the normal session.
    """
    options = {"capture_output": True, "text": True, "errors": "replace", **hidden_process()}
    user = subprocess.run(["whoami", "/user", "/fo", "csv", "/nh"], check=False, **options)
    found = re.search(r"S-1-[0-9-]+", user.stdout or "")
    if found is None:
        raise InstallationError("Windows did not say which account is in use. Try again.")
    # A disk without rights (exFAT) refuses this, and then there is nothing to grant.
    rights = f"*{found.group()}:(OI)(CI)F"
    subprocess.run(["icacls", str(folder), "/grant", rights], check=False, **options)


def make_private(folder: Path) -> None:
    """Create the folder for this user only and check it, before anything is written inside."""
    folder.parent.mkdir(parents=True, exist_ok=True)
    folder.mkdir(mode=0o700, exist_ok=True)
    if not hasattr(os, "getuid"):
        grant_to_user(folder)
        return
    if folder.is_symlink() or not owned_by_user(folder):
        raise InstallationError("That folder belongs to another account. Choose another one.")
    folder.chmod(0o700)
    if stat.S_IMODE(folder.lstat().st_mode) != 0o700:
        raise InstallationError(
            "That disk cannot keep the folder private to you. Choose another folder."
        )
