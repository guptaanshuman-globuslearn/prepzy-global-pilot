"""v0.16 IELTS: the authored full-length tests are complete, valid and graded by code."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from prepzy_check import ielts_tests as it
from prepzy_check.cartridge import load_cartridge
from prepzy_check.practice import grade, public

ROOT = Path(__file__).resolve().parents[1]
INDEX = json.loads((ROOT / "content" / "ielts" / "tests_index.json").read_text())["tests"]
LISTENING = [t for t in INDEX if t["module"] == "listening"]


@pytest.fixture(scope="module")
def cart():
    return load_cartridge(ROOT / "cartridges" / "ielts_english", include_unserved=True)


def test_source_files_compile_to_the_committed_rows():
    files = it.build_ielts_files()
    for rel, text in files.items():
        assert (ROOT / rel).read_text(encoding="utf-8") == text, rel


@pytest.mark.parametrize("t", INDEX, ids=lambda t: t["id"])
def test_every_test_has_forty_valid_questions_in_the_bank(cart, t):
    assert len(t["questions"]) == 40
    nums = []
    for qid in t["questions"]:
        q = cart.questions[qid]
        raw = {"id": q.id, "answer_format": q.answer_format, "question": q.question, "choices": q.choices,
               "answer": q.answer, "stimulus": q.stimulus, "evidence": q.evidence, "key_check": q.key_check,
               "traps": [{"answer": x.answer, "why": x.why, "misconception": x.misconception} for x in q.traps]}
        assert it.validate_row(raw) == [], qid
        nums.append(q.evidence["n"])
        assert q.provenance["source"] == "original_author"
    assert nums == list(range(1, 41))
    assert sum(len(p["questions"]) for p in t["parts"]) == 40


@pytest.mark.parametrize("t", LISTENING, ids=lambda t: t["id"])
def test_listening_tests_have_four_parts_of_ten(cart, t):
    assert [p["part"] for p in t["parts"]] == [1, 2, 3, 4]
    assert all(len(p["questions"]) == 10 for p in t["parts"])
    assert all(cart.questions[q].content_area == "Listening" for q in t["questions"])


def _right(q):
    a = q.answer
    return a["text"] if "text" in a else a["choice"]


@pytest.mark.parametrize("t", INDEX, ids=lambda t: t["id"])
def test_the_key_is_graded_correct_and_every_trap_is_diagnosed(cart, t):
    for qid in t["questions"]:
        q = cart.questions[qid]
        assert grade(q, _right(q)).correct, qid
        if q.answer_format == "text_entry":
            for alias in q.answer.get("aliases", []):
                assert grade(q, alias).correct, (qid, alias)
            assert grade(q, "zzz-not-an-answer").correct is False
        for trap in q.traps:
            g = grade(q, trap.answer)
            assert not g.correct, (qid, trap.answer)
            assert g.misconception == trap.misconception and g.why, (qid, trap.answer)


@pytest.mark.parametrize("t", LISTENING, ids=lambda t: t["id"])
def test_listening_player_data_has_script_voices_and_an_optional_audio_url(cart, t):
    for p in t["parts"]:
        q = cart.questions[p["questions"][0]]
        s = q.stimulus
        assert s["type"] == "ielts_listening" and "audio_url" in s and s["audio_url"] is None
        speakers = {x["speaker"] for x in s["turns"]}
        assert speakers == set(s["voices"]) and len(speakers) >= 1
        for v in s["voices"].values():
            assert v["gender"] in {"female", "male"} and 0.5 <= v["rate"] <= 1.5 and 0.5 <= v["pitch"] <= 1.5
        assert s["pre_read_seconds"] >= 0 and s["part"] == p["part"]
        assert p["speakers"] == sorted(speakers)
    # every question of a part carries the same script
    for p in t["parts"]:
        scripts = {json.dumps(cart.questions[qid].stimulus["turns"]) for qid in p["questions"]}
        assert len(scripts) == 1


def test_a_vendor_audio_url_replaces_the_script_the_student_receives(cart):
    q = cart.questions[LISTENING[0]["parts"][0]["questions"][0]]
    assert "turns" in public(q)["stimulus"]
    hosted = type(q)(**{**q.__dict__, "stimulus": {**q.stimulus, "audio_url": "https://cdn.example/l1p1.mp3"}})
    s = public(hosted)["stimulus"]
    assert s["audio_url"].endswith("l1p1.mp3") and "turns" not in s and s["speakers"]


def test_listening_covers_every_listening_task_family_across_the_two_tests(cart):
    fams = {cart.questions[q].task_type for t in LISTENING for q in t["questions"]}
    assert fams >= {"ielts_listening_form_completion", "ielts_listening_note_completion",
                    "ielts_listening_table_completion", "ielts_listening_flowchart_completion",
                    "ielts_listening_sentence_completion", "ielts_listening_short_answer",
                    "ielts_listening_multiple_choice", "ielts_listening_matching",
                    "ielts_listening_map_labelling"}
    assert len(LISTENING) >= 2


def test_every_word_limited_item_states_its_limit_and_obeys_it(cart):
    n = 0
    for t in INDEX:
        for qid in t["questions"]:
            q = cart.questions[qid]
            if q.answer_format != "text_entry":
                continue
            lim = q.evidence["limit"]
            assert lim["text"] in q.stimulus["instruction"]
            for form in [q.answer["text"], *q.answer.get("aliases", [])]:
                assert it.within_limit(form, lim["words"], lim["number"]), (qid, form)
            n += 1
    assert n >= 40


def test_map_and_flow_figures_are_present_with_alt_text(cart):
    figs = [cart.questions[q].stimulus.get("figure") for t in LISTENING for q in t["questions"]]
    figs = [f for f in figs if f]
    assert len(figs) >= 15
    assert all(f["src"].startswith("data:image/svg+xml;base64,") and len(f["alt"]) > 30 for f in figs)


READING = [t for t in INDEX if t["module"] == "reading"]


def test_two_full_academic_reading_tests_of_three_passages_and_forty_questions(cart):
    assert len(READING) >= 2
    for t in READING:
        assert [p["part"] for p in t["parts"]] == [1, 2, 3]
        assert [len(p["questions"]) for p in t["parts"]] in ([13, 13, 14], [13, 13, 14])
        for p in t["parts"]:
            assert 700 <= p["words"] <= 900, (t["id"], p["part"], p["words"])
        assert all(cart.questions[q].content_area == "Reading" for q in t["questions"])


def test_reading_covers_the_task_types_named_in_the_brief(cart):
    fams = {cart.questions[q].task_type for t in READING for q in t["questions"]}
    assert fams >= {"ielts_true_false_not_given", "ielts_yes_no_not_given", "ielts_matching_headings",
                    "ielts_matching_information", "ielts_matching_features", "ielts_sentence_completion",
                    "ielts_summary_completion", "ielts_diagram_label_completion", "ielts_multiple_choice",
                    "ielts_short_answer"}


@pytest.mark.parametrize("t", READING, ids=lambda t: t["id"])
def test_reading_keys_are_tied_to_spans_inside_the_passage(cart, t):
    for qid in t["questions"]:
        q = cart.questions[qid]
        passage = q.stimulus["passage"]
        assert it.has_span([passage], q.evidence["span"]), qid
        if q.task_type in ("ielts_true_false_not_given", "ielts_yes_no_not_given"):
            rel = q.evidence["relation"]
            if rel in ("false", "no"):
                assert q.evidence["flip"][1] in q.evidence["span"]
            if rel == "not_given":
                assert all(term.lower() not in passage.lower() for term in q.evidence["absent"])
        if q.task_type in ("ielts_matching_information", "ielts_matching_headings"):
            region = q.evidence.get("region") or q.answer["choice"]
            assert it.validate_row({"id": q.id, "answer_format": q.answer_format, "question": q.question,
                                    "choices": q.choices, "answer": q.answer, "stimulus": q.stimulus,
                                    "evidence": q.evidence, "key_check": q.key_check,
                                    "traps": [{"answer": x.answer, "why": x.why, "misconception": x.misconception}
                                              for x in q.traps]}) == []
            assert region in "ABCDEFGH"
