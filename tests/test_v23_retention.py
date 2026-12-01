"""Brief B2: after mastery, retention checks at about 7, 21 and 60 days; a wrong answer reopens the pattern.
Brief B1: noisy learners (guesses, slips, partial learning, forgetting) rarely reach a false mastery."""
import sys
from datetime import timedelta
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import simulate_learners as sim  # noqa: E402

from prepzy_check.cartridge import load_all  # noqa: E402
from prepzy_check.db import Store  # noqa: E402
from prepzy_check.learning import RETENTION_DAYS, Clock, Learning, _key  # noqa: E402


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


def _mastered(carts):
    cid = "gmat_quant"
    found = sim.pairs(carts[cid])
    (skill, mis), where = next((k, v) for k, v in sorted(found.items(), key=lambda kv: kv[0])
                               if sim.run_pair(carts, cid, k[0], k[1], v) == "mastered")
    origin = sim.origin_for(carts[cid], skill, mis, where)
    trap = next(t for t in origin.traps if t.misconception == mis)
    clock = sim.SimClock()
    L = Learning(Store(":memory:"), carts, Clock(clock))
    mid = L.observe("s", cid, origin, correct=False, response=str(trap.answer), misconception=mis)["mistake"]["id"]
    for step in sim.STEPS:
        if step == "review":
            clock.t += timedelta(days=3, minutes=1)
        q = L.next_item("s", mid)
        L.attempt("s", mid, q.id, _key(q))
    assert L.mistake("s", mid)["state"] == "mastered"
    return L, clock, mid


def test_retention_checks_follow_the_schedule_and_keep_mastery(carts):
    L, clock, mid = _mastered(carts)
    assert L.next_item("s", mid) is None                                   # nothing due straight after mastery
    start = clock.t
    for d in RETENTION_DAYS:
        clock.t = start + timedelta(days=d, minutes=1)
        q = L.next_item("s", mid)
        assert q is not None, d
        L.attempt("s", mid, q.id, _key(q))
        assert L.mistake("s", mid)["state"] == "mastered"
    assert L.next_item("s", mid) is None                                   # all three checks passed


def test_a_failed_retention_check_reopens_the_pattern(carts):
    L, clock, mid = _mastered(carts)
    clock.t += timedelta(days=RETENTION_DAYS[0], minutes=1)
    q = L.next_item("s", mid)
    wrong = next((k for k in (q.choices or {}) if k not in q.correct_choices), "0")
    L.attempt("s", mid, q.id, wrong)
    assert L.mistake("s", mid)["state"] == "reopened"


def test_noisy_learners_rarely_master_falsely(carts):
    rep = sim.simulate_noisy(carts, ["gmat_quant"], {**sim.NOISY, "learners": 3})
    g = rep["by_cartridge"]["gmat_quant"]
    assert g["mastered"] > 0 and g["false_mastery_rate"] < 0.02
