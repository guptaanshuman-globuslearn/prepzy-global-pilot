"""Backlog section 5 (memory and personalisation), hard rule: with the new flags off, what the learning loop does and
what Today recommends is byte-identical to the build before section 5.

`scenario()` runs simulated noisy learners (scripts/simulate_learners.py) through the mistake ledger on SAT maths,
including weeks of retention checks after mastery and a relapse, and records after every step the mistake record,
its next step, the intervention engine's next action and Today's card. The golden file was written by this same
function on build 20bc354 (before any section 5 change); ids are renumbered in order of appearance, and the
"recent" block of Today is left out because it reads the wall clock.

Regenerate only on purpose:  PREPZY_WRITE_GOLDEN=1 pytest tests/test_memory_flags_off.py
"""
from __future__ import annotations

import importlib.util
import json
import os
import random
import re
from datetime import timedelta
from pathlib import Path

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.journey import Journey
from prepzy_check.learning import Clock, Learning

ROOT = Path(__file__).resolve().parents[1]
GOLDEN = ROOT / "tests" / "fixtures" / "memory_flags_off_golden.json"
CART = "sat_math"
PAIRS = 4
LEARNERS = 2


def _sim():
    spec = importlib.util.spec_from_file_location("simulate_learners", ROOT / "scripts" / "simulate_learners.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges")


def _norm(obj):
    text = json.dumps(obj, sort_keys=True, default=str)
    ids: dict[str, str] = {}

    def sub(m):
        return ids.setdefault(m.group(0), f"{m.group(1)}_{len(ids)}")
    return json.loads(re.sub(r"\b(mk|ep|ev)_[0-9a-f]{6,}", sub, text))


def _snap(L, J, mid):
    m = L.mistake(L_STUDENT, mid)
    keep = {k: m[k] for k in ("state", "streak", "review_due", "reopened", "occurrences", "evidence", "mastered_at",
                              "next_step", "pattern", "episode", "distinct_items")}
    t = J.today(L_STUDENT, CART)
    t.pop("recent", None)
    return {"mistake": keep, "next_action": L.next_action(L_STUDENT, CART), "today": t}


L_STUDENT = "sim"


class _Hex:
    """Deterministic stand-in for `secrets` inside learning.py: a mistake id seeds its twins, so ids must repeat."""

    def __init__(self) -> None:
        self.n = 0

    def token_hex(self, k: int) -> str:
        import hashlib
        self.n += 1
        return hashlib.sha256(str(self.n).encode()).hexdigest()[:2 * k]


def scenario(carts, flag_on=None) -> list:
    """Noisy learners on the first PAIRS masterable pairs, then up to 200 days of steps (retention checks, relapse)."""
    import prepzy_check.learning as learning_mod
    real = learning_mod.secrets
    learning_mod.secrets = _Hex()
    try:
        return _scenario(carts, flag_on)
    finally:
        learning_mod.secrets = real


def _scenario(carts, flag_on=None) -> list:
    sim = _sim()
    cart = carts[CART]
    found = sorted(sim.pairs(cart).items(), key=lambda kv: kv[0])
    out = []
    used = 0
    for (skill, mis), where in found:
        if used >= PAIRS:
            break
        if sim.run_pair(carts, CART, skill, mis, where) != "mastered":
            continue
        used += 1
        for seed in range(LEARNERS):
            rng = random.Random(f"{skill}:{mis}:{seed}")
            origin = sim.origin_for(cart, skill, mis, where)
            trap = next(t for t in origin.traps if t.misconception == mis)
            clock = sim.SimClock()
            L = Learning(Store(":memory:"), carts, Clock(clock))
            if flag_on is not None:
                L.flag_on = flag_on
            J = Journey(L.db, carts, L)
            mid = L.observe(L_STUDENT, CART, origin, correct=False, response=str(trap.answer),
                            misconception=mis)["mistake"]["id"]
            trace = [_snap(L, J, mid)]
            holds, steps, day = True, 0, 0
            while steps < 40 and day < 200:
                q = L.next_item(L_STUDENT, mid)
                if q is None:
                    clock.t += timedelta(days=1)
                    day += 1
                    if not holds and rng.random() < 0.03:
                        holds = True
                    continue
                resp, right = sim._respond(rng, q, mis, holds, sim.NOISY)
                L.attempt(L_STUDENT, mid, q.id, resp)
                steps += 1
                if holds and rng.random() < (0.15 if right else 0.45):
                    holds = False
                trace.append(_snap(L, J, mid))
            out.append({"pair": f"{skill}:{mis}", "seed": seed, "trace": trace})
    return _norm(out)


def test_flags_off_is_identical_to_the_build_before_section_5(carts):
    got = scenario(carts)
    if os.environ.get("PREPZY_WRITE_GOLDEN"):
        GOLDEN.write_text(json.dumps(got, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    want = json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert got == want


def test_an_unconfigured_flag_store_is_the_same_as_no_flags(carts):
    """The live wiring asks the flag store; an unconfigured store serves nobody the new rules."""
    from prepzy_check.flags import Flags
    flags = Flags(Store(":memory:"))
    got = scenario(carts, flag_on=lambda name, s: flags.enabled(name, s))
    assert got == json.loads(GOLDEN.read_text(encoding="utf-8"))
