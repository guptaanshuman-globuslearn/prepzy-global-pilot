"""Checker golden set (backlog section 9): known-right and known-wrong working on verified bank questions.

The fixture `tests/golden/checker_golden.jsonl` is versioned in the repo. Every deploy runs it
(`scripts/golden_check.py`, `tests/test_golden_set.py`) and must see 0 wrong verdicts, 0 false alarms, 0 abstentions
and 0 stale cases.

How the generated cases are made (by code, from the bank itself; no model):
  right         the item's own worked solution, line for line                         -> expect "correct"
  trap_answer   the same solution with the final answer swapped for a curated trap    -> expect "incorrect"
  trap_value    the line that states the key value rewritten to a trap's answer, the  -> expect "incorrect",
                working cut there (plus "Answer: <trap letter>" for multiple choice)     first wrong line = that line
Only the open exams (catalog.LIVE) and only items that pass the serve gate (`load_all` default) are used.

Reported cases (source "reported") are confirmed "this verdict looks wrong" reports, added with
`scripts/golden_check.py add ...`. `build` keeps them, so a fixed false verdict can never come back unnoticed.

Caveat (backlog section 9): passing shows consistency on the team's own generated working on the verified bank,
**not** accuracy on real students.

Scoring (the same definitions as benchmark.py):
  false_alarm    a right case called incorrect, or with any line marked wrong or any proven mistake
  wrong_verdict  a right case called incorrect, a wrong case called correct, or a step PROVEN wrong at a line
                 other than the labelled first wrong line
  abstained      the verdict is neither the expected one nor a wrong verdict (held, needs review, ...)
  stale          the question is no longer in the verified bank, or its answer key changed since the case was written
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from prepzy_check.catalog import LIVE
from prepzy_check.checker import Checker, CheckRequest

ROOT = Path(__file__).resolve().parents[2]
GOLDEN_PATH = ROOT / "tests" / "golden" / "checker_golden.jsonl"
SET_VERSION = 1
PER_AREA = 4            # items per content area
PER_EXAM = 12           # items per exam
_VALUE_LINE = re.compile(r"^\s*([A-Za-z]\w*)\s*=\s*(-?\d+(?:\.\d+)?)\s*$")
_NUMBER = re.compile(r"^-?\d+(?:\.\d+)?$")


@dataclass
class GoldenCase:
    id: str
    cartridge: str
    question_id: str
    key: dict
    kind: str                       # "right" | "wrong"
    lines: list[str]
    expect: str                     # "correct" | "incorrect"
    first_wrong_line: int | None = None    # 1-based, wrong cases only (None: not labelled)
    source: str = "bank"            # right | trap_answer | trap_value | reported
    note: str = ""
    added: str = ""


@dataclass
class Outcome:
    case: GoldenCase
    verdict: str | None
    status: str                     # ok | false_alarm | wrong_verdict | abstained | stale
    detail: str = ""


@dataclass
class Summary:
    outcomes: list[Outcome] = field(default_factory=list)

    def count(self, status: str) -> int:
        return sum(1 for o in self.outcomes if o.status == status)

    @property
    def wrong_verdicts(self) -> int:
        return self.count("wrong_verdict")

    @property
    def false_alarms(self) -> int:
        return self.count("false_alarm")

    @property
    def ok(self) -> bool:
        return all(o.status == "ok" for o in self.outcomes) and bool(self.outcomes)

    def text(self) -> str:
        rows = [f"golden set v{SET_VERSION}: {len(self.outcomes)} cases; wrong verdicts {self.wrong_verdicts}, "
                f"false alarms {self.false_alarms}, abstained {self.count('abstained')}, stale {self.count('stale')}"]
        rows += [f"  {o.status.upper()} {o.case.id}: {o.detail}" for o in self.outcomes if o.status != "ok"]
        return "\n".join(rows)


# ------------------------------------------------------------------------------------------------ file
def load(path: Path = GOLDEN_PATH) -> list[GoldenCase]:
    out = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            d = json.loads(line)
            if "_meta" not in d:
                out.append(GoldenCase(**d))
    return out


def save(cases: list[GoldenCase], path: Path = GOLDEN_PATH) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    meta = {"_meta": {"set_version": SET_VERSION, "cases": len(cases),
                      "caveat": "consistency on generated working on the verified bank, not accuracy on real students",
                      "how": "src/prepzy_check/golden.py; run scripts/golden_check.py"}}
    body = [json.dumps(meta, ensure_ascii=False)] + [json.dumps(asdict(c), ensure_ascii=False) for c in cases]
    path.write_text("\n".join(body) + "\n", encoding="utf-8")


# ------------------------------------------------------------------------------------------------ build
def _numeric(text: Any) -> str | None:
    text = str(text).strip()
    return text if _NUMBER.match(text) else None


def _swap_answer(solution: list[str], letter: str) -> list[str]:
    lines = list(solution)
    if lines and lines[-1].strip().lower().startswith("answer"):
        lines[-1] = f"Answer: {letter}"
    else:
        lines.append(f"Answer: {letter}")
    return lines


def _trap_value(q) -> tuple[list[str], int] | None:
    """The solution cut at the last 'var = key value' line, that value replaced by a trap's answer."""
    for trap in q.traps:
        wrong = _numeric(q.choices.get(trap.answer)) if q.choices else _numeric(trap.answer)
        if wrong is None:
            continue
        for i in range(len(q.solution) - 1, -1, -1):
            m = _VALUE_LINE.match(q.solution[i])
            if m and m.group(1) in q.key_values and abs(float(m.group(2)) - q.key_values[m.group(1)]) < 1e-9:
                if abs(float(wrong) - q.key_values[m.group(1)]) < 1e-9:
                    return None
                lines = list(q.solution[:i]) + [f"{m.group(1)} = {wrong}"]
                if q.choices:
                    lines.append(f"Answer: {trap.answer}")
                return lines, i + 1
    return None


def generate(cartridges: dict, today: str | None = None) -> list[GoldenCase]:
    """Deterministic candidates from the open exams' verified items (sorted by id, spread over content areas)."""
    today = today or date.today().isoformat()
    cases: list[GoldenCase] = []
    for cid in LIVE:
        cart = cartridges.get(cid)
        if cart is None:
            continue
        per_area: dict[str, int] = {}
        taken = 0
        for q in sorted(cart.questions.values(), key=lambda q: q.id):
            if taken >= PER_EXAM:
                break
            if not q.solution or not q.traps or per_area.get(q.content_area, 0) >= PER_AREA:
                continue
            per_area[q.content_area] = per_area.get(q.content_area, 0) + 1
            taken += 1
            base = dict(cartridge=cid, question_id=q.id, key=dict(q.answer), added=today)
            cases.append(GoldenCase(id=f"{q.id}:right", kind="right", lines=list(q.solution), expect="correct",
                                    source="right", note="the bank's worked solution", **base))
            trap = q.traps[0]
            if q.choices:
                lines = _swap_answer(list(q.solution), trap.answer)
            else:
                lines = [ln for ln in q.solution if not ln.strip().lower().startswith("answer")]
                lines.append(f"Answer: {trap.answer}")
            cases.append(GoldenCase(id=f"{q.id}:trap_answer", kind="wrong", lines=lines, expect="incorrect",
                                    first_wrong_line=len(lines), source="trap_answer",
                                    note=f"final answer swapped for trap {trap.answer} ({trap.error_type})", **base))
            tv = _trap_value(q)
            if tv is not None:
                lines, at = tv
                cases.append(GoldenCase(id=f"{q.id}:trap_value", kind="wrong", lines=lines, expect="incorrect",
                                        first_wrong_line=at, source="trap_value",
                                        note="key value line rewritten to a trap answer", **base))
    return cases


def build(cartridges: dict, path: Path = GOLDEN_PATH, today: str | None = None) -> list[GoldenCase]:
    """Regenerate the generated cases; reported cases already in the file are kept unchanged."""
    kept = [c for c in load(path) if c.source == "reported"] if Path(path).exists() else []
    cases = generate(cartridges, today) + kept
    save(cases, path)
    return cases


# ------------------------------------------------------------------------------------------------ run
def score(case: GoldenCase, result) -> tuple[str, str]:
    verdict = result.verdict
    step = result.first_wrong_step
    if case.kind == "right":
        alarm = (verdict == "incorrect" or any(ln.status == "wrong" for ln in result.lines)
                 or bool(result.mistakes))
        if verdict == "incorrect":
            return "wrong_verdict", f"right working called incorrect: {result.headline}"
        if alarm:
            return "false_alarm", f"line marked wrong in right working: {result.headline}"
        if verdict != case.expect:
            return "abstained", f"verdict {verdict}"
        return "ok", ""
    if verdict == "correct":
        return "wrong_verdict", "wrong working called correct"
    if step is not None and step.basis == "proof" and case.first_wrong_line is not None \
            and step.line_number != case.first_wrong_line:
        return "wrong_verdict", f"proof at line {step.line_number}, labelled {case.first_wrong_line}"
    if verdict != case.expect:
        return "abstained", f"verdict {verdict}"
    return "ok", ""


def run(cartridges: dict, cases: list[GoldenCase], checker: Checker | None = None) -> Summary:
    """Check every case code-only (no model: Checker without llm)."""
    checker = checker or Checker(cartridges)
    summary = Summary()
    for case in cases:
        cart = cartridges.get(case.cartridge)
        q = cart.questions.get(case.question_id) if cart else None
        if q is None:
            summary.outcomes.append(Outcome(case, None, "stale", "question not in the verified bank"))
            continue
        if dict(q.answer) != case.key:
            summary.outcomes.append(Outcome(case, None, "stale", f"answer key changed: {q.answer} vs {case.key}"))
            continue
        result = checker.check(CheckRequest(cartridge=case.cartridge, question_id=case.question_id,
                                            working_text="\n".join(case.lines)))
        status, detail = score(case, result)
        summary.outcomes.append(Outcome(case, result.verdict, status, detail))
    return summary


def add_reported(cartridges: dict, *, cartridge: str, question_id: str, lines: list[str], expect: str,
                 first_wrong_line: int | None, note: str, path: Path = GOLDEN_PATH,
                 today: str | None = None) -> GoldenCase:
    """Append a confirmed "this verdict looks wrong" case. `expect` is the verdict a person confirmed is right."""
    if expect not in ("correct", "incorrect"):
        raise ValueError("expect must be 'correct' or 'incorrect'")
    q = cartridges.get(cartridge).questions.get(question_id) if cartridges.get(cartridge) else None
    if q is None:
        raise ValueError(f"{cartridge}/{question_id} is not in the verified bank")
    lines = [ln.rstrip() for ln in lines if ln.strip()]
    if not lines:
        raise ValueError("no working lines")
    cases = load(path) if Path(path).exists() else []
    n = sum(1 for c in cases if c.question_id == question_id and c.source == "reported") + 1
    case = GoldenCase(id=f"{question_id}:reported{n}", cartridge=cartridge, question_id=question_id,
                      key=dict(q.answer), kind="right" if expect == "correct" else "wrong", lines=lines,
                      expect=expect, first_wrong_line=first_wrong_line, source="reported", note=note,
                      added=today or date.today().isoformat())
    save(cases + [case], path)
    return case
