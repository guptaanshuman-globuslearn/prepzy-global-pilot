"""Off-bank shapes for the v0.16 SAT Advanced Math and ACT Math templates.

Same contract as offbank_shapes.py: a strict pattern, a key computed here in code from the
question's own numbers, REFUSE when the question looks like the shape but cannot be read. A
question that merely looks like one of these (a radical, a modulus, scientific notation) and
does not match abstains, rather than falling through to the generic equation reader, which
would read "sqrt(3x - 9) = 3" as a linear equation.

Shapes: exponential growth/decay model, radical equation, absolute-value equation, binomial
product, difference of squares, polynomial difference, mean of a list, volume of a box or
cylinder, exponent rules, scientific-notation product, simplifying/adding radicals.
"""

from __future__ import annotations

import re
from typing import Any

import sympy as sp

from prepzy_check.cartridge import Cartridge
from prepzy_check.offbank_shapes import (REFUSE, SHAPES, _ex, _ex_letters, _fmt, _low, _norm,
                                         _numbers_in, _parse, _r, _skill)

_FACTORS = {"doubles": sp.Integer(2), "triples": sp.Integer(3), "is cut in half": sp.Rational(1, 2)}

_GROWTH = re.compile(
    r"(?:a colony begins with|the population of a town is|a pond holds) (?P<P>\d+)"
    r"(?: bacteria| fish)?\. (?:the number of (?:bacteria|fish)|its population) "
    r"(?P<ph>doubles|triples|is cut in half|(?:increases|decreases) by (?P<pct>\d+)%) "
    r"each (?:hour|year|month)\. (?:how many (?:bacteria|fish) are in the (?:colony|pond)|"
    r"what is the population) after (?P<t>\d+) (?:hours|years|months)\?")


def growth_model(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    low = _low(stem)
    if not re.search(r"doubles|triples|cut in half|increases by \d+%|decreases by \d+%", low):
        return None
    m = _GROWTH.fullmatch(low)
    skill = _skill(cart, {"sat_math": "nonlinear_functions"})
    if not m or skill is None:
        return REFUSE
    ph = m["ph"]
    if m["pct"]:
        pct = sp.Integer(m["pct"])
        factor = 1 + pct / 100 if ph.startswith("increases") else 1 - pct / 100
    else:
        factor = _FACTORS[ph]
    t = int(m["t"])
    if factor <= 0 or t > 12:
        return REFUSE
    value = sp.nsimplify(int(m["P"]) * factor ** t)
    return _ex(value, skill, choices, _numbers_in(stem),
               [f"Each period multiplies by {_fmt(factor)}", f"{m['P']} × {_fmt(factor)}^{t}"],
               "growth_model")


_RADICAL = re.compile(r"(?:what is the solution to|if) √\((?P<inside>[^()]+)\) = (?P<b>\d+)"
                      r"(?:, what is the value of x)?\?")


def radical_equation(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    if "√" not in stem or "=" not in stem:
        return None
    m = _RADICAL.fullmatch(_low(stem))
    skill = _skill(cart, {"sat_math": "nonlinear_functions"})
    if not m or skill is None:
        return REFUSE
    expr = _parse(m["inside"], {"x"})
    if expr is None:
        return REFUSE
    x = sp.Symbol("x", real=True)
    if not expr.is_polynomial(x) or sp.Poly(expr, x).degree() != 1:
        return REFUSE
    b = sp.Integer(m["b"])
    roots = sp.solve(sp.Eq(expr, b * b), x)
    good = [r for r in roots if sp.sqrt(expr.subs(x, r)) == b]      # no extraneous roots
    if len(good) != 1:
        return REFUSE
    return _ex(good[0], skill, choices, _numbers_in(stem),
               [f"Square both sides: {m['inside']} = {int(b) ** 2}", f"x = {_fmt(good[0])}"],
               "radical_equation")


_ABS = re.compile(r"(?:what is the sum of the solutions to|if) \|(?P<inside>[^|]+)\| = (?P<b>\d+)"
                  r"(?:, what is the sum of all possible values of x)?\?")


def absolute_value(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    if "|" not in stem:
        return None
    m = _ABS.fullmatch(_low(stem))
    skill = _skill(cart, {"sat_math": "nonlinear_functions"})
    if not m or skill is None:
        return REFUSE
    expr = _parse(m["inside"], {"x"})
    x = sp.Symbol("x", real=True)
    if expr is None or not expr.is_polynomial(x) or sp.Poly(expr, x).degree() != 1:
        return REFUSE
    b = sp.Integer(m["b"])
    roots = set(sp.solve(sp.Eq(expr, b), x)) | set(sp.solve(sp.Eq(expr, -b), x))
    if len(roots) != 2 or b <= 0:
        return REFUSE
    value = sum(roots)
    return _ex(value, skill, choices, _numbers_in(stem),
               [f"Two cases: {m['inside']} = {m['b']} or {m['inside']} = -{m['b']}",
                f"solutions: {', '.join(sorted(_fmt(r) for r in roots))}",
                f"sum = {_fmt(value)}"], "absolute_value")


def _choice_poly(text: str, var: str) -> sp.Expr | None:
    expr = _parse(_norm(text), {var})
    return None if expr is None else sp.expand(expr)


def _letters_equal(key: sp.Expr, choices: dict, var: str) -> list[str] | None:
    """Letters whose choice is the same polynomial as `key`; None if a choice cannot be read."""
    out = []
    for letter, text in choices.items():
        poly = _choice_poly(text, var)
        if poly is None:
            return None
        if sp.expand(poly - key) == 0:
            out.append(letter)
    return out


_PRODUCT = re.compile(r"which (?:of the following|expression) is equivalent to (?:the product )?"
                      r"\((?P<p>[^()]+)\)\((?P<q>[^()]+)\)\?")


def expand_binomials(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    m = _PRODUCT.fullmatch(_low(stem))
    if not m:
        return None
    skill = _skill(cart, {"sat_math": "equivalent_expressions"})
    p, q = _parse(m["p"], {"x"}), _parse(m["q"], {"x"})
    if skill is None or p is None or q is None or not choices:
        return REFUSE
    key = sp.expand(p * q)
    letters = _letters_equal(key, choices, "x")
    if letters is None or len(letters) != 1:
        return REFUSE
    return _ex_letters(letters, "multiple_choice", skill, choices, _numbers_in(stem),
                       [f"({m['p']})({m['q']}) = {key}"], "expand_binomials")


_DIFFSQ = re.compile(r"which (?:of the following|expression) is equivalent to "
                     r"(?P<expr>\d+(?P<v>[a-z])\^2 - \d+)\?")


def difference_of_squares(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    m = _DIFFSQ.fullmatch(_low(stem))
    if not m:
        return None
    skill = _skill(cart, {"sat_math": "equivalent_expressions"})
    var = m["v"]
    key = _parse(m["expr"], {var})
    if skill is None or key is None or not choices:
        return REFUSE
    letters = _letters_equal(sp.expand(key), choices, var)
    if letters is None or len(letters) != 1:
        return REFUSE
    return _ex_letters(letters, "multiple_choice", skill, choices, _numbers_in(stem),
                       [f"{m['expr']} is a difference of squares"], "difference_of_squares")


_COMBINE = re.compile(r"if \((?P<p>[^()]+)\) - \((?P<q>[^()]+)\) is written as ax\^2 \+ bx \+ c, "
                      r"where a, b and c are constants, what is the value of a \+ b \+ c\?")


def combine_polynomials(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    m = _COMBINE.fullmatch(_low(stem))
    if not m:
        return None
    skill = _skill(cart, {"sat_math": "equivalent_expressions"})
    p, q = _parse(m["p"], {"x"}), _parse(m["q"], {"x"})
    if skill is None or p is None or q is None:
        return REFUSE
    x = sp.Symbol("x", real=True)
    diff = sp.expand(p - q)
    if sp.Poly(diff, x).degree() > 2:
        return REFUSE
    a, b, c = (sp.Poly(diff, x).coeff_monomial(x ** k) for k in (2, 1, 0))
    return _ex(a + b + c, skill, choices, _numbers_in(stem),
               [f"a = {a}, b = {b}, c = {c}", f"a + b + c = {a + b + c}"], "combine_polynomials")


_MEAN = re.compile(r"what is the mean of these numbers: (?P<list>\d+(?:\.\d+)?"
                   r"(?:, \d+(?:\.\d+)?)+)\?")


def mean_of_list(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    low = _low(stem)
    if not re.search(r"\bmean of these numbers\b", low):
        return None
    m = _MEAN.fullmatch(low)
    skill = _skill(cart, {"act_math": "statistics"})
    if not m or skill is None:
        return REFUSE
    raw = re.findall(r"\d+(?:\.\d+)?", m["list"])
    vals = [_r(x) for x in raw]
    total = sum(vals)
    return _ex(total / len(vals), skill, choices, raw,
               [f"Sum = {_fmt(total)}", f"Mean = {_fmt(total)}/{len(vals)}"], "mean_of_list")


_BOX = re.compile(r"a rectangular box is (?P<l>\d+) (?P<u>inches|centimeters|feet) long, "
                  r"(?P<w>\d+) (?P=u) wide and (?P<h>\d+) (?P=u) tall\. what is its volume, in "
                  r"cubic (?P=u)\?")
_CYL = re.compile(r"a cylinder has a diameter of (?P<d>\d+) (?P<u>inches|centimeters|feet) and a "
                  r"height of (?P<h>\d+) (?P=u)\. what is its volume, in cubic (?P=u)\?")


def solid_volume(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    low = _low(stem)
    if not re.search(r"\bvolume\b", low):
        return None
    skill = _skill(cart, {"act_math": "area_volume"})
    box, cyl = _BOX.fullmatch(low), _CYL.fullmatch(low)
    if skill is None or not (box or cyl):
        return None if skill is None and not (box or cyl) else REFUSE
    if box:
        l, w, h = (int(box[k]) for k in ("l", "w", "h"))
        return _ex(l * w * h, skill, choices, [l, w, h], [f"V = {l} × {w} × {h}"], "box_volume")
    d, h = int(cyl["d"]), int(cyl["h"])
    r = sp.Rational(d, 2)
    return _ex(sp.pi * r ** 2 * h, skill, choices, [d, h],
               [f"r = {_fmt(r)}", f"V = π × {_fmt(r)}² × {h}"], "cylinder_volume")


_POW1 = re.compile(r"what is the value of \((?P<b>\d+)\^(?P<m>\d+) \* (?P=b)\^(?P<n>\d+)\) / "
                   r"(?P=b)\^(?P<k>\d+)\?")
_POW2 = re.compile(r"what is the value of \((?P<b>\d+)\^(?P<m>\d+)\)\((?P=b)\^(?P<n>\d+)\) / "
                   r"(?P=b)\^(?P<k>\d+)\?")
_SCI = re.compile(r"what is \((?P<x>\d+) \* 10\^(?P<p>\d+)\)\((?P<y>\d+) \* 10\^(?P<q>\d+)\) "
                  r"written in scientific notation\?")
_SCI_CHOICE = re.compile(r"(?P<c>\d+(?:\.\d+)?) \* 10\^(?P<e>\d+)")


def number_quantity_powers(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    text = re.sub(r"\s+", " ", _norm(stem)).lower()
    sci = _SCI.fullmatch(text)
    pow_ = _POW1.fullmatch(text) or _POW2.fullmatch(text)
    if not (sci or pow_):
        if "scientific notation" in text or re.search(r"\d\^\d+\)?\s*/\s*\d\^", text):
            return REFUSE
        return None
    skill = _skill(cart, {"act_math": "number_quantity"})
    if skill is None:
        return REFUSE
    if pow_:
        b, m, n, k = (int(pow_[g]) for g in ("b", "m", "n", "k"))
        value = sp.Integer(b) ** (m + n - k)
        return _ex(value, skill, choices, [b, m, n, k],
                   [f"{b}^{m + n} / {b}^{k} = {b}^{m + n - k}"], "exponent_rules")
    x, y, p, q = (int(sci[g]) for g in ("x", "y", "p", "q"))
    coef, exp = sp.Integer(x * y), p + q
    while coef >= 10:
        coef, exp = coef / 10, exp + 1
    letters = []
    for letter, text_ in choices.items():
        c = _SCI_CHOICE.fullmatch(re.sub(r"\s+", " ", _norm(text_)))
        if not c:
            return REFUSE
        if sp.Rational(c["c"]) == coef and int(c["e"]) == exp:
            letters.append(letter)
    if len(letters) != 1:
        return REFUSE
    return _ex_letters(letters, "multiple_choice", skill, choices, [x, y, p, q],
                       [f"{x} × {y} = {x * y}", f"{_fmt(coef)} × 10^{exp}"], "scientific_notation")


_RAD_SIMPLIFY = re.compile(r"which (?:of the following is equivalent to|expression is equal to) "
                           r"√(?P<r>\d+)(?: in simplest form)?\?")
_RAD_SUM = re.compile(r"(?:what is|which expression is equivalent to) (?P<a>\d+)√(?P<m>\d+) \+ "
                      r"(?P<b>\d+)√(?P=m)\?")
_RAD_CHOICE = re.compile(r"(?:(?P<c>\d+)?√(?P<r>\d+)|(?P<n>\d+)|(?P<k>\d+) \+ √(?P<s>\d+))")


def _radical_choice(text: str) -> sp.Expr | None:
    m = _RAD_CHOICE.fullmatch(_norm(text).strip())
    if not m:
        return None
    if m["r"]:
        return (sp.Integer(m["c"]) if m["c"] else sp.Integer(1)) * sp.sqrt(int(m["r"]))
    if m["n"]:
        return sp.Integer(m["n"])
    return sp.Integer(m["k"]) + sp.sqrt(int(m["s"]))


def radicals(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    low = _low(stem)
    if "√" not in low:
        return None
    simplify, added = _RAD_SIMPLIFY.fullmatch(low), _RAD_SUM.fullmatch(low)
    skill = _skill(cart, {"act_math": "number_quantity"})
    if not (simplify or added) or skill is None or not choices:
        return REFUSE
    key = (sp.sqrt(int(simplify["r"])) if simplify
           else (int(added["a"]) + int(added["b"])) * sp.sqrt(int(added["m"])))
    letters = []
    for letter, text in choices.items():
        value = _radical_choice(text)
        if value is None:
            return REFUSE
        if sp.simplify(value - key) == 0:
            letters.append(letter)
    if len(letters) != 1:
        return REFUSE
    return _ex_letters(letters, "multiple_choice", skill, choices, _numbers_in(stem),
                       [f"Key: {key}"], "radicals")


# First in line: the patterns are narrow, and the generic shapes (root_sum reads "the sum of the
# solutions to |x - 2| = 7" as a quadratic and refuses) would otherwise claim these stems.
SHAPES[0:0] = [growth_model, radical_equation, absolute_value, expand_binomials,
               difference_of_squares, combine_polynomials, mean_of_list, solid_volume,
               number_quantity_powers, radicals]
