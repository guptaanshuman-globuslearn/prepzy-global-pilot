"""Cartridges load, validate, and find the right question."""

import json

import pytest

from prepzy_check.cartridge import CartridgeError, load_cartridge


def test_both_cartridges_load_and_cover_every_area_and_format(cartridges):
    assert set(cartridges) == {"sat_math", "gre_quant", "gmat_quant", "gmat_di", "act_math",
                               "toefl_english", "sat_rw", "gre_verbal", "act_english", "gmat_verbal", "ielts_english", "lsat",
                               "act_science"}
    for cartridge in cartridges.values():
        areas = {q.content_area for q in cartridge.questions.values()}
        formats = {q.answer_format for q in cartridge.questions.values()}
        assert areas == set(cartridge.content_areas)
        assert formats == set(cartridge.answer_formats)


def test_exact_question_text_is_found(cartridges):
    for cartridge in cartridges.values():
        for question in cartridge.questions.values():
            match = cartridge.best_match(question.question)
            twins = [x for x in cartridge.questions.values() if x.question == question.question]
            if len(twins) > 1:          # identical wording (the figure differs): never matched to the wrong key
                assert match is None or match[0].id == question.id, question.id
                continue
            assert match is not None and match[0].id == question.id, question.id


def test_paraphrased_question_is_found(cartridges):
    match = cartridges["sat_math"].best_match("jacket $40 after 20% discount, original price?")
    assert match is not None and match[0].id == "sat-psd-001"


def test_unrelated_text_is_not_matched(cartridges):
    assert cartridges["sat_math"].best_match("Name the capital of France") is None


def _write(tmp_path, manifest, questions):
    (tmp_path / "cartridge.json").write_text(json.dumps(manifest), encoding="utf-8")
    (tmp_path / "questions.jsonl").write_text(
        "\n".join(json.dumps(q) for q in questions), encoding="utf-8")


MANIFEST = {"id": "t", "name": "T", "exam": "SAT", "version": "1", "content_areas": ["Algebra"],
            "answer_formats": ["multiple_choice"],
            "skills": {"lin": {"name": "Linear", "content_area": "Algebra"}}}
QUESTION = {"id": "q1", "content_area": "Algebra", "skill": "lin",
            "answer_format": "multiple_choice", "question": "x + 1 = 2?",
            "choices": {"A": "1", "B": "2"}, "answer": {"choice": "A"}, "solution": ["x = 1"]}


def test_a_valid_cartridge_loads(tmp_path):
    _write(tmp_path, MANIFEST, [QUESTION])
    assert list(load_cartridge(tmp_path, include_unserved=True).questions) == ["q1"]


@pytest.mark.parametrize("change, message", [
    ({"skill": "missing"}, "skill"),
    ({"answer": {"choice": "E"}}, "not among the choices"),
    ({"answer_format": "essay"}, "unknown answer_format"),
    ({"content_area": "Geometry"}, "content_area"),
])
def test_a_broken_question_is_rejected_with_a_clear_message(tmp_path, change, message):
    _write(tmp_path, MANIFEST, [{**QUESTION, **change}])
    with pytest.raises(CartridgeError, match=message):
        load_cartridge(tmp_path, include_unserved=True)
