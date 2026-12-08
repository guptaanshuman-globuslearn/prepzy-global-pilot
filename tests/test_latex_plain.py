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
