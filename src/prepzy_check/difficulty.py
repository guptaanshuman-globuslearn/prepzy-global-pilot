"""Item difficulty: a deterministic prior now, measured difficulty later.

v0.7's adaptive engine ranks by "difficulty fit" and promotes "transfer" to hard items, but no
item in the bank had a difficulty, so every item counted as medium and both signals were dead.
This module gives every item a reproducible prior from its structure:

  * reasoning steps in the reference solution (more steps, harder),
  * number size and non-integer answers (heavier arithmetic, harder),
  * how many named traps it has (more attractive wrong paths, harder),
  * the answer format (student-produced / numeric entry gives no choices to test, harder;
    Data Sufficiency is a format students find hard in itself).

The prior is replaced by measured difficulty once real attempts exist: `measured()` uses the
share of first attempts answered correctly, smoothed toward the prior so a handful of attempts
cannot swing it.
"""

from __future__ import annotations

import math
import re
from typing import Any

from prepzy_check.answers import is_answer_line

_NUM = re.compile(r"-?\d+(?:\.\d+)?")
LEVELS = ("easy", "medium", "hard")


def prior_score(item: dict[str, Any]) -> float:
    steps = [s for s in item.get("solution", []) if not is_answer_line(s)]
    numbers = [abs(float(n)) for s in steps for n in _NUM.findall(s)] or [0.0]
    key = str((item.get("answer") or {}).get("value") or "")
    fmt = item.get("answer_format", "")
    score = 0.45 * len(steps)
    score += 0.35 * math.log10(1 + max(numbers))
    score += 0.6 if re.search(r"[./]", key) else 0.0
    score += 0.25 * len(item.get("traps", []))
    score += 0.5 if fmt in ("student_produced_response", "numeric_entry") else 0.0
    score += 1.0 if fmt == "data_sufficiency" else 0.0
    return round(score, 3)


def level(score: float) -> str:
    return "easy" if score < 2.2 else ("medium" if score < 3.2 else "hard")


def prior(item: dict[str, Any]) -> str:
    return level(prior_score(item))


def assign_levels(items: list[dict[str, Any]], *, overwrite: bool = False) -> int:
    """Difficulty RELATIVE to the other items of the same skill: tertiles of prior_score.
    The adaptive engine chooses within a skill, so each skill needs easy, medium and hard
    items; an absolute cut put whole templates into a single level. Skills with fewer than
    6 items fall back to the absolute level. Returns how many items were set."""
    from collections import defaultdict
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        if overwrite or not item.get("difficulty"):
            groups[item.get("skill", "")].append(item)
    changed = 0
    for group in groups.values():
        scored = sorted(group, key=lambda i: (prior_score(i), i.get("id", "")))
        n = len(scored)
        for rank, item in enumerate(scored):
            item["difficulty"] = (LEVELS[min(2, rank * 3 // n)] if n >= 6 else prior(item))
            changed += 1
    return changed


def measured(item: dict[str, Any], first_attempts: int, first_correct: int,
             strength: int = 20) -> str:
    """Blend the prior with observed first-attempt accuracy (beta-style smoothing)."""
    p_prior = {"easy": 0.8, "medium": 0.6, "hard": 0.4}[prior(item)]
    p = (first_correct + strength * p_prior) / (first_attempts + strength)
    return "easy" if p >= 0.72 else ("medium" if p >= 0.5 else "hard")
