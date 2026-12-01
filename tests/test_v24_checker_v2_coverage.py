"""Checker v2 .14 (docs/59 section 4i): code-side coverage work. Every rule here adds PROOF that code runs on the
student's own text or on the question's own numbers; each has a case that must stay refused, because the 0-wrong-verdict
and 0-false-alarm bar is never traded for coverage."""
import json
from fractions import Fraction

import pytest

from prepzy_check import checker_v2 as cv


def _ask(model, parse=None):
    def ask(task, system, user):
        if task == "formalise":
            return model
        lines = json.loads(user)["lines"]
        return parse(lines) if parse else {"lines": [{"relations": []} for _ in lines]}
    return ask


# ------------------------------------------------------------------------------------------ answers
@pytest.mark.parametrize("text,value,pct", [("Answer: 25%", 25, True), ("Answer:-25%", -25, True),
                                            ("Answer: -$7", -7, False), ("Answer: 12 cups", 12, False),
                                            ("182 / 7 = 26\nAnswer: 26", 26, False),
                                            ("gcd(4, 6) = 2, so Answer: 2", 2, False)])
def test_answers_that_are_one_plain_number(text, value, pct):
    assert cv._answer_detail(text) == (Fraction(value), pct)


@pytest.mark.parametrize("text", ["Answer: 20% decrease", "Answer: 25% more", "Answer: 4 or -2", "Answer: 5% and 6%",
                                  "the answer is 3, check: 3*4 = 12", "Answer: (2, 3)"])
def test_answers_with_a_direction_in_words_or_several_values_are_not_read(text):
    assert cv._answer_detail(text)[0] is None


def test_a_percentage_never_turns_a_wrong_answer_into_a_right_one():
    ask = cv._answer_matches
    assert ask(Fraction(25), True, Fraction(1, 4), "What fraction is that?") == "match"      # 25% is 1/4
    assert ask(Fraction(25), True, Fraction(25), "What percent is that?") == "match"         # a key in percent units
    assert ask(Fraction(25), True, Fraction(25), "How many people is that?") == "unclear"    # cannot tell: abstain
    assert ask(Fraction(30), True, Fraction(1, 4), "What fraction is that?") == "mismatch"
    assert ask(Fraction(25), False, Fraction(1, 4), "") == "mismatch"                        # a plain 25 is not 1/4


Q_PCT = "A price rises from 80 to 100. By what percent does it rise?"
M_PCT = {"variables": {}, "equations": [], "target": "(100 - 80)/80*100"}


def test_a_percentage_answer_is_judged_and_a_wrong_one_is_not_called_right():
    ok = cv.check(Q_PCT, ["(100 - 80)/80 = 0.25", "Answer: 25%"], _ask(M_PCT), _ask(M_PCT))
    assert ok.verdict == "correct"
    bad = cv.check(Q_PCT, ["(100 - 80)/100 = 0.2", "Answer: 20%"], _ask(M_PCT), _ask(M_PCT))
    assert bad.verdict == "incorrect"
    unsure = cv.check("A club has 25 members. How many members does it have?", ["Answer: 25%"],
                      _ask({"variables": {}, "equations": [], "target": "25*1"}), _ask({"variables": {}, "equations": [], "target": "25*1"}))
    assert unsure.verdict == "abstain" and unsure.reason == "no_answer"


def test_a_line_with_a_percent_sign_is_never_proven_false():
    """'20/80 x 100 = 25%' is how students write a percentage; the sign may only name the unit."""
    r = cv.check(Q_PCT, ["20/80 × 100 = 25%", "Answer: 25%"], _ask(M_PCT), _ask(M_PCT))
    assert "false" not in r.line_status and r.verdict != "incorrect"      # not proven true either: no proof, no verdict
    assert r.verdict == "abstain" and r.reason == "no_proof"
    r2 = cv.check(Q_PCT, ["20/80 × 100 = 30%", "Answer: 30%"], _ask(M_PCT), _ask(M_PCT))
    assert r2.verdict == "incorrect" and r2.first_wrong_line is None        # answer proven wrong, no line built on a %


# ------------------------------------------------------------------------------------------ the question's key
def test_a_quotient_of_the_questions_own_numbers_is_a_calculation_but_a_count_is_not():
    q = "A rope is 36 feet long and is cut into pieces that are each 4 feet long. How many pieces are made?"
    assert cv.solve_model({"variables": {}, "equations": [], "target": "36/4"}, q)[1] == 9
    with pytest.raises(ValueError):                                         # 2/6: the model counted 2 outcomes itself
        cv.solve_model({"variables": {}, "equations": [], "target": "2/6"},
                       "A fair six-sided die is rolled once. What is the probability of a number greater than 4?")
    with pytest.raises(ValueError):                                         # 3/8: the 8 is not in the question
        cv.solve_model({"variables": {}, "equations": [], "target": "3/8"},
                       "A bag has 3 red and 5 blue marbles. What is the probability of red?")
    with pytest.raises(ValueError):
        cv.solve_model({"variables": {}, "equations": [], "target": "9"}, q)


def test_an_identity_is_matched_by_coefficients_only_when_the_question_says_so():
    q = "The expression 8x-3(x-4) is equivalent to bx+12, where b is a constant. What is the value of b?"
    m = {"variables": {"b": "coefficient"}, "equations": ["8*x-3*(x-4)=b*x+12"], "target": "b"}
    assert cv.solve_model(m, q)[1] == 5
    q2 = "The expression 8x-3(x-4) equals bx+12 when x = 2. What is the value of b?"   # a stated x is not an identity
    with pytest.raises(ValueError):
        cv.solve_model(m, q2)
    q3 = "The expression 2(3x-4)-(x+5) is equivalent to mx+n. What is the value of n?"
    m3 = {"variables": {}, "equations": ["2*(3*x-4)-(x+5)=m*x+n"], "target": "n"}
    assert cv.solve_model(m3, q3)[1] == -13


def test_a_negative_root_is_dropped_only_for_a_length_the_question_asks_for():
    q = "A right triangle has legs of lengths 6 and 8. What is the length of the hypotenuse?"
    m = {"variables": {"h": "hypotenuse"}, "equations": ["6**2 + 8**2 = h**2"], "target": "h"}
    assert cv.solve_model(m, q)[1] == 10
    with pytest.raises(ValueError):                                          # nothing says the answer is a length
        cv.solve_model({"variables": {"x": "n"}, "equations": ["x**2 = 4"], "target": "x"}, "If x^2 = 4, what is x?")
    with pytest.raises(ValueError):                                          # a length in the stem, not the question
        cv.solve_model({"variables": {"x": "n"}, "equations": ["x**2 = 4"], "target": "x"},
                       "A square has a side of length x and x^2 = 4. What is x plus 1?".replace("x plus 1", "the value of x"))


def test_lowercase_min_and_a_gcd_of_powers_are_read():
    q = "What is the greatest common factor of 2^5 * 3^3 and 2^3 * 3^5?"
    assert cv.solve_model({"variables": {}, "equations": [], "target": "2**min(5,3) * 3**min(3,5)"}, q)[1] == 216
    assert cv.solve_model({"variables": {}, "equations": [], "target": "gcd(2**5*3**3, 2**3*3**5)"}, q)[1] == 216
    with pytest.raises(ValueError):                                          # a tower is still refused
        cv._sym("gcd(2**5**3, 4)", set())


# ------------------------------------------------------------------------------------------ the student's own lines
def _truth(line, values=None):
    rels = cv.read_line(line)
    return None if rels is None else cv.judge_relations(rels, values or {})[0]


def test_a_name_on_the_left_and_a_lead_in_are_not_part_of_the_arithmetic():
    assert _truth("Mean = 36/5 = 7.2") == "true"
    assert _truth("Mean = 36/5 = 6") == "false"
    assert _truth("Divide by 3: 27/3 = 9") == "true"
    assert _truth("Divide by 3: 27/3 = 8") == "false"
    assert _truth("q(10) = -8 + (-2)(10 - 7) = -14") == "true"              # -8 - 6 = -14
    assert _truth("q(10) = -8 + (-2)(10 - 7) = -13") == "false"
    assert _truth("(2, 3) = 5") is None                                      # a coordinate pair is not arithmetic
    assert _truth("f(4) = 3(4) + 5") is None                                 # a name and one value: nothing to judge
    assert _truth("The least common multiple = 24") is None                  # words only: not read


def test_lcm_choose_and_congruence_are_read_exactly():
    assert _truth("LCM(8, 12) = 2^3 × 3 = 24") == "true"
    assert _truth("LCM(8, 12) = 2^3 × 3 = 25") == "false"
    assert _truth("C(5,3) = 10") == "true" and _truth("C(5,3) = 11") == "false"
    assert _truth("25 ≡ 12 (mod 13)") == "true"
    assert _truth("25 ≡ 1 (mod 13)") == "false"


def test_a_relation_with_an_unknown_letter_is_skipped_and_the_arithmetic_beside_it_is_judged():
    assert _truth("x = 12 + 5 = 17") == "true" and _truth("x = 12 + 5 = 18") == "false"
    assert _truth("n = 9k + 4") is None


def test_algebra_that_follows_from_earlier_lines_is_a_valid_step_and_a_leap_is_not():
    n, k = cv.read_line("n = 9k + 4")[0]
    prem = [(n, k)]
    assert cv.follows_from(cv.read_line("5n = 45k + 20")[0], prem)
    assert cv.follows_from(cv.read_line("5n = 9(5k + 2) + 2")[0], prem)
    assert not cv.follows_from(cv.read_line("5n = 45k + 21")[0], prem)
    assert not cv.follows_from(cv.read_line("n = 9k + 5")[0], prem)
    assert not cv.follows_from(cv.read_line("5n = 45k + 20")[0], [])            # nothing earlier: no proof
    a, b = cv.read_line("x = 1")[0], cv.read_line("x = 2")[0]
    assert not cv.follows_from(cv.read_line("y = 7")[0], [a, b])                # contradictory premises prove nothing
    two = cv.read_line("2x = 10")[0]
    assert cv.follows_from(cv.read_line("x = 5")[0], [two])
    assert not cv.follows_from(cv.read_line("x = 6")[0], [two])


Q_REM = ("When positive integer n is divided by 9, the remainder is 4. What is the remainder when 5n is divided by 9?")
M_REM = {"variables": {}, "equations": [], "target": "Mod(5*4, 9)"}


def test_a_chain_of_algebra_lines_gets_the_correct_verdict_and_a_broken_chain_does_not():
    good = ["n = 9k + 4", "5n = 45k + 20", "5n = 9(5k + 2) + 2", "Answer: 2"]
    r = cv.check(Q_REM, good, _ask(M_REM), _ask(M_REM))
    assert r.verdict == "correct"
    assert [t["basis"] for t in r.transitions][1:3] == ["follows from earlier lines"] * 2
    broken = ["n = 9k + 4", "5n = 45k + 21", "5n = 9(5k + 2) + 3", "Answer: 3"]
    r2 = cv.check(Q_REM, broken, _ask(M_REM), _ask(M_REM))
    assert r2.verdict == "incorrect" and "follows from earlier lines" not in [t["basis"] for t in r2.transitions]
    luck = ["n = 9k + 4", "5n = 45k + 21", "Answer: 2"]                           # right answer, a step that does not follow
    r3 = cv.check(Q_REM, luck, _ask(M_REM), _ask(M_REM))
    assert r3.verdict == "abstain" and r3.reason == "no_proof"


def test_no_model_output_changes_what_code_read_from_the_students_line():
    # a parse that calls the line true cannot override the student's own text, which code reads as false
    q = "What is 6 plus 7?"
    m = {"variables": {}, "equations": [], "target": "6 + 7"}
    ok = lambda lines: {"lines": [{"relations": ["6 + 7 = 13"] if "=" in ln else [], "answer": None} for ln in lines]}
    r = cv.check(q, ["6 + 7 = 14", "Answer: 14"], _ask(m, ok), _ask(m, ok))
    assert r.line_status[0] != "true" and r.verdict != "correct"


def test_a_whole_number_beside_a_quotient_that_is_not_whole_is_not_a_false_line():
    """"100/12 = 8" (groups that fit) was shown as a false line before the labelled error (corpus)."""
    assert _truth("100/12 = 8") is None and _truth("100/12 = 9") is None        # floor and ceiling: not judged
    assert _truth("100/12 = 10") == "false"                                      # a real slip is still proven false
    assert _truth("6/2 = 4") == "false"                                          # a whole quotient is exact


def test_a_digit_before_a_root_sign_is_not_guessed():
    """"(4√16)^3" is a fourth root cubed (8), not 4 x 4 cubed (4096): a true line was shown as false (corpus)."""
    assert cv.read_line("16^(3/4) = (4√16)^3") is None
    assert cv.read_line("3∛27 = 9") is None                                  # a digit before the sign is still not guessed
    assert cv.read_line("∛27 = 3") == [(3, 3)]                               # a bare cube root sign is exact (.15)
    assert _truth("√16 = 4") == "true"                                       # a bare root sign is fine


def test_a_parse_cannot_settle_a_root_index_either():
    q = "What is 16 to the power three quarters?"
    m = {"variables": {}, "equations": [], "target": "16**(3/4)"}
    parse = lambda lines: {"lines": [{"relations": ["16**(3/4) = (4*sqrt(16))**3"] if "=" in ln else []} for ln in lines]}
    r = cv.check(q, ["16^(3/4) = (4√16)^3", "Answer: 4096"], _ask(m, parse), _ask(m, parse))
    assert r.line_status[0] != "false"                       # not proven false from a guessed reading
