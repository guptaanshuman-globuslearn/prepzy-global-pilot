"""v0.22.1 checker accuracy fixes (docs/55 R1-R5). Every case here was a wrong result before the fix."""

from __future__ import annotations

from pathlib import Path

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.checker import Checker, CheckRequest, chain_slip
from prepzy_check.exam_notation import checkable, strip_labels

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def checker():
    return Checker(load_all(ROOT / "cartridges", include_unserved=True))


def run(checker, qid, work):
    return checker.check(CheckRequest(cartridge="sat_math", question_id=qid, working_text=work))


@pytest.mark.parametrize("unit", ["degrees", "deg", "°", "^\\circ", "^{\\circ}", "%", "mph", "sq units", "cm^2",
                                  "percent", "miles"])
def test_a_unit_after_a_correct_answer_never_produces_a_proof(checker, unit):
    """D1: 3x = 135° was read as 3x = 3π/4 and 'proven' wrong while the answer matched the key."""
    r = run(checker, "sat-geo-004", f"x + 3x = 180\nx = 45\n3x = 135 {unit}")
    assert r.verdict == "correct", (unit, r.decision_trace)
    assert not r.mistakes and r.first_wrong_step is None


def test_degree_signs_inside_trigonometry_keep_the_engines_meaning():
    assert checkable("sin(30°) = 1/2") == "sin(30°) = 1/2"
    assert checkable("x = 45°") == "x = 45"
    assert checkable("x = 45 degrees") == "x = 45"


def test_lines_with_percent_are_never_checked_but_still_give_the_answer():
    assert checkable("0.25 = 25%") is None
    assert strip_labels("x = 25%") == "x = 25%"


def test_trailing_labels_are_removed_only_when_they_are_units_or_question_nouns():
    assert checkable("d = 240 miles") == "d = 240"
    assert checkable("n = 6 students", "How many students are in the class?") == "n = 6"
    assert checkable("n = 6 apples", "How many students?") == "n = 6 apples"          # not a question word
    assert checkable("y = 5 x", variables={"x", "y"}) == "y = 5 x"                     # a variable, kept
    assert checkable("A = 24 sq units") == "A = 24"


def test_a_real_mistake_with_a_unit_is_still_caught(checker):
    r = run(checker, "sat-geo-004", "x + 3x = 180\n3x = 180\nx = 60 degrees")
    assert r.verdict == "incorrect" and r.first_wrong_step.line_number == 2


@pytest.mark.parametrize("work,line", [
    ("g(-2) = (-2)^2 - 3(-2)\n= -4 + 6\n= 2", 2),
    ("(-2)^2 - 3(-2)\n= 4 + 6\n= 12", 3),
])
def test_a_wrong_value_in_an_equals_chain_is_shown_as_take_another_look(checker, work, line):
    r = run(checker, "sat-adv-003", work)
    assert r.verdict == "incorrect"
    assert r.first_wrong_step.line_number == line and r.first_wrong_step.basis == "look_again"


def test_chain_slip_never_evaluates_letters():
    assert chain_slip(["2x + 3", "= 5x"]) is None
    assert chain_slip(["7 * 8", "= 54"]) == (1, "56")
    assert chain_slip(["7 * 8", "= 56"]) is None


@pytest.mark.parametrize("qid,work", [
    ("sat-alg-004", "2x - 3 < 11\n2x < 14\nx < 7\ngreatest integer is 6"),
    ("sat-psd-004", "P(blue) = 5/(4+5+3)\n= 5/12\n≈ 0.4167"),
    ("sat-psd-004", "P(blue) = 5/12 ≈ 0.4167"),
    ("sat-geo-004", "x + 3x = 180\nx = 45\nthe larger angle is 135"),
])
def test_answers_written_as_phrases_or_approximations_are_found(checker, qid, work):
    r = run(checker, qid, work)
    assert r.verdict == "correct", r.decision_trace


def test_a_sentence_that_only_mentions_a_number_is_not_an_answer(checker):
    r = run(checker, "sat-alg-004", "2x - 3 < 11\nmaybe 3 is the answer but I am unsure")
    assert r.answer_status != "correct"
