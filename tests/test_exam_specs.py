"""v0.14: every mock format matches the verified real-exam spec in content/exam_specs.json."""
from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.impact import BLUEPRINTS
from prepzy_check.mocks import CHOICES, COVERAGE, FORMATS, SCALES, Mocks, exam_shaped
from prepzy_check.practice import SECTION, Practice

ROOT = Path(__file__).resolve().parents[1]
SPECS = json.loads((ROOT / "content" / "exam_specs.json").read_text())
ENTRIES = {e["id"]: e for e in SPECS["entries"]}
MOCKS = SPECS["product_mocks"]


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


def test_every_entry_cites_an_official_source_with_date_and_confidence():
    official = ("collegeboard.org", "act.org", "ets.org", "mba.com", "lsac.org", "ielts.org")
    for e in SPECS["entries"]:
        assert e["sources"], e["id"]
        assert all(any(d in u for d in official) for u in e["sources"]), e["id"]
        assert e["checked"] == "2026-11-09" and e["confidence"] in {"high", "medium",
                                                                     "to_be_verified"}


def test_every_mock_format_has_a_spec_and_every_spec_mapping_has_a_format():
    assert set(FORMATS) == set(MOCKS)
    assert set(COVERAGE) == set(FORMATS) and set(CHOICES) == set(FORMATS)


@pytest.mark.parametrize("cid", sorted(FORMATS))
def test_mock_sections_match_real_counts_and_timing(cid):
    spec = ENTRIES[MOCKS[cid]["spec"]]
    stages = spec["stages"]
    assert len(FORMATS[cid]) == len(stages), cid
    for (name, n, secs, nav, routed, edits, tools), st in zip(FORMATS[cid], stages):
        lo, hi = st.get("questions_range", [st["questions"]] * 2)
        assert lo <= n <= hi and n == st["questions"], (cid, name)
        assert secs == st["minutes"] * 60, (cid, name)
        assert ("calculator" in tools) == spec["calculator"], (cid, name)
        if spec["navigation"] == "in_order_with_review":
            assert nav == "sequential" and edits == spec["review_edit_limit"], cid
        else:
            assert nav == "free" and edits is None, cid
    routed = [f[4] for f in FORMATS[cid]]
    if spec["adaptivity"] in {"module", "section"}:
        assert routed == [False] + [True] * (len(routed) - 1), cid
    else:
        assert not any(routed), cid


@pytest.mark.parametrize("cid", sorted(FORMATS))
def test_choice_counts_and_scales_match_spec(cid):
    spec = ENTRIES[MOCKS[cid]["spec"]]
    for fmt, n in CHOICES[cid].items():
        assert spec["answer_formats"][fmt]["choices"] == n, (cid, fmt)
    if MOCKS[cid]["scale"]:
        assert list(SCALES[cid][:2]) == spec["score_scale"], cid
    else:
        assert cid not in SCALES, cid           # no scaled estimate for partial verbal mocks


@pytest.mark.parametrize("cid", sorted(FORMATS))
def test_pace_is_the_first_real_section(cid):
    st = ENTRIES[MOCKS[cid]["spec"]]["stages"][0]
    assert SECTION[cid] == (st["questions"], st["minutes"] * 60)


def test_blueprint_shares_follow_official_domains():
    sat = ENTRIES["sat.math"]["domains"]
    assert {a: round(v, 3) for a, v in BLUEPRINTS["sat_math"][1].items()} == sat
    assert BLUEPRINTS["sat_rw"][1] == ENTRIES["sat.rw"]["domains"]
    assert BLUEPRINTS["act_math"][0] == ENTRIES["act.math"]["scored_questions"]
    act = ENTRIES["act.math"]["domains"]
    covered = sum(v for a, v in act.items() if a in BLUEPRINTS["act_math"][1])
    for area, share in BLUEPRINTS["act_math"][1].items():
        assert abs(share - act[area] / covered) < 1e-9, area


@pytest.mark.parametrize("cid", sorted(FORMATS))
def test_a_created_mock_serves_only_exam_shaped_items(carts, cid):
    db = Store(":memory:")
    mocks = Mocks(db, carts, Practice(db, carts))
    m = mocks.create_mock("spec-check", cid, rng=random.Random(7))
    cart = carts[cid]
    for _ in range(len(FORMATS[cid])):
        sec = m["section"]
        ids = list(sec["all_ids"])
        if sec["nav"] == "sequential":           # answer in order to reveal all items
            while sec["phase"] == "answer":
                qid = sec["all_ids"][-1]
                m = mocks.answer("spec-check", m["id"], qid, "A")
                sec = m["section"]
            ids = list(sec["all_ids"])
        assert len(ids) == sec["n"], (cid, sec["name"])
        for qid in ids:
            assert exam_shaped(cid, cart.questions[qid]), (cid, qid)
        r = mocks.submit_section("spec-check", m["id"])
        if not r["finished"]:
            m = mocks.start_next("spec-check", m["id"])


def test_no_choice_item_has_fewer_options_than_the_real_exam(carts):
    # v0.14 left 365 template items with 2-4 options (excluded from mocks). v0.15 tops them up
    # with distinct numeric neighbours of the key, so every banked item is exam-shaped.
    for cid in CHOICES:
        off = [q.id for q in carts[cid].questions.values() if not exam_shaped(cid, q)]
        assert not off, (cid, off[:5])


def test_topped_up_options_are_distinct_values_and_keep_the_key():
    from prepzy_check.templates import filler_neighbours, top_up_choices, _as_fraction
    item = {"choices": {"A": "3", "B": "0"}, "answer": {"choice": "B"}}
    assert top_up_choices(item, 4) and len(item["choices"]) == 4 and item["answer"]["choice"] == "B"
    values = [_as_fraction(v) for v in item["choices"].values()]
    assert len(set(values)) == 4 and all(v >= 0 for v in values)
    assert filler_neighbours("150%", ["150%", "60%"], 2) == ["155%", "145%"]
    assert filler_neighbours("2x + 1", ["2x + 1"], 2) == []          # expressions are not guessed
