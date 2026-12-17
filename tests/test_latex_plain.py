"""Reader LaTeX shown as the plain maths a student types, before they confirm a photo check."""
import pytest

from prepzy_check.latex_plain import plain_maths


@pytest.mark.parametrize("latex, plain", [
    (r"3 x+5=20", "3x + 5 = 20"),
    (r"\frac{25}{3}", "25/3"),
    (r"x^{2}-4=0", "x^2-4 = 0"),
    (r"\sqrt{x+1}=3", "sqrt(x + 1) = 3"),
    (r"2 \times 3=6", "2 × 3 = 6"),
    (r"\left(x+1\right)^{2}", "(x + 1)^2"),
    (r"x=\frac{-b \pm \sqrt{b^{2}-4 a c}}{2 a}", "x = (-b ± sqrt(b^2-4ac))/(2a)"),
    ("sum = 5 x 18 = 90", "sum = 5 × 18 = 90"),
    (r"\text{Answer: } B", "Answer: B"),
    (r"If \frac{x}{2}=3, what is the value of x?", "If x/2=3, what is the value of x?"),
    ("A tank was 45 percent full of dye.", "A tank was 45 percent full of dye."),
])
def test_reader_latex_becomes_typed_maths(latex, plain):
    assert plain_maths(latex) == plain


def test_no_backslash_ever_survives():
    assert "\\" not in plain_maths(r"\alpha + \beta = \gamma \unknowncommand{x}")


# pilot technical notes (Dec 14, item 4): reader wrappers leaked into the editable text
@pytest.mark.parametrize("latex, plain", [
    (r"\[ x \leqslant 4 \]", "x ≤ 4"),
    (r"x \geqslant -2", "x ≥ -2"),
    (r"\( 3 x+5=20 \)", "3x + 5 = 20"),
    (r"\begin{aligned} 5 x-3 &=2 x+12 \end{aligned}", "5x-3 = 2x + 12"),
])
def test_reader_wrappers_never_reach_the_student(latex, plain):
    assert plain_maths(latex) == plain


def test_a_stack_inside_display_brackets_is_split_into_rows():
    from prepzy_check.plugins import _split_arrays
    rows = _split_arrays([{"text": r"\[ \begin{array}{l} 8 \times 8=63 \\ x=63 \end{array} \]", "confidence": .9}])
    assert [r["text"] for r in rows] == [r"8 \times 8=63", "x=63"]


def test_two_steps_sharing_a_row_stay_two_lines():
    from prepzy_check.plugins import _mathpix_rows
    box = lambda x0, y0, x1, y1: [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]  # noqa: E731
    rows = _mathpix_rows([{"text": "3x+5=20", "cnt": box(0, 0, 100, 20), "confidence": 1},
                          {"text": "3x=15", "cnt": box(120, 2, 200, 22), "confidence": 1},
                          {"text": "x", "cnt": box(0, 40, 10, 60), "confidence": 1},
                          {"text": "=5", "cnt": box(14, 40, 40, 60), "confidence": 1}])
    assert [r["text"] for r in rows] == ["3x+5=20", "3x=15", "x =5"]
