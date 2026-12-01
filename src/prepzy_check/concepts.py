"""Concept mastery: a card for every skill, a mastery level, and a remediation path.

A concept card is what a good tutor writes on the board before practice:
  key idea   the one thing to understand (written here, per skill)
  worked     a real worked example from the bank (the easiest item), with the faster method
  traps      the mistake patterns for this skill, from the mistake library and item traps
  ladder     three practice items, easy -> medium -> hard, chosen for this student

Mastery levels (from the skill's IRT ability and recent answers, never one lucky streak):
  new          fewer than 3 answers
  learning     expected success on a medium item below 60%
  practising   60-80%, or not enough recent consistency yet
  mastered     at least 80% expected, 8+ answers, and 4 of the last 5 right
  review due   mastered, but last practised more than 14 days ago (spaced retention)
"""

from __future__ import annotations

from datetime import datetime, timezone

from prepzy_check import ability, misconceptions
from prepzy_check.cartridge import Cartridge
from prepzy_check.db import Store
from prepzy_check.templates import TEMPLATES

KEY_IDEAS = {
    "linear_equations_one_variable": "Undo operations in reverse order, doing the same thing to both sides; a term that crosses the = sign changes sign.",
    "linear_equations": "Isolate the variable: collect variable terms on one side, constants on the other, then divide by the coefficient.",
    "equations_inequalities": "Treat inequalities like equations, except that multiplying or dividing by a negative number flips the sign.",
    "linear_inequalities": "Solve like an equation, flip the inequality when multiplying or dividing by a negative, and check what 'integer' or 'greatest' asks for.",
    "linear_systems": "Add or subtract the equations to eliminate one variable, or substitute; then answer the variable the question actually asks for.",
    "linear_functions": "Slope is change in y over change in x; in y = mx + b, m is the rate and b is the value when x = 0.",
    "functions": "f(a) means replace every x with a, in brackets; for f(g(x)), work from the inside out.",
    "nonlinear_functions": "Substitute carefully with brackets: (-2)^2 is 4, while -2^2 is -4.",
    "equivalent_expressions": "Expand or factor one side until it matches the other; test a simple value like x = 2 to check equivalence quickly.",
    "quadratics": "Factor to (x - p)(x - q) = 0, so x = p or x = q; check signs by expanding back.",
    "quadratic_equations": "Factor, complete the square, or use the formula; read whether the question wants a root, the sum of roots or the product.",
    "exponential_equations": "Write both sides as powers of the same base, then set the exponents equal.",
    "exponents_roots": "Same base: multiply means add exponents, divide means subtract, power of a power means multiply.",
    "percentages": "Percent of what? 20% off means you pay 80% of the original: 0.8 × original = sale price.",
    "percents": "A percent always refers to a base; find the base before computing, and use multipliers (1.15 for +15%).",
    "fractions_percents": "Convert to one form; successive percent changes multiply, they do not add.",
    "percent_change": "Percent change = change ÷ ORIGINAL × 100.",
    "ratios_rates": "Write the ratio as parts, find one part's value, then scale; for rates, work = rate × time.",
    "ratios_algebra": "A ratio a:b means a = kx and b = kx' for the same k; introduce k to turn ratios into equations.",
    "word_problems": "Name the unknown, translate each sentence into an equation, and check units before solving.",
    "center_spread": "Mean = total ÷ count, so total = mean × count; the median is the middle value once sorted.",
    "averages": "Work with totals: total = average × number of items.",
    "statistics": "Totals carry averages: adding a value changes the total, and the new mean is the new total over the new count.",
    "median_mode_range": "Sort first. Median is the middle (average the two middles if the count is even), mode the most frequent, range is max minus min.",
    "statistics_sets": "Ask what each measure is sensitive to: the mean moves with outliers, the median does not.",
    "probability": "Probability = favourable outcomes ÷ equally likely outcomes; for 'and' multiply, for exclusive 'or' add.",
    "right_triangles": "a² + b² = c² where c is opposite the right angle; spot triples like 3-4-5 and 5-12-13.",
    "triangles": "Angles sum to 180°; similar triangles have proportional sides; right triangles use a² + b² = c².",
    "trigonometry": "SOH CAH TOA: sin = opposite/hypotenuse, cos = adjacent/hypotenuse, tan = opposite/adjacent.",
    "lines_angles": "Straight angles sum to 180°, vertical angles are equal, and parallel lines make equal corresponding angles.",
    "linear_equations_two_variables": "In ax + by = c, fix one variable to find the other; the x-intercept is c/a (y = 0) and each extra unit of x changes y by -a/b.",
    "two_variable_data": "A model predicts; residual = actual - predicted. The slope is the predicted change in y for each one-unit increase in x.",
    "inference_margin_of_error": "A random sample's proportion estimates the population's: population count ≈ proportion × population size, plausibly within ± the margin of error.",
    "statistical_claims": "Generalize only to the population that was randomly sampled; claim cause only when treatments were randomly assigned.",
    "area_volume": "Scale every length by k and area scales by k², volume by k³; volume of a prism or cylinder = base area × height, a cone or pyramid is one third of that.",
    "circles": "Area = πr², circumference = 2πr; check whether you were given the radius or the diameter.",
    "quadrilaterals": "Split shapes into rectangles and triangles; area of a triangle is ½ × base × height.",
    "solids": "Volume = base area × height for prisms and cylinders; surface area adds the area of every face.",
    "integers_divisibility": "a = qb + r with 0 ≤ r < b; divisibility by a product needs every prime factor present.",
    "primes_factors": "Break numbers into primes; the count of factors comes from (exponent + 1) for each prime, multiplied.",
    "number_properties": "Test cases: positive, negative, zero, fractions and odd/even; one counterexample disproves a 'must be' claim.",
    "algebraic_comparison": "Compare by simplifying both quantities the same way; if a sign or value is unknown, try more than one case before answering.",
    "ds_algebra": "Test each statement alone first, then together; sufficient means exactly one value, not that you can solve.",
    "ds_arithmetic": "Do not compute the answer; decide whether it could be computed, and look for two different values both statements allow.",
    "conditional_reasoning": "Write each statement as an arrow. You may follow an arrow forward, or negate and reverse it (the contrapositive); never run it backwards, and never conclude anything from the front being false.",
    "conditional_translation": "The sufficient condition goes in front of the arrow: it follows 'if', 'whenever', 'provided that' and 'all'; it is the negated 'unless' clause; in 'only if' it is the first clause. 'No X are Y' is X → not Y; 'not both' only rules out the pair.",
    "necessary_sufficient": "Sufficient guarantees, necessary is required. In 'if A then B', A is sufficient for B and B is necessary for A; the reverse does not follow.",
    "argument_form": "Strip an argument to its skeleton. Valid: affirm the front, or deny the back. Invalid: affirm the back, deny the front, run a chain backwards, join links that do not meet, or turn 'not both' into 'neither'.",
}


def mastery_level(theta: float, n: int, last5: list[int], last_seen: str | None) -> str:
    p = ability.p_correct(theta, 0.0)
    if n < 3:
        return "new"
    if p >= 0.80 and n >= 8 and sum(last5[-5:]) >= 4:
        if last_seen:
            days = (datetime.now(timezone.utc) - datetime.fromisoformat(last_seen)
                    .replace(tzinfo=timezone.utc)).days
            if days > 14:
                return "review due"
        return "mastered"
    return "learning" if p < 0.60 else "practising"


class Concepts:
    def __init__(self, store: Store, cartridges: dict[str, Cartridge]) -> None:
        self.db, self.carts = store, cartridges

    def mastery(self, student: str, cartridge_id: str) -> list[dict]:
        cart = self.carts[cartridge_id]
        thetas = {r["scope"][6:]: (r["theta"], r["n"]) for r in self.db.all(
            "SELECT scope, theta, n FROM ability WHERE student=? AND scope LIKE 'skill:%'",
            (student,))}
        out = []
        for skill, meta in cart.skills.items():
            rows = self.db.all("SELECT correct, at FROM attempts WHERE student=? AND skill=? "
                               "AND cartridge=? ORDER BY id DESC LIMIT 5",
                               (student, skill, cartridge_id))
            theta, n = thetas.get(skill, (0.0, 0))
            last5 = [r["correct"] for r in reversed(rows)]
            level = mastery_level(theta, n, last5, rows[0]["at"] if rows else None)
            out.append({"skill": skill, "name": meta["name"], "area": meta["content_area"],
                        "level": level, "expected_success": round(ability.p_correct(theta, 0), 2),
                        "answers": n})
        order = {"learning": 0, "review due": 1, "practising": 2, "new": 3, "mastered": 4}
        return sorted(out, key=lambda x: (order[x["level"]], x["expected_success"]))

    def card(self, student: str, cartridge_id: str, skill: str) -> dict:
        cart = self.carts[cartridge_id]
        if skill not in cart.skills:
            raise KeyError(skill)
        from prepzy_check.reports import pulled_set
        pulled = pulled_set(self.db, cartridge_id)      # a pulled item is never the worked example
        items = [q for q in cart.questions.values() if q.skill == skill and q.id not in pulled]
        lv = {"easy": 0, "medium": 1, "hard": 2}
        items.sort(key=lambda q: (lv.get(q.difficulty or "medium", 1), q.id))
        worked = items[0] if items else None
        trap_ids = {m for t in TEMPLATES if t.cartridge == cartridge_id and t.skill == skill
                    for m in t.misconceptions}
        trap_ids |= {t.misconception for q in items[:50] for t in q.traps if t.misconception}
        traps = []
        for m_id in sorted(trap_ids):
            m = misconceptions.get(m_id)
            if m is not None:
                traps.append({"id": m.id, "name": m.name, "stage": m.stage,
                              "check": m.drill[0] if m.drill else None})
        if not traps and worked is not None:
            traps = [{"id": None, "name": t.why, "stage": None, "check": t.corrected_step}
                     for t in worked.traps][:3]
        seen = {r["item_id"] for r in self.db.all(
            "SELECT item_id FROM attempts WHERE student=? AND skill=?", (student, skill))}
        ladder = []
        for level in ("easy", "medium", "hard"):
            q = next((q for q in items if (q.difficulty or "medium") == level
                      and q.id not in seen and q is not worked), None)
            if q is not None:
                ladder.append({"id": q.id, "difficulty": level})
        level = next((m for m in self.mastery(student, cartridge_id) if m["skill"] == skill), {})
        return {"skill": skill, "name": cart.skills[skill]["name"],
                "area": cart.skills[skill]["content_area"],
                "key_idea": KEY_IDEAS.get(skill), "mastery": level,
                "worked_example": None if worked is None else {
                    "id": worked.id, "question": worked.question, "choices": worked.choices,
                    "solution": list(worked.solution), "answer": worked.display_answer(),
                    "faster_method": worked.faster_method},
                "traps": traps, "ladder": ladder}
