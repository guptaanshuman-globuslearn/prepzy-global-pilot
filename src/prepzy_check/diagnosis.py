"""Diagnosis overlay (Session 2 contract B): verified wrong-answer rules for bank items.

`cartridges/<cid>/diagnosis/diagnosis_map.ndjson` holds (NOT generated/: every .jsonl there is loaded as bank items) one JSON object per line:

    {"item_id", "answer" (a choice letter, or the numeric answer as written), "misconception",
     "rule" (the wrong equation), "provenance": {...}}

The files are written only by the lead's generation job, after code re-derived each answer from its stated wrong
rule; nothing here calls a model. `lookup(item_id, response)` names the misconception whose answer the student gave,
or None. Choice letters compare case-insensitively; numeric answers compare by exact value ("0.5" == "1/2" == ".5",
"$40" == "40", "40%" == "40"), using the same normaliser as practice grading. Entries naming a misconception that is
not in the library are ignored. Files are re-read when their modification time or size changes; a missing file is
an empty map.

practice.grade consults the overlay only for a wrong answer that matched no trap, and marks such a grade
`diagnosed_by = "verified_rule"`. The learning loop treats it as any single trap match: "suspected" until
corroborated on a different family.
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
from pathlib import Path

from prepzy_check import misconceptions
from prepzy_check.answers import same_value, to_value

log = logging.getLogger(__name__)

FILENAME = "diagnosis_map.ndjson"
# Override for tests and tools; None means $CARTRIDGES_DIR or <repo>/cartridges, resolved on each lookup.
ROOT: Path | None = None
_DEFAULT_ROOT = Path(__file__).resolve().parents[2] / "cartridges"
_LETTER = re.compile(r"^\s*\(?([A-Za-z])\)?\s*$")

_lock = threading.Lock()
_signature: tuple = ()
_index: dict[str, list[dict]] = {}


def _root() -> Path:
    if ROOT is not None:
        return Path(ROOT)
    return Path(os.environ.get("CARTRIDGES_DIR") or _DEFAULT_ROOT)


def _files(root: Path) -> list[Path]:
    try:
        dirs = sorted(p for p in root.iterdir() if p.is_dir())
    except OSError:
        return []
    return [f for d in dirs if (f := d / "diagnosis" / FILENAME).is_file()]


def _read(path: Path) -> list[dict]:
    out = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return out
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            log.warning("diagnosis map %s:%d is not JSON; skipped", path, n)
            continue
        if not isinstance(row, dict):
            continue
        item, answer, mis = row.get("item_id"), row.get("answer"), row.get("misconception")
        if not isinstance(item, str) or not item or answer is None or str(answer).strip() == "":
            continue
        if not isinstance(mis, str) or mis not in misconceptions.LIBRARY:
            continue                                    # only library misconceptions can be named
        out.append({"item_id": item, "answer": str(answer).strip(), "misconception": mis})
    return out


def _load() -> dict[str, list[dict]]:
    """The item_id -> entries index, rebuilt when any map file appears, disappears or changes."""
    global _signature, _index
    files = _files(_root())
    sig = []
    for f in files:
        try:
            st = f.stat()
        except OSError:
            continue
        sig.append((str(f), st.st_mtime_ns, st.st_size))
    signature = tuple(sig)
    with _lock:
        if signature == _signature:
            return _index
        index: dict[str, list[dict]] = {}
        for path, _, _ in signature:
            for row in _read(Path(path)):
                index.setdefault(row["item_id"], []).append(row)
        _signature, _index = signature, index
        return index


def clear_cache() -> None:
    global _signature, _index
    with _lock:
        _signature, _index = (), {}


def _letters(response) -> set[str]:
    if isinstance(response, (list, tuple, set)):
        return {str(r).strip().upper() for r in response if str(r).strip()}
    return {x for x in re.split(r"[\s,;]+", str(response).strip().upper()) if x}


def _matches(answer: str, response) -> bool:
    letter = _LETTER.match(answer)
    if letter:
        return _letters(response) == {letter.group(1).upper()}
    if isinstance(response, (list, tuple, set)):
        if len(response) != 1:
            return False
        response = next(iter(response))
    text = str(response).strip()
    if not text:
        return False
    want, got = to_value(answer), to_value(text)
    if want is not None:
        return got is not None and same_value(got, want)
    return " ".join(text.casefold().split()) == " ".join(answer.casefold().split())


def lookup(item_id: str, response) -> str | None:
    """The misconception a verified rule produces for this response to this item, or None."""
    if not item_id or response is None:
        return None
    for row in _load().get(item_id, ()):
        if _matches(row["answer"], response):
            return row["misconception"]
    return None
