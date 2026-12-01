"""Public datasets: a licence register, a licence gate, and importers that verify before serving.

Rules
  * Only datasets whose licence allows commercial use can be imported (`gate`). Research-only
    sets (ReClor, RACE) and sets built from official exam questions (AR-LSAT, ReClor) are
    refused in code, whatever the request.
  * An imported item is served to students only when its answer is verified by code. GSM8K
    solutions carry calculator annotations (<<48/2=24>>); every one is re-computed with a safe
    parser and the final answer must match. Anything else goes to a review queue
    (cartridges/<exam>/review/), which the loader never serves.
  * Every item keeps its provenance: dataset, licence, row, and how it was verified.

Licences were checked against the dataset cards and papers on 9 Nov 2026; re-check before
each commercial release (DATASETS register below; docs/26).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from fractions import Fraction
from pathlib import Path
from typing import Any

REGISTER: dict[str, dict[str, Any]] = {
    "gsm8k": {"name": "GSM8K (OpenAI)", "licence": "MIT", "commercial": True,
              "url": "https://github.com/openai/grade-school-math",
              "fit": "multi-step arithmetic word problems: GRE/GMAT/SAT/ACT easier quant",
              "verification": "code: every calculator annotation and the final answer",
              "exam_banks": [], "retired": "16 Nov 2026 (owner decision D2): grade-school level, below SAT/GRE/GMAT; "
                                           "removed from SAT and GRE, kept in cartridges/<cid>/retired/ for history only"},
    "aqua_rat": {"name": "AQuA-RAT (DeepMind)", "licence": "Apache-2.0", "commercial": True,
                 "url": "https://github.com/deepmind/AQuA",
                 "fit": "GRE/GMAT-style algebra word problems, 5 choices, with rationales",
                 "verification": "human review: crowd-sourced, known wrong keys"},
    "math": {"name": "MATH (Hendrycks et al.)", "licence": "MIT", "commercial": True,
             "url": "https://github.com/hendrycks/math",
             "fit": "competition maths: mostly beyond SAT/GRE/GMAT; selective use only",
             "verification": "not imported yet"},
    "mathqa": {"name": "MathQA", "licence": "Apache-2.0", "commercial": True,
               "url": "https://math-qa.github.io", "fit": "AQuA-derived with programs",
               "verification": "not imported yet (programs could make it code-verifiable)"},
    "crmq": {"name": "College Readiness Math Questions (The Learning Agency)", "licence": "CC BY 4.0",
             "commercial": True, "attribution_required": True,
             "url": "https://www.kaggle.com/datasets/k5m1th/college-readiness-math-questions-dataset",
             "fit": "SAT-style maths MCQs with domain/skill/task labels and revision histories",
             "verification": "queued as drafts; approved only by the app's code verification (auto_review.py)",
             "checked": "licence per The Learning Agency datasets page, 16 Nov 2026 (not stated in the archive)"},
    "exam_papers_anon": {"name": "Digitized Student Examination Papers (Mendeley sf3kvjwknt, anonymised by Prepzy)",
                         "licence": "CC BY 4.0", "commercial": True, "attribution_required": True,
                         "url": "https://data.mendeley.com/datasets/sf3kvjwknt/1",
                         "fit": "page-ingest evaluation only (quality flags, teacher red marks); prose, not maths",
                         "verification": "not a question source; never imported into a bank"},
    "hw_equations_60": {"name": "Handwritten equations (60 PNG + XLSX, origin unknown)", "licence": "unknown",
                        "commercial": False,
                        "fit": "internal reader smoke test only, until origin and licence are confirmed",
                        "verification": "labels corrected by Prepzy review"},
    "reclor": {"name": "ReClor", "licence": "non-commercial research only", "commercial": False,
               "url": "http://whyu.me/reclor/", "fit": "GMAT/LSAT logical reasoning",
               "verification": "excluded: licence, and built from official exam questions"},
    "race": {"name": "RACE", "licence": "research use", "commercial": False,
             "url": "https://www.cs.cmu.edu/~glai1/data/race/",
             "fit": "school English reading comprehension",
             "verification": "excluded: licence"},
    "ar_lsat": {"name": "AR-LSAT", "licence": "built from LSAT questions", "commercial": False,
                "url": "https://github.com/zhongwanjun/AR-LSAT", "fit": "LSAT logic games",
                "verification": "excluded: official LSAC questions; section retired"},
    "asdiv": {"name": "ASDiv", "licence": "CC BY-NC 4.0", "commercial": False,
              "url": "https://github.com/chaochun/nlu-asdiv-dataset",
              "fit": "arithmetic word problems", "verification": "excluded: non-commercial"},
}


class LicenceError(PermissionError):
    pass


def gate(dataset_id: str) -> dict[str, Any]:
    entry = REGISTER.get(dataset_id)
    if entry is None:
        raise LicenceError(f"{dataset_id}: not in the dataset register; add it with its licence")
    if not entry["commercial"]:
        raise LicenceError(f"{dataset_id}: licence '{entry['licence']}' does not allow "
                           "commercial use; refused")
    return entry


# ---------------------------------------------------------------------- safe arithmetic

_SAFE = re.compile(r"^[0-9.+\-*/() ]+$")


def safe_eval(expr: str) -> Fraction | None:
    """Exact arithmetic on + - * / ( ) and decimals only; anything else returns None."""
    expr = expr.replace(",", "").replace("x", "*").replace("×", "*").strip()
    if not expr or not _SAFE.match(expr) or "**" in expr:
        return None
    tokens = re.findall(r"\d+\.\d+|\d+|[+\-*/()]", expr)
    pos = 0

    def peek():
        return tokens[pos] if pos < len(tokens) else None

    def take():
        nonlocal pos
        pos += 1
        return tokens[pos - 1]

    def atom():
        t = peek()
        if t == "(":
            take()
            v = add()
            if take() != ")":
                raise ValueError
            return v
        if t == "-":
            take()
            return -atom()
        if t is None or not re.match(r"\d", t):
            raise ValueError
        return Fraction(take())

    def mul():
        v = atom()
        while peek() in ("*", "/"):
            op, r = take(), atom()
            v = v * r if op == "*" else v / r
        return v

    def add():
        v = mul()
        while peek() in ("+", "-"):
            op, r = take(), mul()
            v = v + r if op == "+" else v - r
        return v

    try:
        v = add()
        return v if pos == len(tokens) else None
    except (ValueError, ZeroDivisionError, IndexError):
        return None


def _num(text: str) -> Fraction | None:
    try:
        return Fraction(text.replace(",", "").strip())
    except (ValueError, ZeroDivisionError):
        return None


@dataclass
class Verified:
    ok: bool
    answer: Fraction | None
    steps: list[str]
    reason: str


def verify_gsm8k(answer_text: str) -> Verified:
    notes = re.findall(r"<<([^=<>]+)=([^<>]+)>>", answer_text)
    final = re.search(r"####\s*([-0-9.,/]+)\s*$", answer_text.strip())
    steps = [re.sub(r"<<[^>]*>>", "", line).strip()
             for line in answer_text.split("\n") if line.strip() and not line.startswith("####")]
    if not notes or final is None:
        return Verified(False, None, steps, "no calculator annotations or no final answer")
    last = None
    for expr, result in notes:
        got, want = safe_eval(expr), _num(result)
        if got is None or want is None or got != want:
            return Verified(False, None, steps, f"annotation {expr}={result} does not check")
        last = got
    ans = _num(final.group(1))
    if ans is None or ans != last:
        return Verified(False, None, steps, "final answer differs from the last computation")
    return Verified(True, ans, steps, "every annotation re-computed exactly")


# ---------------------------------------------------------------------- skill attribution

def gsm8k_skill(question: str, cartridge: str) -> str | None:
    """Conservative keyword attribution; None means 'do not import' (no guessing)."""
    q = question.lower()
    rules = [
        (r"\bpercent|%", {"gre_quant": "fractions_percents", "sat_math": "percentages",
                          "gmat_quant": "percents"}),
        (r"\baverage\b|\bmean\b", {"gre_quant": "averages", "sat_math": "center_spread",
                                   "gmat_quant": "statistics"}),
        (r"\bper (hour|minute|day|week)|\bmph\b|\brate\b|\bratio\b", {
            "gre_quant": "word_problems_arithmetic", "sat_math": "ratios_rates",
            "gmat_quant": "ratios_rates"}),
    ]
    for pattern, by in rules:
        if re.search(pattern, q):
            return by.get(cartridge)
    return {"gre_quant": "word_problems_arithmetic", "gmat_quant": "word_problems"}.get(cartridge)


def _show(v: Fraction) -> str:
    return str(v.numerator) if v.denominator == 1 else f"{float(v):g}"


def import_gsm8k(path: str | Path, cartridge: str, cart_skills: dict[str, Any],
                 answer_format: str, limit: int | None = None) -> tuple[list[dict], dict]:
    entry = gate("gsm8k")
    if cartridge not in entry.get("exam_banks", []):
        raise ValueError(f"GSM8K is below exam level and may not be imported into {cartridge} (owner decision D2)")
    items, stats = [], {"read": 0, "verified": 0, "rejected": 0, "unattributed": 0}
    for idx, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines()):
        if limit is not None and stats["verified"] >= limit:
            break
        if not line.strip():
            continue
        stats["read"] += 1
        row = json.loads(line)
        v = verify_gsm8k(row["answer"])
        if not v.ok:
            stats["rejected"] += 1
            continue
        skill = gsm8k_skill(row["question"], cartridge)
        if skill not in cart_skills:
            stats["unattributed"] += 1
            continue
        stats["verified"] += 1
        items.append({
            "id": f"{cartridge.replace('_', '-')}-gsm8k-{idx:05d}",
            "content_area": cart_skills[skill]["content_area"], "skill": skill,
            "answer_format": answer_format, "question": row["question"],
            "answer": {"value": _show(v.answer)}, "solution": v.steps + [f"Answer: {_show(v.answer)}"],
            "difficulty": "easy", "review_status": "approved",
            "provenance": {"source": "licensed", "licence_id": f"{entry['licence']}:gsm8k",
                           "dataset": "gsm8k", "row": idx, "verified_by": "code",
                           "attribution": "GSM8K, Cobbe et al. 2021, OpenAI, MIT licence"}})
    return items, stats


# College Readiness Math Questions skill labels -> sat_math skills that are acceptable for that label. An empty set
# means the cartridge has no matching skill (a reviewer assigns one, or the item stays out of the bank).
CRMQ_SKILLS: dict[str, set[str]] = {
    "Linear equations in one variable": {"linear_equations_one_variable"},
    "Linear equations in two variables": {"linear_functions", "linear_systems"},
    "Linear functions": {"linear_functions"},
    "Linear inequalities in one or two variables": {"linear_inequalities"},
    "Systems of two linear equations in two variables": {"linear_systems"},
    "Nonlinear Functions": {"quadratics", "exponential_equations", "nonlinear_functions"},
    "Nonlinear equations in one variable and systems of equations in two variables":
        {"quadratics", "exponential_equations", "nonlinear_functions"},
    "Equivalent expressions": {"equivalent_expressions"},
    "Ratios, rates, proportional relationships, and units": {"ratios_rates"},
    "Percentages": {"percentages"},
    "One-variable data - Distributions and measures of center and spread": {"center_spread"},
    "Two-Variable Data - Models and Scatterplots": set(),
    "Probability and conditional probability": {"probability"},
    "Inference from sample statistics and margin of error": set(),
    "Evaluating statistical claims - Observational studies and experiments": set(),
    "Area and volume": set(),
    "Lines, angles, and triangles": {"lines_angles", "right_triangles"},
    "Right triangles and trigonometry": {"right_triangles", "trigonometry"},
    "Circles": {"circles"},
}


def valid_choice_key(key, choices) -> str | None:
    """The one choice letter `key` names, or None. A key is valid only if it is a string naming exactly one
    option key that the item actually has ("b " -> "B"); None, "", whitespace, "AB" and absent letters are not.
    (v0.22.1 handoff finding A: `key in "ABCD"` was substring membership.)"""
    if not isinstance(key, str) or not isinstance(choices, dict):
        return None
    k = key.strip().upper()
    if len(k) != 1 or k not in {str(c).strip().upper() for c in choices}:
        return None
    return k


def import_crmq(path: str | Path, cartridge: str, cart_skills: dict[str, Any],
                skill_hint=None) -> tuple[list[dict], dict]:
    """Prepzy's curated College Readiness Math Questions collection (curated_collection.json) -> DRAFT items in the
    review queue. Only the recommended, usable version of each item is taken; excluded items (no correct choice,
    several correct, ill-posed, ambiguous, needs a figure) are never imported. The app then reviews the queue
    itself (`tools auto-review`): an item is served only when code computes its key."""
    entry = gate("crmq")
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    out, stats = [], {"read": 0, "queued": 0, "excluded": 0, "skill_assigned": 0, "excluded_reasons": {}}

    def exclude(reason: str) -> None:
        stats["excluded"] += 1
        stats["excluded_reasons"][reason] = stats["excluded_reasons"].get(reason, 0) + 1

    for it in data["items"]:
        stats["read"] += 1
        rev = it.get("review") or {}
        if not ((it.get("revision") or {}).get("recommended") and rev.get("usable")):
            exclude("not the recommended usable version")
            continue
        choices = it.get("choices")
        if not isinstance(choices, dict) or len(choices) < 2 or not all(
                isinstance(c, str) and c.strip() for c in choices.values()):
            exclude("malformed choices")
            continue
        key = valid_choice_key(it.get("verified_key"), choices)
        if key is None:
            exclude("malformed verified_key (not exactly one of the item's choice letters)")
            continue
        it = dict(it, verified_key=key)
        accept = CRMQ_SKILLS.get(it["classification"]["skill"], set()) & set(cart_skills)
        skill = next(iter(accept)) if len(accept) == 1 else None
        if skill is None and accept and skill_hint is not None:
            hinted = skill_hint(it["question"])
            skill = hinted if hinted in accept else None
        stats["skill_assigned"] += skill is not None
        notes = ["Key verified by Prepzy review" + (" (the dataset's key was wrong and is corrected)"
                                                   if it["original_key"] != it["verified_key"] else "")]
        if rev.get("format_defects"):
            notes.append("fix formatting: " + ", ".join(rev["format_defects"]))
        if rev.get("note"):
            notes.append(rev["note"])
        if skill is None:
            notes.append("assign a skill")
        item = {"id": f"{cartridge.replace('_', '-')}-crmq-{it['internal_id'][-4:]}",
                "question": it["question"], "choices": dict(it["choices"]),
                "answer": {"choice": it["verified_key"]}, "answer_format": "multiple_choice",
                "review_status": "draft", "review_note": "; ".join(notes),
                "provenance": {"source": "licensed", "licence_id": f"{entry['licence']}:crmq", "dataset": "crmq",
                               "row": it["source"]["row"], "source_idx": it["source"]["idx"],
                               "internal_id": it["internal_id"], "original_key": it["original_key"],
                               "verified_by": "review", "taxonomy": it["classification"],
                               "attribution": "College Readiness Math Questions Dataset, The Learning Agency, "
                                              "CC BY 4.0; reviewed and re-keyed by Prepzy"}}
        if skill:
            item["skill"] = skill
            item["content_area"] = cart_skills[skill]["content_area"]
        out.append(item)
        stats["queued"] += 1
    return out, stats


def import_aqua(path: str | Path, cartridge: str) -> tuple[list[dict], dict]:
    """AQuA-RAT rows become DRAFT items for human review; never served automatically."""
    entry = gate("aqua_rat")
    out, stats = [], {"read": 0, "queued": 0, "malformed": 0}
    for idx, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        stats["read"] += 1
        row = json.loads(line)
        opts = {}
        for o in row.get("options", []):
            m = re.match(r"^\s*([A-E])\s*\)\s*(.+)$", o)
            if m:
                opts[m.group(1)] = m.group(2).strip()
        if len(opts) != 5 or valid_choice_key(row.get("correct"), opts) is None or len(set(opts.values())) != 5:
            stats["malformed"] += 1
            continue
        stats["queued"] += 1
        out.append({"id": f"{cartridge.replace('_', '-')}-aqua-{idx:05d}",
                    "question": row["question"], "choices": opts,
                    "answer": {"choice": valid_choice_key(row["correct"], opts)}, "rationale": row.get("rationale", ""),
                    "review_status": "draft",
                    "review_note": "AQuA-RAT is crowd-sourced; verify the key and assign a skill",
                    "provenance": {"source": "licensed", "licence_id": f"{entry['licence']}:aqua_rat",
                                   "dataset": "aqua_rat", "row": idx,
                                   "attribution": "AQuA-RAT, Ling et al. 2017, DeepMind, Apache 2.0"}})
    return out, stats
