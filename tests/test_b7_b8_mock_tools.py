"""Release checklist B7 and B8: the on-screen tools each mock offers match the real exam, and the SAT calculator is
labelled honestly (ours is basic; the real digital SAT has a built-in Desmos graphing calculator)."""
import re
from pathlib import Path

from prepzy_check.mocks import CALCULATOR_NOTE, FORMATS, FULL_EXAMS

APP = (Path(__file__).resolve().parents[1] / "web" / "app.html").read_text(encoding="utf-8")
SAT_NOTE = "Basic calculator and a practice graphing panel; the real test has Desmos."


def _tools(cid):
    return [tuple(f[6]) for f in FORMATS[cid]]


def _full_tools(exam, cid):
    return [tuple(x[9]) for x in FULL_EXAMS[exam]["sections"] if x[1] == cid]


def test_b8_gmat_quant_has_no_calculator():
    assert _tools("gmat_quant") == [()]
    assert _full_tools("gmat_full", "gmat_quant") == [()]
    assert _tools("gmat_verbal") == [()]


def test_b8_gmat_di_has_a_calculator():
    assert _tools("gmat_di") == [("calculator",)]
    assert _full_tools("gmat_full", "gmat_di") == [("calculator",)]


def test_b8_gre_quant_has_a_basic_calculator_and_no_reference():
    assert _tools("gre_quant") == [("calculator",), ("calculator",)]
    assert _full_tools("gre_full", "gre_quant") == [("calculator",), ("calculator",)]
    assert "gre_quant" not in CALCULATOR_NOTE          # the GRE's own calculator is basic, so no caveat is needed


def test_b8_sat_math_has_calculator_and_reference_sheet():
    assert _tools("sat_math") == [("calculator", "reference")] * 2
    assert _full_tools("sat_full", "sat_math") == [("calculator", "reference")] * 2
    assert _full_tools("sat_full", "sat_rw") == [(), ()]


def test_b7_sat_calculator_note_is_honest_and_matches_the_app():
    assert CALCULATOR_NOTE["sat_math"] == SAT_NOTE
    m = re.search(r"const CALC_NOTE=\{sat_math:\"([^\"]+)\"\}", APP)
    assert m and m.group(1) == SAT_NOTE
    # claims rules: never say our calculator is the same as, equivalent to or like the official one
    assert not re.search(r"equivalent|same as|identical|just like|official calculator", SAT_NOTE, re.I)
    # the exam player no longer offers a bare "Practice calculator" for SAT without the note
    assert "calcNote?esc(calcNote)" in APP and "P.calcNote?esc(P.calcNote)" in APP


def test_b7_view_carries_the_note_for_sat_only(tmp_path):
    from prepzy_check import mocks
    src = Path(mocks.__file__).read_text(encoding="utf-8")
    assert '"calculator_note": CALCULATOR_NOTE.get(cart.id) if "calculator" in sec["tools"] else None' in src
