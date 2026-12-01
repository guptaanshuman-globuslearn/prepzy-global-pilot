"""Simulated learners for the learning loop (Session 2 contract C). No model calls, no student data.

For every (skill, misconception) pair the live maths cartridges can diagnose (a bank question or a template family
sets a trap with that misconception on that skill), one simulated learner with an injected clock goes:

    detect     a wrong answer with that misconception on an origin question that sets the trap (Learning.observe)
    twin, twin two fresh twins answered with the key
    review     the clock moves 3 days + 1 minute; one delayed review answered with the key
    transfer   one transfer question answered with the key

The report names each pair "mastered" or the gap that stopped it ("no origin sets the trap", "no twin family",
"no review item", "no targeted transfer", "transfer does not test the misconception", "<step> not counted",
"not mastered (state ...)"), with totals.

    python scripts/simulate_learners.py --out reports/simulator.json [--cartridges cartridges] [--only sat_math]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from prepzy_check import catalog  # noqa: E402
from prepzy_check.cartridge import load_all  # noqa: E402
from prepzy_check.db import Store  # noqa: E402
from prepzy_check.learning import Clock, Learning, _key, _template, sets_trap  # noqa: E402
from prepzy_check.templates import TEMPLATES  # noqa: E402
from prepzy_check.twins import make_item  # noqa: E402

STUDENT = "sim"
STEPS = ("twin", "twin", "review", "transfer")
ORIGIN_SEEDS = range(1, 21)


class SimClock:
    """A settable time source for Learning's Clock."""

    def __init__(self) -> None:
        self.t = datetime(2026, 11, 9, 10, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        return self.t


def pairs(cart) -> dict[tuple[str, str], dict]:
    """(skill, misconception) -> where the trap is set: bank question ids and template names (in a stable order)."""
    out: dict[tuple[str, str], dict] = {}
    for q in sorted(cart.questions.values(), key=lambda q: q.id):
        for t in q.traps:
            if t.misconception:
                out.setdefault((q.skill, t.misconception), {"bank": [], "templates": []})["bank"].append(q.id)
    for tpl in TEMPLATES:
        if tpl.cartridge == cart.id:
            for m in tpl.misconceptions:
                out.setdefault((tpl.skill, m), {"bank": [], "templates": []})["templates"].append(tpl)
    return out


def origin_for(cart, skill: str, mis: str, where: dict):
    """One question that sets the trap, the hardest case first: a bank item from a family no generator makes (its
    family is then used up, so twins and transfer need two more), then a bank item from a generator family, then
    an item built from a family. This matches learning_metrics.transfer_coverage, which counts a pair covered only
    when a targeted transfer exists whichever question the student first got wrong."""
    generators = {t.name for t in where["templates"]}
    bank = sorted(where["bank"], key=lambda qid: (_template(cart.questions[qid]) in generators, qid))
    for qid in bank:
        q = cart.questions[qid]
        if sets_trap(q, mis):
            return q
    # transfer-only g_* families (Session 2) are not where a student first meets a pattern: real origins first
    for tpl in sorted(where["templates"], key=lambda t: (t.name.startswith("g_"), t.name)):
        for seed in ORIGIN_SEEDS:
            q = cart.item_to_question(make_item(tpl, seed))
            if q.skill == skill and sets_trap(q, mis):
                return q
    return None


def run_pair(carts, cid: str, skill: str, mis: str, where: dict) -> str:
    cart = carts[cid]
    origin = origin_for(cart, skill, mis, where)
    if origin is None:
        return "no origin sets the trap"
    trap = next(t for t in origin.traps if t.misconception == mis)
    clock = SimClock()
    L = Learning(Store(":memory:"), carts, Clock(clock))
    seen = L.observe(STUDENT, cid, origin, correct=False, response=str(trap.answer), misconception=mis)
    mistake = seen.get("mistake")
    if not mistake:
        return "not recorded"
    mid = mistake["id"]
    for step in STEPS:
        if step == "review":
            clock.t += timedelta(days=3, minutes=1)
        q = L.next_item(STUDENT, mid)
        if q is None:
            return {"twin": "no twin family", "review": "no review item",
                    "transfer": "no targeted transfer"}[step]
        if step == "transfer" and not sets_trap(q, mis):
            return "transfer does not test the misconception"
        r = L.attempt(STUDENT, mid, q.id, _key(q))
        if not r.get("counted"):
            return f"{step} not counted"
    state = L.mistake(STUDENT, mid)["state"]
    return "mastered" if state == "mastered" else f"not mastered (state {state})"


# ---------------------------------------------------------------------- B1: noisy learners
NOISY = {"guess_mc": 0.25, "guess_value": 0.02, "slip": 0.08, "learn_on_feedback": 0.45, "learn_on_correct": 0.15,
         "relapse_per_day": 0.03, "max_steps": 40, "learners": 12}


def _respond(rng, q, mis: str, holds: bool, p: dict) -> tuple[str, bool]:
    """The learner's answer and whether it is right. A learner who still holds the misconception gives the trap
    answer when the item sets it, else guesses; one who has fixed it is right unless they slip."""
    key = _key(q)
    if not holds:
        if rng.random() >= p["slip"]:
            return str(key), True
        wrong = [k for k in (q.choices or {}) if k not in q.correct_choices] or ["0"]
        return str(rng.choice(wrong)), False
    if q.choices and rng.random() < p["guess_mc"]:
        pick = rng.choice(sorted(q.choices))
        return pick, pick in q.correct_choices
    if not q.choices and rng.random() < p["guess_value"]:
        return str(key), True
    trap = next((t for t in q.traps if t.misconception == mis), None)
    if trap is not None:
        return str(trap.answer), False
    wrong = [k for k in (q.choices or {}) if k not in q.correct_choices] or ["0"]
    return str(rng.choice(wrong)), False


def run_noisy(carts, cid: str, skill: str, mis: str, where: dict, seed: int, p: dict = NOISY) -> dict:
    import random
    rng = random.Random(f"{cid}:{skill}:{mis}:{seed}")
    cart = carts[cid]
    origin = origin_for(cart, skill, mis, where)
    if origin is None:
        return {"outcome": "no origin"}
    trap = next(t for t in origin.traps if t.misconception == mis)
    clock = SimClock()
    L = Learning(Store(":memory:"), carts, Clock(clock))
    mid = (L.observe(STUDENT, cid, origin, correct=False, response=str(trap.answer), misconception=mis)
           .get("mistake") or {}).get("id")
    if not mid:
        return {"outcome": "not recorded"}
    holds, steps, start = True, 0, clock.t
    while steps < p["max_steps"]:
        q = L.next_item(STUDENT, mid)
        if q is None:                                   # nothing due yet: a day passes (forgetting may happen)
            clock.t += timedelta(days=1)
            if not holds and rng.random() < p["relapse_per_day"]:
                holds = True
            if (clock.t - start).days > 120:
                break
            continue
        resp, right = _respond(rng, q, mis, holds, p)
        L.attempt(STUDENT, mid, q.id, resp)
        steps += 1
        if holds and rng.random() < (p["learn_on_correct"] if right else p["learn_on_feedback"]):
            holds = False                               # feedback on a fresh question fixed the idea
        if L.mistake(STUDENT, mid)["state"] == "mastered":
            return {"outcome": "mastered", "false_mastery": holds, "steps": steps, "days": (clock.t - start).days}
    return {"outcome": "churn", "steps": steps, "days": (clock.t - start).days}


def simulate_noisy(carts, cartridge_ids=None, p: dict = NOISY) -> dict:
    """Brief B1: per exam, time to mastery, false-mastery rate (mastered while the misconception persists) and
    churn (no mastery within max_steps answers or 120 days), over the pairs a perfect learner can master."""
    perfect = simulate(carts, cartridge_ids)["pairs"]
    out: dict[str, dict] = {}
    for cid in [c for c in (cartridge_ids or catalog.LIVE) if c in carts]:
        found = pairs(carts[cid])
        runs = []
        for (skill, mis), where in sorted(found.items(), key=lambda kv: kv[0]):
            if perfect.get(f"{cid}:{skill}:{mis}") != "mastered":
                continue
            runs += [run_noisy(carts, cid, skill, mis, where, s, p) for s in range(p["learners"])]
        mastered = [r for r in runs if r["outcome"] == "mastered"]
        false = sum(1 for r in mastered if r["false_mastery"])
        steps = sorted(r["steps"] for r in mastered)
        days = sorted(r["days"] for r in mastered)
        out[cid] = {"learners": len(runs), "mastered": len(mastered),
                    "false_mastery": false, "false_mastery_rate": round(false / len(mastered), 4) if mastered else None,
                    "churn": sum(1 for r in runs if r["outcome"] == "churn"),
                    "median_steps_to_mastery": steps[len(steps) // 2] if steps else None,
                    "median_days_to_mastery": days[len(days) // 2] if days else None}
    total_m = sum(v["mastered"] for v in out.values())
    total_f = sum(v["false_mastery"] for v in out.values())
    return {"parameters": p, "by_cartridge": out,
            "false_mastery_rate": round(total_f / total_m, 4) if total_m else None}


def simulate(carts, cartridge_ids=None) -> dict:
    ids = [c for c in (cartridge_ids or catalog.LIVE) if c in carts]
    results: dict[str, str] = {}
    by_cart: dict[str, dict] = {}
    for cid in ids:
        cart = carts[cid]
        found = pairs(cart)
        mine = {}
        for (skill, mis), where in sorted(found.items(), key=lambda kv: kv[0]):
            mine[f"{cid}:{skill}:{mis}"] = run_pair(carts, cid, skill, mis, where)
        results.update(mine)
        done = sum(1 for v in mine.values() if v == "mastered")
        by_cart[cid] = {"pairs": len(mine), "mastered": done, "gaps": len(mine) - done}
    mastered = sum(1 for v in results.values() if v == "mastered")
    reasons = Counter(v for v in results.values() if v != "mastered")
    return {"pairs": results,
            "totals": {"pairs": len(results), "mastered": mastered, "gaps": len(results) - mastered,
                       "by_reason": dict(sorted(reasons.items())), "by_cartridge": by_cart}}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=ROOT / "reports" / "simulator.json")
    ap.add_argument("--cartridges", type=Path, default=ROOT / "cartridges")
    ap.add_argument("--only", action="append", help="a cartridge id (repeatable); default: the live maths cartridges")
    ap.add_argument("--noisy", action="store_true", help="B1: noisy learners -> reports/simulator_noisy.json")
    a = ap.parse_args(argv)
    carts = load_all(a.cartridges)
    if a.noisy:
        rep = simulate_noisy(carts, a.only)
        out = a.out.with_name("simulator_noisy.json") if a.out.name == "simulator.json" else a.out
        out.write_text(json.dumps(rep, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(rep["by_cartridge"], indent=1), "false mastery", rep["false_mastery_rate"])
        return 0
    report = simulate(carts, a.only)
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    t = report["totals"]
    print(f"{t['pairs']} pairs: {t['mastered']} mastered, {t['gaps']} gaps {t['by_reason']} -> {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
