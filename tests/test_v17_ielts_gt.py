"""v0.17 IELTS General Training Reading: one original full test, keyed and validated like the Academic tests,
served as its own variant of the full-test simulation with a raw score out of 40 and no band."""
from __future__ import annotations

import json
import random
import re
from collections import Counter
from pathlib import Path

import pytest

from prepzy_check import ielts_tests as it
from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.ielts_src import ALL_TESTS, reading_gt_1
from prepzy_check.mocks import FULL_EXAMS, IELTS_BAND_NOTE, Mocks
from prepzy_check.practice import Practice, grade

ROOT = Path(__file__).resolve().parents[1]
SPECS = {e["id"]: e for e in json.loads((ROOT / "content/exam_specs.json").read_text())["entries"]}
INDEX = {t["id"]: t for t in json.loads((ROOT / "content/ielts/tests_index.json").read_text())["tests"]}
GT = "ielts-rdg-gt-t01"
EXAM = "ielts_gt_reading_full"


@pytest.fixture(scope="module")
def carts():
    return load_all(ROOT / "cartridges", include_unserved=True)


@pytest.fixture(scope="module")
def cart(carts):
    return carts["ielts_english"]


def _rows(cart):
    return [cart.questions[q] for q in INDEX[GT]["questions"]]


def _raw(q):
    return {"id": q.id, "answer_format": q.answer_format, "question": q.question, "choices": q.choices,
            "answer": q.answer, "stimulus": q.stimulus, "evidence": q.evidence, "key_check": q.key_check,
            "traps": [{"answer": x.answer, "why": x.why, "misconception": x.misconception} for x in q.traps]}


def _m(carts):
    db = Store(":memory:")
    return Mocks(db, carts, Practice(db, carts))


def _right(q):
    a = q.answer
    return a["text"] if "text" in a else a["choice"]


# ------------------------------------------------------------------ the committed bank is the compiled source

def test_committed_files_are_exactly_what_the_source_compiles_to():
    for rel, text in it.build_ielts_files().items():
        assert (ROOT / rel).read_text(encoding="utf-8") == text, rel
    assert reading_gt_1.TEST in ALL_TESTS


def test_the_test_validates_as_a_whole():
    assert it.validate_test(reading_gt_1.TEST) == []


# ------------------------------------------------------------------ shape of the exam

def test_three_sections_of_14_13_13_questions_and_the_verified_word_range(cart):
    t = INDEX[GT]
    assert t["module"] == "reading_gt" and t["variant"] == "General Training"
    assert [p["part"] for p in t["parts"]] == [1, 2, 3]
    assert [len(p["questions"]) for p in t["parts"]] == [14, 13, 13]
    assert len(t["questions"]) == 40
    lo, hi = (int(x.replace(",", "")) for x in re.findall(r"[\d,]{5}", SPECS["ielts.reading.general"]["passages"]))
    total = sum(p["words"] for p in t["parts"])
    assert lo <= total <= hi, total
    assert [q.evidence["n"] for q in _rows(cart)] == list(range(1, 41))


def test_section_one_is_three_short_everyday_texts_and_section_two_two_work_texts(cart):
    s1 = _rows(cart)[0].stimulus["passage"]
    assert re.findall(r"^Text ([A-C])$", s1, re.M) == ["A", "B", "C"]
    s2 = next(q for q in _rows(cart) if q.stimulus["part"] == 2).stimulus["passage"]
    assert len(re.findall(r"^Text [12] - ", s2, re.M)) == 2
    s3 = next(q for q in _rows(cart) if q.stimulus["part"] == 3).stimulus["passage"]
    assert len(s3.split()) > 700 and "\n\n" in s3


def test_every_row_is_general_training_reading_with_original_provenance(cart):
    for q in _rows(cart):
        assert q.exam == "IELTS" and q.content_area == "Reading"
        assert q.evidence["variant"] == "general_training" and q.evidence["test"] == GT
        assert q.provenance["source"] == "original_author"
        assert q.stimulus["type"] == "ielts_reading" and "General Training" in q.stimulus["title"]


def test_task_types_are_the_ones_the_gt_reading_test_uses(cart):
    fams = Counter(q.task_type for q in _rows(cart))
    assert set(fams) == {"ielts_matching_information", "ielts_true_false_not_given", "ielts_short_answer",
                         "ielts_matching_headings", "ielts_sentence_completion", "ielts_multiple_choice",
                         "ielts_yes_no_not_given", "ielts_summary_completion"}
    assert fams["ielts_true_false_not_given"] == 4 and fams["ielts_yes_no_not_given"] == 5
    assert fams["ielts_matching_information"] == 5 and fams["ielts_matching_headings"] == 5


# ------------------------------------------------------------------ keys are proved by code, not trusted

def test_every_key_passes_the_code_validators(cart):
    for q in _rows(cart):
        assert it.validate_row(_raw(q)) == [], q.id


def test_completion_answers_are_words_from_the_text_and_obey_the_word_limit(cart):
    n = 0
    for q in _rows(cart):
        if q.answer_format != "text_entry":
            continue
        n += 1
        lim = q.evidence["limit"]
        passage = q.stimulus["passage"]
        assert lim["text"] in q.stimulus["instruction"]
        assert it.has_term([passage], q.answer["text"]), q.id
        for form in [q.answer["text"], *q.answer.get("aliases", [])]:
            assert it.within_limit(form, lim["words"], lim["number"]), (q.id, form)
        assert it.has_span([passage], q.evidence["span"]), q.id
    assert n == 13
    assert Counter(q.task_type for q in _rows(cart) if q.answer_format == "text_entry") == {
        "ielts_short_answer": 5, "ielts_sentence_completion": 4, "ielts_summary_completion": 4}


def test_not_given_items_use_terms_that_occur_nowhere_in_the_section(cart):
    ng = [q for q in _rows(cart) if q.evidence.get("relation") == "not_given"]
    assert len(ng) == 2
    for q in ng:
        passage = q.stimulus["passage"].casefold()
        for term in q.evidence["absent"]:
            assert term.casefold() in q.question.casefold()
            assert term.casefold() not in passage and term.casefold()[:6] not in passage, (q.id, term)


def test_true_false_items_cite_a_span_that_really_supports_them(cart):
    for q in _rows(cart):
        rel = q.evidence.get("relation")
        if rel in ("true", "yes"):
            assert it.has_span([q.evidence["span"]], q.evidence["link"][0]), q.id
        if rel in ("false", "no"):
            assert it.has_span([q.evidence["span"]], q.evidence["flip"][1]), q.id
            assert q.evidence["flip"][0].casefold() in q.question.casefold(), q.id


def test_matching_keys_cite_text_inside_the_text_or_paragraph_they_name(cart):
    for q in _rows(cart):
        if q.task_type == "ielts_matching_information":
            body = it._paragraph(q.stimulus["passage"], q.answer["choice"])
            assert body and it.has_span([body], q.evidence["span"]), q.id
            for other in "ABC":
                if other != q.answer["choice"]:
                    assert not it.has_span([it._paragraph(q.stimulus["passage"], other)], q.evidence["span"])
        if q.task_type == "ielts_matching_headings":
            body = it._paragraph(q.stimulus["passage"], q.evidence["region"])
            assert body and it.has_span([body], q.evidence["span"]), q.id


def test_every_key_is_graded_correct_and_every_trap_is_diagnosed(cart):
    for q in _rows(cart):
        assert grade(q, _right(q)).correct, q.id
        for alias in q.answer.get("aliases", []):
            assert grade(q, alias).correct, (q.id, alias)
        for trap in q.traps:
            g = grade(q, trap.answer)
            assert not g.correct and g.misconception == trap.misconception and g.why, (q.id, trap.answer)


def test_the_validators_still_reject_a_broken_gt_key(cart):
    short = next(q for q in _rows(cart) if q.id.endswith("-q10"))
    bad = _raw(short)
    bad["answer"] = {"text": "forty days", "aliases": []}
    bad["key_check"] = {"type": "text_entry", "accepted": ["forty days"]}
    assert it.validate_row(bad)
    ng = _raw(next(q for q in _rows(cart) if q.id.endswith("-q08")))
    ng["evidence"] = {**ng["evidence"], "absent": ["fare"]}           # 'fare' is in the text, so it is not absent
    ng["question"] = "Stoneford Buses will change its fare."
    ng["evidence"]["statement"] = ng["question"]
    assert any("appears in the passage" in m or "not in the statement" in m for m in it.validate_row(ng))
    info = _raw(next(q for q in _rows(cart) if q.id.endswith("-q01")))
    info["answer"] = {"choice": "A"}                                  # span lies in Text B, not Text A
    info["choices"] = dict(info["choices"])
    assert any("not inside paragraph" in m for m in it.validate_row(info))


def test_validate_test_enforces_the_gt_structure():
    t = json.loads(json.dumps(reading_gt_1.TEST))
    t["parts"][2]["paragraphs"] = t["parts"][2]["paragraphs"][:2]       # section 3 becomes too short
    msgs = it.validate_test(t, it.compile_test(reading_gt_1.TEST, set()))
    assert any("section 3" in m and "words" in m for m in msgs) and any("three sections have" in m for m in msgs)


# ------------------------------------------------------------------ the text is original

def _shingles(text: str, n: int = 8) -> set[str]:
    w = it.norm(text).split()
    return {" ".join(w[i:i + n]) for i in range(len(w) - n + 1)}


def test_gt_texts_share_no_eight_word_run_with_any_other_ielts_text_in_the_bank():
    mine = set()
    for part in reading_gt_1.TEST["parts"]:
        mine |= _shingles(" ".join(t for _, t in part["paragraphs"]))
    others = set()
    for t in ALL_TESTS:
        if t is reading_gt_1.TEST:
            continue
        for part in t["parts"]:
            others |= _shingles(" ".join(x for _, x in part["paragraphs"]) if "paragraphs" in part
                                else " ".join(x for _, x in part["turns"]))
    assert not (mine & others)


def test_no_band_or_affiliation_claim_in_the_gt_rows(cart):
    blob = json.dumps([_raw(q) for q in _rows(cart)]).casefold()
    assert not re.search(r"\bbands?\b", blob)
    assert "official ielts" not in blob and "cambridge" not in blob and "british council" not in blob


# ------------------------------------------------------------------ the simulation

def test_the_gt_exam_is_registered_with_the_verified_format():
    spec = FULL_EXAMS[EXAM]
    assert spec["exam"] == "IELTS" and spec["spec"] == ["ielts.reading.general"] and spec["total"] == "raw"
    (name, cid, areas, stream, n, secs, nav, routed, edits, tools, brk) = spec["sections"][0]
    stage = SPECS["ielts.reading.general"]["stages"][0]
    assert (n, secs // 60) == (stage["questions"], stage["minutes"]) == (40, 60)
    assert nav == "free" and not routed and "General Training" in spec["name"]
    assert "no band" in spec["coverage"]


def test_each_variant_serves_only_its_own_forms(carts):
    m = _m(carts)
    assert m.forms(EXAM) == [GT]
    academic = m.forms("ielts_reading_full")
    assert GT not in academic and len(academic) >= 2
    assert m.full_availability(EXAM)["available"] is True
    assert set(m._form_items("ielts_reading_full", academic[0])).isdisjoint(m._form_items(EXAM, GT))


def test_a_student_can_start_the_gt_test_like_an_academic_one(carts):
    m = _m(carts)
    v = m.create_full("s", EXAM, rng=random.Random(1))
    st = m._load("s", v["id"])
    items = st["sections"][0]["items"]
    assert st["sections"][0]["time_limit"] == 3600 and len(items) == 40
    assert [carts["ielts_english"].questions[i].evidence["n"] for i in items] == list(range(1, 41))
    assert {carts["ielts_english"].questions[i].evidence["test"] for i in items} == {GT}
    ac = m._load("s", m.create_full("s", "ielts_reading_full", rng=random.Random(1))["id"])
    assert GT not in {carts["ielts_english"].questions[i].evidence["test"] for i in ac["sections"][0]["items"]}


def test_raw_score_out_of_forty_by_section_and_no_band(carts):
    m = _m(carts)
    mid = m.create_full("s", EXAM, rng=random.Random(2))["id"]
    st = m._load("s", mid)
    for qid in st["sections"][0]["items"]:
        _, q = m.item(st, qid)
        m.answer("s", mid, qid, _right(q))
    m.submit_section("s", mid)
    sc = m.results("s", mid)["score"]
    assert sc["raw"]["correct"] == 40 and sc["raw"]["of"] == 40
    assert [(p["part"], p["correct"], p["of"]) for p in sc["raw"]["by_part"]] == [(1, 14, 14), (2, 13, 13), (3, 13, 13)]
    assert sc["band"] is None and sc["total"] is None and sc["band_note"] == IELTS_BAND_NOTE
    assert sc["form"] == GT


def test_wrong_and_blank_answers_do_not_score(carts):
    m = _m(carts)
    mid = m.create_full("w", EXAM, rng=random.Random(3))["id"]
    st = m._load("w", mid)
    m.answer("w", mid, st["sections"][0]["items"][0], "zzz")
    m.submit_section("w", mid)
    assert m.results("w", mid)["score"]["raw"]["correct"] == 0


def test_the_mock_list_route_offers_the_gt_test(monkeypatch):
    from fastapi.testclient import TestClient
    from prepzy_check.api import create_app
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    c = TestClient(create_app(serve_web=False, db=Store(":memory:")))
    r = c.post("/v1/auth/signup", json={"email": "gt@b.co", "password": "longpass1", "country": "US",
                                         "exam": "ielts_english", "exam_date": "2027-03-13"})
    h = {"Authorization": "Bearer " + r.json()["token"]}
    full = c.get("/v1/mocks/full", headers=h).json()
    assert full[EXAM]["available"] is True and full[EXAM]["minutes"] == 60
    assert full[EXAM]["name"] == "Full IELTS General Training Reading practice test"
    assert full[EXAM]["sections"][0]["questions"] == 40
