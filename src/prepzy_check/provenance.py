"""Provenance and originality gate for items adapted from outside sources.

Rewording a published question keeps the parts that are protected: the scenario, the
selection, the structure and the numbers. Maths facts and skills are free to use; a
particular question's expression is not, and live/recalled exam items are also confidential
material that test owners have sued over. So every item entering a cartridge records where it
came from, and adapted items must pass this gate before they are allowed in:

  * blocked sources never enter (recalled live exam items, leaked forms, "real exam" dumps)
  * licensed sources enter as-is, with the licence id recorded
  * adapted items must differ from their source in wording (5-gram overlap), in numbers
    (the source's distinctive numbers may not be reused) and in answer choices
Prefer templates.py, which writes original items from the skill alone.

This is an engineering control, not legal advice; have counsel set the thresholds and
review the source policy.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

SOURCE_TYPES = {"original_template", "original_author", "licensed", "adapted",
                "student_supplied", "public_domain",
                "model_generated"}     # Session 2: drafted by a model, verified by code; label "model-generated, code-verified"
BLOCKED = {"recalled_live_item", "leaked_form", "exam_dump", "unknown"}

_WORD = re.compile(r"[a-z]+|\d+(?:\.\d+)?")


def _ngrams(text: str, n: int = 5) -> set[tuple[str, ...]]:
    words = _WORD.findall(text.lower())
    return {tuple(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def _numbers(text: str) -> set[str]:
    return {n for n in re.findall(r"\d+(?:\.\d+)?", text) if n not in {"0", "1", "2", "10", "100"}}


@dataclass
class ProvenanceVerdict:
    allowed: bool
    reasons: list[str] = field(default_factory=list)
    overlap: float = 0.0
    reused_numbers: list[str] = field(default_factory=list)


def check_item(item: dict[str, Any], source_text: str | None = None,
               source_choices: dict[str, str] | None = None,
               max_overlap: float = 0.15) -> ProvenanceVerdict:
    prov = item.get("provenance") or {}
    kind = prov.get("source", "unknown")
    reasons: list[str] = []
    if kind in BLOCKED or kind not in SOURCE_TYPES:
        return ProvenanceVerdict(False, [f"source type '{kind}' is not allowed"])
    if kind == "licensed" and not prov.get("licence_id"):
        reasons.append("licensed item without a licence_id")
    if kind != "adapted":
        return ProvenanceVerdict(not reasons, reasons)
    if not source_text:
        return ProvenanceVerdict(False, ["adapted item needs its source text to be checked"])
    mine, theirs = _ngrams(item["question"]), _ngrams(source_text)
    overlap = len(mine & theirs) / max(1, len(mine))
    if overlap > max_overlap:
        reasons.append(f"wording overlap {overlap:.0%} > {max_overlap:.0%}: rewrite the scenario")
    reused = sorted(_numbers(item["question"]) & _numbers(source_text))
    if reused:
        reasons.append(f"reuses the source's numbers {reused}: change the numbers")
    if source_choices and item.get("choices"):
        same = set(source_choices.values()) & set(item["choices"].values())
        if len(same) >= 2:
            reasons.append(f"{len(same)} answer choices identical to the source")
    return ProvenanceVerdict(not reasons, reasons, overlap, reused)
