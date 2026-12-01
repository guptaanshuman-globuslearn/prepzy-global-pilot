"""P1 English objective-bank, key-integrity, practice and verbal-mock regressions."""
from __future__ import annotations

import copy
import json
import random
from collections import Counter
from pathlib import Path

import pytest

from engine.providers.base import ModelResponse, ModelUsage
from prepzy_check.cartridge import CartridgeError, load_all
from prepzy_check.content_audit import audit_all
from prepzy_check.english_content import draft_passage_items, validate_passage_item
from prepzy_check.practice import Practice, grade, public
from prepzy_check.db import Store
from prepzy_check.mocks import Mocks

ROOT = Path(__file__).resolve().parents[1]
ENGLISH = {"toefl_english", "sat_rw", "gre_verbal", "act_english", "gmat_verbal", "ielts_english"}


def _response(q):
    if q.answer_format in {"word_completion", "text_completion"}:
        return list(q.answer["parts"])
    if q.answer_format == "word_order":
        return list(q.answer["order"])
    if q.answer_format == "text_entry":
        return q.answer["text"]
    if q.answer_format == "matching":
        return [f"{k}:{v}" for k, v in q.answer["pairs"].items()]
    if q.answer_format == "multi_blank_choice":
        return [f"{k}:{v}" for k, v in q.answer["blanks"].items()]
    if q.answer_format == "passage_select":
        return q.answer["span_id"]
    return sorted(q.correct_choices)


def test_english_cartridges_load_with_minimum_mock_capacity():
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    assert ENGLISH <= set(carts)
    assert len(carts["toefl_english"].questions) >= 40
    assert len(carts["sat_rw"].questions) >= 54
    assert len(carts["gre_verbal"].questions) >= 30
    assert len(carts["act_english"].questions) >= 20
    assert len(carts["gmat_verbal"].questions) >= 10
    assert len(carts["ielts_english"].questions) >= 10



def test_english_cartridge_content_audit_has_no_errors_or_warnings():
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    results = audit_all(carts[cid] for cid in sorted(ENGLISH))
    assert set(results) == ENGLISH
    for cid, result in results.items():
        assert result.errors == [], (cid, result.errors)
        assert result.warnings == [], (cid, result.warnings)

def test_every_english_seed_item_grades_its_code_key():
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    checked = 0
    for cid in ENGLISH:
        for q in carts[cid].questions.values():
            assert grade(q, _response(q)).correct, (cid, q.id, q.answer_format)
            checked += 1
    assert checked >= 215


def test_gre_and_gmat_single_select_choice_counts_match_exam_formats():
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    for q in carts["gre_verbal"].questions.values():
        if q.answer_format == "multiple_choice_one":
            assert len(q.choices) == 5, q.id
    for q in carts["gmat_verbal"].questions.values():
        if q.answer_format == "multiple_choice_one":
            assert len(q.choices) == 5, q.id


def test_gre_verbal_has_three_rc_response_types_and_up_to_three_tc_blanks():
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    gre = carts["gre_verbal"].questions.values()
    assert any(q.answer_format == "multiple_choice_one" and len(q.choices) == 5 for q in gre)
    assert any(q.answer_format == "multiple_choice_multi" and len(q.choices) == 3 and
               len(q.correct_choices) >= 1 for q in gre)
    assert any(q.answer_format == "passage_select" for q in gre)
    assert any(q.answer_format == "multi_blank_choice" and len(q.answer["blanks"]) == 3 for q in gre)
    for q in gre:
        if q.task_type == "sentence_equivalence":
            assert len(q.choices) == 6 and len(q.correct_choices) == 2, q.id


def test_sat_grammar_traps_name_a_misconception_and_drill():
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    grammar = [q for q in carts["sat_rw"].questions.values()
               if q.content_area == "Standard English Conventions"]
    assert len(grammar) >= 30
    for q in grammar:
        assert q.traps, q.id
        for trap in q.traps:
            result = grade(q, trap.answer)
            assert not result.correct, (q.id, trap.answer)
            assert result.misconception == trap.misconception
            assert result.drill, (q.id, trap.misconception)


def test_passage_keys_have_exact_support_and_distractors_are_rejected():
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    passage_questions = [q for cid in ENGLISH
                         for q in carts[cid].questions.values()
                         if q.stimulus and q.stimulus.get("type") == "passage"]
    assert len(passage_questions) >= 25
    for q in passage_questions:
        raw = {"stimulus": q.stimulus, "evidence": q.evidence, "answer": q.answer,
               "choices": q.choices, "provenance": q.provenance,
               "answer_format": q.answer_format, "key_check": q.key_check, "exam": q.exam,
               "traps": [{"answer": t.answer, "why": t.why, "misconception": t.misconception}
                         for t in q.traps]}
        if q.answer_format == "multiple_choice_multi" or (q.evidence or {}).get("contract") == "entailment_v2":
            # entailment_v2 items (v1 fact-lookup items were replaced in v0.13): the contract is
            # validated here and mutated in tests/test_english_reading.py.
            from prepzy_check.english_content import validate_reading_item
            validate_reading_item(raw)
            continue
        validate_passage_item(raw)
        bad_support = copy.deepcopy(raw)
        bad_support["evidence"]["support_span"] = "not a passage span"
        with pytest.raises(ValueError):
            validate_passage_item(bad_support)
        wrong = copy.deepcopy(raw)
        correct = wrong["answer"]["choice"]
        distractor = next(k for k in wrong["choices"] if k != correct)
        # Make an incorrect claim equal to text that is actually stated in the passage.
        stated = wrong["evidence"]["fact_value"]
        wrong["choices"][distractor] = stated
        wrong["evidence"]["claims"][distractor] = stated
        with pytest.raises(ValueError):
            validate_passage_item(wrong)


def test_student_projection_never_exposes_english_answer_or_evidence():
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    for cid in ENGLISH:
        for q in carts[cid].questions.values():
            view = public(q)
            assert "answer" not in view and "evidence" not in view
            assert "key_check" not in view and "provenance" not in view
            assert "solution" not in view and "traps" not in view
            if q.stimulus:
                assert view["stimulus"] == q.stimulus


@pytest.mark.parametrize("skill", ["toefl.reading.complete_the_words", "toefl.writing.build_sentence"])
def test_typed_toefl_items_grade_through_practice_session(skill):
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    db = Store(":memory:")
    practice = Practice(db, carts)
    session = practice.start("test-student", "toefl_english", mode="skill", length=1, skill=skill)
    first = practice.next("test-student", session["session_id"], rng=random.Random(2))
    q = carts["toefl_english"].questions[first["id"]]
    result = practice.answer("test-student", session["session_id"], q.id, _response(q))
    assert result["correct"] is True


@pytest.mark.parametrize(("cartridge", "first_n", "second_n", "first_time", "second_time"), [
    ("sat_rw", 27, 27, 32 * 60, 32 * 60),
    ("gre_verbal", 12, 15, 18 * 60, 23 * 60),
])
def test_mocks_include_routed_verbal_sections(cartridge, first_n, second_n, first_time, second_time):
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    db = Store(":memory:")
    practice = Practice(db, carts)
    mocks = Mocks(db, carts, practice)
    student = f"mock-{cartridge}"
    state = mocks.create_mock(student, cartridge, rng=random.Random(41))
    assert state["section"]["n"] == first_n
    assert state["section"]["time_left"] <= first_time
    assert len(state["section"]["all_ids"]) == first_n
    for qid in list(state["section"]["all_ids"]):
        q = carts[cartridge].questions[qid]
        state = mocks.answer(student, state["id"], qid, _response(q))
    submitted = mocks.submit_section(student, state["id"])
    assert submitted["finished"] is False
    next_state = mocks.start_next(student, state["id"])
    assert next_state["section"]["n"] == second_n
    assert len(next_state["section"]["all_ids"]) == second_n
    assert next_state["section"]["time_left"] <= second_time
    assert next_state["section"]["route"] == "harder"
    # Finish the second section: verbal-only mocks have no invented exam-scale score.
    for qid in list(next_state["section"]["all_ids"]):
        q = carts[cartridge].questions[qid]
        next_state = mocks.answer(student, state["id"], qid, _response(q))
    finished = mocks.submit_section(student, state["id"])
    assert finished["finished"] is True
    assert mocks.results(student, state["id"])["score"] is None


def test_llm_passage_drafter_constructs_and_checks_choices_in_code():
    class FakeProvider:
        name = "test-provider"
        model = "pinned-test-model"

        def complete_json(self, **kwargs):
            passage = ("The field team opened the North Archive in spring. "
                       "The archive contains 240 catalogued maps, and the survey lasted "
                       "for eight weeks. Researchers checked every map before adding it "
                       "to the public index. The team recorded the date, scale, and "
                       "condition of each document. These records allow later visitors "
                       "to compare the collection across different years.")
            support = "The archive contains 240 catalogued maps"
            return ModelResponse({"passages": [{"title": "Archive Survey", "passage": passage,
                "facts": [{"label": "number of catalogued maps", "value": "240 catalogued maps",
                           "support_span": support,
                           "distractors": ["180 catalogued maps", "310 catalogued maps", "420 catalogued maps"]}]}]},
                usage=ModelUsage(provider=self.name, model=self.model))

    items = draft_passage_items(FakeProvider(), exam="sat_rw", count=1)
    assert len(items) == 1
    item = items[0]
    assert item["provenance"]["provider"] == "test-provider"
    assert len(item["choices"]) == 4
    validate_passage_item(item)


def test_bad_llm_passage_is_rejected_not_written_or_returned():
    class BadProvider:
        name = "test-provider"
        model = "pinned-test-model"

        def complete_json(self, **kwargs):
            passage = ("The field team opened the North Archive in spring. "
                       "The archive contains 240 catalogued maps, and the survey lasted "
                       "for eight weeks. Researchers checked every map before adding it "
                       "to the public index. The team recorded the date, scale, and "
                       "condition of each document. These records allow later visitors "
                       "to compare the collection across different years.")
            return ModelResponse({"passages": [{"title": "Bad", "passage": passage,
                "facts": [{"label": "map count", "value": "240 catalogued maps",
                           "support_span": "not found in passage",
                           "distractors": ["180 maps", "310 maps", "420 maps"]}]}]})

    with pytest.raises(ValueError):
        draft_passage_items(BadProvider(), exam="sat_rw", count=1)


def test_each_target_exam_has_a_declared_task_type_for_every_live_item():
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    for cid in ENGLISH:
        assert carts[cid].questions, cid
        assert all(q.task_type for q in carts[cid].questions.values()), cid
    assert {q.task_type for q in carts["gmat_verbal"].questions.values()} >= {
        "rc_main_idea", "rc_detail", "rc_inference", "rc_logical_structure", "rc_application",
        "cr_assumption", "cr_strengthen", "cr_weaken", "cr_evaluate", "cr_flaw", "cr_method", "cr_paradox"}
    assert {q.task_type for q in carts["ielts_english"].questions.values()} >= {
        "ielts_reading_multiple_choice", "ielts_true_false_not_given", "ielts_yes_no_not_given",
        "ielts_matching_information", "ielts_matching_headings", "ielts_matching_features",
        "ielts_matching_sentence_endings", "ielts_sentence_completion", "ielts_summary_completion",
        "ielts_diagram_label_completion", "ielts_short_answer", "ielts_multiple_choice_multiple_answer"}


def test_english_blueprint_is_a_live_inventory_of_every_cartridge_item():
    carts = load_all(ROOT / "cartridges", include_unserved=True)
    blueprint = json.loads((ROOT / "content" / "english_blueprint.json").read_text(encoding="utf-8"))
    exams = blueprint["exams"]
    assert {entry["cartridge_id"] for entry in exams} == ENGLISH
    assert {entry["exam"] for entry in exams} == {"SAT", "ACT", "GRE", "GMAT", "IELTS", "TOEFL iBT"}
    assert "not a claim of full exam coverage" in blueprint["policy"]
    for entry in exams:
        cart = carts[entry["cartridge_id"]]
        assert entry["item_count"] == len(cart.questions), entry["cartridge_id"]
        observed = dict(sorted(Counter(q.task_type for q in cart.questions.values()).items()))
        assert entry["banked_task_type_counts"] == observed, entry["cartridge_id"]
        assert entry["required_task_types"] and entry["known_gaps"], entry["cartridge_id"]


def test_v010_sentence_equivalence_has_clues_and_grammar_traps_explain_themselves():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "cartridges"
    se = [json.loads(x) for x in (root / "gre_verbal/generated/seed2026.jsonl").read_text().splitlines()
          if '"gre-se-' in x]
    assert se and all(len(r["question"].split(":", 1)[1].split()) >= 12 for r in se)
    grammar = [json.loads(x) for x in (root / "sat_rw/generated/seed2026.jsonl").read_text().splitlines()
               if '"sat-rw-grammar-' in x]
    for r in grammar:
        whys = [t["why"] for t in r["traps"]]
        assert len(set(whys)) == len(whys), r["id"]     # one explanation per mistake
        assert "Check the subject, clause boundary" not in " ".join(r["solution"])
