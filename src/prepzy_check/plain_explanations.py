"""Plain-language explanations shown to students (display only).

`scripts/explanations_rewrite.py` rewrites a question's verified solution and the note on each wrong option in plain
language. A rewrite is used only when code accepted it (no new numbers, the key stated, every wrong option explained)
and it was approved: approved rows live in `cartridges/<cartridge>/review/explanations_plain.jsonl` (owner decision
D37, 30 Nov 2026). The verified `Question.solution` and trap notes stay the source of truth: level audits, guided
solving, family verification and every check read the originals. Only the text a student READS is swapped here.

Set PREPZY_PLAIN_EXPLANATIONS=0 to show the originals everywhere (rollback without a deploy of content).
"""
from __future__ import annotations

import json
import os
import re
from functools import lru_cache
from pathlib import Path

FILE = "review/explanations_plain.jsonl"


def _on() -> bool:
    return os.environ.get("PREPZY_PLAIN_EXPLANATIONS", "1").strip().lower() not in {"0", "false", "no", "off"}


@lru_cache(maxsize=None)
def _load(root: str) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for path in sorted(Path(root).glob(f"*/{FILE}")):
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                row = json.loads(line)
            except ValueError:
                continue
            sol = row.get("solution")
            if row.get("id") and isinstance(sol, list) and sol and all(isinstance(s, str) for s in sol):
                out[row["id"]] = {"solution": sol, "traps": {str(k): str(v) for k, v in (row.get("traps") or {}).items()}}
    return out


def _root() -> str:
    return str(Path(__file__).resolve().parents[2] / "cartridges")


_NUM = re.compile(r"\d+(?:\.\d+)?")


def _fits(row: dict, question) -> bool:
    """A rewrite was approved for the item as it was then. If the item changed since (a CMS re-key or edit), the
    rewrite can state the old answer, so it is used only while it still fits the live item: the same final
    "Answer" line as the verified solution, and no number the live question and solution do not contain."""
    orig = [str(s) for s in (getattr(question, "solution", None) or [])]
    sol = row["solution"]
    if not orig:
        return False
    if orig[-1].strip().lower().startswith("answer") and sol[-1].strip() != orig[-1].strip():
        return False
    choices = getattr(question, "choices", None) or {}
    pool = " ".join(orig + [str(getattr(question, "question", "") or "")] + [str(v) for v in dict(choices).values()]
                    + [str(x) for t in (getattr(question, "traps", None) or []) for x in vars(t).values() if x])
    return set(_NUM.findall(" ".join(sol))) <= set(_NUM.findall(pool))


def _row(question) -> dict | None:
    if question is None or not _on():
        return None
    row = _load(_root()).get(getattr(question, "id", ""))
    return row if row and _fits(row, question) else None


def solution(question) -> list[str]:
    """The solution a student reads: the approved plain rewrite while it fits the live item, else the original."""
    if question is None:
        return []
    row = _row(question)
    return list(row["solution"]) if row else list(question.solution)


def trap_why(question, answer: str | None, original: str | None) -> str | None:
    """The note a student reads for a wrong option: the approved plain rewrite, else the original. Never for the
    option that is now the key."""
    if not answer:
        return original
    row = _row(question)
    keys = {str(c).strip().upper() for c in (getattr(question, "correct_choices", None) or [])}
    if row is None or str(answer).strip().upper() in keys:
        return original
    note = row.get("traps", {}).get(str(answer))
    if not note:
        return original
    # review fix: the trap note must also fit the live item (no number the live question, options, solution or
    # original note lack), so an edited option never shows a stale explanation
    letter = str(answer).strip().upper()
    live = [t for t in (getattr(question, "traps", None) or []) if str(getattr(t, "answer", "")).strip().upper() == letter]
    if not live:                                       # the option's own wrong-path note is gone: the rewrite is stale
        return original
    choices = dict(getattr(question, "choices", None) or {})
    pool = " ".join([str(original or ""), str(choices.get(letter, choices.get(str(answer), "")))]
                    + [f"{t.why} {t.corrected_step}" for t in live] + [str(s) for s in (question.solution or [])])
    return note if set(_NUM.findall(note)) <= set(_NUM.findall(pool)) else original
