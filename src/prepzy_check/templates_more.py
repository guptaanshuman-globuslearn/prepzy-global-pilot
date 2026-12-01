"""v0.9 content growth: 16 more templates, including GRE Quantitative Comparison and
multi-select, so every exam format has generated practice and more skills have twins.

Each builder computes the key in code and builds distractors from named misconceptions, as in
templates.py. Benchmark cases are answer-only (the product is computer-based first): the clean
case answers the key, flawed cases answer each trap, so a regression in grading or trap
attribution still shows up in the benchmark.
"""

from __future__ import annotations

import math
import random
from fractions import Fraction

from prepzy_check import misconceptions as mc
from prepzy_check.templates import LETTERS_GRE, LETTERS_SAT, TEMPLATES, Template, _choices, num

QC = {"A": "Quantity A is greater.", "B": "Quantity B is greater.",
      "C": "The two quantities are equal.",
      "D": "The relationship cannot be determined from the information given."}

NEW = [
    mc.Misconception("ratio.wrong_part", "ratios", "misread", "Gave the other part of the ratio",
                     "That is the number in the other group; the question asks for {asked}.",
                     "{asked_n} = {total} × {share}", ("Which part of the ratio does the question ask for?",)),
    mc.Misconception("ratio.part_over_part", "ratios", "concept", "Used part ÷ part instead of part ÷ whole",
                     "{b}:{a} compares the parts; the fraction of the whole is {b}/({a}+{b}).",
                     "{total} × {b}/{sum} = {ans}", ("What fraction of the whole group is one part?",)),
    mc.Misconception("prob.forgot_complement", "probability", "misread", "Found the probability of the event, not its complement",
                     "The question asks for NOT {colour}; subtract from 1.", "1 − {p_event} = {ans}",
                     ("Does the question ask for the event or for 'not' the event?",)),
    mc.Misconception("prob.part_over_part", "probability", "concept", "Divided by the other outcomes, not by all outcomes",
                     "Probability divides by ALL equally likely outcomes ({total}).", "{fav}/{total}",
                     ("How many outcomes are there in total?",)),
    mc.Misconception("slope.inverted", "linear_functions", "concept", "Computed run over rise",
                     "Slope is change in y over change in x, not the other way round.", "({y2} − {y1})/({x2} − {x1}) = {ans}",
                     ("Which coordinate goes on top in the slope formula?",)),
    mc.Misconception("slope.sign_mismatch", "linear_functions", "slip", "Subtracted the points in different orders",
                     "Subtract in the same order on top and bottom: (y2 − y1)/(x2 − x1).", "({y2} − {y1})/({x2} − {x1}) = {ans}",
                     ("Did you subtract the y-values and x-values in the same order?",)),
    mc.Misconception("ineq.boundary_included", "linear_inequalities", "concept", "Included the boundary of a strict inequality",
                     "x > {k} does not include {k}; the smallest integer is {ans}.", "x > {k}, so x = {ans}",
                     ("Is the boundary value allowed by > ?",)),
    mc.Misconception("circle.diameter_as_radius", "circles", "concept", "Used the diameter as the radius",
                     "The radius is half the diameter: r = {r}.", "A = π × {r}² = {ans}",
                     ("Were you given the radius or the diameter?",)),
    mc.Misconception("circle.used_circumference", "circles", "concept", "Used the circumference formula for area",
                     "Area is πr²; 2πr is the circumference.", "A = π × {r}² = {ans}",
                     ("Which formula gives area, and which gives the distance around?",)),
    mc.Misconception("trig.adjacent_over_hyp", "trigonometry", "concept", "Used cosine instead of sine",
                     "sin = opposite/hypotenuse; adjacent/hypotenuse is cosine.", "sin A = {opp}/{hyp}",
                     ("Which side is opposite angle A?",)),
    mc.Misconception("trig.opp_over_adj", "trigonometry", "concept", "Used tangent instead of sine",
                     "sin divides by the hypotenuse; opposite/adjacent is tangent.", "sin A = {opp}/{hyp}",
                     ("SOH: sine is opposite over what?",)),
    mc.Misconception("exp.added_powers", "exponents", "concept", "Added exponents in a power of a power",
                     "(a^m)^n multiplies the exponents: m × n.", "({m} × {n}) + {k} = {ans}",
                     ("What does (a^m)^n equal?",)),
    mc.Misconception("exp.multiplied_all", "exponents", "concept", "Multiplied exponents when multiplying powers",
                     "a^p × a^k adds the exponents.", "{mn} + {k} = {ans}",
                     ("When you multiply powers with the same base, what happens to the exponents?",)),
    mc.Misconception("rem.not_reduced", "remainders", "slip", "Did not reduce the remainder below the divisor",
                     "A remainder must be less than {d}: {raw} leaves {ans}.", "{raw} mod {d} = {ans}",
                     ("Can a remainder be bigger than the divisor?",)),
    mc.Misconception("work.averaged_times", "work", "concept", "Averaged the two times",
                     "Rates add, times do not: 1/{a} + 1/{b} = 1/t.", "t = {a}×{b}/({a}+{b}) = {ans}",
                     ("How much of the job does each do in one hour?",)),
    mc.Misconception("work.added_times", "work", "concept", "Added the two times",
                     "Working together is faster than either alone; add the rates, not the times.",
                     "t = {a}×{b}/({a}+{b}) = {ans}", ("Should two people together take longer than one?",)),
    mc.Misconception("median.unsorted", "median", "concept", "Took the middle of the unsorted list",
                     "Sort the values first; the median is the middle of the sorted list.", "sorted: {sorted}",
                     ("Is the list in order?",)),
    mc.Misconception("median.even_one_middle", "median", "concept", "Picked one middle value for an even count",
                     "With an even count, average the two middle values.", "({m1} + {m2})/2 = {ans}",
                     ("How many values are there? Odd or even?",)),
    mc.Misconception("pct.added_successive", "percents", "concept", "Added successive percent changes",
                     "Successive changes multiply: {f1} × {f2} = {net}.", "{f1} × {f2} = {net}",
                     ("If a price rises 20% then falls 20%, is it back where it started?",)),
    mc.Misconception("quad.sum_sign", "quadratics", "slip", "Took the wrong sign for the sum of the roots",
                     "For x² + bx + c = 0 the roots sum to −b.", "sum = −({b}) = {ans}",
                     ("Expand (x − p)(x − q): what is the x-coefficient?",)),
    mc.Misconception("qc.assumed_positive", "comparison", "concept", "Assumed an unknown was positive",
                     "x² = {k2} allows x = {k} or x = −{k}, so the comparison can go either way.",
                     "x = ±{k}: answer D", ("Can x be negative here?",)),
    mc.Misconception("multi.picked_multiples", "factors", "concept", "Picked multiples instead of factors",
                     "Factors of {n} divide {n}; multiples are divisible by {n}.", "factors of {n}: {factors}",
                     ("Does it divide {n}, or does {n} divide it?",)),
    mc.Misconception("func.composed_backwards", "functions", "concept", "Composed the functions in the wrong order",
                     "f(g(x)) applies g first, then f.", "g({k}) = {g}, f({g}) = {ans}",
                     ("Which function acts on x first in f(g(x))?",)),
    mc.Misconception("func.negative_squared", "functions", "slip",
                     "Squared a negative input without brackets",
                     "Substitute with brackets: ({k})² = {k2}, not −{k2}.", "f({k}) = {ans}",
                     ("What is (−3)²? And what is −3²?",)),
]
for m in NEW:
    mc.LIBRARY.setdefault(m.id, m)
mc.STAGE.update({"ratio.wrong_part": "read", "prob.forgot_complement": "read",
                 "slope.sign_mismatch": "compute", "rem.not_reduced": "compute",
                 "quad.sum_sign": "compute", "func.composed_backwards": "formulate"})


def _trap(m_id: str, answer: str, params: dict) -> dict:
    m = mc.LIBRARY[m_id]
    why, corrected = m.render(params)
    return {"answer": answer, "error_type": m.error_type, "why": why, "corrected_step": corrected,
            "trap_values": [], "misconception": m_id}


def _distinct(key: str, traps: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Drop traps equal to the key or to an earlier trap: an answer must name one mistake."""
    out, seen = [], {key}
    for m, v in traps:
        if v not in seen:
            out.append((m, v))
            seen.add(v)
    return out


def _mc_item(rng, letters, q, key: str, traps: list[tuple[str, str]], fillers: list[str],
             params: dict, solution: list[str], faster: str | None = None, prefix: str = ""):
    """Multiple-choice item from key + (misconception, wrong value) pairs."""
    traps = _distinct(key, traps)
    vals = [key] + [v for _, v in traps]
    choices, at = _choices(rng, vals, letters, fillers, prefix=prefix)
    item = {"question": q, "choices": choices, "answer": {"choice": at[key]},
            "solution": solution + [f"Answer: {at[key]}"], "faster_method": faster,
            "traps": [_trap(m, at[v], params) for m, v in traps if v in at and v != key]}
    cases = [("clean", [f"Answer: {at[key]}"], None, None)]
    cases += [("flawed", [f"Answer: {t['answer']}"], 0, t["misconception"]) for t in item["traps"]]
    return item, cases


def _value_item(q, key: str, traps: list[tuple[str, str]], params: dict, solution: list[str],
                faster: str | None = None):
    traps = _distinct(key, traps)
    item = {"question": q, "answer": {"value": key}, "solution": solution + [f"Answer: {key}"],
            "faster_method": faster,
            "traps": [_trap(m, v, params) for m, v in traps if v != key]}
    cases = [("clean", [f"Answer: {key}"], None, None)]
    cases += [("flawed", [f"Answer: {t['answer']}"], 0, t["misconception"]) for t in item["traps"]]
    return item, cases


# ---------------------------------------------------------------------- builders

def markup(letters):
    """Reverse percentage after an INCREASE: the transfer partner of the discount template.
    Same misconception (percent of the final amount instead of the original), new context."""
    def build(rng):
        pct = rng.choice([10, 20, 25, 40, 50, 60])
        m = Fraction(100 + pct, 100)
        while True:
            P = rng.randrange(20, 401, 10)
            new = P * m
            if new.denominator == 1:
                break
        new = int(new)
        wrong_base = new - Fraction(new * pct, 100)          # took the % of the new price
        p = {"p": pct, "s": new, "m": num(m), "P": P}
        q = rng.choice(["After a {p}% price increase, a {item} costs ${s}. What was the price "
                        "before the increase?",
                        "A {item} now sells for ${s}, which is {p}% more than it used to cost. "
                        "What did it cost before?"]).format(item=rng.choice(
                            ["ticket", "bicycle", "monthly pass", "toolkit", "camera"]), **p)
        traps = [("pct.wrong_base", num(wrong_base))]
        return _mc_item(rng, letters, q, num(P), traps, [num(new - pct), num(P + 10)], p,
                        [f"New price = {num(m)} × original", f"{num(m)}P = {new}", f"P = {P}"],
                        f"Backsolve: {pct}% more than ${P} is ${new}.", prefix="$")
    return build


def ratio(letters):
    def build(rng):
        a, b = rng.choice([(2, 3), (3, 5), (4, 5), (5, 7), (3, 4), (2, 5)])
        k = rng.randint(3, 9)
        total = (a + b) * k
        g1, g2 = rng.choice([("boys", "girls"), ("red marbles", "blue marbles"),
                             ("adults", "children")])
        ans, other = b * k, a * k
        part_over_part = Fraction(total * b, a)
        p = {"asked": g2, "asked_n": ans, "total": total, "share": f"{b}/{a + b}", "a": a,
             "b": b, "sum": a + b, "ans": ans}
        q = (f"The ratio of {g1} to {g2} in a group is {a} to {b}. If there are {total} in the "
             f"group, how many are {g2}?")
        traps = [("ratio.wrong_part", num(other))]
        if part_over_part.denominator == 1:
            traps.append(("ratio.part_over_part", num(part_over_part)))
        return _mc_item(rng, letters, q, num(ans), traps, [num(ans + k), num(total - 1)], p,
                        [f"{g2} are {b}/{a + b} of the group", f"{total} × {b}/{a + b} = {ans}"],
                        f"One ratio part is {total}/{a + b} = {k}.")
    return build


def probability(letters):
    def build(rng):
        r, b, g = rng.randint(2, 9), rng.randint(2, 9), rng.randint(2, 9)
        tot = r + b + g
        ans = Fraction(b + g, tot)
        p = {"colour": "red", "p_event": f"{r}/{tot}", "ans": f"{b + g}/{tot}",
             "fav": b + g, "total": tot}
        q = (f"A bag holds {r} red, {b} blue and {g} green marbles. One marble is drawn at "
             f"random. What is the probability that it is not red?")
        fmt = lambda f: f"{f.numerator}/{f.denominator}"  # noqa: E731
        traps = [("prob.forgot_complement", fmt(Fraction(r, tot)))]
        if r != tot - r:
            traps.append(("prob.part_over_part", fmt(Fraction(b + g, r)) if (b + g) % r else
                          str((b + g) // r)))
        return _mc_item(rng, letters, q, fmt(ans), traps,
                        [fmt(Fraction(b, tot)), fmt(Fraction(g, tot))], p,
                        [f"Not red: {b} + {g} = {b + g} of {tot}", f"P = {fmt(ans)}"])
    return build


def slope(rng):
    x1, y1 = rng.randint(-5, 5), rng.randint(-5, 5)
    dx, dy = rng.choice([1, 2, 3, 4]), rng.choice([-6, -4, -3, -2, 2, 3, 4, 6])
    if abs(dx) == abs(dy):
        dy += 1
    x2, y2 = x1 + dx, y1 + dy
    ans = Fraction(dy, dx)
    p = {"x1": x1, "y1": y1, "x2": x2, "y2": y2, "ans": num(ans)}
    q = f"A line passes through the points ({x1}, {y1}) and ({x2}, {y2}). What is its slope?"
    traps = [("slope.inverted", num(Fraction(dx, dy))), ("slope.sign_mismatch", num(-ans))]
    return _mc_item(rng, LETTERS_SAT, q, num(ans), traps, [num(ans + 1), num(dy)], p,
                    [f"slope = ({y2} − {y1})/({x2} − {x1}) = {dy}/{dx}", f"slope = {num(ans)}"])


def inequality(rng):
    a = rng.randint(2, 7)
    k = rng.randint(1, 9)
    b = rng.randint(1, 15)
    c = a * k - b
    p = {"k": k, "ans": k + 1}
    q = (f"What is the smallest integer x that satisfies {a}x − {b} > {c}?")
    traps = [("ineq.boundary_included", str(k))]
    return _mc_item(rng, LETTERS_SAT, q, str(k + 1), traps, [str(k + 2), str(k - 1)], p,
                    [f"{a}x > {c + b}", f"x > {k}", f"smallest integer: {k + 1}"])


def circle(letters):
    def build(rng):
        r = rng.randint(2, 15)
        d = 2 * r
        p = {"r": r, "ans": f"{r * r}π"}
        q = rng.choice(["A circle has a diameter of {d}. What is its area?",
                        "A circular garden is {d} metres across. What is its area, in square metres?",
                        "The diameter of a round table top is {d} inches. What is its area, in square inches?"]).format(d=d)
        traps = [("circle.diameter_as_radius", f"{d * d}π"), ("circle.used_circumference", f"{d}π")]
        return _mc_item(rng, letters, q, f"{r * r}π", traps, [f"{2 * r * r}π", f"{r}π"], p,
                        [f"r = {d}/2 = {r}", f"A = π × {r}² = {r * r}π"])
    return build


def trig(rng):
    a, b, c = rng.choice([(3, 4, 5), (5, 12, 13), (8, 15, 17), (7, 24, 25), (20, 21, 29)])
    opp, adj = (a, b) if rng.random() < .5 else (b, a)
    p = {"opp": opp, "hyp": c}
    q = (f"In right triangle ABC, angle C is the right angle, BC = {opp}, AC = {adj} and "
         f"AB = {c}. What is sin A?")
    traps = [("trig.adjacent_over_hyp", f"{adj}/{c}"), ("trig.opp_over_adj", f"{opp}/{adj}")]
    return _mc_item(rng, LETTERS_SAT, q, f"{opp}/{c}", traps, [f"{c}/{opp}"], p,
                    [f"Opposite A is BC = {opp}; hypotenuse AB = {c}", f"sin A = {opp}/{c}"])


def exponents(rng):
    m, n, k = rng.randint(2, 5), rng.randint(2, 4), rng.randint(1, 6)
    base = rng.choice(["a", "x", "y"])
    ans = m * n + k
    p = {"m": m, "n": n, "k": k, "mn": m * n, "ans": ans}
    q = f"If ({base}^{m})^{n} × {base}^{k} = {base}^p, what is p?"
    traps = [("exp.added_powers", str(m + n + k)), ("exp.multiplied_all", str(m * n * k))]
    return _mc_item(rng, LETTERS_GRE, q, str(ans), traps, [str(ans + 1), str(m * n)], p,
                    [f"({base}^{m})^{n} = {base}^{m * n}", f"{base}^{m * n} × {base}^{k} = {base}^{ans}"])


def remainder(letters):
    def build(rng):
        d = rng.randint(5, 12)
        r = rng.randint(2, d - 1)
        k = rng.randint(d - r + 1, 2 * d - r - 1)      # so r + k lies between d and 2d
        raw = r + k
        ans = raw - d
        p = {"d": d, "raw": raw, "ans": ans}
        q = (f"When the positive integer n is divided by {d}, the remainder is {r}. What is the "
             f"remainder when n + {k} is divided by {d}?")
        traps = [("rem.not_reduced", str(raw))]
        return _mc_item(rng, letters, q, str(ans), traps,
                        [str((ans + 1) % d), str(r), str(k % d)], p,
                        [f"n = {d}q + {r}", f"n + {k} = {d}q + {raw}", f"{raw} = {d} + {raw - d}",
                         f"remainder {ans}"], f"Try n = {r}: {r} + {k} = {raw}; {raw} ÷ {d} leaves {ans}.")
    return build


def work(rng):
    a, b = rng.choice([(3, 6), (4, 12), (6, 12), (10, 15), (12, 24), (20, 30), (6, 3), (12, 4),
                       (2, 6), (3, 12), (5, 20), (6, 30), (8, 24), (9, 18), (15, 30), (4, 6),
                       (12, 6), (10, 40), (18, 9), (24, 8)])
    ans = Fraction(a * b, a + b)
    p = {"a": a, "b": b, "ans": num(ans)}
    q = (f"Pipe X fills a tank in {a} hours and pipe Y fills it in {b} hours. Working together, "
         f"how many hours do they take to fill the tank?")
    traps = [("work.averaged_times", num(Fraction(a + b, 2))), ("work.added_times", str(a + b))]
    return _mc_item(rng, LETTERS_GRE, q, num(ans), traps, [num(ans + 1), num(min(a, b))], p,
                    [f"Rates: 1/{a} + 1/{b} = {num(Fraction(a + b, a * b))} tank per hour",
                     f"t = {num(ans)}"], "Product over sum: ab/(a + b).")


def median(rng):
    n = rng.choice([6, 8])
    vals = rng.sample(range(2, 40), n)
    s = sorted(vals)
    m1, m2 = s[n // 2 - 1], s[n // 2]
    if (m1 + m2) % 2:
        s[n // 2] += 1
        vals = [v + 1 if v == m2 else v for v in vals]
        m2 = s[n // 2]
    ans = (m1 + m2) // 2
    unsorted = Fraction(vals[n // 2 - 1] + vals[n // 2], 2)
    p = {"sorted": ", ".join(map(str, s)), "m1": m1, "m2": m2, "ans": ans}
    q = f"What is the median of these numbers: {', '.join(map(str, vals))}?"
    traps = [("median.even_one_middle", str(m2))]
    if unsorted != ans and unsorted.denominator == 1:
        traps.append(("median.unsorted", num(unsorted)))
    return _value_item(q, str(ans), traps, p, [f"Sorted: {p['sorted']}",
                                               f"Median = ({m1} + {m2})/2 = {ans}"])


def successive(rng):
    up, down = rng.choice([(20, 20), (25, 20), (50, 20), (10, 10), (40, 25), (20, 25), (30, 10),
                           (50, 50), (10, 20), (60, 25), (25, 40), (80, 50), (15, 20), (100, 50)])
    net = Fraction(100 + up, 100) * Fraction(100 - down, 100)
    ans = (net - 1) * 100
    p = {"f1": num(Fraction(100 + up, 100)), "f2": num(Fraction(100 - down, 100)), "net": num(net)}
    q = (f"A price is increased by {up}% and the new price is then decreased by {down}%. By what "
         f"percent has the original price changed overall? (Use a negative number for a decrease.)")
    traps = [("pct.added_successive", num(up - down))]
    return _value_item(q, num(ans), traps, p,
                       [f"{p['f1']} × {p['f2']} = {p['net']}", f"change = {num(ans)}%"])


def root_sum(rng):
    r1, r2 = rng.randint(-9, 9), rng.randint(-9, 9)
    if r1 + r2 == 0:
        r2 += 1
    b, c = -(r1 + r2), r1 * r2
    eq = f"x² {'+' if b >= 0 else '−'} {abs(b)}x {'+' if c >= 0 else '−'} {abs(c)} = 0"
    p = {"b": b, "ans": r1 + r2}
    q = f"What is the sum of the solutions of {eq}?"
    return _value_item(q, str(r1 + r2), [("quad.sum_sign", str(b))], p,
                       [f"(x − {r1})(x − {r2}) = 0", f"sum = {r1 + r2}"],
                       "For x² + bx + c = 0 the solutions add up to −b.")


def qc(rng):
    shape = rng.choice(["solve", "square", "positive"])
    k = rng.randint(2, 9)
    if shape == "solve":
        a, b = rng.randint(2, 6), rng.randint(1, 12)
        x = rng.randint(2, 9)
        other = x + rng.choice([-1, 1])
        q = f"Given: {a}x + {b} = {a * x + b}. Quantity A: x. Quantity B: {other}."
        key = "A" if x > other else "B"
        traps, p = [], {}
    elif shape == "square":
        q = f"Given: x² = {k * k}. Quantity A: x. Quantity B: 0."
        key, traps, p = "D", [("qc.assumed_positive", "A")], {"k": k, "k2": k * k}
    else:
        q = f"Given: x > 0 and x² = {k * k}. Quantity A: x. Quantity B: {k}."
        key, traps, p = "C", [], {}
    item = {"question": q, "choices": dict(QC), "answer": {"choice": key},
            "solution": [{"solve": "Solve for x, then compare.",
                          "square": f"x could be {k} or −{k}: A can be greater or smaller.",
                          "positive": f"x > 0 so x = {k}: equal."}[shape], f"Answer: {key}"],
            "traps": [_trap(m, v, p) for m, v in traps]}
    cases = [("clean", [f"Answer: {key}"], None, None)]
    cases += [("flawed", [f"Answer: {t['answer']}"], 0, t["misconception"]) for t in item["traps"]]
    return item, cases


def factors_multi(rng):
    n = rng.choice([12, 18, 20, 24, 28, 30, 36, 40, 42, 45])
    facs = [d for d in range(2, n) if n % d == 0]
    picks = rng.sample(facs, min(3, len(facs)))
    non = [m for m in (n * 2, n + 1, n - 1, 7, 11) if n % m and m not in picks]
    options = picks + rng.sample(non, 5 - len(picks))
    rng.shuffle(options)
    letters = "ABCDE"
    choices = {letters[i]: str(v) for i, v in enumerate(options)}
    key = sorted(letters[i] for i, v in enumerate(options) if n % v == 0)
    mult = next(letters[i] for i, v in enumerate(options) if v % n == 0 and v != n) \
        if any(v % n == 0 for v in options) else None
    p = {"n": n, "factors": ", ".join(map(str, sorted(picks)))}
    item = {"question": f"Which of the following are factors of {n}? Select all that apply.",
            "choices": choices, "answer": {"choices": key},
            "solution": [f"{n} ÷ each option: whole-number results are factors",
                         f"Answer: {', '.join(key)}"],
            "traps": [_trap("multi.picked_multiples", mult, p)] if mult else []}
    return item, [("clean", [f"Answer: {', '.join(key)}"], None, None)]


def compose(rng):
    a, b, k = rng.randint(2, 5), rng.randint(-6, 6), rng.randint(-3, 4)
    g = k * k
    ans = a * g + b
    wrong = (a * k + b) ** 2
    p = {"k": k, "g": g, "ans": ans}
    q = f"If f(x) = {a}x {'+' if b >= 0 else '−'} {abs(b)} and g(x) = x², what is f(g({k}))?"
    traps = [("func.composed_backwards", str(wrong))] if wrong != ans else []
    return _mc_item(rng, LETTERS_SAT, q, str(ans), traps, [str(ans + a), str(g)], p,
                    [f"g({k}) = {g}", f"f({g}) = {a}({g}) {'+' if b >= 0 else '−'} {abs(b)} = {ans}"])


def _poly(a: int, b: int, c: int) -> str:
    """'3x² − 2x + 5' with the exam's minus sign; zero terms left out."""
    out = ("" if a == 1 else str(a)) + "x²"
    for coef, var in ((b, "x"), (c, "")):
        if coef:
            mag = "" if abs(coef) == 1 and var else str(abs(coef))
            out += f" {'+' if coef > 0 else '−'} {mag}{var}"
    return out


def feval(rng):
    """v0.13: evaluate a quadratic function at a (usually negative) input."""
    a, b, c = rng.randint(1, 5), rng.randint(-7, 7), rng.randint(-9, 9)
    k = rng.choice([-5, -4, -3, -2, -1, 2, 3, 4])
    ans = a * k * k + b * k + c
    shown_k = f"−{-k}" if k < 0 else str(k)
    q = f"If f(x) = {_poly(a, b, c)}, what is f({shown_k})?"
    p = {"k": shown_k, "k2": k * k, "ans": ans}
    traps = [("func.negative_squared", str(-a * k * k + b * k + c))] if k < 0 else []
    item, cases = _mc_item(rng, LETTERS_SAT, q, str(ans), traps,
                           [str(a * k * k - b * k + c), str(ans + a), str(a * k + b * k + c)], p,
                           [f"f({shown_k}) = {a}({shown_k})² {'+' if b >= 0 else '−'} "
                            f"{abs(b)}({shown_k}) {'+' if c >= 0 else '−'} {abs(c)}",
                            f"f({shown_k}) = {ans}"],
                           "Substitute with brackets around the input.")
    worked = f"{a}*({k})^2 + ({b})*({k}) + ({c}) = {ans}"
    cases.insert(1, ("shortcut", [worked, cases[0][1][-1]], None, None))
    return item, cases


TEMPLATES.extend([
    Template("markup", "sat_math", "percentages", "Problem-Solving and Data Analysis",
             "multiple_choice", markup(LETTERS_SAT), ("pct.wrong_base",)),
    Template("ratio", "sat_math", "ratios_rates", "Problem-Solving and Data Analysis",
             "multiple_choice", ratio(LETTERS_SAT), ("ratio.wrong_part", "ratio.part_over_part")),
    Template("prob", "sat_math", "probability", "Problem-Solving and Data Analysis",
             "multiple_choice", probability(LETTERS_SAT),
             ("prob.forgot_complement", "prob.part_over_part")),
    Template("slope", "sat_math", "linear_functions", "Algebra", "multiple_choice", slope,
             ("slope.inverted", "slope.sign_mismatch")),
    Template("ineq", "sat_math", "linear_inequalities", "Algebra", "multiple_choice", inequality,
             ("ineq.boundary_included",)),
    Template("circle", "sat_math", "circles", "Geometry and Trigonometry", "multiple_choice",
             circle(LETTERS_SAT), ("circle.diameter_as_radius", "circle.used_circumference")),
    Template("trig", "sat_math", "trigonometry", "Geometry and Trigonometry", "multiple_choice",
             trig, ("trig.adjacent_over_hyp", "trig.opp_over_adj")),
    Template("qc", "gre_quant", "algebraic_comparison", "Algebra", "quantitative_comparison", qc,
             ("qc.assumed_positive",)),
    Template("factors", "gre_quant", "primes_factors", "Arithmetic", "multiple_choice_multi",
             factors_multi, ("multi.picked_multiples",)),
    Template("rem", "gre_quant", "integers_divisibility", "Arithmetic", "multiple_choice_one",
             remainder(LETTERS_GRE), ("rem.not_reduced",)),
    Template("median", "gre_quant", "median_mode_range", "Data Analysis", "numeric_entry", median,
             ("median.even_one_middle", "median.unsorted")),
    Template("succ", "gre_quant", "fractions_percents", "Arithmetic", "numeric_entry", successive,
             ("pct.added_successive",)),
    Template("rootsum", "gre_quant", "quadratic_equations", "Algebra", "numeric_entry", root_sum,
             ("quad.sum_sign",)),
    Template("circle", "gre_quant", "circles", "Geometry", "multiple_choice_one",
             circle(LETTERS_GRE), ("circle.diameter_as_radius", "circle.used_circumference")),
    Template("exp", "gmat_quant", "exponents_roots", "Algebra", "multiple_choice_one", exponents,
             ("exp.added_powers", "exp.multiplied_all")),
    Template("rem", "gmat_quant", "number_properties", "Arithmetic", "multiple_choice_one",
             remainder(LETTERS_GRE), ("rem.not_reduced",)),
    Template("work", "gmat_quant", "word_problems", "Algebra", "multiple_choice_one", work,
             ("work.averaged_times", "work.added_times")),
    Template("ratio", "gmat_quant", "ratios_rates", "Arithmetic", "multiple_choice_one",
             ratio(LETTERS_GRE), ("ratio.wrong_part", "ratio.part_over_part")),
    Template("fog", "act_math", "functions", "Functions", "multiple_choice", compose,
             ("func.composed_backwards",)),
    Template("feval", "act_math", "functions", "Functions", "multiple_choice", feval,
             ("func.negative_squared",)),
])


# v0.12: logical reasoning with answers proven by truth table (logic.py)
from prepzy_check import logic as _logic  # noqa: E402

def _lsat(name: str, skill: str, build, *errors: str) -> Template:
    return Template(name, "lsat", skill, "Logical Reasoning", "multiple_choice_one", build, errors)


L_ = _logic
TEMPLATES.extend([
    _lsat("cond", "conditional_reasoning", L_.build_item, L_.AC, L_.DA, L_.SWAP, L_.POSSIBLE,
          L_.CONTRADICTS),
    _lsat("chain", "conditional_reasoning", L_.build_chain, L_.AC, L_.SWAP, L_.CHAIN,
          L_.POSSIBLE, L_.CONTRADICTS),
    _lsat("trans", "conditional_translation", L_.build_trans, L_.SWAP, L_.UNLESS, L_.NODROP,
          L_.ILLICIT, L_.HALF),
    _lsat("equiv", "conditional_translation", L_.build_equiv, L_.CONVERSE_EQ, L_.HALF,
          L_.NODROP),
    _lsat("nsid", "necessary_sufficient", L_.build_nsid, L_.SWAP),
    _lsat("nsrel", "necessary_sufficient", L_.build_nsrel, L_.SWAP, L_.BICOND, L_.CONTRADICTS),
    _lsat("flaw", "argument_form", L_.build_flaw, L_.MISNAMED),
    _lsat("parallel", "argument_form", L_.build_parallel, L_.AC, L_.DA, L_.SWAP, L_.CHAIN,
          L_.UNLINKED, L_.ILLICIT),
])
