"""The whole flow: question -> working -> verdict -> explanation -> handoff."""

import pytest

from prepzy_check.checker import Checker, CheckRequest, NoReaderError, Policy
from prepzy_check.plugins import TranscriptReader

JACKET = "A jacket costs $40 after a 20% discount. What was its original price?"


def test_the_briefs_jacket_example_end_to_end(check):
    """The brief's example: three lines, the 20% taken of the sale price."""
    r = check("sat_math", None, "20% of 40 = 8", "40 + 8 = 48", "Answer: B", question_text=JACKET)
    assert r.question.question_id == "sat-psd-001" and r.question.matched_by == "search"
    assert r.verdict == "incorrect"
    assert r.first_wrong_step.index == 0
    assert r.first_wrong_step.error_type == "concept"
    # a trap match is not a proof, so by default it is only "take another look"
    assert r.first_wrong_step.basis == "look_again"
    assert r.explanation.corrected_step == "0.8P = 40"
    assert r.explanation.correct_answer == "C ($50)"
    assert r.question.skill == "percentages"
    assert r.doubt_solver is None          # the tutor handoff was removed with the tutor; the field stays null


def test_trap_locations_can_be_released_by_policy(cartridges):
    checker = Checker(cartridges, policy=Policy(release_trap_location=True))
    r = checker.check(CheckRequest(cartridge="sat_math", question_id="sat-psd-001",
                                   working_text="20% of 40 = 8\n40 + 8 = 48\nAnswer: B"))
    assert r.first_wrong_step.basis == "known_trap"
    assert [line.status for line in r.lines] == ["off_track", "after_error", "after_error"]


def test_correct_working(check):
    r = check("sat_math", "sat-psd-001", "0.8P = 40", "P = 40/0.8", "P = 50", "Answer: C")
    assert r.verdict == "correct"
    assert r.first_wrong_step is None and r.doubt_solver is None
    assert [line.status for line in r.lines] == ["ok", "ok", "ok", "answer"]


def test_engine_proves_a_slip_with_a_number(check):
    r = check("sat_math", "sat-alg-001", "3x + 5 = 20", "3x = 25", "x = 25/3", "Answer: C")
    assert r.verdict == "incorrect"
    step = r.first_wrong_step
    assert (step.index, step.basis, step.error_type) == (1, "proof", "slip")
    assert "x = 5" in step.evidence


def test_a_wrong_setup_is_proven_against_the_question(check):
    """The cartridge's givens (0.8*P = 40) let the engine prove the first line wrong."""
    r = check("sat_math", "sat-psd-001", "0.8P = 42", "P = 52.5")
    step = r.first_wrong_step
    assert (r.verdict, step.index, step.basis) == ("incorrect", 0, "proof")
    assert "P = 50" in step.evidence


def test_answer_key_proves_a_wrong_line_with_its_values(check):
    """No givens for this question: the key values alone prove the line wrong."""
    r = check("sat_math", "sat-geo-001", "d = 12 + 5", "d = 17", "Answer: B")
    step = r.first_wrong_step
    assert (r.verdict, step.index, step.basis) == ("incorrect", 0, "proof")
    assert step.evidence == "With d = 13, the left side is 13 but the right side is 17."


def test_function_value_from_the_key(check):
    r = check("sat_math", "sat-adv-003", "g(-2) = (-2)^2 - 3(-2)", "g(-2) = 4 - 6",
              "g(-2) = -2", "Answer: B")
    assert (r.first_wrong_step.index, r.first_wrong_step.basis) == (1, "proof")


def test_identity_question_checks_lines_for_every_x(check):
    r = check("sat_math", "sat-adv-004", "x^2 - 9 = (x - 3)^2", "Answer: A")
    assert (r.verdict, r.first_wrong_step.index, r.first_wrong_step.basis) == \
        ("incorrect", 0, "proof")
    assert "At x = 0" in r.first_wrong_step.evidence


def test_a_line_true_at_the_answer_is_never_called_wrong(check):
    """d^2 = 169 -> d = 13 drops d = -13; a length is positive and the key says 13."""
    r = check("sat_math", "sat-geo-001", "d^2 = 12^2 + 5^2", "d^2 = 169", "d = 13", "Answer: A")
    assert r.verdict == "correct"


def test_backsolving_is_valid_working(check):
    r = check("sat_math", "sat-psd-001", "50 - 0.2*50 = 40", "Answer: C")
    assert r.verdict == "correct"


def test_right_answer_with_a_wrong_step_is_still_flagged(check):
    r = check("sat_math", "sat-alg-001", "3x + 5 = 20", "3x = 16", "x = 5", "Answer: B")
    assert r.verdict == "incorrect" and r.answer_status == "correct"
    assert r.first_wrong_step.index == 1
    assert r.headline.startswith("Your final answer is right")


def test_no_answer(check):
    r = check("sat_math", "sat-alg-001", "3x + 5 = 20")
    assert r.verdict == "no_answer"


def test_question_not_in_the_cartridge_is_checked_without_a_key(check):
    r = check("sat_math", None, "2x + 4 = 10", "2x = 6", "x = 3",
              question_text="Solve 2x + 4 = 10 for the unknown number please")
    assert r.question.matched_by == "none"
    # every line proven by the engine, but with no key the final answer is not confirmed, so it is not "correct"
    assert r.verdict == "needs_review" and r.first_wrong_step is None
    assert r.headline.startswith("Every line follows") and not any(ln.status == "wrong" for ln in r.lines)
    r = check("sat_math", None, "2x + 4 = 10", "2x = 14", "x = 7",
              question_text="Solve 2x + 4 = 10 for the unknown number please")
    # Round 4: without a key a line read as false is held ("take another look"), never released as a verdict
    assert r.verdict == "needs_review" and r.first_wrong_step.index == 1
    assert r.first_wrong_step.basis == "look_again" and not r.mistakes


def test_photo_without_a_reader_is_refused(checker):
    with pytest.raises(NoReaderError):
        checker.check(CheckRequest(cartridge="sat_math", question_id="sat-psd-001",
                                   images=[b"fake-image"]))


def test_photo_through_a_reader_and_reading_confirmation(cartridges):
    reader = TranscriptReader()
    reader.register(b"page-1", [("0.8P = 40", 0.98), ("P = 40/0.8", 0.95), ("P = 50", 0.97),
                                ("Answer: C", 0.99)])
    reader.register(b"page-2", [("0.8P = 40", 0.98), ("P = 4O/0.8", 0.41), ("P = 50", 0.97)])
    checker = Checker(cartridges, reader=reader)
    ok = checker.check(CheckRequest(cartridge="sat_math", question_id="sat-psd-001",
                                    images=[b"page-1"]))
    assert ok.verdict == "correct"
    unsure = checker.check(CheckRequest(cartridge="sat_math", question_id="sat-psd-001",
                                        images=[b"page-2"]))
    assert unsure.verdict == "confirm_reading"
    assert unsure.lines_to_confirm == [1]


def test_unknown_cartridge_or_question(checker):
    with pytest.raises(ValueError):
        checker.check(CheckRequest(cartridge="no_such_exam", working_text="x = 1"))
    with pytest.raises(ValueError):
        checker.check(CheckRequest(cartridge="sat_math", question_id="nope", working_text="x"))
