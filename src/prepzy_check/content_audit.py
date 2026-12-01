"""Static integrity audit for commercial question cartridges.

This is intentionally deterministic: it checks the content package before a release can be
considered. It does not claim that wording is pedagogically perfect; it catches answer/key,
choice, trap, skill and provenance-integrity failures that can create silent student errors.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Iterable

from prepzy_check.cartridge import Cartridge, Question


ENGLISH_CARTRIDGES = frozenset({"sat_rw", "act_english", "gre_verbal", "gmat_verbal",
                                "ielts_english", "toefl_english"})
_STOP = frozenset("that this with from have been were than then they them their there which would could about "
                  "into only also such when while does what whom whose these those each must more most".split())


@dataclass(frozen=True)
class ContentIssue:
    cartridge: str
    question_id: str
    severity: str  # error | warning
    code: str
    message: str


@dataclass
class ContentAudit:
    checked: int = 0
    errors: list[ContentIssue] = field(default_factory=list)
    warnings: list[ContentIssue] = field(default_factory=list)

    @property
    def passed(self) -> bool:
        return not self.errors


def _issue(audit: ContentAudit, q: Question, severity: str, code: str, message: str) -> None:
    issue = ContentIssue(q.exam, q.id, severity, code, message)
    (audit.errors if severity == "error" else audit.warnings).append(issue)


def _normalised(v: str) -> str:
    return " ".join(str(v).strip().lower().split())


def _item_specific(why: str, option_text: str, corpus: str) -> bool:
    """A trap explanation is item-specific if it quotes its own option or uses words from the item."""
    why_l = why.casefold()
    if option_text and option_text.strip().casefold() in why_l:
        return True
    tokens = [t for t in re.findall(r"[a-z][a-z'-]{3,}", (option_text or "").casefold()) if t not in _STOP]
    # compare word stems (drop up to three trailing letters) so 'impatient' matches 'impatience'
    if any(t[:max(4, len(t) - 3)] in why_l for t in tokens):
        return True
    # typed responses (no option text): the explanation must use a word that is in the item itself
    if not option_text:
        words = {t for t in re.findall(r"[a-z][a-z'-]{4,}", corpus.casefold()) if t not in _STOP}
        return any(w[:max(5, len(w) - 3)] in why_l for w in words)
    return False


def _audit_english_traps(q: Question, audit: ContentAudit) -> None:
    """E2: every English item has named, item-specific traps (distinct codes for each failure)."""
    from prepzy_check import misconceptions
    if not q.traps:
        _issue(audit, q, "error", "english_item_without_traps",
               "English item has no traps; a wrong answer would give no diagnosis")
        return
    choice_format = q.answer_format in {"multiple_choice", "multiple_choice_one", "multiple_choice_multi"}
    if choice_format:
        wrong = set(q.choices) - set(q.correct_choices)
        trapped = {str(t.answer).upper() for t in q.traps}
        for letter in sorted(wrong - trapped):
            _issue(audit, q, "error", "english_distractor_without_trap",
                   f"distractor {letter} has no trap, so choosing it gives no diagnosis")
    corpus = " ".join([q.question, *q.choices.values(),
                       str((q.stimulus or {}).get("passage", "")),
                       " ".join(str(x) for x in ((q.stimulus or {}).get("notes") or [])),
                       " ".join(str(t.get("text", "")) for t in ((q.stimulus or {}).get("turns") or [])),
                       str((q.stimulus or {}).get("task_text", "")),
                       " ".join(str(x.get("text", "")) for x in ((q.stimulus or {}).get("segments") or [])),
                       " ".join(q.solution)])
    for i, trap in enumerate(q.traps):
        m = misconceptions.get(trap.misconception)
        if trap.misconception is None:
            _issue(audit, q, "error", "english_trap_unmapped", f"trap {i} has no misconception id")
            continue
        if m is None:
            _issue(audit, q, "error", "english_trap_unknown_misconception",
                   f"trap {i} names {trap.misconception!r}, which is not in misconceptions.LIBRARY")
            continue
        if _normalised(trap.why) == _normalised(m.why):
            _issue(audit, q, "error", "english_trap_generic_explanation",
                   f"trap {i} reuses the library's generic explanation instead of an item-specific one")
        option = q.choices.get(str(trap.answer).upper(), "") if choice_format else ""
        if not _item_specific(trap.why, option, corpus):
            _issue(audit, q, "error", "english_trap_not_specific",
                   f"trap {i} explanation does not refer to its own option or to the item's content")


def key_length_cue(choices: dict[str, str], key: str) -> bool:
    """True when the key is >= 1.3x the longest distractor and >= 50 characters (answerable by length)."""
    key = key.upper()
    lengths = {str(k).upper(): len(str(v)) for k, v in choices.items()}
    if key not in lengths:
        return False
    longest_other = max((n for k, n in lengths.items() if k != key), default=0)
    return lengths[key] >= 50 and lengths[key] >= 1.3 * longest_other


def audit_question(cartridge: Cartridge, q: Question, audit: ContentAudit) -> None:
    audit.checked += 1
    if cartridge.id in ENGLISH_CARTRIDGES:
        _audit_english_traps(q, audit)

    if q.answer_format in {"multiple_choice", "multiple_choice_one", "multiple_choice_multi",
                           "quantitative_comparison", "data_sufficiency"}:
        if not q.correct_choices:
            _issue(audit, q, "error", "missing_choice_key", "choice-based question has no choice key")
        for c in q.correct_choices:
            if c not in q.choices:
                _issue(audit, q, "error", "key_not_in_choices", f"answer choice {c!r} is not present")

    if q.answer_format in {"multiple_choice", "multiple_choice_one", "quantitative_comparison",
                           "data_sufficiency"} and len(q.correct_choices) != 1:
        _issue(audit, q, "error", "choice_cardinality", "single-choice format has zero or multiple correct choices")

    if q.answer_format == "multiple_choice_multi" and not q.correct_choices:
        _issue(audit, q, "error", "multi_choice_empty", "multi-choice question has no correct choices")

    if q.correct_value is None and q.answer_format in {"numeric_entry", "student_produced_response"}:
        _issue(audit, q, "error", "missing_numeric_key", "numeric question has no value answer")

    # A trap must not be the correct answer. If it is, the student can be marked wrong for a
    # correct response or the misconception library can point at a valid path.
    correct = {_normalised(v) for v in q.correct_choices}
    if q.correct_value is not None:
        correct.add(_normalised(q.correct_value))
    for i, trap in enumerate(q.traps):
        if _normalised(trap.answer) in correct:
            _issue(audit, q, "error", "trap_equals_answer", f"trap {i} has the correct answer")
        if not trap.why.strip() or not trap.corrected_step.strip():
            _issue(audit, q, "warning", "weak_trap_explanation", f"trap {i} lacks why/corrected-step detail")
        if trap.misconception is None:
            _issue(audit, q, "warning", "unmapped_trap", f"trap {i} has no misconception id")

    if not q.solution:
        _issue(audit, q, "error", "empty_solution", "question has no solution")
    if not q.question.strip():
        _issue(audit, q, "error", "empty_question", "question text is empty")
    if not q.givens and not q.key_values and not q.key_check and not q.evidence:
        _issue(audit, q, "warning", "no_machine_key", "question has neither givens nor an explicit machine-verifiable key contract; proof coverage may be limited")

    if q.exam.upper() in {"SAT", "ACT", "GRE", "GMAT", "IELTS", "TOEFL"} and not q.provenance:
        _issue(audit, q, "error", "missing_provenance", "English item needs original-template provenance")

    if (q.stimulus and q.stimulus.get("type") == "passage" and q.answer_format == "multiple_choice_one"
            and (q.evidence or {}).get("contract") != "entailment_v2"
            and q.exam.upper() in {"SAT", "ACT", "GRE", "GMAT"}):
        _issue(audit, q, "error", "reading_literal_lookup",
               "passage item uses the v1 fact-lookup contract; its key can be found by matching words "
               "(rebuild it as an entailment_v2 item)")

    if (cartridge.id in ENGLISH_CARTRIDGES and q.answer_format == "multiple_choice_one" and len(q.choices) >= 4
            and key_length_cue(q.choices, str((q.answer or {}).get("choice", "")))):
        _issue(audit, q, "warning", "key_length_cue",
               "the keyed option is at least 1.3x as long as the longest distractor (and 50+ characters), "
               "so a test-taker can pick it by length alone")

    if q.stimulus and q.stimulus.get("type") in {"passage", "reading_text", "segmented_passage"}:
        try:
            from prepzy_check.english_content import validate_reading_item
            # Re-audit the persisted item data, not the builder's in-memory claims.
            raw = {
                "id": q.id, "exam": q.exam, "answer_format": q.answer_format,
                "stimulus": q.stimulus, "evidence": q.evidence, "answer": q.answer,
                "choices": q.choices, "key_check": q.key_check, "provenance": q.provenance,
                "traps": [dict(t) if isinstance(t, dict) else {"answer": t.answer, "why": t.why, "misconception": getattr(t, "misconception", None)} for t in (q.traps or [])],
            }
            validate_reading_item(raw)
        except (ValueError, KeyError, TypeError) as exc:
            _issue(audit, q, "error", "reading_evidence_invalid", str(exc))

    if (q.evidence or {}).get("contract") == "ielts_v1":
        from prepzy_check.ielts_tests import validate_row
        raw = {"id": q.id, "answer_format": q.answer_format, "question": q.question, "choices": q.choices,
               "answer": q.answer, "stimulus": q.stimulus, "evidence": q.evidence, "key_check": q.key_check,
               "traps": [{"answer": t.answer, "why": t.why, "misconception": t.misconception,
                          "kind": (q.evidence.get("trap_kinds") or {}).get(str(t.answer))} for t in q.traps]}
        for msg in validate_row(raw):
            _issue(audit, q, "error", "ielts_key_invalid", msg)

    if q.difficulty is not None and q.difficulty.lower() not in {"easy", "medium", "hard"}:
        _issue(audit, q, "error", "bad_difficulty", f"unknown difficulty {q.difficulty!r}")


def audit_cartridge(cartridge: Cartridge) -> ContentAudit:
    audit = ContentAudit()
    for q in cartridge.questions.values():
        audit_question(cartridge, q, audit)
    if cartridge.id in ENGLISH_CARTRIDGES:
        # no boilerplate: the same explanation text may not be reused by different items
        owner: dict[str, str] = {}
        for q in cartridge.questions.values():
            for trap in q.traps:
                key = _normalised(trap.why)
                if key in owner and owner[key] != q.id:
                    _issue(audit, q, "error", "english_shared_trap_explanation",
                           f"trap explanation is identical to the one in {owner[key]}")
                owner.setdefault(key, q.id)
    return audit


def audit_all(cartridges: Iterable[Cartridge]) -> dict[str, ContentAudit]:
    return {c.id: audit_cartridge(c) for c in cartridges}
