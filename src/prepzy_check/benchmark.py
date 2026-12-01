"""Benchmark: the brief's metrics, per content area, with confidence bounds and ship gates.

    python -m prepzy_check.tools benchmark --per-template 60          # synthetic cases
    python -m prepzy_check.tools benchmark --cases labelled.jsonl      # your labelled cases

Two slices are scored separately:
  bank     the question is in the cartridge (matched by id)
  offbank  only the question text is given; offbank.py must extract and verify it, so this
           slice also measures topic attribution (did we pick the right skill?)

Definitions (each per cartridge x content area; a check is "released" when its verdict is
correct or incorrect, i.e. not held for review, reading confirmation or a missing answer):
  wrong_verdict   released checks that are wrong: correct work called incorrect, flawed work
                  called correct, or a step PROVEN wrong at the wrong line
  false_alarm     clean or shortcut working called incorrect, or with any line proven wrong
  soft_alarm      clean or shortcut working given a "take another look" (not an accusation)
  localisation    flawed cases with a located step: located at the labelled first wrong line
  proof_coverage  flawed cases located exactly AND with a proof (vs "take another look")
  abstention      checks not released
  attribution     offbank: extracted skill == labelled skill
  misconception   flawed cases with a labelled misconception: the right one named

Gates (brief targets; a zero only counts with its bound):
  wrong_verdict upper bound < 1%, false_alarm upper bound < 1%, localisation >= 95%,
  abstention <= 15%, attribution >= 90% (offbank). An area ships only if it passes alone.
Synthetic cases measure the engine on clean transcriptions. Real photos add reading errors,
so ship decisions must also be run on labelled real scripts (--cases).
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from prepzy_check.cartridge import Cartridge
from prepzy_check.checker import Checker, CheckRequest
from prepzy_check.offbank import OffBankResolver
from prepzy_check.stats import Rate, cases_needed
from prepzy_check.templates import BenchCase, generate

# Development gate: useful while building the engine. This is deliberately separate from
# the production release target below, so passing the local synthetic benchmark can never be
# mistaken for evidence of the product's 99.995% accuracy target.
TARGETS = {"wrong_verdict": 0.01, "false_alarm": 0.01, "localisation": 0.95,
           "abstention": 0.15, "attribution": 0.90}

# Production claim target: <= 0.005% error (99.995% accuracy), one-sided 95% bound.
# This target is intentionally difficult: an area cannot ship merely because a small synthetic
# benchmark happens to contain zero failures.
PRODUCTION_ERROR_TARGET = 0.00005
PRODUCTION_MIN_CASES_ZERO_ERROR = cases_needed(PRODUCTION_ERROR_TARGET)


@dataclass
class Tally:
    total: int = 0
    released: int = 0
    wrong_verdict: int = 0
    clean: int = 0
    false_alarm: int = 0
    soft_alarm: int = 0
    flawed: int = 0
    located: int = 0
    located_right: int = 0
    proof_right: int = 0
    attributed: int = 0
    attributed_right: int = 0
    mc_labelled: int = 0
    mc_right: int = 0
    failures: list[str] = field(default_factory=list)

    def rates(self) -> dict[str, Rate]:
        return {
            "wrong_verdict": Rate(self.wrong_verdict, self.released),
            "false_alarm": Rate(self.false_alarm, self.clean),
            "soft_alarm": Rate(self.soft_alarm, self.clean),
            "localisation": Rate(self.located_right, self.located),
            "proof_coverage": Rate(self.proof_right, self.flawed),
            "abstention": Rate(self.total - self.released, self.total),
            "attribution": Rate(self.attributed_right, self.attributed),
            "misconception": Rate(self.mc_right, self.mc_labelled),
        }

    def gate(self, offbank: bool) -> tuple[bool, list[str]]:
        r = self.rates()
        why = []
        need = cases_needed(TARGETS["false_alarm"])
        if r["wrong_verdict"].upper >= TARGETS["wrong_verdict"]:
            why.append(f"wrong-verdict bound {100 * r['wrong_verdict'].upper:.1f}% >= 1%")
        if r["false_alarm"].upper >= TARGETS["false_alarm"]:
            why.append(f"false-alarm bound {100 * r['false_alarm'].upper:.1f}% >= 1% "
                       f"({self.clean} clean cases; ~{need} needed with zero alarms)")
        if r["localisation"].value is None or r["localisation"].value < TARGETS["localisation"]:
            why.append("localisation below 95%")
        if (r["abstention"].value or 0) > TARGETS["abstention"]:
            why.append("abstention above 15%")
        if offbank and (r["attribution"].value is None
                        or r["attribution"].value < TARGETS["attribution"]):
            why.append("attribution below 90%")
        return not why, why


def production_gate(t: Tally) -> tuple[bool, list[str]]:
    """Strict autonomous-release gate for the 99.995% target.

    The gate uses the upper confidence bound, not the observed point estimate. It is intended
    for a labelled, representative holdout set and must be evaluated separately per exam/task
    slice.
    """
    reasons: list[str] = []
    wrong = t.rates()["wrong_verdict"]
    false_alarm = t.rates()["false_alarm"]
    for name, rate in (("wrong-verdict", wrong), ("false-alarm", false_alarm)):
        if rate.n < PRODUCTION_MIN_CASES_ZERO_ERROR:
            reasons.append(f"{name}: {rate.n} cases; need at least {PRODUCTION_MIN_CASES_ZERO_ERROR} "
                           f"for a zero-error 95% bound below 0.005%")
        elif rate.upper >= PRODUCTION_ERROR_TARGET:
            reasons.append(f"{name}: 95% upper bound {100*rate.upper:.5f}% >= 0.005%")
    if t.located and t.located_right / t.located < 0.995:
        reasons.append(f"localisation observed {100*t.located_right/t.located:.3f}% < 99.5%")
    return not reasons, reasons


def _score(t: Tally, case: BenchCase, result: Any, expected_skill: str | None) -> None:
    t.total += 1
    released = result.verdict in ("correct", "incorrect")
    step = result.first_wrong_step
    good = case.kind in ("clean", "shortcut")
    if good:
        t.clean += 1
        alarm = result.verdict == "incorrect" or any(line.status == "wrong"
                                                       for line in result.lines)
        t.false_alarm += alarm
        t.soft_alarm += (not alarm and step is not None)
        if alarm:
            t.failures.append(f"FALSE ALARM {case.case_id}: {case.lines} -> {result.headline}")
    else:
        t.flawed += 1
        if step is not None:
            t.located += 1
            right = step.index == case.first_wrong
            t.located_right += right
            t.proof_right += right and step.basis == "proof"
            if step.basis == "proof" and not right:
                t.failures.append(f"PROOF IN WRONG PLACE {case.case_id}: line {step.index + 1}"
                                  f" vs labelled {case.first_wrong + 1}")
        if case.misconception:
            t.mc_labelled += 1
            t.mc_right += result.misconception == case.misconception
    if released:
        t.released += 1
        wrong = ((good and result.verdict == "incorrect")
                 or (not good and result.verdict == "correct")
                 or (not good and step is not None and step.basis == "proof"
                     and step.index != case.first_wrong))
        t.wrong_verdict += wrong
    if expected_skill is not None and result.question.skill is not None:
        t.attributed += 1
        t.attributed_right += result.question.skill == expected_skill
        if result.question.skill != expected_skill:
            t.failures.append(f"ATTRIBUTION {case.case_id}: {result.question.skill} vs "
                              f"{expected_skill}")


def _question_text(item: dict[str, Any]) -> str:
    text = item["question"]
    if item.get("choices"):
        text += " " + " ".join(f"({k}) {v}" for k, v in sorted(item["choices"].items()))
    return text


def run(cartridges: dict[str, Cartridge], cases: list[BenchCase], *,
        slices: tuple[str, ...] = ("bank", "offbank")) -> dict[tuple[str, str, str], Tally]:
    by_cart: dict[str, list[dict]] = defaultdict(list)
    for case in cases:
        if case.item["id"] not in by_cart[case.cartridge]:
            by_cart[case.cartridge].append(case.item)
    with_items = {cid: c.with_questions([i for i in by_cart.get(cid, [])
                                         if i["id"] not in c.questions])
                  for cid, c in cartridges.items()}
    bank_checker = Checker(with_items)
    off_checker = Checker(cartridges, resolver=OffBankResolver())   # the items are NOT in it
    tallies: dict[tuple[str, str, str], Tally] = defaultdict(Tally)
    for case in cases:
        if case.cartridge not in cartridges:
            continue
        lines = "\n".join(case.lines)
        if "bank" in slices:
            r = bank_checker.check(CheckRequest(cartridge=case.cartridge,
                                                question_id=case.item["id"], working_text=lines))
            _score(tallies[(case.cartridge, case.content_area, "bank")], case, r, None)
        # transfer-only families (g_*, Session 2) are served in the app by id and declined off-bank by design
        # (offbank.py fails closed on their wording), so they are measured in the bank slice only
        if "offbank" in slices and "-gen-g_" not in str(case.item.get("id", "")) \
                and not str(case.item.get("id", "")).startswith("twin-g_"):
            r = off_checker.check(CheckRequest(cartridge=case.cartridge,
                                               question_text=_question_text(case.item),
                                               working_text=lines))
            _score(tallies[(case.cartridge, case.content_area, "offbank")], case, r, case.skill)
    return dict(tallies)


def load_cases(path: str | Path) -> list[BenchCase]:
    """Labelled real cases, one JSON per line: {"cartridge", "item" (a cartridge item, or
    {"id": existing id}), "kind", "lines", "first_wrong", "misconception"}."""
    out = []
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if line.strip():
            d = json.loads(line)
            out.append(BenchCase(d.get("case_id", f"{path}:{n}"), d["cartridge"], d["item"],
                                 d["kind"], d["lines"], d.get("first_wrong"),
                                 d.get("misconception"), d.get("error_type")))
    return out


def report(tallies: dict[tuple[str, str, str], Tally]) -> tuple[str, dict[str, Any]]:
    rows = ["| Cartridge | Area | Slice | n | Wrong verdicts | False alarms | Localisation | "
            "Proof coverage | Abstention | Attribution | Misconception named | Gate |",
            "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    data: dict[str, Any] = {}
    failures: list[str] = []
    for (cart, area, slc), t in sorted(tallies.items()):
        r = t.rates()
        ok, why = t.gate(slc == "offbank")
        rows.append(f"| {cart} | {area} | {slc} | {t.total} | {r['wrong_verdict'].show()} | "
                    f"{r['false_alarm'].show()} | {r['localisation'].show()} | "
                    f"{r['proof_coverage'].show()} | {r['abstention'].show()} | "
                    f"{r['attribution'].show() if slc == 'offbank' else '-'} | "
                    f"{r['misconception'].show()} | {'PASS' if ok else 'FAIL: ' + '; '.join(why)}"
                    " |")
        data[f"{cart}|{area}|{slc}"] = {
            k: {"value": v.value, "upper": v.upper, "lower": v.lower, "n": v.n}
            for k, v in r.items()} | {"gate": ok, "gate_reasons": why}
        failures += t.failures
    text = "\n".join(rows)
    if failures:
        text += "\n\nFailures (first 40):\n" + "\n".join(f"- {f}" for f in failures[:40])
    return text, data


def synthetic(cartridges: dict[str, Cartridge], per_template: int = 40, seed: int = 1
              ) -> list[BenchCase]:
    _, cases = generate(per_template=per_template, seed=seed)
    return [c for c in cases if c.cartridge in cartridges]
