"""v0.16 blueprint-gap templates.

SAT Math "Advanced Math" is ~35% of the real test but had two skills with one item each
(nonlinear_functions, equivalent_expressions). The enhanced ACT Math had no Number and Quantity
area, one Statistics and Probability item and right-triangle-only Geometry. These templates fill
those gaps. As in templates_more.py every key is computed in code and every wrong option is a
named misconception evaluated on the item's own numbers. Each template also emits labelled
working cases: a clean worked solution, a shortcut (one-line) solution and a flawed working whose
first line is an arithmetic slip.
"""

from __future__ import annotations

from fractions import Fraction

from prepzy_check import misconceptions as mc
from prepzy_check.templates import LETTERS_SAT, TEMPLATES, Template, num
from prepzy_check.templates_more import _mc_item, _value_item

NEW = [
    # ---------------------------------------------------------------- SAT nonlinear functions
    mc.Misconception("func.compose_product", "nonlinear_functions", "concept",
                     "Multiplied f and g instead of composing them",
                     "f(g(x)) feeds the output of g into f; it is not f({k}) × g({k}).",
                     "g({k}) = {g}, then f({g}) = {ans}",
                     ("In f(g(x)), what is the input of f?",)),
    mc.Misconception("func.inner_constant_dropped", "nonlinear_functions", "slip",
                     "Left the constant out when evaluating the inner function",
                     "g({k}) = ({k})² + {c} = {g}; the + {c} was left out before applying f.",
                     "g({k}) = {g}, then f({g}) = {ans}",
                     ("Did you evaluate every term of g?",)),
    mc.Misconception("model.times_t", "nonlinear_functions", "concept",
                     "Treated repeated growth as repeated addition of the factor",
                     "Each step multiplies by {f}, so after {t} steps the amount is multiplied by "
                     "{f}^{t}, not by {f} × {t}.", "{P} × {f}^{t} = {ans}",
                     ("What does 'doubles every hour' do after 3 hours: × 2 × 3, or × 2 × 2 × 2?",)),
    mc.Misconception("model.extra_step", "nonlinear_functions", "slip",
                     "Counted the starting amount as one extra step",
                     "The start (time 0) is the given amount; {t} steps means {f}^{t}, not "
                     "{f} to the power {t} + 1.", "{P} × {f}^{t} = {ans}",
                     ("How many multiplications happen in {t} steps?",)),
    mc.Misconception("model.pct_as_factor", "nonlinear_functions", "concept",
                     "Used the percent change itself as the growth factor",
                     "A change of {pct}% multiplies by {f}, not by {pct_dec}.",
                     "{P} × {f}^{t} = {ans}",
                     ("If a quantity grows by 20%, what is the new amount as a multiple of the old?",)),
    mc.Misconception("rad.no_square", "nonlinear_functions", "concept",
                     "Did not square both sides of a radical equation",
                     "Square both sides to remove the root: the right side becomes {b}² = {b2}, "
                     "not {b}.", "{a}x = {b2} − ({c}), x = {ans}",
                     ("What undoes a square root?",)),
    mc.Misconception("rad.sign_flip", "nonlinear_functions", "slip",
                     "Added the constant instead of subtracting it after squaring",
                     "After squaring, {a}x + ({c}) = {b2}, so the constant moves across with the "
                     "opposite sign.", "{a}x = {b2} − ({c}), x = {ans}",
                     ("What happens to a constant when it moves across the = sign?",)),
    mc.Misconception("rad.forgot_constant", "nonlinear_functions", "slip",
                     "Dropped the constant inside the radical",
                     "The radicand is {a}x + ({c}); squaring {b} gives {b2}, and the {c} still "
                     "has to be moved across.", "{a}x = {b2} − ({c}), x = {ans}",
                     ("Is there anything else inside the radical besides {a}x?",)),
    mc.Misconception("abs.single_solution", "nonlinear_functions", "concept",
                     "Found only one solution of an absolute-value equation",
                     "|x − ({a})| = {b} has two solutions, {hi} and {lo}; only {hi} was counted.",
                     "{hi} + ({lo}) = {ans}",
                     ("What two numbers are exactly {b} away from {a}?",)),
    mc.Misconception("abs.negated_only_x", "nonlinear_functions", "slip",
                     "Negated only x in the second case",
                     "The second case is x − ({a}) = −{b}; writing −x − ({a}) = {b} gives "
                     "the wrong root.", "{hi} + ({lo}) = {ans}",
                     ("When you negate one side of an equation, what happens to every term?",)),
    mc.Misconception("abs.sign_of_centre", "nonlinear_functions", "slip",
                     "Used the wrong sign for the centre of the absolute value",
                     "|x − ({a})| = {b} is centred at {a}, not at {na}; the solutions sit "
                     "{b} either side of {a}.", "{hi} + ({lo}) = {ans}",
                     ("What value of x makes the expression inside the bars zero?",)),
    # ---------------------------------------------------------------- SAT equivalent expressions
    mc.Misconception("expand.dropped_cross_terms", "equivalent_expressions", "concept",
                     "Multiplied only the first and last terms",
                     "FOIL has four products; the outer and inner products make the x-term.",
                     "{first} + {outer} + {inner} + {last} = {ans}",
                     ("How many products does (a + b)(c + d) have?",)),
    mc.Misconception("expand.partial_distribution", "equivalent_expressions", "slip",
                     "Forgot the leading coefficient when multiplying the outer term",
                     "The outer product is {m}x × {b}, so its coefficient is {m} × {b}, not {b}.",
                     "{first} + {outer} + {inner} + {last} = {ans}",
                     ("What is the outer product of ({m}x + {a}) and (x + {b})?",)),
    mc.Misconception("expand.added_constants", "equivalent_expressions", "concept",
                     "Added the constants instead of multiplying them",
                     "The last terms multiply: ({a}) × ({b}) = {ab}; they are not added.",
                     "{first} + {outer} + {inner} + {last} = {ans}",
                     ("Do you add or multiply the last terms in FOIL?",)),
    mc.Misconception("diffsq.squared_binomial", "equivalent_expressions", "concept",
                     "Factored a difference of squares as a perfect square",
                     "(ax − b)² has a middle term; a difference of squares factors as "
                     "(ax − b)(ax + b).", "{A2}x² − {B2} = ({a}x − {b})({a}x + {b})",
                     ("What is the middle term of (ax − b)²?",)),
    mc.Misconception("diffsq.coefficient_not_rooted", "equivalent_expressions", "slip",
                     "Used the coefficient itself instead of its square root",
                     "{A2} = {a}², so each factor starts with {a}, not {A2}.",
                     "{A2}x² − {B2} = ({a}x − {b})({a}x + {b})",
                     ("What number squared gives {A2}?",)),
    mc.Misconception("diffsq.constant_not_rooted", "equivalent_expressions", "slip",
                     "Used the constant itself instead of its square root",
                     "{B2} = {b}², so each factor ends in {b}, not {B2}.",
                     "{A2}x² − {B2} = ({a}x − {b})({a}x + {b})",
                     ("What number squared gives {B2}?",)),
    mc.Misconception("combine.sign_not_distributed", "equivalent_expressions", "slip",
                     "Subtracted only the first term of the second bracket",
                     "The minus sign applies to every term in the second bracket.",
                     "a = {a}, b = {b}, c = {c}, a + b + c = {ans}",
                     ("What is −(x² + 2x − 3) with the brackets removed?",)),
    mc.Misconception("combine.added_brackets", "equivalent_expressions", "misread",
                     "Added the two brackets instead of subtracting",
                     "The question subtracts the second expression.",
                     "a = {a}, b = {b}, c = {c}, a + b + c = {ans}",
                     ("Which operation joins the two brackets?",)),
    # ---------------------------------------------------------------- ACT statistics & probability
    mc.Misconception("prob.equal_outcomes", "probability", "concept",
                     "Treated the colours as equally likely",
                     "The counts differ; the probability is the number of favourable items "
                     "({fav}) over all {total}.", "{fav}/{total}",
                     ("Are there the same number of items of each colour?",)),
    mc.Misconception("stats.mean_forgot_divide", "statistics", "slip",
                     "Gave the sum without dividing by the count",
                     "A mean is the sum divided by how many values there are ({n}).",
                     "{total}/{n} = {ans}", ("Total of the values, then what?",)),
    mc.Misconception("stats.median_for_mean", "statistics", "concept",
                     "Gave the median when asked for the mean",
                     "The mean uses every value: add them up and divide by {n}.",
                     "{total}/{n} = {ans}", ("Which measure adds the values?",)),
    mc.Misconception("stats.wrong_count", "statistics", "slip",
                     "Divided by one less than the number of values",
                     "There are {n} values, so divide the sum by {n}, not {n1}.",
                     "{total}/{n} = {ans}", ("How many values are in the list?",)),
    mc.Misconception("stats.mean_for_median", "statistics", "concept",
                     "Gave the mean when asked for the median",
                     "The median is the middle value of the sorted list, not the average of all.",
                     "sorted: {sorted}; median = {ans}", ("Which measure needs the list in order?",)),
    mc.Misconception("stats.middle_position", "statistics", "misread",
                     "Gave the position of the middle value instead of the value",
                     "The median is the value in the middle position ({pos}), not the number "
                     "{pos}.", "sorted: {sorted}; median = {ans}",
                     ("Is the answer a position in the list or a value?",)),
    # ---------------------------------------------------------------- ACT area and volume
    mc.Misconception("vol.surface_for_volume", "area_volume", "concept",
                     "Used the surface-area formula for volume",
                     "Volume is length × width × height; adding face areas gives surface area.",
                     "{l} × {w} × {h} = {ans}",
                     ("Does the question ask for space inside or the covering?",)),
    mc.Misconception("vol.added_dimensions", "area_volume", "concept",
                     "Added the three dimensions",
                     "Volume multiplies length, width and height.", "{l} × {w} × {h} = {ans}",
                     ("How many cubes fit along each edge, and what do you do with the counts?",)),
    mc.Misconception("vol.base_area_only", "area_volume", "slip",
                     "Found the base area and stopped",
                     "{l} × {w} is the area of the base; multiply by the height {h} for volume.",
                     "{l} × {w} × {h} = {ans}", ("What is left to multiply after the base area?",)),
    mc.Misconception("vol.diameter_as_radius", "area_volume", "concept",
                     "Used the diameter as the radius in the volume formula",
                     "The radius is half the diameter: r = {r}, so V = π × {r}² × {h}.",
                     "V = π × {r}² × {h} = {ans}", ("Were you given the radius or the diameter?",)),
    mc.Misconception("vol.radius_not_squared", "area_volume", "slip",
                     "Did not square the radius in the volume formula",
                     "V = πr²h: the radius is squared ({r}² = {r2}).",
                     "V = π × {r}² × {h} = {ans}", ("Which quantity in πr²h is squared?",)),
    mc.Misconception("vol.lateral_for_volume", "area_volume", "concept",
                     "Used the side-area formula 2πrh as the volume",
                     "2πrh is the area of the curved side; volume is the base area πr² times "
                     "the height.", "V = π × {r}² × {h} = {ans}",
                     ("Is the answer an area of a surface, or a space inside?",)),
    mc.Misconception("circle.radius_not_squared", "area_volume", "slip",
                     "Did not square the radius in the area formula",
                     "A = πr²; with r = {r} that is π × {r2}, not π × {r}.",
                     "A = π × {r}² = {ans}", ("Which quantity in πr² is squared?",)),
    # ---------------------------------------------------------------- ACT number and quantity
    mc.Misconception("numq.multiplied_exponents", "number_quantity", "concept",
                     "Multiplied the exponents when multiplying powers of the same base",
                     "Same base, multiply the powers: add the exponents ({m} + {n}), then subtract "
                     "{k} for the division.", "{b}^({m} + {n} − {k}) = {b}^{e} = {ans}",
                     ("What happens to exponents when you multiply powers of one base?",)),
    mc.Misconception("numq.added_when_dividing", "number_quantity", "slip",
                     "Added the exponent of the divisor instead of subtracting",
                     "Dividing powers of one base subtracts the exponent {k}.",
                     "{b}^({m} + {n} − {k}) = {b}^{e} = {ans}",
                     ("What happens to the exponents when you divide powers of one base?",)),
    mc.Misconception("numq.base_multiplied", "number_quantity", "concept",
                     "Multiplied the bases when multiplying powers",
                     "{b}^{m} × {b}^{n} keeps the base {b}; only the exponents combine.",
                     "{b}^({m} + {n} − {k}) = {b}^{e} = {ans}",
                     ("Does the base change when you multiply powers of the same base?",)),
    mc.Misconception("numq.sci_not_normalised", "number_quantity", "slip",
                     "Left the coefficient above 10 in scientific notation",
                     "{prod} × 10^{pq_sum} has the right value but the coefficient must be "
                     "between 1 and 10: {prod} = {c} × 10.",
                     "{prod} × 10^{pq_sum} = {c} × 10^{r}",
                     ("Is the coefficient at least 1 and less than 10?",)),
    mc.Misconception("numq.carry_forgotten", "number_quantity", "slip",
                     "Forgot to carry the extra power of ten when normalising",
                     "Writing {prod} as {c} × 10 adds 1 to the exponent: {pq_sum} + 1 = {r}.",
                     "{prod} × 10^{pq_sum} = {c} × 10^{r}",
                     ("When the coefficient shrinks by a factor of 10, what happens to the exponent?",)),
    mc.Misconception("numq.exponents_multiplied", "number_quantity", "concept",
                     "Multiplied the exponents of the powers of ten",
                     "10^{p} × 10^{q} = 10^({p} + {q}); exponents add.",
                     "{prod} × 10^{pq_sum} = {c} × 10^{r}",
                     ("What do you do to exponents when multiplying powers of 10?",)),
    mc.Misconception("numq.root_as_sum", "number_quantity", "concept",
                     "Split a square root of a product into a sum",
                     "√({k2}·{m}) = √{k2} × √{m} = {k}√{m}; roots of a product multiply, they "
                     "do not add.", "√{rad} = √{k2} × √{m} = {k}√{m}",
                     ("What is the rule for the root of a product?",)),
    mc.Misconception("numq.root_not_taken", "number_quantity", "slip",
                     "Took the perfect square out without square-rooting it",
                     "√{k2} = {k}, so the number outside the radical is {k}, not {k2}.",
                     "√{rad} = √{k2} × √{m} = {k}√{m}", ("What is the square root of {k2}?",)),
    mc.Misconception("numq.dropped_radical", "number_quantity", "slip",
                     "Multiplied the outside number by the radicand and dropped the radical",
                     "{k}√{m} keeps its radical; the {m} stays under the root.",
                     "√{rad} = {k}√{m}", ("Does the {m} stay under the root sign?",)),
    mc.Misconception("numq.added_radicands", "number_quantity", "concept",
                     "Added under the radical when adding like radicals",
                     "Like radicals add their coefficients: {a}√{m} + {b}√{m} = {s}√{m}; the "
                     "radicand does not change.", "({a} + {b})√{m} = {s}√{m}",
                     ("What do {a}√{m} and {b}√{m} have in common, like {a}x and {b}x?",)),
    mc.Misconception("numq.multiplied_coefficients", "number_quantity", "concept",
                     "Multiplied the coefficients when adding like radicals",
                     "Adding like radicals adds the coefficients: {a} + {b} = {s}.",
                     "({a} + {b})√{m} = {s}√{m}",
                     ("Would {a}x + {b}x be {a}{b}x?",)),
    mc.Misconception("numq.multiplied_radicands", "number_quantity", "concept",
                     "Multiplied the numbers under and outside the radical",
                     "The radical stays: {a}√{m} + {b}√{m} = {s}√{m}, not {s} × {m}.",
                     "({a} + {b})√{m} = {s}√{m}",
                     ("Does the radical sign disappear when you add like radicals?",)),
]
for m_ in NEW:
    mc.LIBRARY.setdefault(m_.id, m_)
mc.STAGE.update({"func.compose_product": "formulate", "model.times_t": "formulate",
                 "model.pct_as_factor": "model", "rad.no_square": "formulate",
                 "abs.single_solution": "formulate", "expand.dropped_cross_terms": "compute",
                 "diffsq.squared_binomial": "formulate", "combine.added_brackets": "read",
                 "stats.middle_position": "read", "vol.lateral_for_volume": "model",
                 "numq.sci_not_normalised": "answer", "numq.carry_forgotten": "compute"})


# ---------------------------------------------------------------------- helpers

MINUS = "−"


def _signed_text(n: int) -> str:
    return f"+ {n}" if n > 0 else f"{MINUS} {-n}"


def _lin(m: int, a: int, var: str = "x") -> str:
    lead = var if m == 1 else f"{m}{var}"
    return f"{lead} {_signed_text(a)}"


def _quad_poly(a: int, b: int, c: int) -> str:
    """'3x² − 2x + 5'; zero terms left out."""
    out = ("" if a == 1 else str(a)) + "x²"
    for coef, var in ((b, "x"), (c, "")):
        if coef:
            mag = "" if abs(coef) == 1 and var else str(abs(coef))
            out += f" {'+' if coef > 0 else MINUS} {mag}{var}"
    return out


def _ascii(n: int) -> str:
    """An integer for working lines: negatives in brackets."""
    return f"({n})" if n < 0 else str(n)


def _plus(n: int) -> str:
    return f"+ {n}" if n >= 0 else f"- {-n}"


def _with_working(item, cases, work: list[str], shortcut: list[str], slip: list[str]):
    """Add the clean worked solution, a one-line shortcut and a flawed working whose first
    line is an arithmetic slip (so first_wrong is 0)."""
    answer = cases[0][1][-1]
    cases = list(cases)
    cases += [("clean", work + [answer], None, None),
              ("shortcut", shortcut + [answer], None, None),
              ("flawed", slip, 0, None)]
    return item, cases


class _Thin(Exception):
    """A parameter draw whose named wrong answers collide with the key or each other."""


def _need(key: str, traps: list[tuple[str, str]], at_least: int) -> None:
    taken, n = {key}, 0
    for _, v in traps:
        if v not in taken:
            taken.add(v)
            n += 1
    if n < at_least:
        raise _Thin


def retry(build):
    """Redraw until every item has enough distinct, named wrong answers."""
    def wrapped(rng):
        for _ in range(200):
            try:
                return build(rng)
            except _Thin:
                continue
        raise RuntimeError(f"{build.__name__}: no draw with enough distinct traps")
    wrapped.__name__ = build.__name__
    return wrapped


def _mc(rng, q, key, traps, fillers, params, solution, faster, work, shortcut, slip,
        letters=LETTERS_SAT):
    _need(key, traps, len(letters) - 1)
    item, cases = _mc_item(rng, letters, q, key, traps, fillers, params, solution, faster)
    return _with_working(item, cases, work, shortcut, slip)


def _val(q, key, traps, params, solution, faster, work, shortcut, slip):
    _need(key, traps, 2)
    item, cases = _value_item(q, key, traps, params, solution, faster)
    return _with_working(item, cases, work, shortcut, slip)


# ---------------------------------------------------------------------- SAT: nonlinear functions

@retry
def composition(rng):
    a = rng.randint(2, 6)
    b = rng.choice([x for x in range(-9, 10) if x])
    c = rng.randint(1, 9)
    k = rng.choice([-4, -3, -2, -1, 1, 2, 3, 4, 5])
    g = k * k + c
    ans = a * g + b
    backwards = (a * k + b) ** 2 + c
    product = (a * k + b) * g
    dropped = a * k * k + b
    shown = f"{MINUS}{-k}" if k < 0 else str(k)
    p = {"k": shown, "g": g, "ans": ans, "c": c}
    q = (f"If f(x) = {a}x {_signed_text(b)} and g(x) = x² + {c}, what is the value of "
         f"f(g({shown}))?")
    traps = [("func.composed_backwards", num(backwards)), ("func.compose_product", num(product)),
             ("func.inner_constant_dropped", num(dropped))]
    work = [f"{_ascii(k)}^2 + {c} = {g}", f"{a}*{g} {_plus(b)} = {ans}"]
    short = [f"{a}*({_ascii(k)}^2 + {c}) {_plus(b)} = {ans}"]
    slip = [f"{_ascii(k)}^2 + {c} = {g + 1}", f"{a}*{g + 1} {_plus(b)} = {ans + a}"]
    return _mc(rng, q, num(ans), traps, [num(ans + a), num(ans - a)], p,
               [f"g({shown}) = ({shown})² + {c} = {g}",
                f"f({g}) = {a}({g}) {_signed_text(b)} = {ans}"],
               "Work from the inside out: evaluate g first, then put the result into f.",
               work, short, slip)


GROWTH = [("doubles", Fraction(2), None), ("triples", Fraction(3), None),
          ("is cut in half", Fraction(1, 2), None),
          ("increases by 50%", Fraction(3, 2), 50), ("increases by 20%", Fraction(6, 5), 20),
          ("increases by 25%", Fraction(5, 4), 25), ("decreases by 20%", Fraction(4, 5), 20),
          ("decreases by 25%", Fraction(3, 4), 25), ("decreases by 40%", Fraction(3, 5), 40),
          ("increases by 10%", Fraction(11, 10), 10)]
CONTEXTS = [("A colony begins with {P} bacteria. The number of bacteria {phrase} each hour. "
             "How many bacteria are in the colony after {t} hours?"),
            ("The population of a town is {P}. Its population {phrase} each year. What is the "
             "population after {t} years?"),
            ("A pond holds {P} fish. The number of fish {phrase} each month. How many fish are "
             "in the pond after {t} months?")]


@retry
def growth_model(rng):
    while True:
        phrase, f, pct = rng.choice(GROWTH)
        t = rng.randint(2, 4)
        n, d = f.numerator, f.denominator
        P = d ** t * rng.randint(1, 5) if d > 1 else rng.randint(2, 40)
        ans = P * f ** t
        if ans <= 6000 and ans == int(ans):
            break
    ans = int(ans)
    p = {"P": P, "t": t, "f": num(f), "ans": ans, "pct": pct or "",
         "pct_dec": num(Fraction(pct or 0, 100))}
    q = rng.choice(CONTEXTS).format(P=P, phrase=phrase, t=t)
    traps = [("model.times_t", num(P * f * t)), ("model.extra_step", num(P * f ** (t + 1)))]
    if pct:
        traps.append(("model.pct_as_factor", num(P * Fraction(pct, 100) ** t)))
    div = f"/{d}^{t}" if d > 1 else ""
    work = [f"{P}*{n}^{t}{div} = {ans}"]
    steps, cur = [], P
    for _ in range(t):
        nxt = cur * f
        steps.append(f"{cur}*{n}{'/' + str(d) if d > 1 else ''} = {int(nxt)}")
        cur = nxt
    slip = [f"{P}*{n}^{t}{div} = {ans + n}"]
    return _val(q, str(ans), traps, p,
                [f"Each step multiplies by {num(f)}", f"{P} × {num(f)}^{t} = {ans}"],
                "Multiply step by step: each period applies the same factor.", work, steps, slip)


@retry
def radical_equation(rng):
    while True:
        a, b, x = rng.randint(2, 6), rng.randint(2, 9), rng.randint(1, 12)
        c = b * b - a * x
        if c:
            break
    b2 = b * b
    p = {"a": a, "b": b, "b2": b2, "c": c, "ans": x}
    inside = f"{a}x {_signed_text(c)}"
    q = rng.choice([f"What is the solution to √({inside}) = {b}?",
                    f"If √({inside}) = {b}, what is the value of x?"])
    traps = [("rad.no_square", num(Fraction(b - c, a))), ("rad.sign_flip", num(Fraction(b2 + c, a))),
             ("rad.forgot_constant", num(Fraction(b2, a)))]
    work = [f"{b}^2 = {b2}", f"{b2} {_plus(-c)} = {a * x}", f"{a * x}/{a} = {x}"]
    short = [f"{a}*{x} {_plus(c)} = {b2}"]
    slip = [f"{b}^2 = {b2 + 1}", f"{b2 + 1} {_plus(-c)} = {a * x + 1}"]
    return _val(q, str(x), traps, p,
                [f"Square both sides: {inside} = {b2}", f"{a}x = {b2 - c}", f"x = {x}"],
                f"Substitute: √({a}({x}) {_signed_text(c)}) = √{b2} = {b}.",
                work, short, slip)


@retry
def absolute_value(rng):
    a = rng.choice([x for x in range(-9, 13) if x])
    b = rng.randint(2, 9)
    hi, lo = a + b, a - b
    ans = 2 * a
    p = {"a": a, "b": b, "hi": hi, "lo": lo, "ans": ans, "na": -a}
    inside = f"x {_signed_text(-a)}"
    q = rng.choice([f"What is the sum of the solutions to |{inside}| = {b}?",
                    f"If |{inside}| = {b}, what is the sum of all possible values of x?"])
    traps = [("abs.single_solution", num(hi)), ("abs.negated_only_x", "0"),
             ("abs.sign_of_centre", num(-2 * a))]
    work = [f"{a} + {b} = {hi}", f"{a} - {b} = {lo}", f"{hi} + ({lo}) = {ans}"]
    short = [f"2*({a}) = {ans}"]
    slip = [f"{a} + {b} = {hi + 1}", f"{hi + 1} + ({lo}) = {ans + 1}"]
    return _mc(rng, q, num(ans), traps, [num(ans + b), num(ans - b)], p,
               [f"x {_signed_text(-a)} = {b} or x {_signed_text(-a)} = {-b}",
                f"x = {hi} or x = {lo}", f"{hi} + ({lo}) = {ans}"],
               f"The solutions are symmetric about {a}, so they sum to 2 × {a}.",
               work, short, slip)


# ---------------------------------------------------------------------- SAT: equivalent expressions

@retry
def expand_binomials(rng):
    while True:
        m = rng.randint(2, 5)
        a = rng.choice([x for x in range(-9, 10) if x])
        b = rng.choice([x for x in range(-9, 10) if x])
        if m * b + a:
            break
    mid, ab = m * b + a, a * b
    key = _quad_poly(m, mid, ab)
    p = {"m": m, "a": a, "b": b, "ab": ab, "first": f"{m}x²", "outer": f"{m * b}x",
         "inner": f"{a}x", "last": ab, "ans": key}
    q = rng.choice([f"Which of the following is equivalent to ({_lin(m, a)})({_lin(1, b)})?",
                    f"Which expression is equivalent to the product ({_lin(m, a)})({_lin(1, b)})?"])
    traps = [("expand.dropped_cross_terms", _quad_poly(m, 0, ab)),
             ("expand.partial_distribution", _quad_poly(m, a + b, ab)),
             ("expand.added_constants", _quad_poly(m, mid, a + b))]
    work = [f"{m}*{_ascii(b)} = {m * b}", f"{m * b} {_plus(a)} = {mid}",
            f"{_ascii(a)}*{_ascii(b)} = {ab}"]
    value1 = (m + a) * (1 + b)       # the coefficients of the product sum to its value at x = 1
    short = [f"({m} {_plus(a)})*(1 {_plus(b)}) = {value1}",
             f"{m} {_plus(mid)} {_plus(ab)} = {value1}"]
    slip = [f"{m}*{_ascii(b)} = {m * b + 1}", f"{m * b + 1} {_plus(a)} = {mid + 1}"]
    return _mc(rng, q, key, traps, [_quad_poly(m, mid + 1, ab), _quad_poly(m, mid, -ab)], p,
               [f"First: {m}x · x = {m}x²",
                f"Outer + inner: {m * b}x {_signed_text(a)}x = {mid}x",
                f"Last: ({a})({b}) = {ab}"],
               "Check by plugging in x = 1: both sides must give the same value.",
               work, short, slip)


@retry
def difference_of_squares(rng):
    a = rng.randint(2, 9)
    b = rng.randint(2, 12)
    A2, B2 = a * a, b * b
    var = rng.choice(["x", "x", "n", "t", "y"])

    def fac(c, d, sign):
        return f"({c}{var} {MINUS if sign < 0 else '+'} {d})"
    key = f"{fac(a, b, -1)}{fac(a, b, 1)}"
    p = {"a": a, "b": b, "A2": A2, "B2": B2}
    q = rng.choice([f"Which of the following is equivalent to {A2}{var}² {MINUS} {B2}?",
                    f"Which expression is equivalent to {A2}{var}² {MINUS} {B2}?"])
    traps = [("diffsq.squared_binomial", f"{fac(a, b, -1)}²"),
             ("diffsq.coefficient_not_rooted", f"{fac(A2, b, -1)}{fac(A2, b, 1)}"),
             ("diffsq.constant_not_rooted", f"{fac(a, B2, -1)}{fac(a, B2, 1)}")]
    work = [f"{a}^2 = {A2}", f"{b}^2 = {B2}"]
    short = [f"({a}*1)^2 - {b}^2 = {A2 - B2}"]
    slip = [f"{a}^2 = {A2 + 1}", f"{b}^2 = {B2}"]
    return _mc(rng, q, key, traps, [f"({a}{var} + {b})²"], p,
               [f"{A2}{var}² = ({a}{var})² and {B2} = {b}²",
                f"a² {MINUS} b² = (a {MINUS} b)(a + b)"],
               f"Check at {var} = 1: {A2} {MINUS} {B2} = {A2 - B2} must equal "
               f"({a} {MINUS} {b})({a} + {b}).", work, short, slip)


@retry
def combine_polynomials(rng):
    a1 = rng.randint(3, 9)
    a2 = rng.randint(1, a1 - 1)
    b1, b2, c1, c2 = (rng.choice([x for x in range(-9, 10) if x]) for _ in range(4))
    a, b, c = a1 - a2, b1 - b2, c1 - c2
    ans = a + b + c
    p = {"a": a, "b": b, "c": c, "ans": ans}
    first, second = _quad_poly(a1, b1, c1), _quad_poly(a2, b2, c2)
    q = (f"If ({first}) {MINUS} ({second}) is written as ax² + bx + c, where a, b and c are "
         f"constants, what is the value of a + b + c?")
    traps = [("combine.sign_not_distributed", str((a1 - a2) + (b1 + b2) + (c1 + c2))),
             ("combine.added_brackets", str(a1 + a2 + b1 + b2 + c1 + c2))]
    work = [f"{a1} - {a2} = {a}", f"{_ascii(b1)} - {_ascii(b2)} = {b}",
            f"{_ascii(c1)} - {_ascii(c2)} = {c}", f"{a} {_plus(b)} {_plus(c)} = {ans}"]
    s1, s2 = a1 + b1 + c1, a2 + b2 + c2
    short = [f"{a1} {_plus(b1)} {_plus(c1)} = {s1}", f"{a2} {_plus(b2)} {_plus(c2)} = {s2}",
             f"{s1} - {_ascii(s2)} = {ans}"]
    slip = [f"{a1} - {a2} = {a + 1}", f"{a + 1} {_plus(b)} {_plus(c)} = {ans + 1}"]
    return _val(q, str(ans), traps, p,
                [f"a = {a1} {MINUS} {a2} = {a}", f"b = {b1} {MINUS} ({b2}) = {b}",
                 f"c = {c1} {MINUS} ({c2}) = {c}", f"a + b + c = {ans}"],
                "a + b + c is the value of the expression at x = 1: evaluate each bracket at 1.",
                work, short, slip)


# ---------------------------------------------------------------------- ACT: probability

NOUNS = [("marbles", "marble", "A bag holds"), ("counters", "counter", "A box contains"),
         ("tiles", "tile", "A jar holds"), ("beads", "bead", "A bag contains")]
COLOURS = ["red", "blue", "green"]


def _frac(f: Fraction) -> str:
    return f"{f.numerator}/{f.denominator}"


@retry
def act_probability(rng):
    counts = [rng.randint(2, 9) for _ in range(3)]
    total = sum(counts)
    i = rng.randrange(3)
    colour, cnt = COLOURS[i], counts[i]
    noun, single, lead = rng.choice(NOUNS)
    desc = f"{counts[0]} red, {counts[1]} blue and {counts[2]} green {noun}"
    complement = rng.random() < 0.5
    others = total - cnt
    count_line = f"{counts[0]} + {counts[1]} + {counts[2]} = {total}"
    if complement:
        key_f, event, fav = Fraction(others, total), "not " + colour, others
        traps = [("prob.forgot_complement", _frac(Fraction(cnt, total))),
                 ("prob.part_over_part", _frac(Fraction(others, cnt))),
                 ("prob.equal_outcomes", "2/3")]
        work = [count_line, f"{total} - {cnt} = {others}"]
        short = [f"{total} - {cnt} = {others}"]
    else:
        key_f, event, fav = Fraction(cnt, total), colour, cnt
        traps = [("prob.part_over_part", _frac(Fraction(cnt, others))),
                 ("prob.forgot_complement", _frac(Fraction(others, total))),
                 ("prob.equal_outcomes", "1/3")]
        work = [count_line]
        short = [count_line]
    p = {"colour": colour, "p_event": _frac(Fraction(cnt, total)), "ans": _frac(key_f),
         "fav": fav, "total": total}
    q = (f"{lead} {desc}. One {single} is chosen at random. What is the probability that it is "
         f"{'not ' if complement else ''}{colour}?")
    slip = [f"{counts[0]} + {counts[1]} + {counts[2]} = {total + 1}"]
    fillers = [_frac(Fraction(counts[(i + 1) % 3], total)),
               _frac(Fraction(counts[(i + 2) % 3], total)), _frac(Fraction(total - 1, total))]
    return _mc(rng, q, _frac(key_f), traps, fillers, p,
               [f"Total = {total}", f"Favourable = {fav}", f"P({event}) = {_frac(key_f)}"],
               "Count the total first; the favourable count goes on top.", work, short, slip)


# ---------------------------------------------------------------------- ACT: mean and median

@retry
def act_statistics(rng):
    shape = rng.choice(["mean", "median_odd", "median_even"])
    if shape == "mean":
        n = rng.randint(5, 7)
        mean = rng.randint(10, 40)
        vals = [rng.randint(mean - 8, mean + 8) for _ in range(n - 1)]
        vals.append(n * mean - sum(vals))
        if min(vals) < 1:
            raise _Thin
        rng.shuffle(vals)
        s = sorted(vals)
        median = Fraction(s[n // 2])
        total = sum(vals)
        key = Fraction(mean)
        p = {"n": n, "n1": n - 1, "total": total, "ans": mean}
        q = f"What is the mean of these numbers: {', '.join(map(str, vals))}?"
        traps = [("stats.mean_forgot_divide", str(total)), ("stats.median_for_mean", num(median)),
                 ("stats.wrong_count", num(Fraction(total, n - 1)))]
        plus = " + ".join(map(str, vals))
        work = [f"{plus} = {total}", f"{total}/{n} = {mean}"]
        short = [f"{n}*{mean} = {total}"]
        slip = [f"{plus} = {total + 1}", f"{total + 1}/{n} = {num(Fraction(total + 1, n))}"]
        sol = [f"Sum = {total}", f"Mean = {total}/{n} = {mean}"]
        fillers = [str(mean + 1), str(mean - 1), str(total // 2)]
        faster = "Pick a guess for the mean and add the differences; they must cancel."
    else:
        n = 5 if shape == "median_odd" else 6
        vals = rng.sample(range(2, 60), n)
        s = sorted(vals)
        if shape == "median_even":
            if (s[2] + s[3]) % 2:
                vals = [v + 1 if v == s[3] else v for v in vals]
                if len(set(vals)) != n:
                    raise _Thin
                s = sorted(vals)
            key = Fraction(s[2] + s[3], 2)
        else:
            key = Fraction(s[2])
        total = sum(vals)
        mean = Fraction(total, n)
        mid_unsorted = (Fraction(vals[2] + vals[3], 2) if shape == "median_even"
                        else Fraction(vals[2]))
        p = {"sorted": ", ".join(map(str, s)), "ans": num(key), "pos": (n + 1) // 2,
             "m1": s[2], "m2": s[3] if n == 6 else s[2]}
        q = f"What is the median of these numbers: {', '.join(map(str, vals))}?"
        traps = [("median.unsorted", num(mid_unsorted)), ("stats.mean_for_median", num(mean))]
        if shape == "median_even":
            traps.insert(0, ("median.even_one_middle", str(s[3])))
            work = [f"{s[2]} + {s[3]} = {s[2] + s[3]}", f"{s[2] + s[3]}/2 = {num(key)}"]
            short = [f"({s[2]} + {s[3]})/2 = {num(key)}"]
            slip = [f"{s[2]} + {s[3]} = {s[2] + s[3] + 2}",
                    f"{s[2] + s[3] + 2}/2 = {num(key + 1)}"]
            sol = [f"Sorted: {p['sorted']}", f"Median = ({s[2]} + {s[3]})/2 = {num(key)}"]
        else:
            traps.append(("stats.middle_position", "3"))
            work = [f"{n} - 1 = {n - 1}", f"{n - 1}/2 + 1 = 3"]
            short = [f"({n} + 1)/2 = 3"]
            slip = [f"{n} - 1 = {n}", f"{n}/2 + 1 = 3.5"]
            sol = [f"Sorted: {p['sorted']}", f"Median = middle value = {s[2]}"]
        fillers = [num(key + 1), num(key - 1), num(s[1])]
        faster = "Sort first; the median is the middle of the ordered list."
    return _mc(rng, q, num(key), traps, fillers, p, sol, faster, work, short, slip)


# ---------------------------------------------------------------------- ACT: area and volume

@retry
def act_area_volume(rng):
    shape = rng.choice(["box", "cylinder", "circle"])
    if shape == "box":
        l, w, h = (rng.randint(2, 12) for _ in range(3))
        key = l * w * h
        surface = 2 * (l * w + l * h + w * h)
        unit = rng.choice(["inches", "centimeters", "feet"])
        q = (f"A rectangular box is {l} {unit} long, {w} {unit} wide and {h} {unit} tall. What is "
             f"its volume, in cubic {unit}?")
        p = {"l": l, "w": w, "h": h, "ans": key}
        traps = [("vol.surface_for_volume", str(surface)),
                 ("vol.added_dimensions", str(l + w + h)), ("vol.base_area_only", str(l * w))]
        work = [f"{l}*{w} = {l * w}", f"{l * w}*{h} = {key}"]
        short = [f"{l}*{w}*{h} = {key}"]
        slip = [f"{l}*{w} = {l * w + 1}", f"{l * w + 1}*{h} = {(l * w + 1) * h}"]
        return _mc(rng, q, str(key), traps, [str(key + l), str(key - w)], p,
                   [f"V = {l} × {w} × {h} = {key}"],
                   "Multiply the three dimensions.", work, short, slip)
    if shape == "cylinder":
        r, h = rng.randint(2, 10), rng.randint(2, 15)
        d, key = 2 * r, r * r * h
        unit = rng.choice(["inches", "centimeters", "feet"])
        q = (f"A cylinder has a diameter of {d} {unit} and a height of {h} {unit}. What is its "
             f"volume, in cubic {unit}?")
        p = {"r": r, "r2": r * r, "h": h, "ans": f"{key}π"}
        traps = [("vol.diameter_as_radius", f"{d * d * h}π"),
                 ("vol.radius_not_squared", f"{r * h}π"),
                 ("vol.lateral_for_volume", f"{2 * r * h}π")]
        work = [f"{d}/2 = {r}", f"{r}^2 = {r * r}", f"{r * r}*{h} = {key}"]
        short = [f"{r}^2*{h} = {key}"]
        slip = [f"{d}/2 = {r + 1}", f"{r + 1}^2 = {(r + 1) ** 2}"]
        return _mc(rng, q, f"{key}π", traps, [f"{key * 2}π", f"{key + h}π"], p,
                   [f"r = {d}/2 = {r}", f"V = π × {r}² × {h} = {key}π"],
                   "Radius first (half the diameter), then πr²h.", work, short, slip)
    r = rng.randint(2, 15)
    d, key = 2 * r, r * r
    q = rng.choice([f"A circle has a diameter of {d} units. What is its area, in square units?",
                    f"A circular rug is {d} feet across. What is its area, in square feet?"])
    p = {"r": r, "r2": r * r, "ans": f"{key}π"}
    traps = [("circle.diameter_as_radius", f"{d * d}π"),
             ("circle.used_circumference", f"{d}π"),
             ("circle.radius_not_squared", f"{r}π")]
    work = [f"{d}/2 = {r}", f"{r}^2 = {key}"]
    short = [f"({d}/2)^2 = {key}"]
    slip = [f"{d}/2 = {r + 1}", f"{r + 1}^2 = {(r + 1) ** 2}"]
    return _mc(rng, q, f"{key}π", traps, [f"{2 * key}π", f"{key + r}π"], p,
               [f"r = {d}/2 = {r}", f"A = π × {r}² = {key}π"],
               "Halve the diameter before squaring.", work, short, slip)


# ---------------------------------------------------------------------- ACT: number and quantity

@retry
def exponent_rules(rng):
    if rng.random() < 0.5:
        b = rng.choice([2, 3])
        top = 8 if b == 2 else 5
        m, n = rng.randint(2, 5), rng.randint(2, 5)
        e = rng.randint(2, min(top, m + n - 1))
        k = m + n - e
        ans = b ** e
        p = {"b": b, "m": m, "n": n, "k": k, "e": e, "ans": ans}
        q = rng.choice([f"What is the value of ({b}^{m} × {b}^{n}) ÷ {b}^{k}?",
                        f"What is the value of ({b}^{m})({b}^{n}) / {b}^{k}?"])
        traps = [("numq.multiplied_exponents", str(b ** (m * n - k))),
                 ("numq.added_when_dividing", str(b ** (m + n + k))),
                 ("numq.base_multiplied", str((b * b) ** e))]
        work = [f"{m} + {n} - {k} = {e}", f"{b}^{e} = {ans}"]
        short = [f"{b}^{m}*{b}^{n} = {b ** (m + n)}", f"{b ** (m + n)}/{b}^{k} = {ans}"]
        slip = [f"{m} + {n} - {k} = {e + 1}", f"{b}^{e + 1} = {b ** (e + 1)}"]
        return _mc(rng, q, str(ans), traps, [str(ans + b), str(ans * b)], p,
                   [f"{b}^{m} × {b}^{n} = {b}^{m + n}",
                    f"{b}^{m + n} ÷ {b}^{k} = {b}^{e}", f"{b}^{e} = {ans}"],
                   "Add exponents when multiplying, subtract when dividing; then evaluate.",
                   work, short, slip)
    # scientific notation
    while True:
        x, y = rng.randint(2, 9), rng.randint(2, 9)
        if x * y >= 10:
            break
    pe, qe = rng.sample(range(2, 10), 2)
    prod = x * y
    c = Fraction(prod, 10)
    r = pe + qe + 1
    key = f"{num(c)} × 10^{r}"
    p = {"p": pe, "q": qe, "prod": prod, "pq_sum": pe + qe, "c": num(c), "r": r, "ans": key}
    q = f"What is ({x} × 10^{pe})({y} × 10^{qe}) written in scientific notation?"
    traps = [("numq.sci_not_normalised", f"{prod} × 10^{pe + qe}"),
             ("numq.carry_forgotten", f"{num(c)} × 10^{pe + qe}"),
             ("numq.exponents_multiplied", f"{num(c)} × 10^{pe * qe + 1}")]
    work = [f"{x}*{y} = {prod}", f"{pe} + {qe} = {pe + qe}", f"{pe + qe} + 1 = {r}"]
    short = [f"{x}*{y} = {prod}", f"{prod}/10 = {num(c)}"]
    slip = [f"{x}*{y} = {prod + 1}", f"{pe} + {qe} = {pe + qe}"]
    return _mc(rng, q, key, traps,
               [f"{num(c)} × 10^{r + 1}", f"{num(c)} × 10^{r - 2}"], p,
               [f"{x} × {y} = {prod} and 10^{pe} × 10^{qe} = 10^{pe + qe}",
                f"{prod} × 10^{pe + qe} = {num(c)} × 10^{r}"],
               "Multiply the coefficients, add the exponents, then fix the coefficient.",
               work, short, slip)


@retry
def radicals(rng):
    if rng.random() < 0.5:
        k = rng.randint(2, 12)
        m = rng.choice([2, 3, 5, 6, 7, 10, 11, 13])
        rad = k * k * m
        key = f"{k}√{m}"
        p = {"k": k, "k2": k * k, "m": m, "rad": rad, "ans": key}
        q = rng.choice([f"Which of the following is equivalent to √{rad}?",
                        f"Which expression is equal to √{rad} in simplest form?"])
        traps = [("numq.root_not_taken", f"{k * k}√{m}"),
                 ("numq.root_as_sum", f"{k} + √{m}"), ("numq.dropped_radical", str(k * m))]
        work = [f"{k}^2 = {k * k}", f"{k * k}*{m} = {rad}"]
        short = [f"({k}^2)*{m} = {rad}"]
        slip = [f"{k}^2 = {k * k + 1}", f"{k * k + 1}*{m} = {(k * k + 1) * m}"]
        return _mc(rng, q, key, traps, [f"{m}√{k}", f"{k + m}√{k * m}"], p,
                   [f"{rad} = {k * k} × {m} and {k * k} is a perfect square",
                    f"√{rad} = {k}√{m}"],
                   f"Square the answer: ({k}√{m})² = {k * k} × {m} = {rad}.",
                   work, short, slip)
    a, b = rng.randint(2, 12), rng.randint(2, 12)
    m = rng.choice([2, 3, 5, 6, 7, 10, 11, 13])
    s = a + b
    key = f"{s}√{m}"
    p = {"a": a, "b": b, "m": m, "s": s}
    q = rng.choice([f"What is {a}√{m} + {b}√{m}?",
                    f"Which expression is equivalent to {a}√{m} + {b}√{m}?"])
    traps = [("numq.added_radicands", f"{s}√{2 * m}"),
             ("numq.multiplied_coefficients", f"{a * b}√{m}"),
             ("numq.multiplied_radicands", str(s * m))]
    work = [f"{a} + {b} = {s}"]
    short = [f"{a}*1 + {b}*1 = {s}"]
    slip = [f"{a} + {b} = {s + 1}"]
    return _mc(rng, q, key, traps, [f"{s + 1}√{m}", f"{s}√{m * m}"], p,
               [f"Like radicals: ({a} + {b})√{m} = {s}√{m}"],
               f"Treat √{m} like a variable and add the coefficients.", work, short, slip)


# ---------------------------------------------------------------------- registry

ADV = "Advanced Math"
TEMPLATES.extend([
    Template("fog", "sat_math", "nonlinear_functions", ADV, "multiple_choice", composition,
             ("func.composed_backwards", "func.compose_product", "func.inner_constant_dropped")),
    Template("growth", "sat_math", "nonlinear_functions", ADV, "student_produced_response",
             growth_model, ("model.times_t", "model.extra_step", "model.pct_as_factor")),
    Template("radeq", "sat_math", "nonlinear_functions", ADV, "student_produced_response",
             radical_equation, ("rad.no_square", "rad.sign_flip", "rad.forgot_constant")),
    Template("absval", "sat_math", "nonlinear_functions", ADV, "multiple_choice", absolute_value,
             ("abs.single_solution", "abs.negated_only_x", "abs.sign_of_centre")),
    Template("expand", "sat_math", "equivalent_expressions", ADV, "multiple_choice",
             expand_binomials, ("expand.dropped_cross_terms", "expand.partial_distribution",
                                "expand.added_constants")),
    Template("diffsq", "sat_math", "equivalent_expressions", ADV, "multiple_choice",
             difference_of_squares, ("diffsq.squared_binomial", "diffsq.coefficient_not_rooted",
                                     "diffsq.constant_not_rooted")),
    Template("combine", "sat_math", "equivalent_expressions", ADV, "student_produced_response",
             combine_polynomials, ("combine.sign_not_distributed", "combine.added_brackets")),
    Template("prob", "act_math", "probability", "Statistics and Probability", "multiple_choice",
             act_probability, ("prob.forgot_complement", "prob.part_over_part",
                               "prob.equal_outcomes")),
    Template("stats", "act_math", "statistics", "Statistics and Probability", "multiple_choice",
             act_statistics, ("stats.mean_forgot_divide", "stats.median_for_mean",
                              "stats.wrong_count", "median.unsorted", "median.even_one_middle",
                              "stats.mean_for_median", "stats.middle_position")),
    Template("areavol", "act_math", "area_volume", "Geometry", "multiple_choice", act_area_volume,
             ("vol.surface_for_volume", "vol.added_dimensions", "vol.base_area_only",
              "vol.diameter_as_radius", "vol.radius_not_squared", "vol.lateral_for_volume",
              "circle.diameter_as_radius", "circle.used_circumference",
              "circle.radius_not_squared")),
    Template("numq_pow", "act_math", "number_quantity", "Number and Quantity", "multiple_choice",
             exponent_rules, ("numq.multiplied_exponents", "numq.added_when_dividing",
                              "numq.base_multiplied", "numq.sci_not_normalised",
                              "numq.carry_forgotten", "numq.exponents_multiplied")),
    Template("numq_rad", "act_math", "number_quantity", "Number and Quantity", "multiple_choice",
             radicals, ("numq.root_not_taken", "numq.root_as_sum", "numq.dropped_radical",
                        "numq.added_radicands", "numq.multiplied_coefficients",
                        "numq.multiplied_radicands")),
])
