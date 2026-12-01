"""The marketing demo pack (Round 5, contract C1): a few worked samples the public site can replay with no server,
no account and no model.

Every sample is a bank question plus a short piece of student working written in this file. The build runs the REAL
checker (`checker.Checker`, no model plugged in, so the code-only path) on that stored working and records what it
returned: which lines it proved right, which line it proved wrong, and the named mistake. A sample whose result differs
from what its spec expects makes the build fail, so a wrong or drifting verdict can never be published. The browser
only replays the stored result; nothing in the pack is a model reply and nothing is checked live.

    PYTHONPATH=src python -m prepzy_check.demo_pack --out reports/round5/preview/demo_pack.json
    PYTHONPATH=src python -m prepzy_check.demo_pack --check reports/round5/preview/demo_pack.json

`tests/test_v25_demo_pack.py` rebuilds the pack and compares it with the stored file (apart from `built_at`).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

SCHEMA = "demo-pack-1"
EXAMS = {"sat_math": "sat", "gre_quant": "gre", "gmat_quant": "gmat"}
ROOT = Path(__file__).resolve().parents[2]

# `reason` (optional) is authored one-sentence copy for the line the checker proved wrong; the verdict, the line and
# the named mistake always come from the checker, never from this text.
# (sample_id, cartridge, bank question id, the student's working one line each, expected outcome, expected line)
# found_error: the checker must PROVE that line wrong; all_correct: it must pass the working; cannot_prove: it knows
# the final answer does not match the key but cannot prove which line is wrong, so it says so.
SPECS: list[dict[str, Any]] = [
    {"id": "sat-001", "cart": "sat_math", "q": "sat-alg-001", "expect": "found_error", "line": 2,
     "working": ["3x + 5 = 20", "3x = 20 + 5 = 25", "x = 25/3"]},
    {"id": "sat-002", "cart": "sat_math", "q": "sat-math-gen-quad-7-0003", "expect": "found_error", "line": 2,
     "reason": "The factors have the wrong signs, so the roots come out as -11 and 5 instead of 11 and -5.",
     "working": ["x^2 - 6x - 55 = 0", "(x + 11)(x - 5) = 0", "x = -11 or x = 5", "x = 5"]},
    {"id": "sat-003", "cart": "sat_math", "q": "sat-psd-001", "expect": "found_error", "line": 3, "correction": "P = 40 / 0.8 = 50",
     "working": ["Let P be the original price.", "0.8P = 40", "P = 40 * 0.8 = 32"]},
    {"id": "sat-004", "cart": "sat_math", "q": "sat-math-gen-exp-7-0001", "expect": "all_correct", "line": None,
     "working": ["3125 = 5^5", "x + 2 = 5", "x = 3"]},
    {"id": "sat-005", "cart": "sat_math", "q": "sat-math-gen-pyth-7-0001", "expect": "cannot_prove", "line": None,
     "working": ["Draw the diagonal to make a right triangle", "The diagonal is longer than either side", "Answer: D"]},
    {"id": "gre-001", "cart": "gre_quant", "q": "gre-quant-gen-neither-2026-0002", "expect": "found_error", "line": 2, "correction": "n = 46 - (21 + 13 - 5) = 17",
     "reason": "The 5 students who study both were counted twice, so 21 + 13 = 34 is too many.",
     "working": ["a = 21 + 13 = 34", "n = 46 - 34 = 12", "Answer: 12"]},
    {"id": "gre-002", "cart": "gre_quant", "q": "gre-quant-gen-rate-2026-0001", "expect": "found_error", "line": 2,
     "reason": "A constant rate scales by multiplying (3 per hour for 6 hours), it does not add.",
     "working": ["r = 6/2 = 3", "n = 6 + 3 = 9", "Answer: C"]},
    {"id": "gre-003", "cart": "gre_quant", "q": "gre-quant-gen-tri-7-0001", "expect": "all_correct", "line": None,
     "working": ["d² = 84² + 63² = 11025", "d = 105", "Answer: 105"]},
    {"id": "gre-004", "cart": "gre_quant", "q": "gre-quant-gen-rect-2026-0001", "expect": "cannot_prove", "line": None,
     "working": ["width = 90/10 = 9", "10 + 9 = 19", "Answer: 19"]},
    {"id": "gmat-001", "cart": "gmat_quant", "q": "gmat-ari-002", "expect": "found_error", "line": 3,
     "working": ["Total = 5 × 18 = 90", "Remaining total = 90 - 30 = 60", "a = 60/5 = 12", "Answer: A"]},
    {"id": "gmat-002", "cart": "gmat_quant", "q": "gmat-alg-001", "expect": "found_error", "line": 2,
     "working": ["4x - 7 = 2x + 9", "4x - 2x = 9 - 7", "2x = 2", "x = 1", "Answer: A"]},
    {"id": "gmat-003", "cart": "gmat_quant", "q": "gmat-alg-002", "expect": "all_correct", "line": None,
     "working": ["81 = 3^4", "2x = 4", "x = 2", "Answer: B"]},
    {"id": "gmat-004", "cart": "gmat_quant", "q": "gmat-alg-002", "expect": "cannot_prove", "line": None,
     "working": ["I think x is about 2 because 3 squared is 9 and that seems small", "Answer: C"]},
]

_STATUS = {"ok": "valid", "wrong": "first_wrong", "unchecked": "unchecked", "answer": "unchecked",
           "after_error": "unchecked", "look_again": "unchecked"}
_GENERIC = re.compile(r"^(This line is not true|Line \d+ does not follow|No AI judge)", re.I)


class DemoPackError(RuntimeError):
    pass


def _first_sentence(text: str) -> str:
    text = " ".join((text or "").split())
    m = re.match(r"(.+?[.!?])(\s|$)", text)
    return (m.group(1) if m else text).strip()


def _token(question) -> str:
    """The thing a visitor types or taps for the twin: a choice letter, or the value."""
    if question.choices:
        return sorted(question.correct_choices)[0]
    return str(question.correct_value or "").strip().lower().replace(" ", "")


def key_hash(sample_id: str, token: str) -> str:
    return hashlib.sha256(f"{sample_id}|{token}".encode()).hexdigest()


def _trap_for(question, student_answer: str | None):
    for t in question.traps:
        if student_answer and str(t.answer).strip().upper() == str(student_answer).strip().upper():
            return t
    return None


def build_sample(checker, cartridges, spec: dict[str, Any]) -> dict[str, Any]:
    from prepzy_check import misconceptions
    from prepzy_check.checker import CheckRequest
    from prepzy_check.twins import twin_for

    cart = cartridges[spec["cart"]]
    question = cart.questions[spec["q"]]
    res = checker.check(CheckRequest(cartridge=spec["cart"], question_id=spec["q"],
                                     working_text="\n".join(spec["working"])))
    fw = res.first_wrong_step
    if fw is not None and fw.basis == "proof":
        outcome = "found_error"
    elif res.verdict == "correct":
        outcome = "all_correct"
    elif res.verdict in ("incorrect", "needs_review", "no_answer") or (fw is not None):
        outcome = "cannot_prove"
    else:
        outcome = "cannot_prove"
    if outcome != spec["expect"]:
        raise DemoPackError(f"{spec['id']}: expected {spec['expect']}, the real checker gave {outcome} "
                            f"({res.verdict}, {res.headline})")
    if outcome == "found_error" and fw.line_number != spec["line"]:
        raise DemoPackError(f"{spec['id']}: expected line {spec['line']}, the checker proved line {fw.line_number}")

    working = []
    for line in res.lines:
        status = _STATUS.get(line.status, "unchecked")
        if outcome == "all_correct" and line.status == "answer":
            status = "valid"
        if outcome == "cannot_prove" and status == "unchecked":
            status = "cannot_prove"
        working.append({"n": line.index + 1, "text": line.text, "verdict": status})

    first_wrong = None
    mis = None
    if outcome == "found_error":
        trap = _trap_for(question, res.student_answer)
        mid = fw.misconception or res.misconception or (trap.misconception if trap else None)
        mis = misconceptions.get(mid)
        reason = spec.get("reason") or _first_sentence(fw.reason)
        if not spec.get("reason") and (_GENERIC.match(reason) or len(reason) < 25):
            reason = _first_sentence(trap.why if trap and trap.why else (mis.why if mis else reason))
        first_wrong = {"line": fw.line_number, "reason": reason, "misconception_id": mid or "unnamed",
                       "misconception_name": mis.name if mis else None,
                       "correction": spec.get("correction") or (res.explanation.corrected_step if res.explanation else None) or (trap.corrected_step if trap else None)}
        if not first_wrong["correction"]:
            raise DemoPackError(f"{spec['id']}: no correction available for the wrong line")
        if first_wrong["misconception_id"] == "unnamed":
            raise DemoPackError(f"{spec['id']}: the checker proved a line wrong but no named mistake is attached")

    twin_q = twin_for(cart, question, misconception=first_wrong["misconception_id"] if first_wrong else None)
    if twin_q is None:
        raise DemoPackError(f"{spec['id']}: no twin available")
    skill = cart.skills.get(question.skill, {}).get("name") or question.skill.replace("_", " ").capitalize()

    # the worked steps from the bank, only for a "can't pin down the line" example: the demo shows them beside the student's lines
    worked = [str(x) for x in question.solution] if outcome == "cannot_prove" else None
    rules = [f"basis.{fw.basis}"] if fw else []
    if fw and fw.engine_error_type:
        rules.append(f"engine.{fw.engine_error_type}")
    if first_wrong:
        rules.append(f"misconception.{first_wrong['misconception_id']}")
    rules.append(f"answer_key.{res.answer_status}")
    return {
        "sample_id": spec["id"], "exam": spec["cart"], "skill": skill,
        "question": {"stem": question.question, "choices": dict(question.choices) or None,
                     "answer_format": question.answer_format},
        "working": working, "first_wrong": first_wrong, "outcome": outcome,
        "headline": res.headline,
        **({"worked": worked} if worked else {}),
        "twin": {"stem": twin_q.question, "choices": dict(twin_q.choices) or None,
                 "answer_format": twin_q.answer_format,
                 "key_hash": key_hash(spec["id"], _token(twin_q))},
        "proof": {"checker_version": res.engine.get("checker") or _engine_version(), "rule_ids": sorted(set(rules)),
                  "bank_item_id": question.id},
    }


def _engine_version() -> str:
    from engine.version import versions
    return versions()["engine"]


def build_pack(root: str | Path = ROOT, *, built_at: str | None = None) -> dict[str, Any]:
    root = Path(root)
    sys.path.insert(0, str(root / "src")) if str(root / "src") not in sys.path else None
    from prepzy_check.cartridge import load_all
    from prepzy_check.checker import Checker

    cartridges = load_all(root / "cartridges")
    checker = Checker(cartridges)                      # no model provider: the code-only path
    samples = [build_sample(checker, cartridges, s) for s in SPECS]
    for exam in EXAMS:
        if sum(1 for s in samples if s["exam"] == exam) < 3:
            raise DemoPackError(f"fewer than 3 samples for {exam}")
    if not any(s["outcome"] == "cannot_prove" for s in samples):
        raise DemoPackError("the pack needs at least one cannot_prove sample")
    return {"schema": SCHEMA, "built_at": built_at or datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "engine": _engine_version(), "samples": samples}


def dumps(pack: dict[str, Any]) -> str:
    return json.dumps(pack, indent=1, ensure_ascii=False, sort_keys=False) + "\n"


def counts(pack: dict[str, Any]) -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for s in pack["samples"]:
        row = out.setdefault(s["exam"], {"total": 0, "found_error": 0, "all_correct": 0, "cannot_prove": 0})
        row["total"] += 1
        row[s["outcome"]] += 1
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", help="write the pack here (and a .js twin for file:// previews with --js)")
    ap.add_argument("--js", help="also write `window.PREPZY_DEMO_PACK = ...;` here")
    ap.add_argument("--check", help="rebuild and compare with this file; exit 1 if it differs (built_at ignored)")
    a = ap.parse_args(argv)
    if a.check:
        stored = json.loads(Path(a.check).read_text(encoding="utf-8"))
        fresh = build_pack(built_at=stored.get("built_at"))
        if fresh != stored:
            print("demo pack is stale: rebuild it", file=sys.stderr)
            return 1
        print("demo pack is current")
        return 0
    pack = build_pack()
    if a.out:
        Path(a.out).write_text(dumps(pack), encoding="utf-8")
    if a.js:
        Path(a.js).write_text("window.PREPZY_DEMO_PACK = " + json.dumps(pack, ensure_ascii=False) + ";\n",
                              encoding="utf-8")
    print(json.dumps(counts(pack)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
