"""v0.22.1 maths coverage: every SAT Math, GRE Quant and GMAT Quant skill gets at least two template families.

Why (docs/learning-engine/01_CURRENT_ARCHITECTURE.md section 4): the learning loop needs, for each skill,
fresh twins that set the student's trap AND a different template family for the transfer check. Before this
module 8 skills had no generator at all (no fresh question could be served) and most had only one (the transfer
check fell back to any hand-written item). Every builder here computes its key and every distractor from the
parameters, names the misconception behind each distractor, and is checked at runtime by the twin generator
(the key must grade correct and each trap must grade to its misconception) and by
tests/test_v22_math_coverage.py over many seeds.

A builder takes `letters` (a choice alphabet) or None (a numeric answer), so one family serves SAT (4 choices or
student-produced response), GRE (5 choices or numeric entry) and GMAT (5 choices).
"""

from __future__ import annotations

import math
from fractions import Fraction

from prepzy_check import misconceptions as mc
from prepzy_check.templates import LETTERS_GRE, LETTERS_SAT, TEMPLATES, TRIPLES, Template, _choices, _mean, num
from prepzy_check.templates_more import QC, _distinct, _mc_item, _value_item, median, probability, ratio, work

M = mc.Misconception
NEW = [
    M("lin.both_sides_sign", "linear_equations_one_variable", "slip", "Moved the x-term across = without changing its sign",
      "{c1}x moved to the left side must become −{c1}x: {a1}x − {c1}x = {a}x, not {a_plus_c}x.",
      "{a}x = {d} − {b} = {c_minus_b}", ("When {c1}x moves across =, what sign does it take?",)),
    M("line.intercept_sign", "linear_functions", "slip", "Added m·x instead of subtracting it to find the intercept",
      "From y = mx + b, b = y − mx = {y1} − ({m})({x1}).", "b = {y1} − ({m})({x1}) = {ans}",
      ("Rearrange y = mx + b for b. What do you do with mx?",)),
    M("ineq.flip_forgotten", "linear_inequalities", "concept", "Did not reverse the inequality after dividing by a negative",
      "Dividing both sides by −{a} reverses the sign: x < {k}, not x > {k}.", "x < {k}, so the greatest integer is {ans}",
      ("What happens to < or > when you divide by a negative number?",)),
    M("ineq.strict_boundary_kept", "linear_inequalities", "concept", "Kept the boundary of a strict inequality",
      "x < {k} does not include {k}; the greatest integer is {ans}.", "x < {k}, so x = {ans}",
      ("Is the boundary value allowed by < ?",)),
    M("quad.vertex_sign", "quadratics", "slip", "Took the wrong sign for the vertex",
      "For y = x² + bx + c the vertex is at x = −b/2 = {ans}.", "x = −({B})/2 = {ans}",
      ("Where is the vertex of (x − h)²? Is h the number after the minus sign?",)),
    M("quad.vertex_forgot_two", "quadratics", "slip", "Used −b instead of −b/(2a) for the vertex",
      "The vertex is at x = −b/(2a); with a = 1 divide −b by 2.", "x = −({B})/2 = {ans}",
      ("What is the formula for the x-coordinate of the vertex?",)),
    M("expeq.shift_ignored", "exponential_equations", "strategy", "Matched the exponent but did not finish solving for x",
      "{rhs} = {g}^{n}, so x + {k} = {n}; x itself is {n} − {k}.", "x = {n} − {k} = {x}",
      ("Once the bases match, what equation do the exponents give you?",)),
    M("rate.additive", "ratios_rates", "concept", "Added instead of scaling a constant rate",
      "A constant rate scales by multiplying: {d1} in {t1} hours is {u} per hour.", "{u} × {t2} = {ans}",
      ("How much is made in one hour?",)),
    M("rate.inverted", "ratios_rates", "concept", "Set up the proportion upside down",
      "Amount ÷ time must stay the same: {d1}/{t1} = x/{t2}.", "x = {d1} × {t2}/{t1} = {ans}",
      ("Which quantity grows when the time grows?",)),
    M("prob.wrong_denominator", "probability", "concept", "Divided by everyone instead of the given group",
      "'Given that the student takes {given}' limits the outcomes to those {b} students.", "{c}/{b}",
      ("Who is in the group the question has already chosen from?",)),
    M("prob.used_other_group", "probability", "misread", "Divided by the wrong condition group",
      "The condition is {given} ({b} students), not {other} ({a} students).", "{c}/{b}",
      ("Which group does 'given that' name?",)),
    M("tri.long_leg_for_hyp", "right_triangles", "concept", "Used the long leg of a 30-60-90 triangle as the hypotenuse",
      "In a 30-60-90 triangle the hypotenuse is twice the short leg; s√3 is the long leg.", "hypotenuse = 2 × {s} = {ans}",
      ("Which side is opposite the 30° angle, and how does the hypotenuse compare to it?",)),
    M("tri.used_45", "right_triangles", "concept", "Used the 45-45-90 ratio for a 30-60-90 triangle",
      "s√2 belongs to a 45-45-90 triangle; with a 30° angle the hypotenuse is 2s.", "hypotenuse = 2 × {s} = {ans}",
      ("Which special triangle has angles 30°, 60° and 90°?",)),
    M("trig.cos_gave_sin", "trigonometry", "concept", "Gave sine when the question asked for cosine",
      "cos A = adjacent/hypotenuse = {b}/{c}; opposite/hypotenuse is sine.", "cos A = {b}/{c}",
      ("Which leg touches angle A?",)),
    M("trig.cos_gave_tan", "trigonometry", "concept", "Gave tangent when the question asked for cosine",
      "cos divides by the hypotenuse; opposite/adjacent is tangent.", "cos A = {b}/{c}",
      ("CAH: cosine is adjacent over what?",)),
    M("arc.used_area", "circles", "concept", "Used the area formula for an arc length",
      "Arc length is a fraction of the circumference 2πr; πr² gives a sector's area.", "{theta}/360 × 2π × {r} = {ans}",
      ("Is an arc a length or an area?",)),
    M("arc.forgot_fraction", "circles", "strategy", "Gave the whole circumference",
      "Only {theta}° of the 360° is subtended, so take {theta}/360 of 2πr.", "{theta}/360 × 2π × {r} = {ans}",
      ("What fraction of the full circle is the arc?",)),
    M("angle.assumed_equal", "lines_angles", "concept", "Treated supplementary angles as equal",
      "Same-side interior angles add to 180°; they are equal only when both are 90°.", "180 − {a} = {ans}",
      ("Do the two angles look equal, or do they make a straight line together?",)),
    M("angle.complement_for_supplement", "lines_angles", "concept", "Used 90° instead of 180°",
      "Angles on a straight line (or same-side interior angles) add to 180°, not 90°.", "180 − {a} = {ans}",
      ("What do angles on a straight line add up to?",)),
    M("angle.sum_360", "lines_angles", "concept", "Used 360° for the angles of a triangle",
      "A triangle's angles add to 180°; 360° is a quadrilateral.", "180 − {x} − {y} = {ans}",
      ("How many degrees are in a triangle?",)),
    M("angle.subtracted_one", "lines_angles", "slip", "Subtracted only one of the known angles",
      "Both known angles come off 180°: {x} and {y}.", "180 − {x} − {y} = {ans}",
      ("How many angles are already known?",)),
    M("pctof.added_percents", "fractions_percents", "concept", "Added the percents instead of applying one to the other",
      "{x}% of {y}% of {z} multiplies: {x}/100 × {y}/100 × {z}.", "{xf} × {yf} × {z} = {ans}",
      ("What is 50% of 50%?",)),
    M("lcm.used_product", "integers", "concept", "Multiplied the numbers instead of finding the least common multiple",
      "{a} × {b} is a common multiple, but they share the factor {g}, so a smaller one exists.", "{a} × {b}/{g} = {ans}",
      ("Is {a} × {b} the SMALLEST number both divide?",)),
    M("lcm.used_gcd", "integers", "concept", "Gave the greatest common factor instead of the least common multiple",
      "{g} divides both numbers; the question asks for a number both divide.", "{a} × {b}/{g} = {ans}",
      ("Divisible BY both, or a divisor OF both?",)),
    M("pf.largest_divisor", "primes_factors", "concept", "Gave the largest factor, which is not prime",
      "{wrong} divides {n} but is not prime ({wrong} = {wrong_f}).", "{n} = {fact}: greatest prime factor {ans}",
      ("Is your answer itself prime?",)),
    M("avg.gave_new_mean", "averages", "misread", "Gave the new average instead of the added number",
      "{B} is the new average; the question asks for the number that was added.", "{n1} × {B} − {n} × {A} = {ans}",
      ("What does the question ask you to find?",)),
    M("avg.old_count", "averages", "slip", "Used the old count for the new total",
      "After adding a number there are {n1} numbers, so the new total is {n1} × {B}.", "{n1} × {B} − {n} × {A} = {ans}",
      ("How many numbers are there after one is added?",)),
    M("range.unsorted_ends", "statistics", "slip", "Used the first and last numbers of the unsorted list",
      "Range is the greatest value minus the least value: {hi} − {lo}.", "{hi} − {lo} = {ans}",
      ("Which value is the greatest, and which is the least?",)),
    M("range.gave_max", "statistics", "misread", "Gave the greatest value instead of the range",
      "Range is a difference: greatest − least = {hi} − {lo}.", "{hi} − {lo} = {ans}",
      ("Range measures spread. What do you subtract?",)),
    M("rect.half_perimeter", "quadrilaterals", "slip", "Added one length and one width only",
      "A rectangle has two lengths and two widths: 2 × ({l} + {w}).", "2 × ({l} + {w}) = {ans}",
      ("How many sides does the perimeter go around?",)),
    M("trap.forgot_half", "quadrilaterals", "slip", "Forgot the ½ in the trapezoid area formula",
      "A trapezoid's area is the AVERAGE base times the height: ({b1} + {b2})/2 × {h}.", "({b1} + {b2})/2 × {h} = {ans}",
      ("Two copies of a trapezoid make what shape?",)),
    M("sets.overlap_not_subtracted", "sets", "concept", "Counted the overlap twice",
      "The {c} in both groups are counted in {a} and again in {b}; subtract them once.", "{a} + {b} − {c} = {ans}",
      ("Who is counted in both lists?",)),
    M("sets.overlap_subtracted_twice", "sets", "slip", "Subtracted the overlap twice",
      "The overlap is counted twice in {a} + {b}, so subtract it once, not twice.", "{a} + {b} − {c} = {ans}",
      ("How many times is the overlap counted in {a} + {b}?",)),
    M("sets.neither_double_count", "sets", "concept", "Ignored the overlap when finding 'neither'",
      "In at least one: {a} + {b} − {c} = {u}; neither = {t} − {u}.", "{t} − {u} = {ans}",
      ("Were the {c} in both groups subtracted twice from {t}?",)),
    M("sets.gave_union", "sets", "misread", "Gave the number in at least one group",
      "{u} are in at least one group; the question asks for those in neither.", "{t} − {u} = {ans}",
      ("Does the question ask for 'at least one' or 'neither'?",)),
    M("speed.averaged_speeds", "rates", "concept", "Averaged the two speeds",
      "More time is spent at the slower speed; average speed = total distance ÷ total time.",
      "2 × {v1} × {v2}/({v1} + {v2}) = {ans}", ("Which leg of the trip takes longer?",)),
    M("di.part_over_other", "data_interpretation", "concept", "Divided by the rest instead of the total",
      "A share of the total divides by the total ({t}), not by the other categories ({rest}).", "{part}/{t} × 100 = {ans}%",
      ("What is the whole here?",)),
]
for m in NEW:
    mc.LIBRARY.setdefault(m.id, m)
mc.STAGE.update({"lin.both_sides_sign": "compute", "line.intercept_sign": "compute", "expeq.shift_ignored": "answer",
                 "prob.used_other_group": "read", "avg.gave_new_mean": "read", "range.gave_max": "read",
                 "sets.gave_union": "read", "rect.half_perimeter": "compute", "trap.forgot_half": "compute"})


def _item(rng, letters, q, key, traps, fillers, p, solution, faster=None, prefix=""):
    """A multiple-choice item when `letters` is given, a numeric-answer item otherwise."""
    if letters:
        return _mc_item(rng, letters, q, key, traps, fillers, p, solution, faster, prefix)
    return _value_item(q, key, traps, p, solution, faster)


def _with(built, givens: list[str], key_values: dict, aliases: dict | None = None):
    """Attach the maths the checker needs to prove a student's line right or wrong (givens + key values)."""
    item, cases = built
    key_values = {k: (int(v) if Fraction(v).denominator == 1 else float(v)) for k, v in key_values.items()}
    item.update(givens=givens, key_values=key_values)
    if aliases:
        item["aliases"] = aliases
    return item, cases


def _custom_trap(m_id: str, answer: str, why: str, corrected: str) -> dict:
    """A trap whose explanation is written for this item (the misconception id still names the error)."""
    return {"answer": answer, "error_type": mc.LIBRARY[m_id].error_type, "why": why, "corrected_step": corrected,
            "trap_values": [], "misconception": m_id}


def _frac(f: Fraction) -> str:
    return str(f.numerator) if f.denominator == 1 else f"{f.numerator}/{f.denominator}"


def to_mc(letters, value_builder):
    """Serve a numeric-answer family as multiple choice: the key and every trap become options."""
    def build(rng):
        item, cases = value_builder(rng)
        key = str(item["answer"]["value"])
        vals = [key] + [str(t["answer"]) for t in item["traps"]]
        k = Fraction(key)
        choices, at = _choices(rng, vals, letters, [num(k + 1), num(k + 2), num(2 * k), num(k - 1)])
        item = dict(item, choices=choices, answer={"choice": at[key]})
        item["traps"] = [dict(t, answer=at[str(t["answer"])]) for t in item["traps"] if str(t["answer"]) in at]
        item["solution"] = [s for s in item["solution"] if not s.startswith("Answer:")] + [f"Answer: {at[key]}"]
        cases = [("clean", [f"Answer: {at[key]}"], None, None)] + \
                [("flawed", [f"Answer: {t['answer']}"], 0, t["misconception"]) for t in item["traps"]]
        return item, cases
    return build


# ---------------------------------------------------------------------- algebra
def lin_both_sides(letters):
    def build(rng):
        while True:
            a, c = rng.randint(3, 9), rng.randint(1, 7)
            if a > c + 1:
                break
        x, b = rng.randint(2, 12), rng.randint(1, 15)
        d = (a - c) * x + b
        p = {"a": a - c, "c_minus_b": d - b, "x": x, "a1": a, "c1": c, "b": b, "d": d,
             "a_plus_c": a + c}
        q = rng.choice(["If {a1}x + {b} = {c1}x + {d}, what is the value of x?",
                        "What value of x satisfies {a1}x + {b} = {c1}x + {d}?"]).format(**p)
        traps = [("lin.stopped_early", num(d - b))]
        wrong = Fraction(d - b, a + c)
        if wrong.denominator == 1:
            traps.append(("lin.both_sides_sign", num(wrong)))
        item, cases = _item(rng, letters, q, num(x), traps, [num(x + 1), num(2 * x), num(x + 2)], p,
                            [f"{a}x − {c}x + {b} = {d}", f"{a - c}x = {d - b}", f"x = {x}"],
                            f"Try the choices: {a}({x}) + {b} = {c}({x}) + {d}.")
        item.update(givens=[f"{a}*x + {b} = {c}*x + {d}"], key_values={"x": x})
        return item, cases
    return build


def line_intercept(letters):
    def build(rng):
        m = rng.choice([-5, -4, -3, -2, 2, 3, 4, 5])
        x1, y1 = rng.choice([-4, -3, -2, 2, 3, 4, 5]), rng.randint(-9, 12)
        b = y1 - m * x1
        p = {"m": m, "x1": x1, "y1": y1, "ans": b}
        q = (f"A line in the xy-plane has slope {m} and passes through the point ({x1}, {y1}). "
             f"What is the y-coordinate of the line's y-intercept?")
        return _with(_item(rng, letters, q, num(b), [("line.intercept_sign", num(y1 + m * x1))],
                     [num(b + 1), num(b - 1), num(m), num(y1)], p,
                     [f"y = {m}x + b through ({x1}, {y1})", f"{y1} = ({m})({x1}) + b", f"b = {b}"]),
                     [f"{y1} = {m}*({x1}) + b"], {"b": b})
    return build


def inequality_negative(letters):
    def build(rng):
        a, k = rng.randint(2, 6), rng.randint(2, 9)
        c = rng.randint(-10, 10)
        b = c + a * k
        p = {"a": a, "k": k, "ans": k - 1}
        q = f"What is the greatest integer x that satisfies {b} − {a}x > {c}?"
        return _item(rng, letters, q, num(k - 1),
                     [("ineq.flip_forgotten", num(k + 1)), ("ineq.strict_boundary_kept", num(k))],
                     [num(k - 2), num(-k), num(k + 2)], p,
                     [f"−{a}x > {c} − {b} = {c - b}", f"x < {k} (divide by −{a}: the sign flips)",
                      f"greatest integer: {k - 1}"])
    return build


def vertex(letters):
    def build(rng):
        h = rng.choice([-6, -5, -4, -3, -2, 2, 3, 4, 5, 6, 7])
        C = rng.randint(-9, 12)
        B = -2 * h
        p = {"B": B, "ans": h}
        poly = f"x² {'+' if B > 0 else '−'} {abs(B)}x {'+' if C >= 0 else '−'} {abs(C)}"
        q = f"What is the x-coordinate of the vertex of the parabola y = {poly}?"
        return _item(rng, letters, q, num(h), [("quad.vertex_sign", num(-h)), ("quad.vertex_forgot_two", num(-B))],
                     [num(C), num(h + 1), num(h * h)], p,
                     [f"x = −b/(2a) = −({B})/2", f"x = {h}"], "Complete the square: (x − h)².")
    return build


def exp_equation(letters):
    def build(rng):
        g = rng.choice([2, 3, 5])
        n = rng.randint(3, {2: 7, 3: 5, 5: 4}[g])
        k = rng.randint(1, n - 1)
        x = n - k
        p = {"g": g, "n": n, "k": k, "x": x, "rhs": g ** n}
        q = f"If {g}^(x + {k}) = {g ** n}, what is the value of x?"
        traps = [("expeq.shift_ignored", num(n)), ("exp.added_offset", num(n + k))]
        return _with(_item(rng, letters, q, num(x), traps, [num(x + 1), num(g ** n // g), num(2 * x + 1)], p,
                           [f"{g ** n} = {g}^{n}", f"x + {k} = {n}", f"x = {x}"]), [f"x + {k} = {n}"], {"x": x})
    return build


def systems_tickets(letters):
    def build(rng):
        while True:
            pa, pc = rng.choice([(12, 8), (15, 10), (9, 5), (20, 12), (14, 9), (11, 6)])
            x, y = rng.randint(10, 60), rng.randint(10, 60)
            if x != y:
                break
        n, R = x + y, pa * x + pc * y
        p = {"s": n, "y": y, "x": x}
        q = (f"A theater sold {n} tickets for a total of ${R}. Adult tickets cost ${pa} and child tickets "
             f"cost ${pc}. How many adult tickets were sold?")
        item, cases = _item(rng, letters, q, num(x), [("sys.solved_other_variable", num(y))],
                            [num(x + 5), num(n // 2), num(x - 3)], p,
                            [f"a + c = {n}", f"{pa}a + {pc}c = {R}", f"{pa}a + {pc}({n} − a) = {R}",
                             f"{pa - pc}a = {R - pc * n}", f"a = {x}"])
        item.update(givens=[f"a + c = {n}", f"{pa}*a + {pc}*c = {R}"], key_values={"a": x})
        return item, cases
    return build


def rate_scale(letters):
    def build(rng):
        while True:
            t1, u, t2 = rng.randint(2, 6), rng.randint(3, 15), rng.randint(3, 12)
            if t2 != t1:
                break
        d1, ans = u * t1, u * t2
        p = {"d1": d1, "t1": t1, "t2": t2, "u": u, "ans": ans}
        what = rng.choice([("machine", "parts"), ("printer", "pages"), ("baker", "loaves")])
        q = f"A {what[0]} makes {d1} {what[1]} in {t1} hours. At this rate, how many {what[1]} does it make in {t2} hours?"
        traps = [("rate.additive", num(d1 + t2 - t1))]
        inv = Fraction(d1 * t1, t2)
        if inv.denominator == 1:
            traps.append(("rate.inverted", num(inv)))
        return _with(_item(rng, letters, q, num(ans), traps, [num(ans + u), num(d1 * t2), num(ans - u)], p,
                           [f"{d1}/{t1} = {u} per hour", f"{u} × {t2} = {ans}"], "Unit rate first."),
                     [f"{d1}/{t1} = n/{t2}"], {"n": ans})
    return build


def avg_added(letters):
    def build(rng):
        n, A = rng.randint(4, 9), rng.randint(10, 40)
        while True:
            B = A + rng.choice([-3, -2, -1, 1, 2, 3, 4])
            ans = (n + 1) * B - n * A
            if ans > 0 and ans not in (B, A):
                break
        p = {"n": n, "n1": n + 1, "A": A, "B": B, "ans": ans}
        q = (f"The average of {n} numbers is {A}. When one more number is added, the average of the {n + 1} "
             f"numbers is {B}. What number was added?")
        return _with(_item(rng, letters, q, num(ans), [("avg.gave_new_mean", num(B)), ("avg.old_count", num(n * B - n * A))],
                           [num(ans + n), num(ans - 1), num(A)], p,
                           [f"Old total = {n} × {A} = {n * A}", f"New total = {n + 1} × {B} = {(n + 1) * B}",
                            f"Added number = {(n + 1) * B} − {n * A} = {ans}"]),
                     [f"({n}*{A} + x)/{n + 1} = {B}"], {"x": ans})
    return build


def range_of(letters):
    def build(rng):
        while True:
            vals = rng.sample(range(3, 60), rng.randint(6, 8))
            hi, lo = max(vals), min(vals)
            ends = vals[-1] - vals[0]
            if vals[0] != lo and vals[-1] != hi and ends > 0 and ends != hi - lo:
                break
        p = {"hi": hi, "lo": lo, "ans": hi - lo}
        q = f"What is the range of these numbers: {', '.join(map(str, vals))}?"
        return _item(rng, letters, q, num(hi - lo), [("range.unsorted_ends", num(ends)), ("range.gave_max", num(hi))],
                     [num(hi - lo + 1), num(lo), num(hi + lo)], p, [f"greatest {hi}, least {lo}", f"{hi} − {lo} = {hi - lo}"])
    return build


# ---------------------------------------------------------------------- arithmetic, sets, rates
def percent_of_percent(letters):
    def build(rng):
        while True:
            x, y = rng.sample([10, 20, 25, 40, 50, 60, 75], 2)
            z = rng.choice([200, 400, 600, 800, 1000, 1200, 2000])
            ans = Fraction(x * y * z, 10000)
            wrong = Fraction((x + y) * z, 100)
            if ans.denominator == 1 and wrong.denominator == 1 and ans != wrong:
                break
        p = {"x": x, "y": y, "z": z, "xf": num(Fraction(x, 100)), "yf": num(Fraction(y, 100)), "ans": num(ans)}
        q = f"What is {x}% of {y}% of {z}?"
        return _with(_item(rng, letters, q, num(ans), [("pctof.added_percents", num(wrong))],
                           [num(ans * 2), num(Fraction(y * z, 100)), num(ans + 10)], p,
                           [f"{y}% of {z} = {num(Fraction(y * z, 100))}", f"{x}% of that = {num(ans)}"]),
                     [f"n = {x}/100*{y}/100*{z}"], {"n": ans})
    return build


def lcm_of(letters):
    def build(rng):
        while True:
            g = rng.choice([2, 3, 4, 5, 6])
            m1, m2 = rng.sample([2, 3, 5, 7], 2)
            a, b = g * m1, g * m2
            if math.gcd(a, b) == g:
                break
        ans = a * b // g
        p = {"a": a, "b": b, "g": g, "ans": ans}
        q = f"What is the least positive integer that is divisible by both {a} and {b}?"
        return _item(rng, letters, q, num(ans), [("lcm.used_product", num(a * b)), ("lcm.used_gcd", num(g))],
                     [num(ans * 2), num(a + b), num(max(a, b))], p,
                     [f"gcd({a}, {b}) = {g}", f"lcm = {a} × {b}/{g} = {ans}"])
    return build


def greatest_prime_factor(letters):
    def build(rng):
        while True:
            big = rng.choice([7, 11, 13, 17, 19, 23])
            i, j = rng.randint(1, 3), rng.randint(0, 2)
            n = 2 ** i * 3 ** j * big
            if n > 30:
                break
        wrong = n // 2
        fact = " × ".join(["2"] * i + ["3"] * j + [str(big)])
        wrong_f = " × ".join(["2"] * (i - 1) + ["3"] * j + [str(big)])
        p = {"n": n, "ans": big, "wrong": wrong, "wrong_f": wrong_f, "fact": fact}
        q = f"What is the greatest prime factor of {n}?"
        return _item(rng, letters, q, num(big), [("pf.largest_divisor", num(wrong))],
                     [num(2), num(3), num(big + 2), num(big * 2)], p, [f"{n} = {fact}", f"greatest prime: {big}"])
    return build


def qc_square_of_sum(rng):
    v = rng.choice("xyabmn")
    k = rng.randint(2, 9)
    q = f"Given: {v} > 0. Quantity A: ({v} + {k})². Quantity B: {v}² + {k * k}."
    p = {"first": f"{v}²", "outer": f"{k}{v}", "inner": f"{k}{v}", "last": str(k * k),
         "ans": f"{v}² + {2 * k}{v} + {k * k}"}
    item = {"question": q, "choices": dict(QC), "answer": {"choice": "A"},
            "solution": [f"({v} + {k})² = {v}² + {2 * k}{v} + {k * k}", f"{2 * k}{v} > 0 because {v} > 0",
                         "Quantity A is greater.", "Answer: A"],
            "traps": [{"answer": "C", "error_type": mc.LIBRARY["expand.dropped_cross_terms"].error_type,
                       "why": mc.LIBRARY["expand.dropped_cross_terms"].why.format(**p),
                       "corrected_step": mc.LIBRARY["expand.dropped_cross_terms"].corrected_step.format(**p),
                       "trap_values": [], "misconception": "expand.dropped_cross_terms"}]}
    return item, [("clean", ["Answer: A"], None, None), ("flawed", ["Answer: C"], 0, "expand.dropped_cross_terms")]


def union_count(letters):
    def build(rng):
        c = rng.randint(3, 15)
        a, b = c + rng.randint(4, 30), c + rng.randint(4, 30)
        ans = a + b - c
        p = {"a": a, "b": b, "c": c, "ans": ans}
        q = (f"In a club, {a} members play chess, {b} play go, and {c} play both. How many members play at "
             f"least one of the two games?")
        built = _item(rng, letters, q, num(ans), [("sets.overlap_not_subtracted", num(a + b)),
                                                 ("sets.overlap_subtracted_twice", num(a + b - 2 * c))],
                     [num(ans + 1), num(max(a, b)), num(ans - c + 1)], p, [f"{a} + {b} − {c} = {ans}"])
        return _with(built, [f"n = {a} + {b} - {c}"], {"n": ans})
    return build


def neither_count(letters):
    def build(rng):
        c = rng.randint(3, 12)
        a, b = c + rng.randint(4, 25), c + rng.randint(4, 25)
        u = a + b - c
        t = u + rng.randint(5, 40)
        p = {"a": a, "b": b, "c": c, "u": u, "t": t, "ans": t - u}
        q = (f"Of the {t} students in a year group, {a} study French, {b} study Spanish, and {c} study both. "
             f"How many study neither language?")
        traps = [("sets.gave_union", num(u))]
        if t - a - b > 0:
            traps.insert(0, ("sets.neither_double_count", num(t - a - b)))
        return _with(_item(rng, letters, q, num(t - u), traps, [num(t - u + c), num(t - u + 1), num(c)], p,
                           [f"at least one: {a} + {b} − {c} = {u}", f"neither: {t} − {u} = {t - u}"]),
                     [f"n = {t} - ({a} + {b} - {c})"], {"n": t - u})
    return build


SPEEDS = [(30, 60), (40, 60), (20, 30), (60, 90), (6, 12), (45, 90), (10, 15), (36, 45), (24, 40), (12, 24),
          (15, 30), (30, 45), (40, 120), (20, 60)]


def average_speed(letters):
    def build(rng):
        v1, v2 = rng.choice(SPEEDS)
        if rng.random() < 0.5:
            v1, v2 = v2, v1
        ans = Fraction(2 * v1 * v2, v1 + v2)
        avg = Fraction(v1 + v2, 2)
        d = rng.choice([60, 90, 120, 180, 360])
        p = {"v1": v1, "v2": v2, "ans": num(ans)}
        q = (f"A cyclist rides {d} kilometres to a town at {v1} km per hour and returns along the same road at "
             f"{v2} km per hour. What is her average speed, in km per hour, for the whole trip?")
        return _with(_item(rng, letters, q, num(ans), [("speed.averaged_speeds", num(avg))],
                     [num(min(v1, v2)), num(ans + 2), num(abs(v1 - v2))], p,
                     [f"time = {d}/{v1} + {d}/{v2} = {num(Fraction(d, v1) + Fraction(d, v2))} h",
                      f"average = {2 * d}/{num(Fraction(d, v1) + Fraction(d, v2))} = {num(ans)}"],
                     "Equal distances: 2ab/(a + b)."), [f"v = 2*{d}/({d}/{v1} + {d}/{v2})"], {"v": ans})
    return build


def reverse_percent(letters):
    def build(rng):
        while True:
            pct = rng.choice([10, 20, 25, 40, 50, 60])
            P = rng.randrange(20, 401, 20)
            s = Fraction(P * (100 + pct), 100)
            wrong = s - Fraction(s * pct, 100)
            if s.denominator == 1 and wrong.denominator == 1 and wrong != P:
                break
        s = int(s)
        q = (f"After a {pct}% increase, the price of a {rng.choice(['bicycle', 'jacket', 'lamp', 'chair'])} is "
             f"${s}. What was the price before the increase?")
        item, cases = _mc_item(rng, letters, q, num(P), [], [num(wrong), num(P + 10), num(s - pct)], {},
                               [f"{num(Fraction(100 + pct, 100))}P = {s}", f"P = {P}"], prefix="$")
        wl = next((k for k, v in item["choices"].items() if v == f"${num(wrong)}"), None)
        if wl:
            item["traps"] = [_custom_trap(
                "pct.wrong_base", wl, f"{pct}% was taken of the new price (${s}) instead of the original price.",
                f"{num(Fraction(100 + pct, 100))} × P = {s}, so P = {P}")]
            cases.append(("flawed", [f"Answer: {wl}"], 0, "pct.wrong_base"))
        return _with((item, cases), [f"{num(Fraction(100 + pct, 100))}*P = {s}"], {"P": P}, {"P": ["p"]})
    return build


# ---------------------------------------------------------------------- geometry
def special_right(letters):
    def build(rng):
        s = rng.randint(2, 30)
        p = {"s": s, "ans": 2 * s}
        q = rng.choice([f"In a right triangle, one angle measures 30° and the side opposite that angle has length {s}. "
                        f"What is the length of the hypotenuse?",
                        f"Triangle PQR has a right angle at Q and angle R measures 30°. If PQ = {s}, what is PR?"])
        return _item(rng, letters, q, num(2 * s), [("tri.long_leg_for_hyp", f"{s}√3"), ("tri.used_45", f"{s}√2")],
                     [num(s), f"{2 * s}√3", num(3 * s), f"{s}√5"], p,
                     ["30-60-90: sides s, s√3, 2s", f"hypotenuse = 2 × {s} = {2 * s}"])
    return build


SMALL_TRIPLES = [t for t in TRIPLES if t[2] <= 41]


def cos_ratio(letters):
    def build(rng):
        a, b, c = rng.choice(SMALL_TRIPLES)
        f = lambda x, y: _frac(Fraction(x, y))  # noqa: E731
        p = {"b": b, "c": c}
        q = (f"In right triangle ABC, angle C is the right angle, BC = {a}, AC = {b}, and AB = {c}. "
             f"What is the value of cos A?")
        return _item(rng, letters, q, f(b, c), [("trig.cos_gave_sin", f(a, c)), ("trig.cos_gave_tan", f(a, b))],
                     [f(c, b), f(b, a), f(c, a)], p, [f"cos A = adjacent/hypotenuse = AC/AB = {b}/{c}"])
    return build


def arc_length(letters):
    def build(rng):
        while True:
            r, th = rng.randint(2, 12), rng.choice([30, 40, 45, 60, 72, 90, 120, 135, 150, 180, 240, 270])
            k = Fraction(r * th, 180)
            area = Fraction(r * r * th, 360)
            if k != area and k != 2 * r:
                break
        pi = lambda f: f"{_frac(f)}π" if f != 1 else "π"  # noqa: E731
        p = {"r": r, "theta": th, "ans": pi(k)}
        q = f"A circle has radius {r}. What is the length of an arc of the circle subtended by a central angle of {th}°?"
        return _item(rng, letters, q, pi(k), [("arc.used_area", pi(area)), ("arc.forgot_fraction", pi(Fraction(2 * r)))],
                     [pi(k * 2), pi(Fraction(r)), pi(k + 1)], p,
                     [f"circumference = 2π × {r} = {2 * r}π", f"{th}/360 × {2 * r}π = {pi(k)}"])
    return build


def parallel_angles(letters):
    def build(rng):
        a = rng.choice([x for x in range(35, 146, 5) if x != 90])
        p = {"a": a, "ans": 180 - a}
        q = (f"Two parallel lines are cut by a transversal. One of the angles formed measures {a}°. What is the "
             f"measure, in degrees, of the same-side interior angle paired with it?")
        traps = [("angle.assumed_equal", num(a))]
        if a < 90:
            traps.append(("angle.complement_for_supplement", num(90 - a)))
        return _with(_item(rng, letters, q, num(180 - a), traps, [num(360 - a), num(180 - a + 10), num(a + 10)], p,
                           ["same-side interior angles add to 180°", f"180 − {a} = {180 - a}"]),
                     [f"{a} + x = 180"], {"x": 180 - a})
    return build


def triangle_sum(letters):
    def build(rng):
        while True:
            x, y = rng.randint(25, 95), rng.randint(20, 80)
            if x + y < 160 and x != y:
                break
        p = {"x": x, "y": y, "ans": 180 - x - y}
        q = f"Two angles of a triangle measure {x}° and {y}°. What is the measure, in degrees, of the third angle?"
        return _with(_item(rng, letters, q, num(180 - x - y),
                           [("angle.sum_360", num(360 - x - y)), ("angle.subtracted_one", num(180 - x))],
                           [num(180 - y), num(90 - x + y), num(x + y)], p, [f"180 − {x} − {y} = {180 - x - y}"]),
                     [f"{x} + {y} + t = 180"], {"t": 180 - x - y})
    return build


def box_volume(letters):
    def build(rng):
        l, w, h = rng.randint(2, 12), rng.randint(2, 9), rng.randint(2, 10)
        ans = l * w * h
        p = {"l": l, "w": w, "h": h, "ans": ans}
        q = f"A rectangular box is {l} cm long, {w} cm wide and {h} cm high. What is its volume, in cubic centimetres?"
        traps = [("vol.surface_for_volume", num(2 * (l * w + l * h + w * h))), ("vol.base_area_only", num(l * w)),
                 ("vol.added_dimensions", num(l + w + h))]
        return _with(_item(rng, letters, q, num(ans), traps, [num(ans + l), num(ans * 2)], p, [f"{l} × {w} × {h} = {ans}"]),
                     [f"V = {l}*{w}*{h}"], {"V": ans}, {"V": ["v"]})
    return build


def cylinder_volume(letters):
    def build(rng):
        r, h = rng.randint(2, 8), rng.randint(2, 12)
        pi = lambda n: f"{n}π"  # noqa: E731
        p = {"r": r, "h": h, "r2": r * r, "ans": pi(r * r * h)}
        q = f"A cylinder has a base diameter of {2 * r} and a height of {h}. What is its volume?"
        return _item(rng, letters, q, pi(r * r * h), [("vol.diameter_as_radius", pi(4 * r * r * h)),
                                                       ("vol.radius_not_squared", pi(r * h))],
                     [pi(2 * r * h), pi(r * r), pi(2 * r * r * h)], p,
                     [f"r = {2 * r}/2 = {r}", f"V = π × {r}² × {h} = {r * r * h}π"])
    return build


def rectangle_perimeter(letters):
    def build(rng):
        l, w = rng.randint(4, 20), rng.randint(2, 15)
        if l == w:
            l += 1
        p = {"l": l, "w": w, "ans": 2 * (l + w)}
        q = f"A rectangle has an area of {l * w} square metres and a length of {l} metres. What is its perimeter, in metres?"
        return _with(_item(rng, letters, q, num(2 * (l + w)), [("rect.half_perimeter", num(l + w))],
                           [num(l * w), num(4 * l), num(2 * l + w)], p,
                           [f"width = {l * w}/{l} = {w}", f"2 × ({l} + {w}) = {2 * (l + w)}"]),
                     [f"{l}*w = {l * w}", f"P = 2*({l} + w)"], {"w": w, "P": 2 * (l + w)})
    return build


def trapezoid_area(letters):
    def build(rng):
        while True:
            b1, b2, h = rng.randint(3, 15), rng.randint(4, 20), rng.randint(2, 12)
            if b1 != b2 and ((b1 + b2) * h) % 2 == 0:
                break
        ans = (b1 + b2) * h // 2
        p = {"b1": b1, "b2": b2, "h": h, "ans": ans}
        q = f"A trapezoid has parallel sides of length {b1} and {b2} and a height of {h}. What is its area?"
        return _with(_item(rng, letters, q, num(ans), [("trap.forgot_half", num((b1 + b2) * h))],
                           [num(b1 * b2), num(ans + h), num(max(b1, b2) * h)], p, [f"({b1} + {b2})/2 × {h} = {ans}"]),
                     [f"A = ({b1} + {b2})/2*{h}"], {"A": ans})
    return build


# ---------------------------------------------------------------------- data
def conditional_probability(letters):
    def build(rng):
        while True:
            n = rng.randint(30, 80)
            c = rng.randint(3, 12)
            a, b = c + rng.randint(3, 20), c + rng.randint(3, 20)
            if a + b - c <= n and a != b and Fraction(c, b) not in (Fraction(c, n), Fraction(c, a)):
                break
        p = {"given": "Spanish", "other": "French", "a": a, "b": b, "c": c}
        q = (f"Of {n} students, {a} take French, {b} take Spanish and {c} take both. A student who takes Spanish is "
             f"chosen at random. What is the probability that the student also takes French?")
        return _item(rng, letters, q, _frac(Fraction(c, b)), [("prob.wrong_denominator", _frac(Fraction(c, n))),
                                                              ("prob.used_other_group", _frac(Fraction(c, a)))],
                     [_frac(Fraction(a, n)), _frac(Fraction(b, n)), _frac(Fraction(c, a + b))], p,
                     [f"given Spanish: {b} students", f"of them, {c} take French", f"P = {c}/{b}"])
    return build


def table_change(letters):
    def build(rng):
        while True:
            x = rng.randrange(40, 801, 20)
            pc = rng.choice([10, 20, 25, 40, 50, 60, 75, -10, -20, -25, -40, -50])
            y = Fraction(x * (100 + pc), 100)
            wb = Fraction((y - x) * 100, y) if y else None
            if y.denominator == 1 and wb is not None and wb.denominator == 1 and abs(int(y) - x) != abs(pc):
                break
        y = int(y)
        yr = rng.choice([2021, 2022, 2023])
        thing = rng.choice(["bicycles sold by a shop", "visitors to a museum", "tickets sold for a festival"])
        q = (f"The table shows the number of {thing}: {yr}: {x}; {yr + 1}: {y}. By what percent did the number "
             f"change from {yr} to {yr + 1}?")
        pct = lambda v: f"{v}%" if v <= 0 else f"{v}%"  # noqa: E731
        key = pct(pc)
        wrong = {"pct.difference_as_percent": pct(y - x), "pct.ratio_as_change": pct(int(Fraction(y * 100, x))),
                 "pct.wrong_base": pct(int(wb)), "pct.sign": pct(-pc)}
        traps = _distinct(key, list(wrong.items()))
        vals = [key] + [v for _, v in traps]
        choices, at = _choices(rng, vals, letters, [pct(pc + 5), pct(pc * 2), pct(pc - 5)])
        why = {"pct.difference_as_percent": (f"{y - x} is the change in the count, not a percent; divide by {x}.",
                                             f"({y} − {x})/{x} × 100 = {pc}%"),
               "pct.ratio_as_change": (f"{y}/{x} × 100 is the new value as a percent of the old; subtract 100.",
                                       f"{y}/{x} × 100 − 100 = {pc}%"),
               "pct.wrong_base": (f"Percent change divides by the starting value ({x}), not the later one ({y}).",
                                  f"({y} − {x})/{x} × 100 = {pc}%"),
               "pct.sign": ("A fall is a negative change and a rise a positive one.", f"({y} − {x})/{x} × 100 = {pc}%")}
        item = {"question": q, "choices": choices, "answer": {"choice": at[key]},
                "solution": [f"({y} − {x})/{x} × 100 = {pc}%", f"Answer: {at[key]}"],
                "traps": [_custom_trap(m, at[v], *why[m]) for m, v in traps if v in at]}
        cases = [("clean", [f"Answer: {at[key]}"], None, None)] + \
                [("flawed", [f"Answer: {t['answer']}"], 0, t["misconception"]) for t in item["traps"]]
        return item, cases
    return build


def table_share(letters):
    def build(rng):
        while True:
            t = rng.choice([200, 400, 500, 800])
            part = rng.choice([x for x in range(t // 10, t // 2 + 1, t // 20)])
            other = rng.randrange(t // 20, t - part, t // 20)
            third = t - part - other
            share = Fraction(part * 100, t)
            wrong = Fraction(part * 100, t - part)
            if third > 0 and share.denominator == 1 and wrong.denominator == 1 and part not in (other, third):
                break
        cats = rng.sample(["bus", "car", "bicycle", "walking", "train"], 3)
        p = {"t": t, "part": part, "rest": t - part, "ans": int(share)}
        q = (f"In a survey of how people travel to work, the results were: {cats[0]} {part}, {cats[1]} {other}, "
             f"{cats[2]} {third}. What percent of the people surveyed travel by {cats[0]}?")
        return _item(rng, letters, q, f"{int(share)}%", [("di.part_over_other", f"{int(wrong)}%")],
                     [f"{int(share) + 5}%", f"{part // 10}%", f"{int(Fraction(other * 100, t))}%"], p,
                     [f"total = {t}", f"{part}/{t} × 100 = {int(share)}%"])
    return build


# ---------------------------------------------------------------------- registry
SAT, GRE = LETTERS_SAT, LETTERS_GRE
_REG = [
    # SAT Math: a second family for every skill, two for lines and angles
    ("lin2", "sat_math", "linear_equations_one_variable", "Algebra", "multiple_choice", lin_both_sides(SAT),
     ("lin.stopped_early", "lin.both_sides_sign")),
    ("sys2", "sat_math", "linear_systems", "Algebra", "multiple_choice", systems_tickets(SAT), ("sys.solved_other_variable",)),
    ("linint", "sat_math", "linear_functions", "Algebra", "multiple_choice", line_intercept(SAT), ("line.intercept_sign",)),
    ("ineq2", "sat_math", "linear_inequalities", "Algebra", "multiple_choice", inequality_negative(SAT),
     ("ineq.flip_forgotten", "ineq.strict_boundary_kept")),
    ("vertex", "sat_math", "quadratics", "Advanced Math", "multiple_choice", vertex(SAT),
     ("quad.vertex_sign", "quad.vertex_forgot_two")),
    ("expeq", "sat_math", "exponential_equations", "Advanced Math", "student_produced_response", exp_equation(None),
     ("expeq.shift_ignored", "exp.added_offset")),
    ("rate", "sat_math", "ratios_rates", "Problem-Solving and Data Analysis", "multiple_choice", rate_scale(SAT),
     ("rate.additive", "rate.inverted")),
    ("median", "sat_math", "center_spread", "Problem-Solving and Data Analysis", "student_produced_response", median,
     ("median.even_one_middle", "median.unsorted")),
    ("probint", "sat_math", "probability", "Problem-Solving and Data Analysis", "multiple_choice",
     conditional_probability(SAT), ("prob.wrong_denominator", "prob.used_other_group")),
    ("special", "sat_math", "right_triangles", "Geometry and Trigonometry", "multiple_choice", special_right(SAT),
     ("tri.long_leg_for_hyp", "tri.used_45")),
    ("trigcos", "sat_math", "trigonometry", "Geometry and Trigonometry", "multiple_choice", cos_ratio(SAT),
     ("trig.cos_gave_sin", "trig.cos_gave_tan")),
    ("arc", "sat_math", "circles", "Geometry and Trigonometry", "multiple_choice", arc_length(SAT),
     ("arc.used_area", "arc.forgot_fraction")),
    ("angsupp", "sat_math", "lines_angles", "Geometry and Trigonometry", "multiple_choice", parallel_angles(SAT),
     ("angle.assumed_equal", "angle.complement_for_supplement")),
    ("trisum", "sat_math", "lines_angles", "Geometry and Trigonometry", "student_produced_response", triangle_sum(None),
     ("angle.sum_360", "angle.subtracted_one")),
    # GRE Quant
    ("pctof", "gre_quant", "fractions_percents", "Arithmetic", "numeric_entry", percent_of_percent(None),
     ("pctof.added_percents",)),
    ("lcm", "gre_quant", "integers_divisibility", "Arithmetic", "multiple_choice_one", lcm_of(GRE),
     ("lcm.used_product", "lcm.used_gcd")),
    ("pctrev", "gre_quant", "percent_change", "Arithmetic", "multiple_choice_one", reverse_percent(GRE), ("pct.wrong_base",)),
    ("gpf", "gre_quant", "primes_factors", "Arithmetic", "multiple_choice_one", greatest_prime_factor(GRE),
     ("pf.largest_divisor",)),
    ("qcsq", "gre_quant", "algebraic_comparison", "Algebra", "quantitative_comparison", qc_square_of_sum,
     ("expand.dropped_cross_terms",)),
    ("lin2", "gre_quant", "linear_equations", "Algebra", "numeric_entry", lin_both_sides(None),
     ("lin.stopped_early", "lin.both_sides_sign")),
    ("vertex", "gre_quant", "quadratic_equations", "Algebra", "numeric_entry", vertex(None),
     ("quad.vertex_sign", "quad.vertex_forgot_two")),
    ("arc", "gre_quant", "circles", "Geometry", "multiple_choice_one", arc_length(GRE), ("arc.used_area", "arc.forgot_fraction")),
    ("trisum", "gre_quant", "triangles", "Geometry", "numeric_entry", triangle_sum(None), ("angle.sum_360", "angle.subtracted_one")),
    ("avgnew", "gre_quant", "averages", "Data Analysis", "numeric_entry", avg_added(None), ("avg.gave_new_mean", "avg.old_count")),
    ("range", "gre_quant", "median_mode_range", "Data Analysis", "numeric_entry", range_of(None),
     ("range.unsorted_ends", "range.gave_max")),
    ("ratio", "gre_quant", "ratios_algebra", "Algebra", "multiple_choice_one", ratio(GRE),
     ("ratio.wrong_part", "ratio.part_over_part")),
    ("rate", "gre_quant", "ratios_algebra", "Algebra", "multiple_choice_one", rate_scale(GRE), ("rate.additive", "rate.inverted")),
    ("boxvol", "gre_quant", "solids", "Geometry", "numeric_entry", box_volume(None),
     ("vol.surface_for_volume", "vol.base_area_only", "vol.added_dimensions")),
    ("cylvol", "gre_quant", "solids", "Geometry", "multiple_choice_one", cylinder_volume(GRE),
     ("vol.diameter_as_radius", "vol.radius_not_squared")),
    ("rect", "gre_quant", "quadrilaterals", "Geometry", "numeric_entry", rectangle_perimeter(None), ("rect.half_perimeter",)),
    ("trapz", "gre_quant", "quadrilaterals", "Geometry", "numeric_entry", trapezoid_area(None), ("trap.forgot_half",)),
    ("prob", "gre_quant", "probability", "Data Analysis", "multiple_choice_one", probability(GRE),
     ("prob.forgot_complement", "prob.part_over_part")),
    ("probint", "gre_quant", "probability", "Data Analysis", "multiple_choice_one", conditional_probability(GRE),
     ("prob.wrong_denominator", "prob.used_other_group")),
    ("union", "gre_quant", "statistics_sets", "Data Analysis", "numeric_entry", union_count(None),
     ("sets.overlap_not_subtracted", "sets.overlap_subtracted_twice")),
    ("neither", "gre_quant", "statistics_sets", "Data Analysis", "numeric_entry", neither_count(None),
     ("sets.neither_double_count", "sets.gave_union")),
    ("work", "gre_quant", "word_problems_arithmetic", "Arithmetic", "multiple_choice_one", work,
     ("work.averaged_times", "work.added_times")),
    ("speed", "gre_quant", "word_problems_arithmetic", "Arithmetic", "multiple_choice_one", average_speed(GRE),
     ("speed.averaged_speeds",)),
    ("dichg", "gre_quant", "data_interpretation", "Data Analysis", "multiple_choice_one", table_change(GRE),
     ("pct.difference_as_percent", "pct.ratio_as_change", "pct.wrong_base", "pct.sign")),
    ("dishare", "gre_quant", "data_interpretation", "Data Analysis", "multiple_choice_one", table_share(GRE),
     ("di.part_over_other",)),
    # GMAT Quant
    ("pctrev", "gmat_quant", "percents", "Arithmetic", "multiple_choice_one", reverse_percent(GRE), ("pct.wrong_base",)),
    ("rate", "gmat_quant", "ratios_rates", "Arithmetic", "multiple_choice_one", rate_scale(GRE), ("rate.additive", "rate.inverted")),
    ("mean", "gmat_quant", "statistics", "Arithmetic", "multiple_choice_one", to_mc(GRE, _mean("value")),
     ("mean.total_from_wrong_count",)),
    ("avgnew", "gmat_quant", "statistics", "Arithmetic", "multiple_choice_one", avg_added(GRE),
     ("avg.gave_new_mean", "avg.old_count")),
    ("lcm", "gmat_quant", "number_properties", "Arithmetic", "multiple_choice_one", lcm_of(GRE),
     ("lcm.used_product", "lcm.used_gcd")),
    ("ineq2", "gmat_quant", "equations_inequalities", "Algebra", "multiple_choice_one", inequality_negative(GRE),
     ("ineq.flip_forgotten", "ineq.strict_boundary_kept")),
    ("expeq", "gmat_quant", "exponents_roots", "Algebra", "multiple_choice_one", exp_equation(GRE),
     ("expeq.shift_ignored", "exp.added_offset")),
    ("speed", "gmat_quant", "word_problems", "Algebra", "multiple_choice_one", average_speed(GRE), ("speed.averaged_speeds",)),
]
TEMPLATES.extend(Template(n, c, s, a, f, b, m) for n, c, s, a, f, b, m in _REG)
