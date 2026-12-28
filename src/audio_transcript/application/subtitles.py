"""Shorter subtitle cues from a finished transcript, without transcribing again.

The transcript only knows when each audio chunk starts and ends. Times inside a chunk are
estimated from the length of the text and must always be presented as estimates.
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from ..domain.models import Segment


@dataclass(frozen=True)
class Density:
    line_chars: int
    lines: int
    max_seconds: float


DENSITIES = {
    "standard": Density(line_chars=42, lines=2, max_seconds=7.0),
    "dense": Density(line_chars=42, lines=1, max_seconds=4.0),
}
ESTIMATED = "estimated"
_SENTENCE = (".", "!", "?", "…")
_CLAUSE = (",", ";", ":")


def _cut(words: list[str], limit: int) -> int:
    """Words to take for the next cue: a sentence end, else a comma, else what fits."""
    rest = len(" ".join(words))
    if limit < rest < limit * 1.4:  # share the last two cues instead of leaving a scrap
        limit = max(rest // 2 + 1, max(map(len, words)))
    size = fits = sentence = clause = 0
    for index, word in enumerate(words, 1):
        size += len(word) + (index > 1)
        if size > limit and index > 1:
            break
        fits = index
        if size >= limit * 0.4:  # an earlier stop would leave a very short cue
            if word.endswith(_SENTENCE):
                sentence = index
            elif word.endswith(_CLAUSE):
                clause = index
    if fits == len(words):
        return fits
    return sentence or clause or fits


def _wrap(text: str, density: Density) -> str:
    """Up to two balanced lines; a word is never broken."""
    if density.lines < 2 or len(text) <= density.line_chars:
        return text
    spaces = [i for i, char in enumerate(text) if char == " "]
    if not spaces:
        return text
    middle = min(spaces, key=lambda i: abs(i - len(text) / 2))
    return text[:middle] + "\n" + text[middle + 1 :]


def split_segment(segment: Segment, density: Density) -> list[Segment]:
    words = segment.text.split()
    text = " ".join(words)
    length = segment.end - segment.start
    limit = density.line_chars * density.lines
    if length > density.max_seconds:  # slow speech: less text per cue keeps it on time
        limit = min(limit, max(1, int(len(text) * density.max_seconds / length)))
    parts: list[str] = []
    while words:
        count = _cut(words, limit)
        parts.append(" ".join(words[:count]))
        words = words[count:]
    if len(parts) <= 1:
        return [replace(segment, text=_wrap(text, density))]
    total = sum(len(part) for part in parts)
    cues, done = [], 0
    for part in parts:
        start = segment.start + length * done / total
        done += len(part)
        end = segment.end if done == total else segment.start + length * done / total
        if round(end * 1000) <= round(start * 1000):  # no room for a separate cue
            return [segment]
        cues.append(
            replace(
                segment, start=start, end=end, text=_wrap(part, density), timing_source=ESTIMATED
            )
        )
    return cues


def split_cues(segments, name: str) -> list[Segment]:
    density = DENSITIES[name]
    return [cue for segment in segments for cue in split_segment(segment, density)]
