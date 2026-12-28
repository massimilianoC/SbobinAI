"""Copyright, project address and licenses, read from the package metadata and license files.

Nothing here names a license: pyproject.toml and the files are the only source. The desktop
package carries them as ordinary package metadata (packaging/build.py).
"""

from __future__ import annotations

import os
import subprocess
import sys
import tomllib
import webbrowser
from importlib import metadata
from pathlib import Path

from .. import __version__
from ..application.resources import BUNDLED

FIRST_YEAR = 2026
REPOSITORY = Path(__file__).resolve().parents[3]
NOTICES = BUNDLED / "THIRD-PARTY.txt"
LICENSE_FILES = ("LICENSE.md", "NOTICE.md", "LICENSING.md")  # the terms first; then a summary


def project_table() -> dict | None:
    """The project table of pyproject.toml when this runs from a source checkout."""
    path = REPOSITORY / "pyproject.toml"
    if not path.is_file() or not (REPOSITORY / "src" / "audio_transcript").is_dir():
        return None
    return tomllib.loads(path.read_text(encoding="utf-8"))["project"]


def facts() -> dict:
    project = project_table()
    if project is not None:
        author, name = project["authors"][0]["name"], project["license"]
        address = project["urls"]["Repository"]
    else:
        fields = metadata.metadata("sbobinai")
        author, name = fields["Author"], fields["License-Expression"]
        addresses = dict(item.split(", ", 1) for item in fields.get_all("Project-URL") or [])
        address = addresses["Repository"]
    return {
        "name": "SbobinAI",
        "version": __version__,
        "copyright": f"© {FIRST_YEAR} {author}",
        "license": name,
        "license_name": license_file(LICENSE_FILES[0]).splitlines()[0].lstrip("# "),
        "project": address,
        "notices": NOTICES.is_file(),
    }


def license_file(name: str) -> str:
    if project_table() is not None:
        return (REPOSITORY / name).read_text(encoding="utf-8")
    text = metadata.distribution("sbobinai").read_text(f"licenses/{name}")
    if not text:
        raise FileNotFoundError("The license text is missing from this installation")
    return text


def license_text() -> str:
    """The license, the notice of the licensor and the summary, one after the other."""
    return f"\n{'=' * 72}\n\n".join(license_file(name) for name in LICENSE_FILES)


def open_page(address: str) -> None:
    """Show a public page in the system browser."""
    if not address.startswith("https://"):
        raise ValueError("Only https addresses can be opened")
    if sys.platform == "darwin":
        subprocess.Popen(["/usr/bin/open", address])
    elif os.name == "nt":
        os.startfile(address)
    else:
        webbrowser.open(address)


class AboutBridge:
    """The part of the page bridge shared by the app and by setup."""

    def about(self) -> dict:
        return facts()

    def legal(self) -> dict:
        notices = NOTICES.read_text(encoding="utf-8") if NOTICES.is_file() else ""
        return {"license": license_text(), "notices": notices}

    def open_project(self) -> dict:
        open_page(facts()["project"])
        return {"opened": True}
