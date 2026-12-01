"""E3: bank sizes and three full mocks per verbal format without a repeated item."""
from __future__ import annotations

import random
from pathlib import Path

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.mocks import Mocks
from prepzy_check.practice import Practice
from test_english_content import _response

ROOT = Path(__file__).resolve().parents[1]
FLOOR = {"sat_rw": 162, "gre_verbal": 81, "gmat_verbal": 60, "act_english": 60}


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


@pytest.mark.parametrize("cid", sorted(FLOOR))
def test_bank_reaches_its_floor(carts, cid):
    assert len(carts[cid].questions) >= FLOOR[cid], (cid, len(carts[cid].questions))


@pytest.mark.parametrize("cid", ["sat_rw", "gre_verbal"])
def test_three_full_mocks_never_repeat_an_item(carts, cid):
    db = Store(":memory:")
    mocks = Mocks(db, carts, Practice(db, carts))
    served: list[str] = []
    for n in range(3):
        state = mocks.create_mock("repeat-check", cid, rng=random.Random(n + 1))
        first = list(state["section"]["all_ids"])
        for qid in first:
            state = mocks.answer("repeat-check", state["id"], qid, _response(carts[cid].questions[qid]))
        mocks.submit_section("repeat-check", state["id"])
        second_state = mocks.start_next("repeat-check", state["id"])
        second = list(second_state["section"]["all_ids"])
        for qid in second:
            second_state = mocks.answer("repeat-check", state["id"], qid, _response(carts[cid].questions[qid]))
        mocks.submit_section("repeat-check", state["id"])
        served += first + second
    assert len(served) == len(set(served)) == FLOOR[cid]


def test_no_english_bank_has_a_repeated_question_text(carts):
    for cid in FLOOR:
        texts = [q.question for q in carts[cid].questions.values()]
        assert len(texts) == len(set(texts)), cid
