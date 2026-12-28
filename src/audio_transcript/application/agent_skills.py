"""Install the SbobinAI skill where the AI agents of this user look for skills.

The folders are the documented personal ones: Claude Code reads ``~/.claude/skills``, Codex and
other agents the shared ``~/.agents/skills``, Google Antigravity ``~/.gemini/config/skills``.
Only agents that are already there get it. A skill that SbobinAI did not write is never touched.
"""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path

NAME = "sbobinai"
MARK = "<!-- Installed by SbobinAI for: "
AGENTS = (  # (agent, folders that show it is in use, where it reads personal skills)
    ("Claude Code", (".claude",), ".claude/skills"),
    ("Codex", (".codex", ".agents"), ".agents/skills"),
    ("Antigravity", (".gemini",), ".gemini/config/skills"),
)


@dataclass(frozen=True)
class Place:
    agent: str
    file: Path  # the SKILL.md of our skill, present or not


def places(home: Path | None = None) -> list[Place]:
    home = home or Path.home()
    return [
        Place(agent, home / skills / NAME / "SKILL.md")
        for agent, signs, skills in AGENTS
        if any((home / sign).is_dir() for sign in signs)
    ]


def owner(place: Place) -> str | None:
    """The command our skill was written for; empty for a skill of someone else."""
    if place.file.parent.is_symlink() or place.file.is_symlink():
        return ""
    if not place.file.parent.exists():
        return None
    try:
        lines = place.file.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        return ""
    for line in lines:
        if line.startswith(MARK) and line.endswith(" -->"):
            return line[len(MARK) : -len(" -->")]
    return ""


def install(command: str, text: str, home: Path | None = None) -> list[dict]:
    """Write the skill for every agent found; ``state`` is installed, kept or failed."""
    result = []
    for place in places(home):
        state, detail = "installed", ""
        if owner(place) == "":
            state, detail = "kept", "another sbobinai skill is already there"
        else:
            try:
                place.file.parent.mkdir(parents=True, exist_ok=True)
                handle, name = tempfile.mkstemp(prefix=".skill-", dir=place.file.parent)
                with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
                    stream.write(f"{text.rstrip()}\n\n{MARK}{command} -->\n")
                os.chmod(name, 0o644)
                os.replace(name, place.file)
            except OSError as exc:
                state, detail = "failed", exc.strerror or str(exc)
        result.append(
            {"agent": place.agent, "path": str(place.file), "state": state, "detail": detail}
        )
    return result


def installed(command: str, home: Path | None = None) -> list[Place]:
    """Skills written for this command."""
    return [place for place in places(home) if owner(place) == command]


def remove(command: str, home: Path | None = None) -> list[str]:
    """Remove only the skills written for this command; returns their paths."""
    removed = []
    for place in installed(command, home):
        try:
            place.file.unlink()
            removed.append(str(place.file))
            place.file.parent.rmdir()  # only when nothing else is inside
        except OSError:
            continue
    return removed
