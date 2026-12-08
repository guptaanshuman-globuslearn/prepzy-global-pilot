"""v0.13 off-bank shape extractors: each shape must give the right key when the question is
exactly its shape, and must ABSTAIN on look-alikes (a wrong key is worse than no key)."""

from pathlib import Path

import pytest

from prepzy_check.cartridge import load_all
from prepzy_check.checker import Checker, CheckRequest
from prepzy_check.offbank import Extraction, OffBankResolver, RuleExtractor

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def hand():
    return load_all(ROOT / "cartridges", include_generated=False, include_unserved=True)


@pytest.fixture(scope="module")
def off(hand):
    return Checker(hand, resolver=OffBankResolver())


def key(hand, cart, text, extractor=None):
    resolver = OffBankResolver([extractor] if extractor else None)
    q = resolver.resolve(hand[cart], text).question
    if q is None:
        return None
    return (q.skill, q.answer.get("choice") or q.answer.get("choices") or q.answer.get("value"))


def abstains(hand, cart, text, extractor=None):
    return key(hand, cart, text, extractor) is None


# ---------------------------------------------------------------- framework
def test_only_rule_extractors_may_compute_a_key(hand):
    class Sneaky:
        def extract(self, text, cartridge):
            return Extraction([], "", "percentages", {"A": "5", "B": "7"}, value=7,
                              skill_fixed=True, source="llm")
    assert OffBankResolver([Sneaky()]).resolve(hand["sat_math"], "anything (A) 5 (B) 7"
                                               ).question is None


def test_computed_key_numbers_must_be_in_the_question(hand):
    class Inventive:
        def extract(self, text, cartridge):
            return Extraction([], "", "percentages", {"A": "5", "B": "7"}, value=7,
                              inputs=("99",), skill_fixed=True)
    r = OffBankResolver([Inventive()]).resolve(hand["sat_math"], "What is 3 + 4? (A) 5 (B) 7")
    assert r.question is None and "not in the question" in r.reason


def test_percent_change_trap_locates_the_wrong_base_line(off):
    q = ("A town's population grew from 160 to 200 thousand. What was the percent increase? "
         "(A) 40% (B) 25% (C) 125% (D) 35% (E) 20%")
    r = off.check(CheckRequest(cartridge="gre_quant", question_text=q,
                               working_text="200 - 160 = 40\n40/200 = 0.2\n0.2*100 = 20\n"
                                            "Answer: E"))
    assert r.verdict == "incorrect" and r.first_wrong_step.index == 1
    assert r.misconception == "pctchg.new_as_base"


# ---------------------------------------------------------------- ratio / reverse % / probability
def test_ratio_split(hand):
    q = ("The ratio of boys to girls in a club is 3 to 5. If there are 48 in the club, how many "
         "are boys? (A) 18 (B) 30 (C) 16 (D) 28")
    assert key(hand, "sat_math", q) == ("ratios_rates", "A")
    assert key(hand, "gmat_quant", q.replace("(D) 28", "(D) 28 (E) 20")) == ("ratios_rates", "A")


@pytest.mark.parametrize("q", [
    # a part is given, not the total
    "The ratio of boys to girls in a club is 3 to 5. If there are 30 boys in the club, how many "
    "are girls? (A) 18 (B) 50",
    # asks a difference
    "The ratio of boys to girls in a club is 3 to 5. If there are 48 in the club, how many more "
    "girls than boys are there? (A) 12 (B) 30",
    # asks a group that is not in the ratio
    "The ratio of boys to girls in a club is 3 to 5. If there are 48 in the club, how many are "
    "teachers? (A) 12 (B) 30",
    # three-part ratio
    "The ratio of boys to girls to adults in a club is 3 to 5 to 2. If there are 50 in the club, "
    "how many are boys? (A) 15 (B) 25",
    # the total does not split into whole people
    "The ratio of boys to girls in a club is 3 to 5. If there are 50 in the club, how many are "
    "boys? (A) 18.75 (B) 30",
])
def test_ratio_look_alikes_abstain(hand, q):
    assert abstains(hand, "sat_math", q)


def test_reverse_percent_after_increase(hand, off):
    q = ("After a 25% price increase, a lamp costs $50. What was the price before the increase? "
         "(A) $40 (B) $37.50 (C) $62.50 (D) $45")
    assert key(hand, "sat_math", q) == ("percentages", "A")
    r = off.check(CheckRequest(cartridge="sat_math", question_text=q,
                               working_text="25% of 50 = 12.5\n50 - 12.5 = 37.5\nAnswer: B"))
    assert r.verdict == "incorrect" and r.misconception == "pct.wrong_base"
    assert r.first_wrong_step.index == 0
    q2 = ("A camera now sells for $90, which is 50% more than it used to cost. What did it cost "
          "before? (A) $45 (B) $60 (C) $135 (D) $40")
    assert key(hand, "sat_math", q2) == ("percentages", "B")


def test_reverse_percent_look_alike_abstains(hand):
    assert abstains(hand, "sat_math", "After a 25% price increase, a lamp costs $50. What was "
                                      "the amount of the increase? (A) $10 (B) $12.50")


def test_probability_of_not_a_colour(hand, off):
    q = ("A bag holds 3 red, 5 blue and 2 green marbles. One marble is drawn at random. What is "
         "the probability that it is not blue? (A) 1/2 (B) 1/5 (C) 3/10 (D) 1")
    assert key(hand, "sat_math", q) == ("probability", "A")
    r = off.check(CheckRequest(cartridge="sat_math", question_text=q, working_text="Answer: D"))
    assert r.verdict == "incorrect" and r.misconception == "prob.part_over_part"


@pytest.mark.parametrize("q", [
    "A bag holds 3 red, 5 blue and 2 green marbles. Two marbles are drawn at random. What is the "
    "probability that both are blue? (A) 2/9 (B) 1/4",
    "A bag holds 3 red, 5 blue and 2 green marbles. One marble is drawn at random. What is the "
    "probability that it is yellow? (A) 0 (B) 1/5",
    "A bag holds 3 red, 5 blue and 3 red marbles. One marble is drawn at random. What is the "
    "probability that it is red? (A) 6/11 (B) 3/11",
])
def test_probability_look_alikes_abstain(hand, q):
    assert abstains(hand, "sat_math", q)


# ---------------------------------------------------------------- remainders
def test_remainders(hand, off):
    q = ("When the positive integer n is divided by 6, the remainder is 4. What is the "
         "remainder when n + 5 is divided by 6? (A) 9 (B) 3 (C) 1 (D) 5 (E) 4")
    assert key(hand, "gre_quant", q) == ("integers_divisibility", "B")
    assert key(hand, "gmat_quant", q) == ("number_properties", "B")
    r = off.check(CheckRequest(cartridge="gre_quant", question_text=q, working_text="Answer: A"))
    assert r.verdict == "incorrect" and r.misconception == "rem.not_reduced"
    q2 = ("When the positive integer n is divided by 6, the remainder is 4. What is the "
          "remainder when 2n is divided by 6? (A) 8 (B) 2 (C) 4 (D) 0 (E) 1")
    assert key(hand, "gre_quant", q2) == ("integers_divisibility", "B")
    # a divisor of 6 is still determined: n + 5 = 6q + 9 leaves 0 when divided by 3
    q3 = ("When the positive integer n is divided by 6, the remainder is 4. What is the "
          "remainder when n + 5 is divided by 3? (A) 0 (B) 1 (C) 2")
    assert key(hand, "gre_quant", q3) == ("integers_divisibility", "A")


@pytest.mark.parametrize("q", [
    # 4 does not divide 6: the remainder depends on n
    "When the positive integer n is divided by 6, the remainder is 4. What is the remainder when "
    "n + 5 is divided by 4? (A) 1 (B) 3",
    # impossible remainder
    "When the positive integer n is divided by 6, the remainder is 7. What is the remainder when "
    "n + 5 is divided by 6? (A) 0 (B) 1",
    # not an integer polynomial
    "When the positive integer n is divided by 6, the remainder is 4. What is the remainder when "
    "n/2 is divided by 6? (A) 2 (B) 1",
])
def test_remainder_look_alikes_abstain(hand, q):
    assert abstains(hand, "gre_quant", q)


# ---------------------------------------------------------------- Quantitative Comparison
QC = (" (A) Quantity A is greater. (B) Quantity B is greater. (C) The two quantities are equal. "
      "(D) The relationship cannot be determined from the information given.")


def test_quantitative_comparison(hand, off):
    assert key(hand, "gre_quant", "Given: 5x + 7 = 37. Quantity A: x. Quantity B: 7." + QC) \
        == ("algebraic_comparison", "B")
    assert key(hand, "gre_quant", "Given: x² = 81. Quantity A: x. Quantity B: 0." + QC) \
        == ("algebraic_comparison", "D")
    assert key(hand, "gre_quant", "Given: x > 0 and x² = 49. Quantity A: x. Quantity B: 7." + QC) \
        == ("algebraic_comparison", "C")
    assert key(hand, "gre_quant", "Given: x^2 = 16. Quantity A: x. Quantity B: -5." + QC) \
        == ("algebraic_comparison", "A")
    # the four standard choices are filled in when the student types only the stem
    assert key(hand, "gre_quant", "Given: x^2 = 16. Quantity A: x^2. Quantity B: 16.") \
        == ("algebraic_comparison", "C")
    r = off.check(CheckRequest(cartridge="gre_quant", working_text="Answer: A",
                               question_text="Given: x² = 81. Quantity A: x. Quantity B: 0." + QC))
    assert r.verdict == "incorrect" and r.misconception == "qc.assumed_positive"


@pytest.mark.parametrize("q", [
    "Given: x > 3. Quantity A: x. Quantity B: 4.",                       # infinitely many x
    "Given: x^2 = 16 and y = 2. Quantity A: x. Quantity B: y.",          # two unknowns
    "Quantity A: 3/7. Quantity B: 0.43.",                                # no unknown
    "Given: x is an integer and x^2 = 16. Quantity A: x. Quantity B: 0.",  # words in a condition
    "Given: 5x + 7 = 37. Quantity A: x. Quantity B: 7. (A) 6 (B) 7 (C) 8 (D) 9",  # not QC choices
])
def test_qc_look_alikes_abstain(hand, q):
    assert abstains(hand, "gre_quant", q)


def test_qc_never_falls_through_to_the_equation_reader(hand):
    # the equation reader would have keyed x = 6 as a numeric answer to a comparison question
    assert abstains(hand, "gre_quant", "Given: 5x + 7 = 37 for some x. Quantity A: x. Quantity "
                                       "B: 7.")


# ---------------------------------------------------------------- median / successive percent
def test_median(hand, off):
    assert key(hand, "gre_quant", "What is the median of these numbers: 7, 3, 9, 1, 12?") \
        == ("median_mode_range", "7")
    assert key(hand, "gre_quant", "What is the median of these numbers: 7, 3, 9, 1?") \
        == ("median_mode_range", "5")
    r = off.check(CheckRequest(cartridge="gre_quant", working_text="Answer: 7",
                               question_text="What is the median of these numbers: 7, 3, 9, 1?"))
    assert r.verdict == "incorrect" and r.misconception == "median.even_one_middle"


@pytest.mark.parametrize("q", [
    "What is the median of these numbers after 4 is removed: 7, 3, 9, 1?",
    "What is the mean of these numbers: 7, 3, 9, 1?",
    "What is the median of these numbers: 7, -3, 9, 1?",
    "The median of 3, x, 9 and 12 is 8. What is x?",
])
def test_median_look_alikes_abstain(hand, q):
    assert abstains(hand, "gre_quant", q)


SUCC = ("A price is increased by {u}% and the new price is then {d} by {v}%. By what percent "
        "has the original price {asked} overall?")


def test_successive_percent(hand, off):
    signed = " (Use a negative number for a decrease.)"
    q = SUCC.format(u=25, d="decreased", v=20, asked="changed") + signed
    assert key(hand, "gre_quant", q) == ("fractions_percents", "0")
    q = SUCC.format(u=20, d="decreased", v=20, asked="changed") + signed
    assert key(hand, "gre_quant", q) == ("fractions_percents", "-4")
    assert key(hand, "gre_quant", SUCC.format(u=10, d="decreased", v=10, asked="decreased")) \
        == ("fractions_percents", "1")
    assert key(hand, "gre_quant", SUCC.format(u=10, d="increased", v=10, asked="increased")) \
        == ("fractions_percents", "21")
    r = off.check(CheckRequest(cartridge="gre_quant", working_text="Answer: 0",
                               question_text=SUCC.format(u=20, d="decreased", v=20,
                                                         asked="changed") + signed))
    assert r.verdict == "incorrect" and r.misconception == "pct.added_successive"


@pytest.mark.parametrize("q", [
    # a decrease with no sign convention and no choices
    SUCC.format(u=10, d="decreased", v=10, asked="changed"),
    # asks for an increase but the price fell
    SUCC.format(u=10, d="decreased", v=10, asked="increased"),
    "A price is increased by 10% and the new price is then decreased by $10. By what percent has "
    "the original price changed overall?",
    "A price is increased by 10% and a different price is then decreased by 10%. By what percent "
    "has the original price changed overall?",
])
def test_successive_look_alikes_abstain(hand, q):
    assert abstains(hand, "gre_quant", q)


# ---------------------------------------------------------------- circles / trig
def test_circle_area_and_circumference(hand, off):
    assert key(hand, "sat_math", "A circle has a radius of 6. What is its area? (A) 12π (B) 36π "
                                 "(C) 144π (D) 6π") == ("circles", "B")
    assert key(hand, "sat_math", "A circle has a radius of 6. What is its circumference? (A) 12π "
                                 "(B) 36π (C) 144π (D) 6π") == ("circles", "A")
    q = ("A circular garden is 14 metres across. What is its area, in square metres? (A) 49π "
         "(B) 196π (C) 14π (D) 98π (E) 7π")
    assert key(hand, "gre_quant", q) == ("circles", "A")
    r = off.check(CheckRequest(cartridge="gre_quant", question_text=q, working_text="Answer: B"))
    assert r.verdict == "incorrect" and r.misconception == "circle.diameter_as_radius"
    q = ("The diameter of a round table top is 10 inches. What is its area, in square inches? "
         "(A) 25π (B) 100π (C) 10π (D) 50π")
    assert key(hand, "sat_math", q) == ("circles", "A")


@pytest.mark.parametrize("q", [
    "A semicircle has a radius of 6. What is its area? (A) 18π (B) 36π",
    "A circle has a diameter of 12. What is the area of the square inscribed in it? (A) 72 (B) 36π",
    "A circle has a diameter of 12. What is its area to the nearest whole number? (A) 113 (B) 36π",
    "A circle has a diameter of 12 and a radius of 6. What is its area? (A) 36π (B) 144π",
    "A circle has an area of 36π. What is its radius? (A) 6 (B) 36",
    "A circle has a radius of 6. What is its area?",          # an irrational key needs choices
    "Round the area of a circle with radius 6 to the nearest tenth. (A) 113.1 (B) 36π",
])
def test_circle_look_alikes_abstain(hand, q):
    assert abstains(hand, "sat_math", q)


def test_right_triangle_trig(hand, off):
    q = ("In right triangle ABC, angle C is the right angle, BC = 5, AC = 12 and AB = 13. What is "
         "sin A? (A) 5/13 (B) 12/13 (C) 5/12 (D) 13/5")
    assert key(hand, "sat_math", q) == ("trigonometry", "A")
    assert key(hand, "sat_math", q.replace("sin A", "cos A")) == ("trigonometry", "B")
    r = off.check(CheckRequest(cartridge="sat_math", question_text=q, working_text="Answer: B"))
    assert r.verdict == "incorrect" and r.misconception == "trig.adjacent_over_hyp"
    q2 = ("In right triangle ABC, angle B is the right angle, BC = 5, AC = 13. What is tan A? "
          "(A) 5/12 (B) 12/5 (C) 5/13 (D) 13/5")
    assert key(hand, "sat_math", q2) == ("trigonometry", "A")


@pytest.mark.parametrize("q", [
    # sides that are not a right triangle
    "In right triangle ABC, angle C is the right angle, BC = 5, AC = 12 and AB = 14. What is "
    "sin A? (A) 5/14 (B) 12/14",
    # asks about the right angle itself
    "In triangle ABC, angle C is the right angle, BC = 5, AC = 12 and AB = 13. What is sin C? "
    "(A) 1 (B) 0",
    # a side that is not a side of the triangle
    "In right triangle ABC, angle C is the right angle, BD = 5, AC = 12 and AB = 13. What is "
    "sin A? (A) 5/13 (B) 12/13",
])
def test_trig_look_alikes_abstain(hand, q):
    assert abstains(hand, "sat_math", q)


# ---------------------------------------------------------------- functions
def test_function_composition_and_evaluation(hand, off):
    q = "If f(x) = 2x + 1 and g(x) = x^2 - 3, what is g(f(2))? (A) 22 (B) 3 (C) 25 (D) 2"
    assert key(hand, "sat_math", q) == ("nonlinear_functions", "A")
    r = off.check(CheckRequest(cartridge="sat_math", question_text=q, working_text="Answer: B"))
    assert r.verdict == "incorrect" and r.misconception == "func.composed_backwards"
    assert key(hand, "sat_math", "If f(x) = 3x² − 2x + 1, what is f(−2)? (A) 17 (B) 9 (C) 7 "
                                 "(D) 13") == ("nonlinear_functions", "A")


@pytest.mark.parametrize("q", [
    "If f(x) = 2x + 1 and g(x) = x^2 - 3, what is f(g(x))? (A) 2x^2 - 5 (B) 4x^2",
    "If f(x) = 2x + 1 and g(x) = x^2 - 3, what is h(2)? (A) 2 (B) 5",
    "If f(x) = ax + 1 and f(2) = 7, what is a? (A) 3 (B) 4",
    "If f(x) = 2x + 1 and f(x) = 3x, what is f(2)? (A) 5 (B) 6",
    "If f(x) = 1/x, what is f(0)? (A) 0 (B) 1",
])
def test_function_look_alikes_abstain(hand, q):
    assert abstains(hand, "sat_math", q)


# ---------------------------------------------------------------- slope / integer inequality
def test_slope_through_two_points(hand, off):
    q = ("A line passes through the points (1, 2) and (4, 11). What is its slope? (A) 3 (B) 1/3 "
         "(C) -3 (D) 9")
    assert key(hand, "sat_math", q) == ("linear_functions", "A")
    r = off.check(CheckRequest(cartridge="sat_math", question_text=q, working_text="Answer: B"))
    assert r.verdict == "incorrect" and r.misconception == "slope.inverted"
    assert key(hand, "sat_math", "A line passes through the points (−2, 5) and (2, −3). What is "
                                 "its slope? (A) 2 (B) -2 (C) -1/2 (D) 8") == ("linear_functions",
                                                                              "B")


@pytest.mark.parametrize("q", [
    "A line passes through the points (1, 2) and (1, 11). What is its slope? (A) 0 (B) 9",
    "A line passes through the points (1, 2) and (4, 11). What is the slope of a line "
    "perpendicular to it? (A) -1/3 (B) 3",
    "A line passes through the points (1, 2) and (4, 11). What is its y-intercept? (A) -1 (B) 3",
])
def test_slope_look_alikes_abstain(hand, q):
    assert abstains(hand, "sat_math", q)


def test_smallest_and_greatest_integer(hand, off):
    q = "What is the smallest integer x that satisfies 3x − 4 > 11? (A) 5 (B) 6 (C) 4 (D) 7"
    assert key(hand, "sat_math", q) == ("linear_inequalities", "B")
    r = off.check(CheckRequest(cartridge="sat_math", question_text=q, working_text="Answer: A"))
    assert r.verdict == "incorrect" and r.misconception == "ineq.boundary_included"
    assert key(hand, "sat_math", q.replace(">", ">=")) == ("linear_inequalities", "A")
    assert key(hand, "sat_math", "What is the greatest integer x that satisfies -2x + 3 > 10? "
                                 "(A) -4 (B) -3 (C) -5 (D) 4") == ("linear_inequalities", "A")


@pytest.mark.parametrize("q", [
    "What is the smallest integer x that satisfies -2x + 3 > 10? (A) -4 (B) -3",   # unbounded
    "What is the smallest positive integer x that satisfies 3x - 4 > 11? (A) 5 (B) 6",
    "What is the smallest integer x that satisfies x^2 > 10? (A) 4 (B) -3",
    "What is the smallest integer x that satisfies 3x - 4 = 11? (A) 5 (B) 6",
    "What is the smallest integer x that satisfies -3 < 2x + 1 < 9? (A) -1 (B) -2",
])
def test_inequality_look_alikes_abstain(hand, q):
    assert abstains(hand, "sat_math", q)


# ---------------------------------------------------------------- factors multi-select
def test_factor_multi_select(hand, off):
    q = ("Which of the following are factors of 36? Select all that apply. (A) 4 (B) 72 (C) 9 "
         "(D) 5 (E) 12")
    assert key(hand, "gre_quant", q) == ("primes_factors", ["A", "C", "E"])
    r = off.check(CheckRequest(cartridge="gre_quant", question_text=q,
                               working_text="Answer: A, C, E"))
    assert r.verdict == "correct"
    r = off.check(CheckRequest(cartridge="gre_quant", question_text=q, working_text="Answer: A, C"))
    assert r.verdict == "incorrect"


@pytest.mark.parametrize("q", [
    "Which of the following are prime factors of 36? Select all that apply. (A) 2 (B) 3 (C) 9",
    "Which of the following are factors of 36? Select all that apply. (A) 4 (B) x (C) 9",
    "Which of the following are factors of 35? Select all that apply. (A) 4 (B) 6 (C) 9",
    "Which of the following is a factor of 36? (A) 5 (B) 7 (C) 9 (D) 11",
])
def test_factor_look_alikes_abstain(hand, q):
    assert abstains(hand, "gre_quant", q)


# ---------------------------------------------------------------- sum / product of roots
def test_root_sums_are_on_by_default(hand):
    q = "What is the sum of the solutions of x² − 5x + 6 = 0?"
    assert key(hand, "gre_quant", q) == ("quadratic_equations", "5")
    assert abstains(hand, "gre_quant", q, RuleExtractor(root_sums=False))
    assert key(hand, "gre_quant", "What is the product of the roots of 2x^2 - 6x - 8 = 0?") \
        == ("quadratic_equations", "-4")
    # sum vs product of the same equation, non-integer roots, a factored left side, choices
    assert key(hand, "gre_quant", "What is the sum of the solutions of 2x^2 - 3x - 2 = 0?") \
        == ("quadratic_equations", "3/2")
    assert key(hand, "gre_quant", "What is the product of the solutions of 2x^2 - 3x - 2 = 0?") \
        == ("quadratic_equations", "-1")
    assert key(hand, "gre_quant", "What is the sum of the solutions of x^2 - x - 1 = 0?") \
        == ("quadratic_equations", "1")
    assert key(hand, "gre_quant", "What is the product of the solutions of x(x - 3) = 4?") \
        == ("quadratic_equations", "-4")
    assert key(hand, "gre_quant", "What is the sum of the solutions of x^2 - 5x + 6 = 0? (A) 5 "
                                  "(B) -5 (C) 6 (D) 1 (E) 3") == ("quadratic_equations", "A")


@pytest.mark.parametrize("q", [
    "What is the sum of the solutions of x^2 - 6x + 9 = 0?",      # repeated root
    "What is the sum of the solutions of x^2 + 1 = 0?",           # no real roots
    "What is the sum of the solutions of x^3 - x = 0?",           # not a quadratic
    "What is the sum of the solutions of x^2 - y = 0?",           # two letters
    "What is the sum of the solutions of x^2 + 4x + 4 = 0?",      # repeated root (-2 or -4?)
    "What is the sum of the positive solutions of x^2 - 5x - 6 = 0?",   # a subset of roots
    "What is the sum of the squares of the solutions of x^2 - 5x + 6 = 0?",
    "What is the sum of the solutions of x^2 - 5x + 6 = 0 and x > 2?",  # extra condition
    "What is the sum of the solutions of |x - 2| = 3?",
])
def test_root_sum_look_alikes_abstain(hand, q):
    assert abstains(hand, "gre_quant", q)


def test_pythagorean_templates_have_enough_variety():
    from prepzy_check.templates import TRIPLES, generate
    assert all(a * a + b * b == c * c and c <= 150 for a, b, c in TRIPLES)
    assert len(TRIPLES) == 178 and (3, 4, 5) in TRIPLES and (4, 3, 5) in TRIPLES
    items, _ = generate("sat_math", per_template=150, seed=1)
    assert sum(i["template"] == "sat_math:pyth" for i in items) == 150


def test_choosing_a_root_is_not_called_a_mistake(off):
    # v0.13 benchmark: the bank item sat-adv-001 has no key values, and the transition audit
    # proved "x = 7" after "(x - 7)(x + 2) = 0" wrong for a correct student.
    r = off.check(CheckRequest(cartridge="sat_math",
                               question_text="What is the positive solution to x^2 - 5x - 14 = 0?",
                               working_text="x^2 - 5x - 14 = 0\n(x - 7)(x + 2) = 0\nx = 7\n"
                                            "Answer: 7"))
    assert r.verdict == "correct" and not r.mistakes
    # a value that is NOT a root is still a proven mistake
    r = off.check(CheckRequest(cartridge="sat_math",
                               question_text="What is the positive solution to x^2 - 5x - 14 = 0?",
                               working_text="x^2 - 5x - 14 = 0\n(x - 7)(x + 2) = 0\nx = 5\n"
                                            "Answer: 5"))
    assert r.verdict == "incorrect"


def test_sat_advanced_math_templates_have_enough_variety():
    from prepzy_check.templates import generate
    items, cases = generate("sat_math", per_template=150, seed=1)
    clean = [c for c in cases if c.content_area == "Advanced Math"
             and c.kind in ("clean", "shortcut")]
    assert len(clean) >= 300


# ---------------------------------------------------------------- agreement with code-built keys
COVERED = {"sat_math:markup", "sat_math:ratio", "sat_math:prob", "sat_math:slope",
           "sat_math:ineq", "sat_math:circle", "sat_math:trig", "gre_quant:qc",
           "gre_quant:factors", "gre_quant:rem", "gre_quant:median", "gre_quant:succ",
           "gre_quant:circle", "gmat_quant:rem", "gmat_quant:ratio"}


def test_extracted_keys_agree_with_template_keys(hand):
    """Templates compute their keys independently of the extractors: on every covered shape
    the off-bank key must equal the template key, and the extractor must not abstain."""
    from prepzy_check.benchmark import _question_text
    from prepzy_check.templates import generate
    items, _ = generate(per_template=12, seed=29)
    resolver = OffBankResolver()
    checked = 0
    for item in items:
        if item["template"] not in COVERED:
            continue
        cart = item["template"].split(":")[0]
        q = resolver.resolve(hand[cart], _question_text(item)).question
        assert q is not None, item["question"]
        assert q.skill == item["skill"], item["question"]
        assert q.answer == item["answer"], (item["question"], q.answer, item["answer"])
        checked += 1
    assert checked >= 12 * len(COVERED) - 30


def test_unknown_exponent_is_attributed_to_exponents(hand):
    assert key(hand, "gmat_quant", "If (x^2)^4 × x^4 = x^p, what is p? (A) 13 (B) 32 (C) 8 "
                                   "(D) 10 (E) 12") == ("exponents_roots", "E")
    # an ordinary quadratic is still a quadratic
    assert key(hand, "sat_math", "What is the positive solution to x^2 - 4x - 21 = 0?") == (
        "quadratics", "7")


def test_a_solved_value_with_a_free_symbol_abstains_instead_of_raising(hand):
    """R7 baseline: _verify raised TypeError ('Cannot convert expression to float') when the givens left the unknown in
    terms of another symbol. The resolver must abstain (no key, never a verdict) and say why."""
    class Loose:
        def extract(self, text, cartridge):
            return Extraction(["x = y + 2"], "x", "linear_equations")
    res = OffBankResolver([Loose()]).resolve(hand["sat_math"], "Solve x = y + 2 for x, given the number 2.")
    assert res.question is None
