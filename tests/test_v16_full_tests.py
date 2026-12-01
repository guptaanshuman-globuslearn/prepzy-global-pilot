"""v0.16: three LSAT and three GRE full tests can be assembled and run with no question shared."""
from __future__ import annotations

import random
from pathlib import Path

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.mocks import FULL_EXAMS, Mocks
from prepzy_check.practice import Practice
from test_v15_exams import _right, _run

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


def _mocks(carts):
    db = Store(":memory:")
    return Mocks(db, carts, Practice(db, carts))


def _served(m, student, mid):
    st = m._load(student, mid)
    return [qid for sec in st["sections"] for qid in sec["items"]]


@pytest.mark.parametrize("exam", ["lsat_full", "gre_full"])
def test_three_full_tests_share_no_question(carts, exam):
    m = _mocks(carts)
    assert m.full_availability(exam)["tests"] >= 3
    ids = [m.create_full("s", exam, rng=random.Random(k))["id"] for k in (1, 2, 3)]   # all made up front
    for mid in ids:
        _run(m, "s", mid)
    per_test = [_served(m, "s", mid) for mid in ids]
    for items in per_test:
        assert len(items) == len(set(items))
    flat = [q for items in per_test for q in items]
    assert len(flat) == len(set(flat)), "a question was served in more than one of the three tests"


def test_lsat_sections_have_the_real_shape_in_every_one_of_three_tests(carts):
    m = _mocks(carts)
    cart = carts["lsat"]
    ids = [m.create_full("l", "lsat_full", rng=random.Random(k))["id"] for k in (4, 5, 6)]
    for mid in ids:
        st = m._load("l", mid)
        sizes = [len(s["items"]) for s in st["sections"]]
        assert sizes == [spec[4] for spec in FULL_EXAMS["lsat_full"]["sections"]]
        for sec in st["sections"]:
            qs = [cart.questions[i] for i in sec["items"]]
            if qs[0].content_area == "Reading Comprehension":
                sets = {q.set_id for q in qs}
                assert len(sets) == 4 and all(sets)
                pairs = {q.set_id for q in qs if str((q.stimulus or {}).get("passage", "")).startswith("Passage A")}
                assert len(pairs) == 1, pairs                       # one comparative pair per RC section
            else:
                prose = [q for q in qs if q.id.startswith(("lsat-lr-15", "lsat-lr-16", "lsat-lr-17"))]
                assert len(prose) >= 15, len(prose)


def test_when_the_bank_runs_out_a_test_still_assembles_and_repeats_are_the_fallback(carts):
    m = _mocks(carts)
    ids = [m.create_full("r", "lsat_full", rng=random.Random(k))["id"] for k in range(1, 6)]   # five tests > bank of three
    for mid in ids:
        sizes = [len(s["items"]) for s in m._load("r", mid)["sections"]]
        assert sizes == [spec[4] for spec in FULL_EXAMS["lsat_full"]["sections"]]
    first3 = [set(_served(m, "r", mid)) for mid in ids[:3]]
    assert not (first3[0] & first3[1]) and not (first3[0] & first3[2]) and not (first3[1] & first3[2])
