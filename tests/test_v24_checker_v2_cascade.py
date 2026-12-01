"""Checker v2 .16 (R7 check): the cascade, and the code-side additions that came with it. Every addition only helps code
PROVE something (a key, a step) and has a must-still-refuse case. A model's bare answer is never a verdict and no gate moved."""
from __future__ import annotations


import pytest

from prepzy_check import checker_v2 as cv


def _key(model, q="x"):
    return cv.solve_model(model, q)[1]


# ------------------------------------------------------------------ cascade
Q = "A box has 3 red and 5 blue marbles. What is the probability a marble drawn is red?"
LINES = ["3/(3+5) = 3/8", "Answer: 3/8"]


def _formal(target):
    return lambda task, system, user: {"variables": {}, "equations": [], "target": target} if task == "formalise" else \
        {"lines": [{"relations": ["3/(3+5) = 3/8"], "answer": None}, {"relations": [], "answer": "3/8"}]}


def _counting(fn, log, name):
    def f(task, system, user):
        log.append((name, task))
        return fn(task, system, user)
    return f


def test_cascade_stops_at_the_cheap_pair_when_it_judges():
    log: list = []
    r = cv.check_cascade(Q, LINES, _counting(_formal("3/(3+5)"), log, "first"), _counting(_formal("3/(3+5)"), log, "cheap"),
                         _counting(_formal("3/(3+5)"), log, "strong"))
    assert r.verdict == "correct" and r.tier == "cheap"
    assert not [c for c in log if c[0] == "strong"]                     # the strong model was never called


def test_cascade_escalates_on_disagreement_and_the_strong_pair_needs_the_same_gates():
    log: list = []
    cheap = _counting(_formal("5/(3+5)"), log, "cheap")                  # the cheap formaliser gives another key
    r = cv.check_cascade(Q, LINES, _counting(_formal("3/(3+5)"), log, "first"), cheap, _counting(_formal("3/(3+5)"), log, "strong"))
    assert r.verdict == "correct" and r.tier == "strong"
    # the same first-formaliser and parse calls are made once, not twice
    assert sum(1 for c in log if c == ("first", "formalise")) == 1 and sum(1 for c in log if c == ("first", "parse")) == 1
    # the strong pair disagreeing too: still an abstention, never a verdict
    r2 = cv.check_cascade(Q, LINES, _formal("3/(3+5)"), _formal("5/(3+5)"), _formal("1/(3+5)"))
    assert r2.verdict == "abstain" and r2.tier == "strong" and r2.key is None


def test_cascade_dissent_option_refuses_to_overrule_the_cheap_formaliser():
    r = cv.check_cascade(Q, LINES, _formal("3/(3+5)"), _formal("5/(3+5)"), _formal("3/(3+5)"), dissent_abstains=True)
    assert r.verdict == "abstain" and r.formal_keys == ("3/8", "5/8")


def test_cascade_mapping_only_does_not_pay_for_an_abstention_the_second_model_cannot_change():
    log: list = []
    bad_lines = ["3/(3+5) = 3/8", "so it is three eighths"]            # no answer line: no_answer, whatever the models say
    r = cv.check_cascade(Q, bad_lines, _counting(_formal("3/(3+5)"), log, "first"), _counting(_formal("3/(3+5)"), log, "cheap"),
                         _counting(_formal("3/(3+5)"), log, "strong"), escalate="mapping")
    assert r.verdict == "abstain" and r.reason == "no_answer" and not [c for c in log if c[0] == "strong"]


def test_cascade_never_accepts_a_models_bare_answer():
    r = cv.check_cascade(Q, LINES, _formal("3/8"), _formal("3/8"), _formal("3/8"))     # 8 is given, but 3/8 is the answer itself
    assert r.verdict == "abstain"


# ------------------------------------------------------------------ keys code can prove
def test_remainder_period_is_the_modulus_not_the_coefficients():
    q = "The integer n leaves a remainder of 4 when divided by 7. What remainder does 3n + 5 leave when divided by 7?"
    m = {"variables": {"n": "the integer"}, "equations": ["Mod(n, 7) = 4"], "target": "Mod(3*n + 5, 7)"}
    assert _key(m, q) == 3
    with pytest.raises(ValueError):                                      # the remainder depends on the residue: still no key
        _key({"variables": {"n": ""}, "equations": ["Mod(n, 8) = 3"], "target": "Mod(n + 14, 12)"}, "remainder 3 divided by 8; n + 14 by 12")
    with pytest.raises(ValueError):                                      # a target that is not one Mod is not periodic: refused
        _key({"variables": {"n": ""}, "equations": ["Mod(n, 7) = 4"], "target": "n*Mod(n, 7)"}, q)


def test_degree_trig_and_least_prime_factor_helpers():
    assert _key({"target": "14*sind(30)"}, "angle 30 degrees, hypotenuse 14: opposite side") == 7
    assert _key({"target": "6*sqrt(3)/sind(60)"}, "angle 60 degrees, opposite 6*sqrt(3): hypotenuse") == 12
    assert _key({"target": "8*tand(45)"}, "angle 45 degrees, adjacent leg 8") == 8
    assert _key({"target": "least_prime_factor(91)"}, "smallest prime factor of 91") == 7
    with pytest.raises(ValueError):                                      # an irrational ratio can never be a key (no rounded values)
        _key({"target": "12/tand(37)"}, "angle 37 degrees, opposite 12: adjacent")


def test_count_bound_one_inside_the_given_number_is_allowed_only_inside_the_counting_helper():
    q = "How many positive integers less than 30 are prime?"
    assert _key({"target": "count_primes(1, 29)"}, q) == 10
    with pytest.raises(ValueError):
        _key({"target": "10"}, q)                                        # the answer written by the model
    with pytest.raises(ValueError):
        _key({"target": "29 - 19"}, q)                                   # arithmetic around a bound is not the helper's off-by-one


def test_prime_search_and_integer_search_run_in_code():
    q = "If p and q are distinct prime numbers such that p + q = 30 and pq is as large as possible, what is pq?"
    m = {"search": {"variables": ["p", "q"], "domain": "prime", "goal": "greatest", "objective": "p*q",
                    "conditions": ["p + q = 30", "p != q"]}}
    assert _key(m, q) == 221
    assert _key({"search": {"variables": ["p", "q"], "domain": "prime", "goal": "only", "objective": "p + q",
                            "conditions": ["p*q = 77"]}}, "The product of two distinct prime numbers is 77. What is their sum?") == 18
    assert _key({"search": {"variable": "x", "goal": "least", "conditions": ["x > 0", "divisor_count(x) = 12"]}},
                "What is the smallest positive integer that has exactly 12 positive factors?") == 60
    assert _key({"search": {"variable": "x", "goal": "least", "conditions": ["2*x - 7 < 9", "5*x + 1 >= 16"]}}, "2x - 7 < 9, 5x + 1 >= 16") == 3


def test_search_refuses_what_it_cannot_prove():
    with pytest.raises(ValueError):                                      # no end to the set
        _key({"search": {"variable": "x", "goal": "greatest", "conditions": ["x > 3"]}}, "x > 3, the greatest integer")
    with pytest.raises(ValueError):                                      # the objective takes more than one value
        _key({"search": {"variables": ["p", "q"], "domain": "prime", "goal": "only", "objective": "p*q",
                         "conditions": ["p + q = 30"]}}, "primes with p + q = 30")
    with pytest.raises(ValueError):                                      # no solution
        _key({"search": {"variables": ["p", "q"], "domain": "prime", "goal": "greatest", "objective": "p*q",
                         "conditions": ["p + q = 3"]}}, "primes with p + q = 3")
    with pytest.raises(ValueError):                                      # conditions that use none of the question's numbers
        _key({"search": {"variables": ["p", "q"], "domain": "prime", "goal": "greatest", "objective": "p*q",
                         "conditions": ["p + q = 30"]}}, "two primes with a large product")


def test_a_chain_step_with_a_quotient_of_letters_follows_from_the_students_own_line():
    import sympy as sp
    h = sp.Symbol("h", real=True)
    assert cv.follows_from((h, 10), [(sp.Rational(1, 2), 5 / h)])
    assert not cv.follows_from((h, 11), [(sp.Rational(1, 2), 5 / h)])    # a wrong step is not proved


# ------------------------------------------------------------------ reading the student's lines
def test_arithmetic_inside_a_sentence_is_proved_true_only():
    assert cv.read_embedded("The tables have 10 × 2 = 20 seats, so they cannot seat all 24 students.") == (1, 0)
    assert cv.read_embedded("4 cards + 3 cards + 5 cards = 12 cards") == (1, 0)
    assert cv.read_embedded("15 is counted twice, so favorable outcomes = 6 + 4 - 1 = 9") == (1, 0)
    # refused: a correspondence of different units, a fragment of a longer claim, a letter that is not known, a flipped unit
    assert cv.read_embedded("3 parts = 18 cups") == (0, 0)
    assert cv.read_embedded("x + 2 = 2") == (0, 0)
    assert cv.read_embedded("So 50% of 20 = 20") == (0, 1)               # the whole claim is false: never read as true
    assert cv.read_embedded("2 + 3 = 5 plus 4 = 9") == (0, 0)


def test_a_statistic_line_is_proved_against_the_questions_own_list_and_never_called_false():
    q = "What is the range of the data set 6, 11, 14, 14, 19?"
    for line in ("Largest value = 19", "Smallest value = 6", "Median = 14", "Mode = 14", "Range = 13", "14 appears 2 times"):
        assert cv.statistic_line_true(line, q)
    assert not cv.statistic_line_true("Largest value = 18", q)           # not proved (and not called false either)
    assert not cv.statistic_line_true("Median = 14", "values 1, 2, 3 and also 7, 8, 9: median?")    # two lists: no data
    assert not cv.statistic_line_true("Median = 14", "How many apples?")


def test_degree_trig_in_a_students_line_is_exact():
    rel = cv.read_line("sin(30°) = 0.5")
    assert rel and cv.judge_relations(rel, {})[0] == "true"
    rel = cv.read_line("cos 60° = 5/h")
    assert rel and cv.judge_relations(rel, {})[0] is None                # an unknown letter: not judged
    rel = cv.read_line("tan(45°) = 2")
    assert rel and cv.judge_relations(rel, {})[0] == "false"             # a trig fact that is wrong is a proof


def test_trailing_unit_words_after_the_last_number_are_dropped_in_a_line():
    assert cv.read_line("V = 3 × 9 × 8 = 216 cubic units")
    assert cv.read_expression("Area = 54 square units") == 54


def test_formaliser_prompt_names_the_new_helpers_and_the_cache_key_changed():
    for word in ("least_prime_factor", "sind(", "\"domain\": \"prime\"", "count_primes(1, 29)"):
        assert word in cv.FORMAL_SYSTEM
    assert cv.VERSION.endswith(".16")
