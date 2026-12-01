"""Checker v2 .15: the formaliser may call whitelisted helper functions and the integer search, code runs residue
classes, and rewriting steps are proved by chain. Every one of these only helps code PROVE something; each has a
must-still-refuse case. The model never decides a verdict."""
from __future__ import annotations

import pytest

from prepzy_check import checker_v2 as cv


def _key(model, q="x"):
    return cv.solve_model(model, q)[1]


def test_helpers_run_in_code_and_need_the_questions_numbers():
    q = "A fair six-sided die is rolled twice. What is the probability that the sum of the two rolls is 8?"
    assert _key({"target": "dice_ways(8, 2, 6)/6**2"}, q) == cv.Fraction(5, 36)
    assert _key({"target": "median(4, 7, 7, 9, 12)"}, "The numbers 4, 7, 7, 9, and 12. What is the median?") == 7
    assert _key({"target": "mode(6, 2, 6, 9, 4, 6, 1)"}, "values 6, 2, 6, 9, 4, 6 and 1: mode?") == 6
    assert _key({"target": "count_primes(1, 10)/10"}, "A spinner numbered 1 through 10: a prime?") == cv.Fraction(2, 5)
    assert _key({"target": "sum_distinct_prime_factors(84)"}, "prime factors of 84, each once") == 12
    assert _key({"target": "greatest_prime_factor(84)"}, "greatest prime factor of 84") == 7
    assert _key({"target": "count_multiples(3, 1, 8)/8"}, "a spinner 1 to 8, a multiple of 3") == cv.Fraction(1, 4)


def test_a_bare_answer_or_a_hand_count_is_still_refused():
    with pytest.raises(ValueError):
        _key({"target": "5/36"}, "A fair six-sided die is rolled twice. Sum 8?")      # 36 is not a number the question gives
    with pytest.raises(ValueError):
        _key({"target": "7"}, "The numbers 4, 7, 7, 9, and 12. What is the median?")   # the model answered
    with pytest.raises(ValueError):
        _key({"target": "mode(1, 1, 2, 2)"}, "1 1 2 2 mode")                           # two modes: no key
    with pytest.raises(ValueError):
        _key({"target": "count_primes(1, 10**9)/2"}, "numbers 1 to 2")                  # out of range


def test_helpers_are_not_available_to_a_students_line_or_a_parse():
    with pytest.raises(ValueError):
        cv._sym("median(1, 2, 3)", set())                                              # helpers=False by default
    assert cv._sym("median(1, 2, 3)", set(), helpers=True) == 2


def test_a_remainder_is_run_over_every_residue_class():
    q = "A positive integer n leaves a remainder of 3 when divided by 8. What is the remainder when n + 14 is divided by 8?"
    assert _key({"equations": ["Mod(n, 8) = 3"], "target": "Mod(n + 14, 8)"}, q) == 1
    assert _key({"equations": ["n = 7*k + 3"], "target": "Mod(5*n, 7)"}, "n = 7k + 3. remainder of 5n / 7") == 1
    # a remainder that depends on which n is allowed is not a key
    with pytest.raises(ValueError):
        _key({"equations": ["Mod(n, 7) = 3"], "target": "Mod(n, 14)"}, "n leaves 3 on division by 7; remainder by 14?")
    with pytest.raises(ValueError):
        _key({"equations": ["Mod(n, 7) = 9"], "target": "Mod(n, 7)"}, "n leaves 9 on division by 7")   # 9 is not a remainder


def test_least_and_greatest_integer_are_found_by_search():
    q = "What is the least integer value of x that satisfies both 2x - 7 < 9 and 5x + 1 >= 16?"
    s = {"search": {"variable": "x", "goal": "least", "conditions": ["2*x - 7 < 9", "5*x + 1 >= 16"]}}
    assert _key(s, q) == 3                                       # two models that both wrote ceiling(16/5) = 4 were wrong
    s2 = {"search": {"variable": "x", "goal": "greatest", "conditions": ["4*x + 7 < 31"]}}
    assert _key(s2, "greatest integer x with 4x + 7 < 31") == 5
    with pytest.raises(ValueError):                              # an unbounded set has no least value
        _key({"search": {"variable": "x", "goal": "least", "conditions": ["4*x + 7 < 31"]}}, "4x + 7 < 31")
    with pytest.raises(ValueError):                              # conditions that use none of the question's numbers
        _key({"search": {"variable": "x", "goal": "least", "conditions": ["x > 2"]}}, "x > 9, least integer")
    with pytest.raises(ValueError):
        _key({"search": "least x"}, "x")


def test_percent_forms_of_the_questions_numbers_count_as_the_questions_numbers():
    assert cv.Fraction(4, 5) in cv.question_numbers("decreased by 20%")
    with pytest.raises(ValueError):
        _key({"target": "0.37"}, "decreased by 20%")             # a bare number is still refused


def _lines(q, lines, key, ans):
    def ask(task, system, user):
        if task == "formalise":
            return {"variables": {"x": "v"}, "equations": [], "target": key}
        return {"lines": [{"relations": [], "answer": None} for _ in lines]}
    return cv.check(q, lines, ask, lambda t, s, u: ask(t, s, u))


def test_a_rewriting_step_is_proved_by_chain_and_a_changed_step_is_not():
    assert cv.read_expression("Distributing the -3: 8x - 3x + 12") is not None
    assert cv.read_inequality("Dividing both sides by 3: x < 5") == cv.read_inequality("3x < 15")
    q = "What is 8x - 3x + 12 when x = 2? (simplify first)"
    r = _lines(q, ["8x - 3x + 12", "Combining like terms: 5x + 12", "Answer: 22"], "5*2 + 12", "22")
    assert r.line_status[1] == "true" and r.transitions[1]["basis"] == "follows from earlier lines"
    bad = _lines(q, ["8x - 3x + 12", "Combining like terms: 4x + 12", "Answer: 22"], "5*2 + 12", "22")
    assert bad.line_status[1] != "true"                          # a changed expression is never proved valid
    # a flipped inequality (dividing by a negative without turning the sign) is not the same solution set
    assert cv.read_inequality("-3x < 15") != cv.read_inequality("x < -5")


def test_percent_of_pi_and_cube_roots_are_read_by_code():
    assert cv.read_line("15% of 240 = 15/100 × 240") == [(36, 36)]
    assert cv.read_line("After a 20% decrease: 100 × 0.80 = 80") == [(80, 80)]
    assert cv.read_line("2 + 3: 4 = 5") is None                          # arithmetic in a lead-in is still not read
    import sympy as sp
    rels = cv.read_line("A = π × 6²")
    assert rels and sp.simplify(rels[0][1] - 36 * sp.pi) == 0
    assert cv.read_line("27^(2/3) = (∛27)^2 = 3^2 = 9") == [(9, 9)] * 3


def test_a_correspondence_or_a_unit_change_is_never_proof_of_a_false_line():
    assert cv._unit_statement("3 parts = 18 cups") and cv._unit_statement("1 box = 12 eggs")
    assert not cv._unit_statement("4 pens + 3 pens = 8 pens") and not cv._unit_statement("Area = 3 cm × 4 cm = 12 cm")
    assert cv._angle_unit_change("120° = 2π/3") and not cv._angle_unit_change("2 + 2 = 5")

    def ask(task, system, user):
        if task == "formalise":
            return {"variables": {}, "equations": [], "target": "36/2"}
        return {"lines": [{"relations": ["3 = 18"], "answer": None}, {"relations": [], "answer": "18"}]}
    r = cv.check("Cups of paint needed for 6 parts if 36 cups are mixed in 2 batches?", ["3 parts = 18 cups", "Answer: 18"], ask,
                 lambda t, s, u: ask(t, s, u))
    assert r.line_status[0] != "false"                       # the parse said 3 = 18; the words make it a correspondence
    assert cv.read_line("5 + 5 = 11") is not None            # plain arithmetic is still judged


def test_a_second_parser_must_map_a_variable_line_the_same_way():
    q = "A recipe uses 5 cups of flour for 2 batches. How many cups of flour are used for 6 batches?"
    lines = ["total flour = 15", "Answer: 15"]

    def formal(task, system, user):
        return {"variables": {"total": "cups for 6 batches"}, "equations": ["total = 5*6/2"], "target": "total"}

    def parse1(task, system, user):
        if task == "formalise":
            return formal(task, system, user)
        return {"lines": [{"relations": ["total = 15"], "answer": None}, {"relations": [], "answer": "15"}]}

    def parse2_same(task, system, user):
        return {"lines": [{"relations": ["total = 15"], "answer": None}, {"relations": [], "answer": "15"}]}

    def parse2_other(task, system, user):
        return {"lines": [{"relations": ["total = 14"], "answer": None}, {"relations": [], "answer": "15"}]}

    def parse2_empty(task, system, user):
        return None                                           # a timeout or a malformed reply
    alone = cv.check(q, lines, parse1, parse1)
    assert alone.line_status[0] == "true" and alone.verdict == "correct"
    same = cv.check(q, lines, parse1, parse1, ask_parse2=parse2_same)
    assert same.line_status[0] == "true" and same.verdict == "correct"
    for bad in (parse2_other, parse2_empty):                  # disagreement, or no reply: nothing is proved from the mapping
        r = cv.check(q, lines, parse1, parse1, ask_parse2=bad)
        assert r.line_status[0] == "unknown" and r.verdict == "abstain" and any("second parser" in t for t in r.trace)
