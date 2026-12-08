"""Round 4 Session 4.1: the checker corpus is well-formed and Checker v2 only judges what code proves."""
import json
from fractions import Fraction
from pathlib import Path

import pytest

from prepzy_check import checker_v2

ROOT = Path(__file__).resolve().parents[1]
CORPUS = ROOT / "eval" / "checker" / "corpus"


def test_corpus_rows_are_labelled_by_construction():
    rows = [json.loads(x) for p in CORPUS.glob("*.jsonl") for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    if not rows:
        pytest.skip("no corpus built")
    for r in rows:
        assert r["label"]["verdict"] in ("correct", "incorrect") and r["provenance"]["verified_by_code"] is True
        assert r["lines"] and Fraction(r["key"]) is not None
        if r["label"]["verdict"] == "incorrect":
            assert r["label"]["first_wrong_line"] >= 1


def _fake(model):
    def ask(task, system, user):
        if task == "formalise":
            return model
        lines = json.loads(user)["lines"]
        return {"lines": [{"relations": [ln] if "=" in ln and not ln.lower().startswith("answer") else [],
                           "answer": None} for ln in lines]}
    return ask


Q = "A printer prints 18 pages in 3 minutes. At that rate, how many pages does it print in 7 minutes?"
MODEL = {"variables": {"r": "rate", "p": "pages"}, "equations": ["r = 18/3", "p = r*7"], "target": "p"}


def test_v2_proves_correct_work_and_locates_a_false_line():
    ok = checker_v2.check(Q, ["18/3 = 6", "6*7 = 42", "Answer: 42"], _fake(MODEL), _fake(MODEL))
    assert ok.verdict == "correct" and ok.key == "42"
    bad = checker_v2.check(Q, ["18/3 = 6", "6*7 = 48", "Answer: 48"], _fake(MODEL), _fake(MODEL))
    assert bad.verdict == "incorrect" and bad.first_wrong_line == 2


def test_v2_abstains_when_the_two_formalisations_disagree_or_a_parse_changes_numbers():
    other = {**MODEL, "equations": ["r = 18/3", "p = r*8"]}
    r = checker_v2.check(Q, ["Answer: 42"], _fake(MODEL), _fake(other))
    assert r.verdict == "abstain" and r.reason == "could_not_map_question"

    def fixing(task, system, user):                 # a parser that silently corrects the student's arithmetic
        if task == "formalise":
            return MODEL
        return {"lines": [{"relations": ["18/3 = 6"]}, {"relations": ["6*7 = 42"]}, {"relations": []}]}
    r = checker_v2.check(Q, ["18/3 = 6", "6*7 = 48", "Answer: 42"], fixing, _fake(MODEL))
    assert r.verdict == "abstain"                    # the parse does not carry the student's 48: never "correct"


def test_v2_never_says_correct_when_the_answer_is_wrong():
    r = checker_v2.check(Q, ["18/3 = 6", "Answer: 41"], _fake(MODEL), _fake(MODEL))
    assert r.verdict == "incorrect"


def test_v2_evaluates_functions_on_values_not_symbols():
    """Found by the corpus: gcd(a, b) on SymPy symbols is 1, so a correct GCF answer was called wrong."""
    model = {"variables": {"a": "first", "b": "second"}, "equations": ["a = 84", "b = 126"], "target": "gcd(a, b)"}
    r = checker_v2.check("What is the greatest common factor of 84 and 126?", ["2*3*7 = 42", "Answer: 42"],
                         _fake(model), _fake(model))
    assert r.key == "42" and r.verdict == "correct"


def test_search_match_must_be_the_same_question():
    """Round 4 corpus finding: a different question with the same numbers was matched to a bank item and correct
    working was judged against the wrong key."""
    from prepzy_check.cartridge import load_all
    from prepzy_check.checker import Checker, CheckRequest, near_identical
    assert not near_identical("A circle has a diameter of 6. What is its area?",
                              "A circle has a radius of 6. What is the length of its diameter?")
    chk = Checker(load_all("cartridges", include_unserved=True))
    r = chk.check(CheckRequest(cartridge="sat_math",
                               question_text="A circle has a radius of 6. What is the length of its diameter?",
                               working_text="d = 2r\nd = 2*6\nd = 12"))
    assert r.verdict != "incorrect"


def test_v2_folds_gcd_and_lcm_and_refuses_a_bare_answer():
    """Corpus findings: SymPy's lcm(2, 3, 5) is 6 (the third argument is a generator), and two models once agreed on a
    wrong key by writing the answer ("3", "1+1+1+1") instead of a calculation."""
    import pytest
    from prepzy_check.checker_v2 import solve_model
    assert solve_model({"equations": [], "target": "lcm(2, 3, 5)"})[1] == 30
    assert solve_model({"equations": [], "target": "gcd(12, 18, 30)"})[1] == 6
    q = "When 210 is written as a product of prime factors, how many distinct prime factors does it have?"
    assert solve_model({"equations": [], "target": "primenu(210)"}, q)[1] == 4
    for bare in ("3", "1+1+1+1"):
        with pytest.raises(ValueError):
            solve_model({"equations": [], "target": bare}, q)


def test_checker_v2_hook_returns_proved_verdicts_and_falls_back_on_abstention():
    """The production hook: an off-bank typed question with the flag on goes to Checker v2; a v2 abstention falls back
    to v1, which holds what it cannot prove."""
    import json
    from engine.providers.base import ModelResponse
    from prepzy_check.cartridge import load_all
    from prepzy_check.checker import Checker, CheckRequest

    class Fake:
        name = "fake"

        def __init__(self, model):
            self.model = model

        def complete_json(self, *, system, prompt, images=None, max_tokens=2000):
            data = json.loads(prompt)
            if "lines" in data:
                first = data["lines"][0]                      # a faithful parse: the student's own line
                return ModelResponse({"lines": [{"relations": [first]}, {"answer": data["lines"][1][8:]}]})
            return ModelResponse({"variables": {}, "equations": [], "target": "3*7 + 4"})
    chk = Checker(load_all("cartridges", include_unserved=True))
    chk.v2_models = (Fake("a"), Fake("b"))
    q = "A club sells 3 tickets for 7 dollars each and adds a 4 dollar fee to the order. What is the total cost?"
    r = chk.check(CheckRequest(cartridge="sat_math", question_text=q, working_text="3*7 + 4 = 25\nAnswer: 25",
                               offbank_v2=True))
    assert r.verdict == "correct" and r.engine.get("checker", "").startswith("checker-v2")
    r = chk.check(CheckRequest(cartridge="sat_math", question_text=q, working_text="3*7 + 4 = 26\nAnswer: 26",
                               offbank_v2=True))
    assert r.verdict == "incorrect" and r.first_wrong_step.line_number == 1 and r.first_wrong_step.basis == "proof"
    r = chk.check(CheckRequest(cartridge="sat_math", question_text=q, working_text="3*7 + 4 = 25\nAnswer: 25"))
    assert "checker v2" not in " ".join(r.decision_trace)          # flag off: v2 is never called


def test_checker_v2_flag_is_off_by_default():
    from prepzy_check.flags import DEFAULTS
    assert DEFAULTS["checker_v2"]["on"] is False and DEFAULTS["checker_v2"]["percent"] == 0


@pytest.mark.parametrize("bank,typed", [
    ("A circle has a diameter of 6. What is its area?", "A circle has a radius of 6. What is its area?"),
    ("A square has side 5. What is its area?", "A square has side 5. What is its perimeter?"),
    ("What is the mean of 2, 4 and 9?", "What is the median of 2, 4 and 9?"),
])
def test_one_word_different_is_a_different_question(bank, typed):
    """Session 4.1 review: a 0.9 similarity cutoff accepted these pairs."""
    from prepzy_check.checker import near_identical
    assert not near_identical(bank, typed)
    assert near_identical(bank, bank.upper().replace(" ", "  "))


def test_v2_a_parse_that_drops_a_number_is_not_proof():
    """Session 4.1 review: "2x = 11 - 3" parsed as "2*x = 11" made a true line look false."""
    model = {"variables": {"x": "x"}, "equations": ["2*x + 3 = 11"], "target": "x"}

    def dropping(task, system, user):
        if task == "formalise":
            return model
        return {"lines": [{"relations": ["2*x + 3 = 11"]}, {"relations": ["2*x = 11"]}, {"relations": []}]}
    r = checker_v2.check("If 2x + 3 = 11, what is x?", ["2x + 3 = 11", "2x = 11 - 3", "Answer: 5"], dropping,
                         _fake(model))
    assert r.first_wrong_line is None and r.line_status[1] != "false"   # Task 6: code reads "2x = 11 - 3" itself (true)


def test_v2_bounds_work_before_evaluating():
    import time
    from prepzy_check.checker_v2 import _sym
    for t in ("9**9**9", "factorial(100000)", "Mod(9**9**9, 7)", "x.subs(x, 2)"):
        t0 = time.time()
        with pytest.raises(Exception):  # noqa: B017 (any refusal passes; the test checks it is quick)
            _sym(t, {"x"})
        assert time.time() - t0 < 2


def test_v2_answer_lines_are_read_strictly_and_rounding_abstains():
    from prepzy_check.checker_v2 import _answer
    assert _answer("Answer: 7") == 7 and _answer("Answer: 12,000") == 12000
    for a in ("Answer: x = 4 or x = -2", "Answer: 50%", "the answer is 3, check: 3*4 = 12", "Answer: (2, 3)"):
        assert _answer(a) is None
    r = checker_v2.check("To the nearest tenth, what is 10/3?", ["10/3 = 3.3", "Answer: 3.3"], _fake(MODEL),
                         _fake(MODEL))
    assert r.verdict == "abstain"


def test_v2_refuses_a_key_written_as_the_answer():
    from prepzy_check.checker_v2 import solve_model
    q = "A fair coin is flipped. What is the probability of heads?"
    with pytest.raises(ValueError):
        solve_model({"equations": [], "target": "Rational(1, 2)"}, q)
    with pytest.raises(ValueError):
        solve_model({"variables": {"x": "answer"}, "equations": ["x = 7"], "target": "x"}, "What is 3 + 4?")


# ---------------------------------------------------------------- Task 2b: roots and repeated numbers
def _solve(eqs, target, constraints=None, question=None, variables=None):
    from prepzy_check.checker_v2 import solve_model
    m = {"variables": variables or {}, "equations": eqs, "target": target}
    if constraints is not None:
        m["constraints"] = constraints
    return solve_model(m, question)


def test_v2_never_drops_a_root_and_abstains_when_two_values_survive():
    q = "The square of a number x is 4. What is x?"
    with pytest.raises(ValueError, match="2 values"):
        _solve(["x**2 = 4"], "x", question=q)                    # -2 is an answer too: no single key
    with pytest.raises(ValueError, match="2 values"):
        _solve(["x**2 = 9", "y = x + 1"], "y", question="x squared is 9. Find y = x + 1.")
    # a student who answers -2 is never told "wrong": the whole check abstains
    r = checker_v2.check(q, ["x^2 = 4", "x = -2", "Answer: -2"],
                         _fake({"variables": {"x": "n"}, "equations": ["x**2 = 4"], "target": "x"}),
                         _fake({"variables": {"x": "n"}, "equations": ["x**2 = 4"], "target": "x"}))
    assert r.verdict == "abstain" and r.reason == "could_not_map_question"


def test_v2_a_target_that_is_the_same_for_every_root_is_a_key():
    assert _solve(["x**2 = 4"], "x**2", question="x squared is 4. Find x squared.")[1] == 4
    assert _solve(["Abs(x) = 3"], "x**2", question="|x| = 3. What is x squared?")[1] == 9


def test_v2_a_repeated_root_is_one_value():
    assert _solve(["(x - 3)**2 = 0"], "x", question="(x - 3)^2 = 0. Find x.")[1] == 3


def test_v2_a_stated_domain_selects_the_root_and_an_unstated_one_is_refused():
    pos = "x squared is 4 and x is a positive number. What is x?"
    assert _solve(["x**2 = 4"], "x", ["x > 0"], pos)[1] == 2
    assert _solve(["x**2 = 4"], "x", ["x < 0"], "x squared is 4 and x is negative. What is x?")[1] == -2
    with pytest.raises(ValueError, match="does not state"):       # the formaliser invented the restriction
        _solve(["x**2 = 4"], "x", ["x > 0"], "The square of a number x is 4. What is x?")
    with pytest.raises(ValueError, match="2 values"):             # a restriction that leaves both roots
        _solve(["x**2 = 4"], "x", ["x != 5"], "x squared is 4, x is not 5; positive or not unknown.")
    with pytest.raises(ValueError, match="one comparison"):
        _solve(["x**2 = 4"], "x", ["0 < x < 5"], pos)
    with pytest.raises(ValueError, match="0 values"):             # nothing survives: no key
        _solve(["x**2 = 4"], "x", ["x > 5"], "x squared is 4 and x is greater than 5.")


def test_v2_absolute_value_two_roots_abstain_and_a_domain_resolves():
    with pytest.raises(ValueError, match="2 values"):
        _solve(["Abs(x - 1) = 3"], "x", question="|x - 1| = 3. Find x.")
    assert _solve(["Abs(x - 1) = 3"], "x", ["x > 0"], "|x - 1| = 3 and x is positive. Find x.")[1] == 4


def test_v2_inequalities_never_become_equations_and_max_min_are_calculations():
    for bad in ("x > 3", "x >= 3", "x <= 3", "x == 3"):
        with pytest.raises(ValueError):
            _solve([bad], "x", question="x is greater than 3.")
    assert _solve([], "Max(3, 7, 5)", question="The numbers are 3, 7 and 5; what is the greatest?")[1] == 7
    assert _solve([], "Min(3, 7, 5)", question="The numbers are 3, 7 and 5; what is the least?")[1] == 3
    assert _solve([], "5 - 6**2/4", question="Minimum of x^2 - 6x + 5 where x is real (5 and 6).")[1] == -4


def test_v2_insufficient_constraints_abstain():
    with pytest.raises(ValueError):
        _solve(["x + y = 5"], "x", question="x + y = 5. Find x.")              # y is free
    with pytest.raises(ValueError, match="left free|leaves"):
        _solve(["x + y = 5"], "x", ["y > 0"], "x + y = 5 and y is positive. Find x.")


def _parse_with(relations):
    def ask(task, system, user):
        if task == "formalise":
            return MODEL
        return {"lines": [{"relations": r, "answer": None} for r in relations]}
    return ask


def test_v2_repeated_numbers_are_counted_not_a_set():
    from prepzy_check.checker_v2 import _faithful
    n = {"x"}
    assert _faithful("2 + 2 = 4", ["2 + 2 = 4"], n, {})
    assert not _faithful("2 + 2 = 4", ["2 + 4 = 4"], n, {})          # the old set test passed this
    assert not _faithful("3 + 3 = 6", ["3 + 6 = 6"], n, {})
    assert _faithful("x = 5 and x = 5", ["x = 5", "x = 5"], n, {})
    assert not _faithful("2x + 2x = 20", ["2*x + 4*x = 20"], n, {})
    # a restated value may repeat a number; an added number is refused
    assert _faithful("90 - 68 = 22", ["90 - 68 = 22", "base_angle = 22"], {"base_angle"}, {})
    assert not _faithful("90 - 68 = 22", ["90 - 68 = 22", "base_angle = 23"], {"base_angle"}, {})
    assert not _faithful("90 - 68 = 22", ["90 - 68 = 22 = 22 + 1"], n, {})


def test_v2_equivalence_catches_a_changed_operator_sign_or_ocr_symbol():
    from prepzy_check.checker_v2 import _faithful
    n = set()
    assert not _faithful("2 × 3 = 6", ["2 + 3 = 6"], n, {})          # same numbers, operator changed
    assert not _faithful("-3 + 5 = 2", ["3 + 5 = 2"], n, {})         # a negative lost its sign
    assert not _faithful("2^3 = 8", ["2 * 3 = 8"], n, {})            # exponent read as a product
    assert not _faithful("1/2 + 1/2 = 1", ["1/2 - 1/2 = 1"], n, {})
    assert not _faithful("5 - 3 = 2", ["5 + 3 = 2"], n, {})          # OCR changed one symbol
    assert not _faithful("2*3 = 6", ["2*3 = 8"], n, {})              # a number the line lacks
    assert not _faithful("12 - 4 = 8", ["12 = 4 - 8"], n, {})        # sides moved


def test_v2_equivalence_accepts_reordering_and_formatting_variants():
    from prepzy_check.checker_v2 import _faithful
    n = set()
    assert _faithful("3 + 2 = 5", ["2 + 3 = 5"], n, {})                       # reordered terms
    assert _faithful("2 × 3 = 6", ["2*3 = 6"], n, {})
    assert _faithful("2·3 = 6", ["2*3 = 6"], n, {})
    assert _faithful("2³ = 8", ["2**3 = 8"], n, {})
    assert _faithful("2^3 = 8", ["2**3 = 8"], n, {})
    assert _faithful("12,000 / 4 = 3,000", ["12000/4 = 3000"], n, {})
    assert _faithful("(1/2)(6) = 3", ["(1/2)*6 = 3"], n, {})
    assert _faithful("1/2 + 1/3 = 5/6", ["1/2 + 1/3 = 5/6"], n, {})
    assert _faithful("−3 + 5 = 2", ["-3 + 5 = 2"], n, {})                      # unicode minus
    assert _faithful("Mean = 36/5 = 7.2", ["36/5 = 7.2"], n, {})              # words: counts only


def test_v2_a_true_line_with_repeated_numbers_is_not_shown_as_wrong():
    q = "A box holds 2 red and 2 blue pens. How many pens are in the box?"
    model = {"variables": {"p": "pens"}, "equations": ["p = 2 + 2"], "target": "p"}

    def ask(relations):
        def f(task, system, user):
            return model if task == "formalise" else {"lines": [{"relations": r} for r in relations]}
        return f
    # a parser that rewrites the true "2 + 2 = 4" as "2 + 4 = 4" gives a false relation: it must not be believed
    r = checker_v2.check(q, ["2 + 2 = 4", "Answer: 4"], ask([["2 + 4 = 4"], []]), ask([["2 + 4 = 4"], []]))
    assert r.verdict != "incorrect" and r.line_status[0] != "false"   # Task 6: code reads "2 + 2 = 4" itself (true)
    r = checker_v2.check(q, ["2 + 2 = 4", "Answer: 4"], ask([["2 + 2 = 4"], []]), ask([["2 + 2 = 4"], []]))
    assert r.verdict == "correct" and r.line_status[0] == "true"
