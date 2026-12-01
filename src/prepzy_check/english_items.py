"""Shared builders for hand-authored English items (choice items with named, item-specific traps).

Authoring rule: a key is never typed as a letter. The author supplies the correct text and the
wrong texts; code shuffles them deterministically from the item id and derives the keyed letter,
so a mis-keyed item cannot be written by hand. Every wrong option carries (misconception id,
item-specific explanation); both are checked by ``content_audit`` and the English test-suite.
"""
from __future__ import annotations

import random
from typing import Any, Sequence

Wrong = tuple[str, str, str]          # (option text, misconception id, item-specific why)


def _error_type(misconception_id: str) -> str:
    from prepzy_check import misconceptions
    m = misconceptions.get(misconception_id)
    if m is None:
        raise ValueError(f"unknown misconception id {misconception_id!r}")
    return m.error_type


def choice_item(qid: str, exam: str, area: str, skill: str, task_type: str, question: str,
                key: str, wrongs: Sequence[Wrong], solution: Sequence[str], *,
                stimulus: dict[str, Any] | None = None, difficulty: str = "medium",
                template: str | None = None, letters: str = "ABCD") -> dict[str, Any]:
    """Single-answer choice item. ``solution[0]`` is the item-specific corrected step."""
    if len(wrongs) != len(letters) - 1:
        raise ValueError(f"{qid}: needs {len(letters) - 1} wrong options, got {len(wrongs)}")
    texts = [key, *[w[0] for w in wrongs]]
    if len({t.strip().casefold() for t in texts}) != len(texts):
        raise ValueError(f"{qid}: duplicate option text")
    rng = random.Random(qid)
    order = list(texts)
    rng.shuffle(order)
    choices = {letters[i]: t for i, t in enumerate(order)}
    letter_of = {t: k for k, t in choices.items()}
    tmpl = template or f"{exam.lower()}.{task_type}.original.v2"
    item: dict[str, Any] = {
        "id": qid, "exam": exam, "content_area": area, "skill": skill, "task_type": task_type,
        "answer_format": "multiple_choice_one", "question": question,
        "choices": choices, "answer": {"choice": letter_of[key]},
        "solution": list(solution), "difficulty": difficulty,
        "key_check": {"type": "template_answer", "correct_text": key, "template": tmpl},
        "traps": [{"answer": letter_of[text], "error_type": _error_type(misc), "why": why,
                   "corrected_step": solution[0], "misconception": misc}
                  for text, misc, why in wrongs],
        "provenance": {"source": "original_template", "template": tmpl},
    }
    if stimulus:
        item["stimulus"] = stimulus
    return item


def multi_item(qid: str, exam: str, area: str, skill: str, task_type: str, question: str,
               keys: Sequence[str], wrongs: Sequence[Wrong], solution: Sequence[str], *,
               key_check: dict[str, Any] | None = None, difficulty: str = "medium",
               template: str | None = None, letters: str = "ABCDEF") -> dict[str, Any]:
    """Select-all/select-two item (GRE Sentence Equivalence): code derives the keyed letters."""
    if len(keys) + len(wrongs) != len(letters):
        raise ValueError(f"{qid}: needs {len(letters)} options in total")
    texts = [*keys, *[w[0] for w in wrongs]]
    if len({t.strip().casefold() for t in texts}) != len(texts):
        raise ValueError(f"{qid}: duplicate option text")
    rng = random.Random(qid)
    order = list(texts)
    rng.shuffle(order)
    choices = {letters[i]: t for i, t in enumerate(order)}
    letter_of = {t: k for k, t in choices.items()}
    tmpl = template or f"{exam.lower()}.{task_type}.original.v2"
    return {
        "id": qid, "exam": exam, "content_area": area, "skill": skill, "task_type": task_type,
        "answer_format": "multiple_choice_multi", "question": question, "choices": choices,
        "answer": {"choices": sorted(letter_of[k] for k in keys)},
        "solution": list(solution), "difficulty": difficulty,
        "key_check": key_check or {"type": "choice_text_set", "correct_texts": list(keys), "template": tmpl},
        "traps": [{"answer": letter_of[text], "error_type": _error_type(misc), "why": why,
                   "corrected_step": solution[0], "misconception": misc} for text, misc, why in wrongs],
        "provenance": {"source": "original_template", "template": tmpl},
    }
