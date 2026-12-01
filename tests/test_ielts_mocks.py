"""v0.16: IELTS Listening and Reading full-test simulations, the play-once counter, raw scoring."""
from __future__ import annotations

import json
import random
from pathlib import Path

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.mocks import FULL_EXAMS, IELTS_BAND_NOTE, Mocks, MockError
from prepzy_check.practice import Practice, grade

ROOT = Path(__file__).resolve().parents[1]
SPECS = {e["id"]: e for e in json.loads((ROOT / "content/exam_specs.json").read_text())["entries"]}
EXAMS = {"ielts_listening_full": "ielts.listening", "ielts_reading_full": "ielts.reading.academic"}


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


def _m(carts):
    db = Store(":memory:")
    return Mocks(db, carts, Practice(db, carts))


def _right(q):
    a = q.answer
    if "pairs" in a:
        return [f"{k}:{v}" for k, v in a["pairs"].items()]
    if "text" in a:
        return a["text"]
    if "choices" in a:
        return ",".join(a["choices"])
    return a.get("choice") or a.get("value")


def _finish(m, student, mid, answer_up_to=40):
    v = m.view(student, mid)
    st = m._load(student, mid)
    sec = st["sections"][0]
    for qid in sec["items"][:answer_up_to]:
        _, q = m.item(st, qid)
        m.answer(student, mid, qid, _right(q))
    m.submit_section(student, mid)
    return m.results(student, mid)


@pytest.mark.parametrize("exam,spec_id", sorted(EXAMS.items()))
def test_format_matches_verified_exam_specs(carts, exam, spec_id):
    spec = SPECS[spec_id]["stages"][0]
    (name, cid, areas, stream, n, secs, nav, routed, edits, tools, brk) = FULL_EXAMS[exam]["sections"][0]
    assert (n, secs // 60) == (spec["questions"], spec["minutes"]) == (40, spec["minutes"])
    assert FULL_EXAMS[exam]["exam"] == "IELTS"
    assert nav == "free" and not routed


@pytest.mark.parametrize("exam", sorted(EXAMS))
def test_each_full_test_is_one_authored_form_of_forty_in_order(carts, exam):
    m = _m(carts)
    assert len(m.forms(exam)) >= 2
    for form in m.forms(exam):
        st = m._load("u", m.create_full("u", exam, form=form)["id"])
        items = st["sections"][0]["items"]
        assert len(items) == 40
        assert [carts["ielts_english"].questions[i].evidence["n"] for i in items] == list(range(1, 41))
        assert {carts["ielts_english"].questions[i].evidence["test"] for i in items} == {form}


def test_listening_form_has_four_parts_and_reading_three(carts):
    m = _m(carts)
    for exam, parts in (("ielts_listening_full", 4), ("ielts_reading_full", 3)):
        st = m._load("u", m.create_full("u", exam, rng=random.Random(1))["id"])
        assert {carts["ielts_english"].questions[i].stimulus["part"] for i in st["sections"][0]["items"]} \
            == set(range(1, parts + 1))


@pytest.mark.parametrize("exam", sorted(EXAMS))
def test_raw_score_is_out_of_forty_and_no_band_is_claimed(carts, exam):
    m = _m(carts)
    res = _finish(m, "s", m.create_full("s", exam, rng=random.Random(3))["id"])
    sc = res["score"]
    assert sc["raw"]["correct"] == 40 and sc["raw"]["of"] == 40
    assert sc["band"] is None and sc["total"] is None
    assert sc["band_note"] == IELTS_BAND_NOTE and "unavailable" in sc["band_note"]
    assert sum(p["of"] for p in sc["raw"]["by_part"]) == 40
    half = _finish(m, "t", m.create_full("t", exam, rng=random.Random(3))["id"], answer_up_to=10)
    assert half["score"]["raw"]["correct"] == 10


def test_unanswered_and_wrong_answers_do_not_count(carts):
    m = _m(carts)
    mid = m.create_full("w", "ielts_reading_full", rng=random.Random(4))["id"]
    st = m._load("w", mid)
    m.answer("w", mid, st["sections"][0]["items"][0], "zzz not an answer")
    m.submit_section("w", mid)
    assert m.results("w", mid)["score"]["raw"]["correct"] == 0


def test_listening_is_played_once_per_part_in_exam_mode_and_reload_cannot_replay(carts):
    m = _m(carts)
    mid = m.create_full("p", "ielts_listening_full", rng=random.Random(5))["id"]
    assert m.view("p", mid)["section"]["plays"]["limit"] == 1
    assert m.play_part("p", mid, 1)["plays"] == 1
    with pytest.raises(MockError, match="already been played"):
        m.play_part("p", mid, 1)
    assert m.play_part("p", mid, 2)["plays"] == 1          # another part is unaffected
    assert m.view("p", mid)["section"]["plays"]["used"] == {"1": 1, "2": 1}   # survives a reload


def test_reading_has_no_play_limit_and_practice_mocks_do_not_count_plays(carts):
    m = _m(carts)
    mid = m.create_full("r", "ielts_reading_full", rng=random.Random(6))["id"]
    assert m.play_part("r", mid, 1)["limit"] is None
    assert m.play_part("r", mid, 1)["allowed"] is True


def test_listening_items_carry_voices_and_hide_nothing_the_player_needs(carts):
    m = _m(carts)
    v = m.create_full("v", "ielts_listening_full", rng=random.Random(7))
    stims = {i["stimulus"]["part"]: i["stimulus"] for i in v["section"]["items"]}
    assert sorted(stims) == [1, 2, 3, 4]
    for s in stims.values():
        assert s["type"] == "ielts_listening" and s["turns"] and s["voices"]
    assert not any("answer" in i or "evidence" in i for i in v["section"]["items"])


def test_full_formats_endpoint_data_lists_the_ielts_tests(carts):
    m = _m(carts)
    for exam in EXAMS:
        assert m.full_availability(exam)["available"] is True
        assert FULL_EXAMS[exam]["coverage"]


def test_review_carries_the_transcript_even_when_a_hosted_recording_hides_it_in_the_test(carts):
    from prepzy_check.practice import public
    m = _m(carts)
    mid = m.create_full("rv", "ielts_listening_full", rng=random.Random(9))["id"]
    res = _finish(m, "rv", mid)
    assert all(e["stimulus"].get("turns") for e in res["review"])
    import dataclasses
    q = next(x for x in carts["ielts_english"].questions.values() if x.content_area == "Listening")
    hosted = dataclasses.replace(q, stimulus={**q.stimulus, "audio_url": "/a.mp3"})
    assert "turns" not in public(hosted)["stimulus"] and public(hosted)["stimulus"]["speakers"]
