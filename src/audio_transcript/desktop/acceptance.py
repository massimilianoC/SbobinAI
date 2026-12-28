"""The license is accepted once, before the first use, and again only when its text changes.

The text and its fingerprint come from the license files of this version (``about``): nothing
here names or repeats a license. The answer is a small file beside the configuration; it
stays on this computer.

    python -m audio_transcript.desktop.acceptance --folder DIR [--accept]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path

from .. import __version__
from . import about

FILE = "license-accepted.json"
TERMS, NOTICE, SUMMARY = about.LICENSE_FILES  # only the first is the license


class LicenseNotAccepted(RuntimeError):
    def __init__(self) -> None:
        super().__init__("Read and accept the license first")


def fingerprint() -> str:
    # Without line endings: Git may change them, and that is not a new text.
    text = "\n".join(about.license_file(TERMS).split())
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def accepted(folder: Path) -> bool:
    try:
        data = json.loads((folder / FILE).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and data.get("sha256") == fingerprint()


def record(folder: Path) -> None:
    """Write down that the user accepted the current text."""
    folder.mkdir(parents=True, exist_ok=True)
    data = {
        "license": about.facts()["license"],
        "sha256": fingerprint(),
        "app_version": __version__,
        "accepted_at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    partial = folder / f"{FILE}.part"
    partial.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    os.replace(partial, folder / FILE)


def italian_summary() -> list:
    """The Italian part of the summary: paragraphs, and table rows as lists of cells."""
    part = about.license_file(SUMMARY).split("\n## Italiano\n", 1)[1].split("\n## ", 1)[0]
    part = part.replace("**", "")  # shown as plain text, in the window and in the terminal
    result: list = []
    for line in filter(None, (line.strip() for line in part.splitlines())):
        if not line.startswith("|"):
            result.append(line)
        elif set(line) - set("|-: "):  # not the line below the table header
            result.append([cell.strip() for cell in line.strip("|").split("|")])
    return result


def view(needed: bool) -> dict:
    """What a page shows; ``sha256`` comes back with the answer and names the text shown."""
    return {
        "needed": needed,
        "sha256": fingerprint(),
        "text": f"{about.license_file(TERMS).rstrip()}\n\n{about.license_file(NOTICE)}",
        "summary": italian_summary(),
    }


def check_shown(sha256: object) -> None:
    if sha256 != fingerprint():
        raise ValueError("The license changed while it was shown. Read it again.")


def ask(folder: Path, accept: bool, question=input) -> bool:
    """Terminal version. Without an answer (no terminal) the license is not accepted."""
    if accepted(folder):
        return True
    if not accept:
        shown = view(True)
        print(shown["text"])
        print("Riassunto in italiano. Vale il testo inglese qui sopra.\n")
        for item in shown["summary"]:
            print(item if isinstance(item, str) else "- " + ": ".join(item))
        print()
        try:
            answer = question("Do you accept this license? [y/N] ").strip().lower()
        except EOFError:
            answer = ""
        if answer not in {"y", "yes", "s", "si", "sì"}:
            print("The license was not accepted.")
            return False
    record(folder)
    return True


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--accept", action="store_true", help="the user has accepted it")
    args = parser.parse_args(argv)
    return 0 if ask(args.folder, args.accept) else 1


if __name__ == "__main__":
    raise SystemExit(main())
