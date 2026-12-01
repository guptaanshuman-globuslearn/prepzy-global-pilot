"""v0.16: TOEFL iBT (January 2026 format) multistage Reading and Listening, Build a Sentence set.

Counts come from content/exam_specs.json; keys, spans and flaws are validated by code.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import pytest

from prepzy_check import mocks as mocks_mod
from prepzy_check import toefl_ms
from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.english_reading import shared_run
from prepzy_check.mocks import Mocks, MockError, TOEFL_MOCKS, toefl_module_ids, toefl_raw
from prepzy_check.practice import Practice, grade, public

ROOT = Path(__file__).resolve().parents[1]
SPECS = {e["id"]: e for e in json.loads((ROOT / "content/exam_specs.json").read_text())["entries"]}


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


@pytest.fixture(scope="module")
def cart(carts):
    return carts["toefl_english"]


def _rows():
    path = ROOT / "cartridges/toefl_english/generated/multistage2026.jsonl"
    return [json.loads(x) for x in path.read_text().splitlines() if x.strip()]


def _mocks(carts):
    db = Store(":memory:")
    return Mocks(db, carts, Practice(db, carts))


def _paths(cart, section):
    spec = TOEFL_MOCKS[section]
    for path, second in (("easier", "lower"), ("harder", "upper")):
        mods = [None] if section == "writing" else ["router", second]
        yield path, [q for m in mods for q in (cart.questions[i] for i in toefl_module_ids(cart, section, m))]


# --------------------------------------------------------------------------- counts per the spec
def test_reading_counts_per_path_are_in_the_verified_ranges(cart):
    ranges = {k: v["items"] for k, v in SPECS["toefl.reading"]["task_types"].items()}
    assert SPECS["toefl.reading"]["questions_total"] == 50
    for path, qs in _paths(cart, "reading"):
        raw = Counter()
        for q in qs:
            raw[q.task_type] += toefl_raw(q, None)[1]
        assert raw["complete_the_words"] == ranges["complete_the_words"] == 30, path
        for task in ("read_in_daily_life", "read_an_academic_passage"):
            lo, hi = (int(x) for x in ranges[task].split("-"))
            assert lo <= raw[task] <= hi, (path, task)
        assert sum(raw.values()) == 50, path


def test_listening_counts_per_path_are_in_the_verified_ranges(cart):
    spec = SPECS["toefl.listening"]
    assert spec["questions_total"] == 47
    for path, qs in _paths(cart, "listening"):
        raw = Counter(q.task_type for q in qs)
        for task, info in spec["task_types"].items():
            key = {"listen_and_choose_a_response": "listen_and_choose_a_response"}.get(task, task)
            n = info["items"]
            lo, hi = (int(x) for x in n.split("-")) if isinstance(n, str) else (n, n)
            assert lo <= raw[key] <= hi, (path, task, raw[key])
        assert sum(raw.values()) == 47, path
        assert all(len(q.choices) == 4 for q in qs)
        # 4 questions per academic talk, 2 per conversation (spec): whole sets only
        sets = Counter(q.set_id for q in qs if q.set_id)
        for sid, n in sets.items():
            task = next(q.task_type for q in qs if q.set_id == sid)
            assert n == {"listen_to_an_academic_talk": 4, "listen_to_a_conversation": 2,
                         "listen_to_an_announcement": 2}[task], sid


def test_build_a_sentence_set_has_ten_code_checked_orders(cart):
    qs = [q for _, qs in _paths(cart, "writing") for q in qs][:10]
    assert len(qs) == 10 and SPECS["toefl.writing"]["task_types"]["build_a_sentence"]["items"] == 10
    assert {q.set_id for q in qs} == {"toefl-ms-a-bs"} and [q.set_pos for q in qs] == list(range(1, 11))
    for q in qs:
        order = q.answer["order"]
        assert order != sorted(order), "the key must never be T1..Tn"
        assert " ".join(q.choices[t] for t in order) == q.key_check["expected_text"]
        assert grade(q, order).correct and not grade(q, list(reversed(order))).correct
        sentence = q.key_check["expected_text"]
        assert sentence[0].isupper() and sentence[-1] in ".?"
        assert (q.stimulus or {}).get("context")


# --------------------------------------------------------------------------- Complete the Words
def test_complete_the_words_keys_are_exact_letters(cart):
    ctw = [q for q in cart.questions.values() if q.skill == toefl_ms.SKILL_CTW and (q.provenance or {}).get("form")]
    assert len(ctw) == 5
    for q in ctw:
        passage = q.stimulus["passage"]
        plain = re.sub(r"\[\d+\] ([A-Za-z]+)(_+)", lambda m: m.group(1), passage)
        assert 70 <= len(re.findall(r"[A-Za-z']+", re.sub(r"\[\d+\]\s", "", passage))) <= 105
        assert len(q.key_check) == 10 == len(q.answer["parts"])
        for i, c in enumerate(q.key_check, 1):
            assert c["prefix"] + c["suffix"] == c["word"]
            assert c["suffix"] == q.answer["parts"][i - 1]
            assert len(c["prefix"]) >= len(c["suffix"]) >= 2           # about half the word is printed
            # one underscore per missing letter, so the length of the answer is visible
            assert f"[{i}] {c['prefix']}{'_' * len(c['suffix'])}" in passage
        assert grade(q, list(q.answer["parts"])).correct
        wrong = list(q.answer["parts"])
        wrong[3] = wrong[3][:-1] + "x"
        assert not grade(q, wrong).correct
        assert toefl_raw(q, wrong) == (9, 10) and toefl_raw(q, list(q.answer["parts"])) == (10, 10)
        assert toefl_raw(q, None) == (0, 10)


def test_ctw_builder_rejects_bad_paragraphs():
    ok = ("Our team opened a small shop near the station last year. We [[prepared]] the shelves, [[ordered]] "
          "stock, and [[painted]] the walls before the opening. Customers [[usually]] visit during lunch, and "
          "they [[prefer]] fresh bread. The owner [[checks]] every delivery and [[records]] prices daily. "
          "The shop opens at seven each morning and stays open until the evening, so workers and students can "
          "stop by on their way. Many [[visitors]] come back because the staff [[remember]] their names and always offer a "
          "[[friendly]] greeting at the door of the shop.")
    toefl_ms.ctw_item("x-1", ok, module="router", set_id="s", set_pos=1)
    with pytest.raises(ValueError, match="exactly 10 gaps"):
        toefl_ms.ctw_item("x-2", ok.replace("[[remember]]", "remember"), module="router", set_id="s", set_pos=1)
    with pytest.raises(ValueError, match="70-100 words"):
        toefl_ms.ctw_item("x-3", ok.replace(" The shop opens at seven each morning and stays open until the evening, so workers and students can stop by on their way.", ""),
                          module="router", set_id="s", set_pos=1)
    with pytest.raises(ValueError, match="first sentence"):
        toefl_ms.ctw_item("x-4", ok.replace("Our team opened", "Our team [[opened]]").replace("[[prepared]]", "prepared"),
                          module="router", set_id="s", set_pos=1)
    with pytest.raises(ValueError, match="five or more"):
        toefl_ms.ctw_item("x-5", ok.replace("[[prefer]]", "[[like]]"), module="router", set_id="s", set_pos=1)


# --------------------------------------------------------------------------- MC keys, spans, flaws
def test_reading_mc_keys_are_tied_to_cited_spans_and_every_distractor_is_labelled(cart):
    mc = [q for q in cart.questions.values() if (q.provenance or {}).get("form") == "A"
          and q.skill in {toefl_ms.SKILL_DAILY, toefl_ms.SKILL_ACAD}]
    assert len(mc) == 32
    for q in mc:
        ev = q.evidence
        passage = q.stimulus["passage"]
        key = q.answer["choice"]
        assert set(ev["keys"]) == {key}
        assert all(s in passage for s in ev["keys"][key]["spans"]), q.id
        assert len(ev["flaws"]) == 3 and key not in ev["flaws"]
        assert len({f["type"] for f in ev["flaws"].values()}) >= 2, q.id
        for letter, f in ev["flaws"].items():
            assert f["type"] in toefl_ms.FLAWS
            if f["type"] in toefl_ms.SPAN_REQUIRED:
                assert f["span"] in passage, (q.id, letter)
        for t in q.traps:
            assert t.why == ev["flaws"][t.answer]["note"]
        assert not any(shared_run(text, passage) for text in q.choices.values()), q.id
        assert len(q.choices) == 4


def test_listening_keys_are_tied_to_transcript_spans_and_transcript_is_never_public(cart):
    qs = [q for q in cart.questions.values() if q.content_area == "Listening"]
    assert len(qs) == 79
    for q in qs:
        script = " ".join(t["text"] for t in q.evidence["transcript"])
        key = q.answer["choice"]
        assert all(s in script for s in q.evidence["keys"][key]["spans"]), q.id
        assert len(q.evidence["flaws"]) == 3 and len({f["type"] for f in q.evidence["flaws"].values()}) >= 2
        assert not shared_run(q.choices[key], script, 6), q.id
        for letter, f in q.evidence["flaws"].items():
            if f["type"] in toefl_ms.SPAN_REQUIRED:
                assert f["span"] in script, (q.id, letter)
        # nothing a student can see before answering carries the script
        shown = json.dumps(public(q))
        assert script[:60] not in shown and "transcript" not in shown
        stim = q.stimulus
        assert stim["type"] == "listening_audio" and stim["play_once"] is True and stim["audio_url"] is None
        assert {t["speaker"] for t in q.evidence["transcript"]} <= set(stim["speakers"])
    # speakers in a conversation are distinct people with a voice hint each
    conv = [q for q in qs if q.task_type == "listen_to_a_conversation"]
    assert all(len(q.stimulus["speakers"]) == 2 and set(q.stimulus["speakers"].values()) <= {"f", "m"} for q in conv)


def test_listening_validator_rejects_a_leaked_transcript_and_a_mislabelled_flaw():
    row = next(r for r in _rows() if r["id"] == "toefl-ms-a-lower-lr-01")
    toefl_ms.validate_listening_item(row)
    leaked = json.loads(json.dumps(row))
    leaked["stimulus"]["transcript"] = "Excuse me"
    with pytest.raises(ValueError, match="must not carry the transcript"):
        toefl_ms.validate_listening_item(leaked)
    bad = json.loads(json.dumps(row))
    first = next(iter(bad["evidence"]["flaws"]))
    bad["evidence"]["flaws"][first]["type"] = "contradicted"
    bad["evidence"]["flaws"][first]["span"] = "not in the recording"
    with pytest.raises(ValueError):
        toefl_ms.validate_listening_item(bad)
    off_key = json.loads(json.dumps(row))
    off_key["evidence"]["keys"] = {"Z": off_key["evidence"]["keys"][off_key["answer"]["choice"]]}
    with pytest.raises(ValueError, match="evidence.keys"):
        toefl_ms.validate_listening_item(off_key)


def test_questions_are_original_and_distinct(cart):
    rows = _rows()
    assert len({r["question"] for r in rows}) == len(rows)
    assert all((r["provenance"]["source"] == "original_author") for r in rows)
    assert all(r["provenance"].get("form") == "A" for r in rows)


# --------------------------------------------------------------------------- multistage mock
def _answer_all(m, student, mid, v, right_for):
    """Answer a section's items; ``right_for(q)`` picks the response."""
    sec = v["section"]
    cart = m.carts["toefl_english"]
    for it in sec["items"]:
        v = m.answer(student, mid, it["id"], right_for(cart.questions[it["id"]]))
    return v


def _key(q):
    if q.answer_format == "word_completion":
        return list(q.answer["parts"])
    if q.answer_format == "word_order":
        return list(q.answer["order"])
    return q.answer["choice"]


def _wrong(q):
    if q.answer_format == "word_completion":
        return ["zz"] * len(q.answer["parts"])
    if q.answer_format == "word_order":
        return list(reversed(q.answer["order"]))
    return next(k for k in q.choices if k != q.answer["choice"])


@pytest.mark.parametrize("section", ["reading", "listening"])
@pytest.mark.parametrize("perfect", [True, False])
def test_router_decides_the_second_module(carts, section, perfect):
    m = _mocks(carts)
    v = m.create_toefl("stu", section)
    mid = v["id"]
    assert v["section"]["name"].endswith("router module") and v["section"]["toefl"]["section"] == section
    router_ids = list(v["section"]["all_ids"])
    assert router_ids == toefl_module_ids(carts["toefl_english"], section, "router")
    _answer_all(m, "stu", mid, v, _key if perfect else _wrong)
    out = m.submit_section("stu", mid)
    assert not out["finished"]
    assert m.view("stu", mid)["on_break"]                       # the next clock starts only on Start
    v2 = m.start_next("stu", mid)
    assert v2["section"]["route"] == ("harder" if perfect else "easier")
    expected = toefl_module_ids(carts["toefl_english"], section, "upper" if perfect else "lower")
    assert list(v2["section"]["all_ids"]) == expected
    _answer_all(m, "stu", mid, v2, _key)
    assert m.submit_section("stu", mid)["finished"]
    res = m.results("stu", mid)
    # raw counts only: no band, and a clear sentence saying why
    assert res["score"] is None and res["toefl"]["band_estimate"] is None
    assert "unavailable until calibrated" in res["toefl"]["note"]
    stages = res["toefl"]["stages"]
    assert [s["route"] for s in stages] == [None, "harder" if perfect else "easier"]
    assert stages[0]["correct"] == (stages[0]["of"] if perfect else 0)
    assert stages[1]["correct"] == stages[1]["of"]
    total = sum(s["of"] for s in stages)
    assert total == (50 if section == "reading" else 47)
    assert [(s["correct"], s["of"]) for s in res["sections"]] == [(x["correct"], x["of"]) for x in stages]
    if section == "reading":
        assert set(stages[0]["by_task"]) == {"complete_the_words", "read_in_daily_life", "read_an_academic_passage"}
        assert stages[0]["by_task"]["complete_the_words"]["of"] == 10


def test_complete_the_words_counts_each_gap_in_the_routing_and_results(carts):
    m = _mocks(carts)
    v = m.create_toefl("gap", "reading")
    cart = carts["toefl_english"]
    for it in v["section"]["items"]:
        q = cart.questions[it["id"]]
        resp = _key(q)
        if q.answer_format == "word_completion":
            resp = resp[:-2] + ["zz", "zz"]                     # eight of ten gaps right
        v = m.answer("gap", v["id"], it["id"], resp)
    m.submit_section("gap", v["id"])
    state = m._load("gap", v["id"])
    sec = state["sections"][0]
    assert sec["raw_total"] == 18 and sec["accuracy"] == pytest.approx(16 / 18)


def test_listening_is_played_once_and_answers_are_forward_only(carts):
    m = _mocks(carts)
    v = m.create_toefl("ear", "listening")
    mid, cart = v["id"], carts["toefl_english"]
    first = v["section"]["items"][0]
    audio = first["stimulus"]["audio_id"]
    assert "turns" not in json.dumps(v) and v["section"]["forward"] is True
    payload = m.play("ear", mid, audio)
    assert payload["turns"] and payload["play_once"] and {"speaker", "text", "voice"} <= set(payload["turns"][0])
    with pytest.raises(MockError, match="already been played"):
        m.play("ear", mid, audio)                               # reload / second click: no replay
    assert audio in m.view("ear", mid)["section"]["toefl"]["played"]
    with pytest.raises(MockError, match="not in the current section"):
        m.play("ear", mid, "toefl-ms-a-upper-lr-01")            # a recording from a module not yet served
    v = m.answer("ear", mid, first["id"], "A")
    with pytest.raises(MockError, match="cannot be changed"):
        m.answer("ear", mid, first["id"], "B")
    assert m.answer("ear", mid, first["id"], "A")               # re-sending the same answer is harmless
    with pytest.raises(MockError):
        mm = _mocks(carts)
        rv = mm.create_toefl("rd", "reading")
        mm.play("rd", rv["id"], "toefl-ms-a-router-lr-01")      # Reading has no recordings


def test_reading_is_not_forward_only_and_writing_is_one_set(carts):
    m = _mocks(carts)
    v = m.create_toefl("w", "reading")
    assert v["section"]["forward"] is False
    it = next(i for i in v["section"]["items"] if i["answer_format"] == "multiple_choice_one")
    m.answer("w", v["id"], it["id"], "A")
    assert m.answer("w", v["id"], it["id"], "B")["section"]["answers"][it["id"]] == "B"
    wv = m.create_toefl("w", "writing")
    assert wv["section"]["n"] == 10 and wv["section"]["time_left"] is None
    ids = wv["section"]["all_ids"]
    for qid in ids:
        wv = m.answer("w", wv["id"], qid, _key(carts["toefl_english"].questions[qid]))
    assert m.submit_section("w", wv["id"])["finished"]
    res = m.results("w", wv["id"])
    assert res["sections"][0]["correct"] == 10 and res["toefl"]["band_estimate"] is None


def test_availability_reports_counts_and_honest_timing(carts):
    av = _mocks(carts).toefl_availability()
    assert all(x["available"] for x in av.values())
    assert av["reading"]["paths"]["harder"]["raw_total"] == 50 and av["listening"]["paths"]["easier"]["raw_total"] == 47
    assert av["reading"]["timing"] == "to be verified"
    assert "unavailable until calibrated" in mocks_mod.TOEFL_NO_BAND


def test_results_show_the_transcript_only_after_the_exam(carts):
    m = _mocks(carts)
    v = m.create_toefl("tr", "listening")
    mid = v["id"]
    v = _answer_all(m, "tr", mid, v, _key)
    m.submit_section("tr", mid)
    v = m.start_next("tr", mid)
    v = _answer_all(m, "tr", mid, v, _key)
    m.submit_section("tr", mid)
    res = m.results("tr", mid)
    assert all(e["transcript"] for e in res["review"]) and len(res["review"]) > 40
