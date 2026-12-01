"""Final answers: found in the working and compared with the key, in every answer format."""

import pytest

from prepzy_check.answers import check_answer, find_answer, is_answer_line


@pytest.mark.parametrize("lines, letters, value", [
    (["x = 5", "Answer: B"], {"B"}, None),
    (["(C)"], {"C"}, None),
    (["Answer: A, B, D"], {"A", "B", "D"}, None),
    (["0.8P = 40", "P = 50"], set(), "50"),
    (["ans = 5/12"], set(), "5/12"),
    (["Answer: $1,200"], set(), "1200"),
    (["C = 2 pi r = 14 pi"], set(), "14*pi"),
])
def test_find_answer(lines, letters, value):
    found = find_answer(lines)
    assert set(found.letters) == letters
    if value is None:
        assert found.value is None
    else:
        import sympy as sp
        assert sp.simplify(found.value - sp.sympify(value)) == 0


def test_answer_lines_are_not_maths_but_conclusions_are():
    assert is_answer_line("Answer: C")
    assert is_answer_line("A, C")
    assert not is_answer_line("so x = 5")
    assert not is_answer_line("3x = 15")


def _status(cartridges, cartridge, qid, *lines):
    question = cartridges[cartridge].questions[qid]
    return check_answer(question, find_answer(list(lines))).status


@pytest.mark.parametrize("cartridge, qid, lines, expected", [
    ("sat_math", "sat-psd-001", ["Answer: C"], "correct"),
    ("sat_math", "sat-psd-001", ["P = 50"], "correct"),          # value of the right choice
    ("sat_math", "sat-psd-001", ["Answer: B"], "incorrect"),
    ("sat_math", "sat-psd-004", ["P = 5/12"], "correct"),         # student-produced response
    ("sat_math", "sat-psd-004", ["Answer: .4167"], "correct"),    # an accepted decimal form
    ("sat_math", "sat-psd-004", ["Answer: 0.42"], "incorrect"),
    ("sat_math", "sat-geo-003", ["C = 14 pi"], "correct"),        # a choice with π
    ("gre_quant", "gre-ari-004", ["Answer: A, B, C, D"], "correct"),   # select all
    ("gre_quant", "gre-ari-004", ["Answer: A, B, C"], "incorrect"),    # one missing
    ("gre_quant", "gre-alg-001", ["Answer: D"], "correct"),       # quantitative comparison
    ("gre_quant", "gre-alg-002", ["x = 5"], "correct"),           # numeric entry
    ("gre_quant", "gre-alg-002", ["x = 4"], "incorrect"),
    ("sat_math", "sat-alg-001", ["Answer: 15"], "incorrect"),     # 15 is 3x, not x
    ("sat_math", "sat-alg-001", ["3x = 15"], "incorrect"),        # 15 is choice D (a trap)
    ("sat_math", "sat-alg-001", ["3x + 5 = 20"], "no_answer"),    # restating the question
    ("gre_quant", "gre-geo-002", ["4k = 80"], "correct"),         # a final step that is the key
])
def test_check_answer(cartridges, cartridge, qid, lines, expected):
    assert _status(cartridges, cartridge, qid, *lines) == expected


def test_a_wrong_answer_names_its_trap(cartridges):
    question = cartridges["sat_math"].questions["sat-psd-001"]
    result = check_answer(question, find_answer(["40 + 8 = 48"]))
    assert result.status == "incorrect"
    assert question.traps[result.matched_trap].answer == "B"
