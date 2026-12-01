"""Transfer families (dev(7) review P0.1): a second, different kind of question for the most common maths mistakes.

A pattern is only marked mastered after a transfer question from a DIFFERENT family that can elicit the SAME
misconception. Before this module most SAT/GRE/GMAT patterns had a single family that set their trap, so they
could never be confirmed. Each family here puts the same error into a different kind of question (a word problem
instead of a bare equation, a map scale instead of a production rate, a decrease instead of an increase, a target
score instead of a missing value), computes its key and every trap from the parameters, explains each trap in its
own words, and is verified by code over many seeds (tests/test_v22_math_coverage.py) and at run time by the
learning engine (the key must grade correct and each trap must grade to its misconception).

They are TRANSFER_ONLY: the deterministic bank top-up (scripts/build_math_coverage.py) does not use them, so the
committed bank and the ids students have already seen do not change.
"""

from __future__ import annotations

import math
from fractions import Fraction

from prepzy_check.templates import LETTERS_GRE, LETTERS_SAT, TEMPLATES, Template, num
from prepzy_check.templates_more import _mc_item, _value_item
from prepzy_check import misconceptions as mc

SAT, GRE = LETTERS_SAT, LETTERS_GRE


def _trap_obj(m_id: str, answer: str, why: str, corrected: str) -> dict:
    return {"answer": answer, "error_type": mc.LIBRARY[m_id].error_type, "why": why, "corrected_step": corrected,
            "trap_values": [], "misconception": m_id}


def _build(rng, letters, q, key: str, traps: list[tuple[str, str, str, str]], fillers: list[str],
           solution: list[str], givens: list[str], key_values: dict, faster: str | None = None, prefix: str = ""):
    """An item whose traps carry item-specific explanations. traps: (misconception, value, why, corrected)."""
    seen, kept = {key}, []
    for t in traps:
        if t[1] not in seen:
            kept.append(t)
            seen.add(t[1])
    if letters:
        item, _ = _mc_item(rng, letters, q, key, [], [t[1] for t in kept] + fillers, {}, solution, faster, prefix)
        at = {v[len(prefix):]: k for k, v in item["choices"].items()}
        item["traps"] = [_trap_obj(m, at[v], why, cor) for m, v, why, cor in kept if v in at]
        cases = [("clean", [f"Answer: {item['answer']['choice']}"], None, None)]
    else:
        item, _ = _value_item(q, key, [], {}, solution, faster)
        item["traps"] = [_trap_obj(m, v, why, cor) for m, v, why, cor in kept]
        cases = [("clean", [f"Answer: {key}"], None, None)]
    cases += [("flawed", [f"Answer: {t['answer']}"], 0, t["misconception"]) for t in item["traps"]]
    kv = {k: (int(v) if Fraction(v).denominator == 1 else float(v)) for k, v in key_values.items()}
    item.update(givens=givens, key_values=kv)
    return item, cases


# ------------------------------------------------------------------ linear equations from a word problem
def lin_word(letters):
    """lin.move_term_keeps_sign, lin.stopped_early: a fee + per-hour bill, instead of a bare equation."""
    def build(rng):
        while True:
            a, x, b = rng.randint(3, 12), rng.randint(2, 15), rng.randint(5, 60)
            d = a * x + b
            if (d + b) % a == 0 and (d + b) // a != x and d - b != x:
                break
        who = rng.choice(["plumber", "tutor", "electrician", "dog walker"])
        q = (f"A {who} charges a fixed fee of ${b} plus ${a} for each hour worked. A customer's bill was ${d}. "
             f"For how many hours was the customer charged?")
        traps = [("lin.move_term_keeps_sign", num((d + b) // a),
                  f"The fixed fee ${b} was added to the bill instead of subtracted: {a}h + {b} = {d} gives "
                  f"{a}h = {d} − {b}, not {d} + {b}.", f"{a}h = {d} − {b} = {d - b}, so h = {x}"),
                 ("lin.stopped_early", num(d - b),
                  f"{d - b} is the cost of the hours ({a}h), not the number of hours: divide by {a}.",
                  f"h = {d - b}/{a} = {x}")]
        return _build(rng, letters, q, num(x), traps, [num(x + 1), num(x + 2), num(2 * x)],
                      [f"{a}h + {b} = {d}", f"{a}h = {d - b}", f"h = {x}"], [f"{a}*h + {b} = {d}"], {"h": x},
                      "Take off the fixed fee, then divide by the hourly rate.")
    return build


# ------------------------------------------------------------------ percentages
def pct_sale(letters):
    """pct.wrong_base: the original price before a DISCOUNT (pctrev asks about an increase)."""
    def build(rng):
        while True:
            pct = rng.choice([10, 20, 25, 40, 50])
            P = rng.randrange(40, 401, 20)
            s = Fraction(P * (100 - pct), 100)
            wrong = s + Fraction(s * pct, 100)
            if s.denominator == 1 and wrong.denominator == 1 and wrong != P:
                break
        s = int(s)
        thing = rng.choice(["coat", "lamp", "bicycle", "suitcase"])
        q = f"In a sale, a {thing} costs ${s}, which is {pct}% less than its original price. What was the original price?"
        f = num(Fraction(100 - pct, 100))
        traps = [("pct.wrong_base", num(wrong),
                  f"{pct}% was added back on the sale price (${s}); the {pct}% was taken off the ORIGINAL price.",
                  f"{f} × P = {s}, so P = {P}")]
        return _build(rng, letters, q, num(P), traps, [num(P + 20), num(s + pct), num(P - 20)],
                      [f"{f}P = {s}", f"P = {s}/{f} = {P}"], [f"{f}*P = {s}"], {"P": P}, prefix="$")
    return build


def pct_drop(letters):
    """pctchg.new_as_base: a percent DECREASE (pctchg asks about an increase)."""
    def build(rng):
        r = rng.choice([20, 50, 60, 75, 80])
        while True:
            a = rng.randrange(40, 401, 20)
            b = Fraction(a * (100 - r), 100)
            if b.denominator == 1 and b > 0:
                break
        b = int(b)
        on_new = Fraction((a - b) * 100, b)
        what = rng.choice([("The number of visitors to a museum fell from {a} to {b} a day.", "visitors"),
                           ("A shop's monthly sales fell from {a} to {b} units.", "sales")])
        q = what[0].format(a=a, b=b) + " By what percent did they decrease?"
        traps = [("pctchg.new_as_base", num(on_new),
                  f"The drop ({a - b}) was divided by the new value {b}; a percent change is measured from the "
                  f"original value {a}.", f"{a - b}/{a} × 100 = {r}%")]
        return _build(rng, letters, q, num(r), traps, [num(100 - r), num(a - b), num(r + 10)],
                      [f"Decrease = {a} − {b} = {a - b}", f"{a - b}/{a} × 100 = {r}"],
                      [f"({a} - {b})/{a}*100 = r"], {"r": r})
    return build


# ------------------------------------------------------------------ rates and ratios
def rate_map(letters):
    """rate.additive, rate.inverted: a map scale instead of a production rate."""
    def build(rng):
        while True:
            t1, u, t2 = rng.randint(2, 6), rng.randint(5, 25), rng.randint(3, 12)
            d1 = u * t1
            if t2 != t1 and (d1 * t1) % t2 == 0 and d1 * t1 // t2 != u * t2:
                break
        ans = u * t2
        q = (f"On a map, {t1} centimetres represent {d1} kilometres. How many kilometres do {t2} centimetres "
             f"represent?")
        traps = [("rate.additive", num(d1 + t2 - t1),
                  f"The scale was treated as adding {t2 - t1} to the distance; a scale multiplies: each centimetre "
                  f"is {u} km.", f"{u} × {t2} = {ans}"),
                 ("rate.inverted", num(d1 * t1 // t2),
                  f"The proportion was set up upside down; km ÷ cm stays the same: {d1}/{t1} = n/{t2}.",
                  f"n = {d1} × {t2}/{t1} = {ans}")]
        return _build(rng, letters, q, num(ans), traps, [num(ans + u), num(d1 * t2), num(ans - u)],
                      [f"1 cm = {d1}/{t1} = {u} km", f"{t2} cm = {u} × {t2} = {ans} km"],
                      [f"{d1}/{t1} = n/{t2}"], {"n": ans}, "Find what one centimetre stands for.")
    return build


def ratio_mix(letters):
    """ratio.part_over_part, ratio.wrong_part: a mixture to be made, instead of a group to be split."""
    def build(rng):
        while True:
            a, b = rng.choice([(1, 3), (2, 3), (3, 5), (1, 4), (2, 5), (3, 4), (4, 5)])
            k = rng.randint(2, 12)
            T = (a + b) * k
            if (T * b) % a == 0 and T * b // a != b * k:
                break
        ans, other = b * k, a * k
        mix = rng.choice([("concentrate", "water", "litres of a drink"), ("cement", "sand", "kilograms of mortar"),
                          ("red paint", "white paint", "litres of pink paint")])
        q = (f"{mix[0].capitalize()} and {mix[1]} are mixed in the ratio {a} : {b}. How much {mix[1]} is needed "
             f"to make {T} {mix[2]}?")
        traps = [("ratio.wrong_part", num(other),
                  f"{other} is the amount of {mix[0]} ({a} of the {a + b} parts); the question asks for {mix[1]}.",
                  f"{T} × {b}/{a + b} = {ans}"),
                 ("ratio.part_over_part", num(T * b // a),
                  f"{b}/{a} compares the two parts; the share of the whole mixture is {b}/{a + b}.",
                  f"{T} × {b}/{a + b} = {ans}")]
        return _build(rng, letters, q, num(ans), traps, [num(ans + k), num(T - 1), num(T)],
                      [f"{mix[1]} is {b}/{a + b} of the mixture", f"{T} × {b}/{a + b} = {ans}"],
                      [f"{a}*w = {b}*({T} - w)"], {"w": ans}, f"One part is {T}/{a + b} = {k}.")
    return build


# ------------------------------------------------------------------ averages
def mean_target(letters):
    """mean.total_from_wrong_count: the score needed for a target average, instead of a missing value."""
    def build(rng):
        while True:
            n, m = rng.randint(4, 7), rng.randint(60, 85)
            M = m + rng.randint(1, 4)
            ans = n * M - (n - 1) * m
            if ans <= 100 and ans != M:
                break
        wrong = (n - 1) * M - (n - 1) * m
        q = (f"A student's average score on {n - 1} tests is {m}. What score does she need on test {n} to raise "
             f"her average for all {n} tests to {M}?")
        traps = [("mean.total_from_wrong_count", num(wrong),
                  f"The new total was rebuilt with {n - 1} tests ({n - 1} × {M}); an average of {M} over {n} tests "
                  f"needs a total of {n} × {M}.", f"{n} × {M} − {n - 1} × {m} = {ans}")]
        return _build(rng, letters, q, num(ans), traps, [num(M), num(ans - 2), num(ans + n)],
                      [f"Needed total = {n} × {M} = {n * M}", f"Total so far = {n - 1} × {m} = {(n - 1) * m}",
                       f"Score needed = {n * M} − {(n - 1) * m} = {ans}"],
                      [f"({n - 1}*{m} + s)/{n} = {M}"], {"s": ans})
    return build


def avg_left(letters):
    """avg.gave_new_mean, avg.old_count: someone LEAVES the group (avgnew adds a number)."""
    def build(rng):
        while True:
            n, A = rng.randint(5, 10), rng.randint(20, 60)
            B = A + rng.choice([-3, -2, -1, 1, 2, 3])
            ans = n * A - (n - 1) * B
            old = n * A - n * B
            if ans > 0 and len({ans, B, old}) == 3 and old > 0:
                break
        thing = rng.choice([("players on a team", "weight, in kilograms,"), ("parcels in a van", "mass, in kilograms,"),
                            ("employees in a team", "age, in years,")])
        q = (f"The average {thing[1]} of {n} {thing[0]} is {A}. When one of them leaves, the average of the "
             f"remaining {n - 1} is {B}. What is the {thing[1].split(',')[0]} of the one who left?")
        traps = [("avg.gave_new_mean", num(B),
                  f"{B} is the new average, not the value that left.", f"{n} × {A} − {n - 1} × {B} = {ans}"),
                 ("avg.old_count", num(old),
                  f"The new total was found with {n} instead of the {n - 1} that remain.",
                  f"{n} × {A} − {n - 1} × {B} = {ans}")]
        return _build(rng, letters, q, num(ans), traps, [num(A), num(ans + n), num(abs(ans - 1))],
                      [f"Old total = {n} × {A} = {n * A}", f"New total = {n - 1} × {B} = {(n - 1) * B}",
                       f"Left = {n * A} − {(n - 1) * B} = {ans}"],
                      [f"({n}*{A} - x)/{n - 1} = {B}"], {"x": ans})
    return build


# ------------------------------------------------------------------ number properties
def lcm_lights(letters):
    """lcm.used_gcd, lcm.used_product: two repeating events, instead of 'the least common multiple of'."""
    def build(rng):
        while True:
            g = rng.randint(2, 6)
            p, q_ = rng.sample([2, 3, 4, 5, 7], 2)
            if math.gcd(p, q_) == 1:
                break
        a, b = g * p, g * q_
        ans = a * b // math.gcd(a, b)
        what = rng.choice([("Two lighthouses flash", "seconds"), ("Two buses leave a station", "minutes"),
                           ("Two alarms beep", "minutes")])
        q = (f"{what[0]} every {a} and every {b} {what[1]}. They do so together now. After how many {what[1]} "
             f"will they next do so together?")
        traps = [("lcm.used_gcd", num(math.gcd(a, b)),
                  f"{math.gcd(a, b)} is the largest number dividing both; the next time together is the smallest "
                  f"number both divide.", f"lcm({a}, {b}) = {ans}"),
                 ("lcm.used_product", num(a * b),
                  f"{a} × {b} is a common time, but not the first: {a} and {b} share the factor {math.gcd(a, b)}.",
                  f"{a} × {b}/{math.gcd(a, b)} = {ans}")]
        return _build(rng, letters, q, num(ans), traps, [num(ans + a), num(a + b), num(2 * ans)],
                      [f"Multiples of {a} and {b}: the first in both lists is {ans}"],
                      [f"t = {a}*{b}/{math.gcd(a, b)}"], {"t": ans})
    return build


_REG = [
    ("linword", "sat_math", "linear_equations_one_variable", "Algebra", "multiple_choice", lin_word(SAT),
     ("lin.move_term_keeps_sign", "lin.stopped_early")),
    ("linword", "gre_quant", "linear_equations", "Algebra", "numeric_entry", lin_word(None),
     ("lin.move_term_keeps_sign", "lin.stopped_early")),
    ("linword", "gmat_quant", "equations_inequalities", "Algebra", "multiple_choice_one", lin_word(GRE),
     ("lin.move_term_keeps_sign", "lin.stopped_early")),
    ("pctsale", "gre_quant", "percent_change", "Arithmetic", "multiple_choice_one", pct_sale(GRE), ("pct.wrong_base",)),
    ("pctsale", "gmat_quant", "percents", "Arithmetic", "multiple_choice_one", pct_sale(GRE), ("pct.wrong_base",)),
    ("pctdrop", "gre_quant", "percent_change", "Arithmetic", "numeric_entry", pct_drop(None), ("pctchg.new_as_base",)),
    ("pctdrop", "gmat_quant", "percents", "Arithmetic", "multiple_choice_one", pct_drop(GRE), ("pctchg.new_as_base",)),
    ("ratemap", "sat_math", "ratios_rates", "Problem-Solving and Data Analysis", "multiple_choice", rate_map(SAT),
     ("rate.additive", "rate.inverted")),
    ("ratemap", "gre_quant", "ratios_algebra", "Algebra", "multiple_choice_one", rate_map(GRE),
     ("rate.additive", "rate.inverted")),
    ("ratemap", "gmat_quant", "ratios_rates", "Arithmetic", "multiple_choice_one", rate_map(GRE),
     ("rate.additive", "rate.inverted")),
    ("ratiomix", "sat_math", "ratios_rates", "Problem-Solving and Data Analysis", "multiple_choice", ratio_mix(SAT),
     ("ratio.part_over_part", "ratio.wrong_part")),
    ("ratiomix", "gre_quant", "ratios_algebra", "Algebra", "multiple_choice_one", ratio_mix(GRE),
     ("ratio.part_over_part", "ratio.wrong_part")),
    ("ratiomix", "gmat_quant", "ratios_rates", "Arithmetic", "multiple_choice_one", ratio_mix(GRE),
     ("ratio.part_over_part", "ratio.wrong_part")),
    ("meantarget", "sat_math", "center_spread", "Problem-Solving and Data Analysis", "multiple_choice", mean_target(SAT),
     ("mean.total_from_wrong_count",)),
    ("meantarget", "gre_quant", "averages", "Data Analysis", "numeric_entry", mean_target(None),
     ("mean.total_from_wrong_count",)),
    ("meantarget", "gmat_quant", "statistics", "Arithmetic", "multiple_choice_one", mean_target(GRE),
     ("mean.total_from_wrong_count",)),
    ("avgleft", "gre_quant", "averages", "Data Analysis", "numeric_entry", avg_left(None),
     ("avg.gave_new_mean", "avg.old_count")),
    ("avgleft", "gmat_quant", "statistics", "Arithmetic", "multiple_choice_one", avg_left(GRE),
     ("avg.gave_new_mean", "avg.old_count")),
    ("lcmlights", "gre_quant", "integers_divisibility", "Arithmetic", "multiple_choice_one", lcm_lights(GRE),
     ("lcm.used_gcd", "lcm.used_product")),
    ("lcmlights", "gmat_quant", "number_properties", "Arithmetic", "multiple_choice_one", lcm_lights(GRE),
     ("lcm.used_gcd", "lcm.used_product")),
]

TRANSFER_ONLY = frozenset(n for n, *_ in _REG)
TEMPLATES.extend(Template(n, c, s, a, f, b, m) for n, c, s, a, f, b, m in _REG)
