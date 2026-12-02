"""The serve gate: which questions may reach a student (master instructions, decision 1).

servable = every deterministic check passes AND (the key is proved by code OR a human approval is on record).
Anything else is `human_review_required` or `check_failed` and is never served. Model agreement is never proof.

Tiers (one per item):
  key_proved            the key is proved by code: recomputed from the figure spec (SAT figure items), or every given equation holds
                        at the answer's values and the keyed option/value equals one of those values (sympy, exact), or
                        (quantitative comparison) the item's qc_proof certificate proves the keyed letter (qc_proof.py)
  approved_on_record    a decision in cartridges/<id>/review/decisions.jsonl whose reviewer is a person (not a tool) approves it
  check_failed          a deterministic integrity check found an error (bank_integrity)
  human_review_required no proof and no human approval on record
"""
from __future__ import annotations

import json
import re
from fractions import Fraction
from pathlib import Path

from prepzy_check import key_check
from prepzy_check.cartridge import Question

KEY_PROVED, APPROVED, FAILED, REVIEW = "key_proved", "approved_on_record", "check_failed", "human_review_required"
OPEN_BANKS = ("sat_math", "gre_quant", "gmat_quant")
FLOOR = 20                                         # fewer eligible items than this in a skill: "not enough verified questions yet"
_TOOL = re.compile(r"auto-?review|code|claude|gpt|model|bot|script|generator|\bai\b", re.I)
_NUM = re.compile(r"[-+]?\d+(?:\.\d+)?(?:/\d+)?")


def _as_fraction(text: str) -> Fraction | None:
    t = str(text).replace(",", "").replace("$", "").replace("\\", "").replace("%", "").strip()
    m = _NUM.fullmatch(t)
    if not m:
        m2 = _NUM.findall(t)
        if len(m2) != 1:
            return None
        t = m2[0]
    try:
        return Fraction(t)
    except (ValueError, ZeroDivisionError):
        return None


def approvals_from_decisions(decisions) -> set[str]:
    """Ids approved by a person on record, from decision dicts in file order (the last per id wins). A reviewer
    string that names a tool or a model does not count. Shared by the file store and the bank database."""
    latest: dict[str, dict] = {}
    for d in decisions:
        latest[d["id"]] = d
    return {i for i, d in latest.items() if d.get("decision") == "approved" and d.get("reviewer") and not _TOOL.search(str(d["reviewer"]))}


def human_approvals(folder: Path) -> set[str]:
    """Ids approved by a person on record. A reviewer string that names a tool or a model does not count."""
    path = folder / "review" / "decisions.jsonl"
    rows = []
    if path.exists():
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    return approvals_from_decisions(rows)


def key_is_proved(q: Question) -> tuple[bool, str]:
    kc = q.key_check if isinstance(q.key_check, dict) else None
    if q.id.startswith("sat-math-fig-") and kc and kc.get("type") == "computed":
        return True, "recomputed from the figure spec (tests/test_sat_figure_items.py)"
    if q.answer_format == "quantitative_comparison":
        return _qc_key_is_proved(q, kc)
    if q.givens and q.key_values:
        res = key_check.check_key_values(q, list(q.givens))
        if res.wrong or len(res.true_lines) != len(q.givens):
            return False, "givens do not all hold at the key values"
        keyed = q.correct_value if q.answer_format in ("student_produced_response", "numeric_entry") else (
            q.choices.get(next(iter(q.correct_choices))) if len(q.correct_choices) == 1 else None)
        kv = _as_fraction(keyed) if keyed is not None else None
        if kv is None:
            return False, "the keyed answer is not a single number"
        if any(Fraction(str(v)).limit_denominator(10**6) == kv for v in q.key_values.values()):
            return True, "every given equation holds at the answer's values and the keyed value is one of them"
        return False, "the keyed value is not one of the proved values"
    return False, "no machine proof of the key on record"


QC_CHOICES = {"A": "Quantity A is greater.", "B": "Quantity B is greater.", "C": "The two quantities are equal.",
              "D": "The relationship cannot be determined from the information given."}


def _qc_key_is_proved(q: Question, kc: dict | None) -> tuple[bool, str]:
    """A QC key is proved when its qc_proof certificate proves the keyed letter (prepzy_check.qc_proof) and the four
    options are the standard ones, so the letter means what the proof proved."""
    if not kc or kc.get("type") != "qc_proof":
        return False, "no machine proof of the comparison on record"
    if {k: " ".join(str(v).split()) for k, v in q.choices.items()} != QC_CHOICES or len(q.correct_choices) != 1:
        return False, "QC options are not the standard four, or more than one is keyed"
    from prepzy_check import qc_proof
    return qc_proof.prove(kc, next(iter(q.correct_choices)))


IMPORTED_SOURCES = frozenset({"licensed", "crowd_sourced", "public_dataset"})  # plus any row naming a dataset


def is_imported(q: Question) -> bool:
    """A row taken from an outside dataset (AQuA-RAT, crmq, ...): crowd-sourced keys are known to be wrong at times."""
    prov = q.provenance if isinstance(q.provenance, dict) else {}
    return bool(prov.get("dataset")) or str(prov.get("source", "")).lower() in IMPORTED_SOURCES \
        or "-aqua-" in q.id or "-crmq-" in q.id


def _human_approved(q: Question, approvals: set[str]) -> bool:
    prov = q.provenance if isinstance(q.provenance, dict) else {}
    ap = prov.get("approval") if isinstance(prov.get("approval"), dict) else {}
    return q.id in approvals or (ap.get("human_verified") is True and ap.get("kind") == "human")


def classify(q: Question, check_errors: list[str], approvals: set[str]) -> tuple[str, str]:
    if check_errors:
        return FAILED, ", ".join(check_errors)
    ok, why = key_is_proved(q)
    if is_imported(q):
        # release checklist B9: an imported/crowd-sourced row needs BOTH a code-proved key AND a person's approval.
        # Neither alone, and never the two-AI-reviewer path.
        if ok and _human_approved(q, approvals):
            return APPROVED, "imported row: key proved by code and approved by a person on record"
        return REVIEW, "imported row needs a code-proved key and a person's approval" + ("" if ok else f" ({why})")
    if ok:
        return KEY_PROVED, why
    prov = q.provenance if isinstance(q.provenance, dict) else {}
    if q.id in approvals or (isinstance(prov.get("approval"), dict) and prov["approval"].get("human_verified") is True
                             and prov["approval"].get("kind") == "human"):
        return APPROVED, "approved by a person on record"
    ap = prov.get("approval") if isinstance(prov.get("approval"), dict) else {}
    if (ap.get("kind") == "code" and ap.get("gate") == "auto_review" and ap.get("confirmation_independent") is True
            and isinstance(ap.get("readers"), list) and len(ap["readers"]) == 2):
        # owner decision 20 Nov 2026: two independent AI reviewers that both lead code to the keyed choice are enough; a person is
        # optional. "Independent" means the two readers are different models (auto_review._readers); code still did the maths.
        return APPROVED, "approved by two independent AI reviewers whose translations code checked (a person may still override)"
    return REVIEW, why


_CACHE: dict[tuple, tuple[frozenset, dict]] = {}


def _signature(folder: Path) -> tuple:
    files = sorted(folder.rglob("*.jsonl")) + sorted(folder.glob("retired/*.json"))
    return (str(folder.resolve()), tuple((str(p.relative_to(folder)), p.stat().st_mtime_ns, p.stat().st_size) for p in files))


def decide(folder: Path, questions: dict[str, Question]) -> tuple[frozenset, dict]:
    """(servable ids, tier per id) for the loaded items of one open bank. Cached per file signature; always fail-closed."""
    sig = _signature(folder)
    hit = _CACHE.get(sig)
    if hit is not None and hit[1].keys() == questions.keys():
        return hit
    result = decide_with(human_approvals(folder), questions)
    _CACHE.clear() if len(_CACHE) > 8 else None
    _CACHE[sig] = result
    return result


def decide_with(approvals: set[str], questions: dict[str, Question]) -> tuple[frozenset, dict]:
    """The gate itself, with the approvals given (files or the bank database). Uncached, fail-closed."""
    tiers, ok = {}, set()
    for qid, q in questions.items():
        try:
            tier, why = classify(q, structural_errors(q), approvals)
        except Exception as exc:                   # noqa: BLE001  an item the gate cannot judge is not served
            tier, why = FAILED, f"gate error: {type(exc).__name__}"
        tiers[qid] = {"tier": tier, "reason": why}
        if tier in (KEY_PROVED, APPROVED):
            ok.add(qid)
    per_skill: dict[str, int] = {}
    for qid in ok:
        per_skill[questions[qid].skill] = per_skill.get(questions[qid].skill, 0) + 1
    for qid in [i for i in ok if per_skill[questions[i].skill] < FLOOR]:      # never backfill a thin skill: it is not offered
        ok.discard(qid)
        tiers[qid] = {"tier": REVIEW, "reason": f"skill has fewer than {FLOOR} verified questions"}
    return frozenset(ok), tiers


_PLACEHOLDER = re.compile(r"\b(?:TODO|TBD|FIXME|XXX|lorem ipsum|author note)\b|\{\{|\}\}", re.I)
_UNSAFE = re.compile(r"<\s*/?\s*(?:script|iframe|object|embed|img|svg|style|link)\b|\bon\w+\s*=|javascript:", re.I)


def structural_errors(q: Question) -> list[str]:
    """The cheap checks that run on every load. The full audit (typesetting, assets, duplicates) is bank_integrity."""
    errs: list[str] = []
    texts = [q.question, *q.choices.values(), *q.solution]
    if any(_PLACEHOLDER.search(t) for t in texts):
        errs.append("placeholder_or_author_note")
    if any(_UNSAFE.search(t) for t in texts):
        errs.append("unsafe_markup")
    if q.choices:
        vals = [" ".join(str(v).split()).casefold() for v in q.choices.values()]
        if len(set(vals)) != len(vals):
            errs.append("duplicate_options")
        if not q.correct_choices or not q.correct_choices <= set(q.choices):
            errs.append("key_not_in_options")
    if not q.solution:
        errs.append("no_solution")
    return errs
