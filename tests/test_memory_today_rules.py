"""Backlog 5.7: Today rules behind the today_rules flag (off by default). Recurring mistakes come before new content,
skills answered quickly and correctly are not drilled, the plan shrinks after time away, an "under 10 minutes" version
is always there, every card says why, and nothing promises a score. Flag off: Today is unchanged (no plan; the
simulated-learner golden in tests/test_memory_flags_off.py)."""
from __future__ import annotations

import importlib.util
import json
import re
from datetime import timedelta
from pathlib import Path

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.journey import Journey
from prepzy_check.learning import Clock, Learning, _key
from prepzy_check.personal import FLAG_TODAY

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
def pairs(sim, carts):
    out = []
    for (skill, mis), where in sorted(sim.pairs(carts[CID]).items(), key=lambda kv: kv[0]):
        if sim.run_pair(carts, CID, skill, mis, where) == "mastered":
            out.append((skill, mis, where))
        if len(out) == 2:
            return out
    pytest.skip("need two masterable pairs")


def world(sim, carts, flag=True):
    clock = sim.SimClock()
    L = Learning(Store(":memory:"), carts, Clock(clock))
    L.flag_on = lambda name, s: flag and name == FLAG_TODAY
    return L, Journey(L.db, carts, L), clock


def wrong(sim, carts, L, pair):
    skill, mis, where = pair
    origin = sim.origin_for(carts[CID], skill, mis, where)
    trap = next(t for t in origin.traps if t.misconception == mis)
    return L.observe(S, CID, origin, correct=False, response=str(trap.answer), misconception=mis)["mistake"]["id"]


def fix(L, clock, mid):
    for step in ("twin", "twin", "review", "transfer"):
        if step == "review":
            clock.t += timedelta(days=3, minutes=1)
        q = L.next_item(S, mid)
        assert L.attempt(S, mid, q.id, _key(q))["counted"]


def texts(obj) -> str:
    return json.dumps(obj).lower()


def test_flag_off_today_has_no_plan(sim, carts, pairs):
    L, J, _ = world(sim, carts, flag=False)
    wrong(sim, carts, L, pairs[0])
    assert "plan" not in J.today(S, CID)


def test_recurring_mistakes_come_first_then_new_content(sim, carts, pairs):
    L, J, clock = world(sim, carts)
    plain = wrong(sim, carts, L, pairs[1])
    back = wrong(sim, carts, L, pairs[0])
    fix(L, clock, back)
    wrong(sim, carts, L, pairs[0])                                     # it came back: reopened
    assert L.mistake(S, back)["state"] == "reopened"
    t = J.today(S, CID)
    cards = t["plan"]["cards"]
    assert [c["kind"] for c in cards] == ["remediate", "remediate", "practice"]
    assert cards[0]["mistake_id"] == back and cards[0]["recurring"] and "keeps coming back" in cards[0]["why"]
    assert cards[1]["mistake_id"] == plain
    assert t["primary"]["mistake_id"] == back and t["primary"]["kind"] == "remediate"
    assert all(c["why"] for c in cards)
    assert "new content comes after your mistakes" in cards[2]["why"].lower()
    short = t["plan"]["under_10"]
    assert short["cards"] and short["minutes"] <= 10
    # never a promise of a score or a gain
    body = texts({k: v for k, v in t.items() if k != "note"})
    assert "score" not in body and not re.search(r"\b(boost|guarantee|points? (higher|more))\b", body)
    assert "does not promise a score" in t["note"]


def test_fast_and_correct_skills_are_not_drilled(sim, carts, pairs):
    L, J, clock = world(sim, carts)
    skill = pairs[0][0]
    at = clock.t.strftime("%Y-%m-%d %H:%M:%S")
    with L.db.tx() as c:
        for i in range(6):
            c.execute("INSERT INTO attempts(student, cartridge, item_id, skill, correct, response, seconds, at) "
                      "VALUES (?,?,?,?,?,?,?,?)", (S, CID, f"q{i}", skill, 1, "x", 30.0, at))
    t = J.today(S, CID)
    practice = t["plan"]["cards"][-1]
    assert practice["kind"] == "practice" and practice["skip_skills"] == [skill]
    assert "quickly and correctly" in practice["why"]
    assert skill not in [p["skill"] for p in t["priority_skills"]]
    assert t["plan"]["not_drilled"]


@pytest.mark.parametrize("days,most", [(1, 3), (4, 2), (10, 1)])
def test_the_plan_shrinks_after_time_away_without_blame(sim, carts, pairs, days, most):
    L, J, clock = world(sim, carts)
    wrong(sim, carts, L, pairs[0])
    wrong(sim, carts, L, pairs[1])
    clock.t += timedelta(days=days)
    p = J.today(S, CID)["plan"]
    assert len(p["cards"]) == most and p["days_away"] == days
    if days >= 3:
        assert p["welcome"].startswith("Welcome back")
        assert not re.search(r"missed|lazy|streak|behind|fail", p["welcome"].lower())
    else:
        assert p["welcome"] is None
    assert p["under_10"]["minutes"] <= 10


def test_under_10_minutes_trims_a_long_first_step(sim, carts):
    L, J, _ = world(sim, carts)
    p = J.today(S, CID)["plan"]                                       # nothing yet: a practice set
    assert p["cards"][0]["kind"] == "practice"
    assert p["under_10"]["minutes"] <= 10 and p["under_10"]["cards"]
