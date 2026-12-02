"""Backlog 5.5: spacing for fixed mistakes at 1, 3, 7 and 21 days, behind the mistake_spacing flag (off by default).
A failed check reopens the pattern and, once it is fixed again, the ladder restarts one step back. With the flag off
the old schedule (7, 21, 60 days from mastery) is untouched (also tests/test_memory_flags_off.py)."""
from __future__ import annotations

import importlib.util
from datetime import timedelta
from pathlib import Path

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.learning import FLAG_SPACING, SPACING_DAYS, Clock, Learning, _key

ROOT = Path(__file__).resolve().parents[1]
CID = "sat_math"
S = "sim"


@pytest.fixture(scope="module")
def sim():
    spec = importlib.util.spec_from_file_location("simulate_learners", ROOT / "scripts" / "simulate_learners.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges")


@pytest.fixture(scope="module")
def pair(sim, carts):
    for (skill, mis), where in sorted(sim.pairs(carts[CID]).items(), key=lambda kv: kv[0]):
        if sim.run_pair(carts, CID, skill, mis, where) == "mastered":
            return skill, mis, where
    pytest.skip("no masterable pair")


def mastered(sim, carts, pair, flag):
    skill, mis, where = pair
    origin = sim.origin_for(carts[CID], skill, mis, where)
    trap = next(t for t in origin.traps if t.misconception == mis)
    clock = sim.SimClock()
    L = Learning(Store(":memory:"), carts, Clock(clock))
    L.flag_on = lambda name, s: flag and name == FLAG_SPACING
    mid = L.observe(S, CID, origin, correct=False, response=str(trap.answer), misconception=mis)["mistake"]["id"]
    fix(L, clock, mid)
    return L, clock, mid, trap


def fix(L, clock, mid):
    for step in ("twin", "twin", "review", "transfer"):
        if step == "review":
            clock.t += timedelta(days=3, minutes=1)
        q = L.next_item(S, mid)
        assert L.attempt(S, mid, q.id, _key(q))["counted"], step
    assert L.mistake(S, mid)["state"] == "mastered"


def answer_check(L, mid, right: bool, mis=None):
    q = L.next_item(S, mid)
    assert q is not None
    resp = _key(q) if right else next(str(t.answer) for t in q.traps if t.misconception == mis)
    return L.attempt(S, mid, q.id, resp)


def test_flag_off_keeps_the_old_retention_schedule(sim, carts, pair):
    L, clock, mid, _ = mastered(sim, carts, pair, flag=False)
    ns = L.mistake(S, mid)["next_step"]
    assert "spacing" not in ns and ns["retention"] == {"done": 0, "of": 3}
    clock.t += timedelta(days=1, minutes=1)
    assert L.mistake(S, mid)["next_step"]["action"] == "none"        # nothing at 1 day: the first check is at 7
    assert L.db.one("SELECT COUNT(*) n FROM mistake_spacing")["n"] == 0


def test_flag_on_checks_at_1_3_7_21_days_from_the_last_check(sim, carts, pair):
    L, clock, mid, _ = mastered(sim, carts, pair, flag=True)
    assert SPACING_DAYS == (1, 3, 7, 21)
    for i, days in enumerate(SPACING_DAYS):
        ns = L.mistake(S, mid)["next_step"]
        assert ns["action"] == "none" and ns["spacing"]["step"] == i and ns["retention"] == {"done": i, "of": 4}
        clock.t += timedelta(days=days) - timedelta(minutes=2)
        assert L.mistake(S, mid)["next_step"]["action"] == "none", days          # not yet
        clock.t += timedelta(minutes=3)
        assert L.mistake(S, mid)["next_step"]["action"] == "retention", days
        assert answer_check(L, mid, True)["counted"]
    done = L.mistake(S, mid)["next_step"]
    assert done["action"] == "none" and done["retention"] == {"done": 4, "of": 4} and "21 days" in done["label"]


def test_a_failed_check_reopens_and_the_next_ladder_starts_one_step_back(sim, carts, pair):
    L, clock, mid, trap = mastered(sim, carts, pair, flag=True)
    for days in SPACING_DAYS[:2]:                                    # pass the 1- and 3-day checks
        clock.t += timedelta(days=days, minutes=1)
        assert answer_check(L, mid, True)["counted"]
    clock.t += timedelta(days=SPACING_DAYS[2], minutes=1)             # fail the 7-day check (step 2)
    out = answer_check(L, mid, False, trap.misconception)
    assert out["mistake"]["state"] == "reopened"
    assert L.db.one("SELECT start_step FROM mistake_spacing WHERE mistake_id=?", (mid,))["start_step"] == 1
    fix(L, clock, mid)
    ns = L.mistake(S, mid)["next_step"]
    assert ns["spacing"]["started_at_step"] == 1 and ns["retention"]["done"] == 1
    clock.t += timedelta(days=SPACING_DAYS[1], minutes=1)             # the next check is the 3-day one
    assert L.mistake(S, mid)["next_step"]["action"] == "retention"


def test_failing_the_first_check_stays_at_the_first_step(sim, carts, pair):
    L, clock, mid, trap = mastered(sim, carts, pair, flag=True)
    clock.t += timedelta(days=1, minutes=1)
    assert answer_check(L, mid, False, trap.misconception)["mistake"]["state"] == "reopened"
    assert L.db.one("SELECT start_step FROM mistake_spacing WHERE mistake_id=?", (mid,))["start_step"] == 0
