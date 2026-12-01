"""Ask before blaming: misreadings must never become "you made a mistake".

Handwriting readers confuse look-alike symbols: x² read as x2, 7 as 1, 5 as S, 4 as 9, 6 as b,
z as 2. If the line we are about to mark wrong becomes correct under one such look-alike
reading, we do not know whether the student erred or we misread. So we ask the student, once,
which they wrote, showing both readings, and only then check.

What this never does: silently choose the reading that makes the working correct. That would
hide real mistakes. The student's answer decides; their choice is recorded either way.
"""

from __future__ import annotations

import re

from engine.domain.models import SymbolicStatus
from engine.pipeline.verifier import compare_lines

# Pairs of symbols handwriting readers confuse, in both directions
LOOKALIKES: list[tuple[str, str]] = [
    ("1", "7"), ("4", "9"), ("5", "6"), ("3", "8"), ("0", "6"), ("2", "z"), ("6", "b"),
    ("1", "l"), ("9", "g"),
]
# Rarely confused by good readers, and the most common genuine student mistakes: only
# considered when the reader itself was unsure of the line
LOW_CONFIDENCE_LOOKALIKES: list[tuple[str, str]] = [("+", "-"), ("x", "y")]
LOW_CONFIDENCE = 0.75
MAX_CANDIDATES = 40
TYPED_CONFIDENCE = 1.0  # typed lines cannot be misread


def lookalike_readings(text: str, confidence: float = 0.9) -> list[str]:
    """Plausible alternative readings of one line: one confusion at a time, plus x2 -> x^2."""
    candidates: list[str] = []

    def add(value: str) -> None:
        if value != text and value not in candidates:
            candidates.append(value)

    # A small raised 2 or 3 read on the line: x2 -> x^2, (x+1)2 -> (x+1)^2
    for match in re.finditer(r"(?<=[A-Za-z)])([23])(?![0-9^])", text):
        add(text[: match.start()] + "^" + match.group(1) + text[match.end():])
    pairs = LOOKALIKES + (LOW_CONFIDENCE_LOOKALIKES if confidence < LOW_CONFIDENCE else [])
    for a, b in pairs:
        for source, target in ((a, b), (b, a)):
            for match in re.finditer(re.escape(source), text):
                add(text[: match.start()] + target + text[match.end():])
                if len(candidates) >= MAX_CANDIDATES:
                    return candidates
    return candidates


def plausible_misreading(previous: str | None, line: str, following: str | None,
                         confidence: float = 0.9) -> str | None:
    """A look-alike reading under which this line follows correctly from the previous one and
    the next line still follows from it; None if the mistake stands under every reading."""
    if previous is None:
        return None
    for candidate in lookalike_readings(line, confidence):
        if compare_lines(previous, candidate)[0] != SymbolicStatus.EQUIVALENT:
            continue
        if following is not None and \
                compare_lines(candidate, following)[0] == SymbolicStatus.NOT_EQUIVALENT:
            continue
        return candidate
    return None
