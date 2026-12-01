"""Off-bank shape extractors (v0.13): question shapes that are not "solve this equation".

Each extractor reads ONE narrow, well-defined question shape with a strict pattern and hands
offbank.py an Extraction whose key was computed here, in code, from the question's own
numbers. offbank._verify_computed then re-checks that every number used is stated in the
question, that the skill exists in the cartridge, and that the key lands on exactly one
choice. A model never reaches this path.

Return values:
  None    not this shape: the next extractor (and finally the equation reader) may try
  REFUSE  this shape, but something about it is unusual: abstain. A wrong key is far worse
          than no key, so anything outside the narrow pattern abstains.

Shapes: ratio split, reverse percent after an increase, remainders, Quantitative Comparison,
median, successive percent change, circle area/circumference, right-triangle trig ratios,
function evaluation/composition, slope through two points, smallest/greatest integer
satisfying a linear inequality, probability of (not) a colour, factor/multiple multi-select,
conditional-logic "must be true" (LSAT), and sum/product of a quadratic's solutions (on by
default, see RuleExtractor).
"""

from __future__ import annotations

import itertools
import re
from fractions import Fraction
from typing import Any, Callable

import sympy as sp

from prepzy_check.cartridge import Cartridge

REFUSE = object()

_N = r"\d+(?:\.\d+)?"
_RELS = ("<=", ">=", "≤", "≥", "<", ">", "=")


def _norm(text: str) -> str:
    return (text.replace("−", "-").replace("–", "-").replace("×", "*").replace("÷", "/")
            .replace("²", "^2").replace("³", "^3").replace("’", "'").replace("\u00a0", " ")
            .strip())


def _low(text: str) -> str:
    return re.sub(r"\s+", " ", _norm(text).lower())


def _skill(cartridge: Cartridge, by_cart: dict[str, str]) -> str | None:
    skill = by_cart.get(cartridge.id)
    return skill if skill in cartridge.skills else None


def _r(text: str | int) -> sp.Rational:
    return sp.Rational(str(text))


def _fmt(value: Any) -> str:
    value = sp.nsimplify(value)
    if value.is_Integer:
        return str(int(value))
    if value.is_Rational:
        f = Fraction(int(value.p), int(value.q))
        as_float = f.numerator / f.denominator
        if round(as_float, 4) == as_float and len(repr(as_float)) <= 7:
            return f"{as_float:g}"
        return f"{f.numerator}/{f.denominator}"
    return str(value)


def _parse(expr: str, allowed: set[str]) -> sp.Expr | None:
    """Parse maths with the engine's restricted parser; only the allowed letters may appear."""
    from engine.pipeline.verifier import UnsafeExpressionError, safe_parse
    expr = expr.strip()
    if not expr or len(expr) > 80 or re.search(r"[a-z]{2,}", expr, re.I):
        return None
    try:
        parsed = safe_parse(expr)
    except (UnsafeExpressionError, ValueError, TypeError, SyntaxError, ZeroDivisionError):
        return None
    if not isinstance(parsed, sp.Expr) or parsed.atoms(sp.Function, sp.Derivative):
        return None
    names = {str(s) for s in parsed.free_symbols}
    if not names <= allowed:
        return None
    return parsed.subs({s: sp.Symbol(str(s), real=True) for s in parsed.free_symbols})


def _numbers_in(text: str) -> list[str]:
    return re.findall(r"(?<![a-zA-Z])\d+(?:\.\d+)?", text.replace(",", ""))


def _ex(value: Any, skill: str, choices: dict, inputs, steps, shape: str, traps=()) -> Any:
    from prepzy_check.offbank import Extraction
    return Extraction([], "", skill, dict(choices), value=sp.nsimplify(value),
                      inputs=tuple(str(i) for i in inputs), skill_fixed=True,
                      steps=list(steps), traps=list(traps), shape=shape)


def _ex_letters(keys, fmt: str, skill: str, choices: dict, inputs, steps, shape: str,
                traps=()) -> Any:
    from prepzy_check.offbank import Extraction
    return Extraction([], "", skill, dict(choices), key_choices=tuple(keys), answer_format=fmt,
                      inputs=tuple(str(i) for i in inputs), skill_fixed=True,
                      steps=list(steps), traps=list(traps), shape=shape)


# ---------------------------------------------------------------------- ratio split

_RATIO = re.compile(
    rf"the ratio of (?P<g1>[a-z][a-z ]*?) to (?P<g2>[a-z][a-z ]*?) (?:in|at|on|among|for) "
    rf"(?:a|an|the) (?P<where>[a-z][a-z ]*?) is (?P<a>\d+) ?(?:to|:) ?(?P<b>\d+)\. "
    rf"if there are (?P<t>\d+) (?:in the (?P=where)|in all|in total|altogether), "
    rf"how many (?:are (?P<ask>[a-z][a-z ]*?)|(?P<ask2>[a-z][a-z ]*?) are there)\?")


def ratio_split(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    low = _low(stem).replace(",", ",")
    m = _RATIO.fullmatch(low)
    if not m:
        return None
    skill = _skill(cart, {"sat_math": "ratios_rates", "gmat_quant": "ratios_rates",
                          "gre_quant": "ratios_algebra"})
    g1, g2, ask = m["g1"], m["g2"], m["ask"] or m["ask2"]
    a, b, t = int(m["a"]), int(m["b"]), int(m["t"])
    if skill is None or g1 == g2 or ask not in (g1, g2) or a <= 0 or b <= 0:
        return REFUSE
    mine, other = (b, a) if ask == g2 else (a, b)
    if (t * mine) % (a + b):
        return REFUSE                     # a count of people or things must be whole
    value = Fraction(t * mine, a + b)
    traps = [{"misconception": "ratio.wrong_part", "value": Fraction(t * other, a + b),
              "params": {"asked": ask, "asked_n": _fmt(value), "total": t,
                         "share": f"{mine}/{a + b}"}},
             {"misconception": "ratio.part_over_part", "value": Fraction(t * mine, other),
              "params": {"a": other, "b": mine, "sum": a + b, "total": t,
                         "ans": _fmt(value)}}]
    return _ex(value, skill, choices, (a, b, t),
               [f"{ask} are {mine}/{a + b} of the {m['where']}",
                f"{t} × {mine}/{a + b} = {_fmt(value)}"], "ratio_split", traps)


# ---------------------------------------------------------------------- reverse % (increase)

_MARKUP = [
    re.compile(rf"after an? (?P<p>{_N})% (?:price )?increase, an? (?P<item>[a-z][a-z ]*?) "
               rf"(?:costs|sells for) \$(?P<s>{_N})\. what was (?:the|its) price before the "
               rf"increase\?"),
    re.compile(rf"an? (?P<item>[a-z][a-z ]*?) now (?:sells for|costs) \$(?P<s>{_N}), which is "
               rf"(?P<p>{_N})% more than it used to cost\. what did it cost before\?"),
]


def markup(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    low = _low(stem).replace(",", ",")
    m = next((x for x in (p.fullmatch(low.replace("$ ", "$")) for p in _MARKUP) if x), None)
    if not m:
        return None
    skill = _skill(cart, {"sat_math": "percentages", "act_math": "percentages",
                          "gmat_quant": "percents", "gre_quant": "fractions_percents"})
    p, s = _r(m["p"]), _r(m["s"])
    if skill is None or p <= 0:
        return REFUSE
    value = s * 100 / (100 + p)
    factor = (100 + p) / 100
    taken = s * p / 100
    traps = [{"misconception": "pct.wrong_base", "value": s - taken, "trap_values": [taken],
              "params": {"p": _fmt(p), "s": _fmt(s), "m": _fmt(factor), "P": _fmt(value)}}]
    return _ex(value, skill, choices, (m["p"], m["s"]),
               [f"New price = {_fmt(factor)} × original", f"{_fmt(factor)}P = {_fmt(s)}",
                f"P = {_fmt(value)}"], "reverse_percent", traps)


# ---------------------------------------------------------------------- remainders

_REM = re.compile(
    r"when (?:the |a )?(?:positive )?integer (?P<v>[a-z]) is divided by (?P<d>\d+), the "
    r"remainder is (?P<r>\d+)\. what is the remainder when (?P<expr>[^?]+?) is divided by "
    r"(?P<d2>\d+)\?")


def remainder(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    m = _REM.fullmatch(_low(stem))
    if not m:
        return None
    skill = _skill(cart, {"gre_quant": "integers_divisibility",
                          "gmat_quant": "number_properties"})
    v, d, r, d2 = m["v"], int(m["d"]), int(m["r"]), int(m["d2"])
    expr = _parse(m["expr"], {v})
    if (skill is None or expr is None or d < 2 or not 0 <= r < d or d2 < 2 or d % d2
            or v not in {str(s) for s in expr.free_symbols}):
        return REFUSE
    poly = sp.Poly(expr, sp.Symbol(v, real=True)) if expr.is_polynomial() else None
    if poly is None or not all(c.is_Integer for c in poly.all_coeffs()):
        return REFUSE                    # only integer polynomials keep remainders well defined
    raw = int(poly.eval(r))
    value = raw % d2
    lead = [n for n in _numbers_in(m["expr"])]
    traps = ([{"misconception": "rem.not_reduced", "value": raw,
               "params": {"d": d2, "raw": raw, "ans": value}}] if raw >= d2 else [])
    return _ex(value, skill, choices, (d, r, d2, *lead),
               [f"{v} = {d}q + {r}", f"{m['expr']} leaves the same remainder as "
                f"{raw} when divided by {d2}", f"remainder {value}"], "remainder", traps)


# ---------------------------------------------------------------------- Quantitative Comparison

QC_CHOICES = {"A": "Quantity A is greater.", "B": "Quantity B is greater.",
              "C": "The two quantities are equal.",
              "D": "The relationship cannot be determined from the information given."}

_QC = re.compile(r"(?:given:?\s*(?P<given>.+?)\.\s+)?quantity a:\s*(?P<qa>.+?)\.\s+"
                 r"quantity b:\s*(?P<qb>.+?)\.?", re.I | re.S)


def _qc_choices_ok(choices: dict) -> bool:
    if set(choices) != set("ABCD"):
        return False
    c = {k: v.lower() for k, v in choices.items()}
    return ("quantity a" in c["A"] and "greater" in c["A"] and "quantity b" in c["B"]
            and "greater" in c["B"] and "equal" in c["C"] and "cannot be determined" in c["D"])


def _relation(text: str, allowed: set[str]) -> tuple[sp.Expr, str, sp.Expr] | None:
    t = text.strip().replace("≤", "<=").replace("≥", ">=")
    ops = re.findall(r"<=|>=|<|>|=", t)
    if len(ops) != 1:
        return None
    left, right = t.split(ops[0])
    lhs, rhs = _parse(left, allowed), _parse(right, allowed)
    if lhs is None or rhs is None:
        return None
    return lhs, ops[0], rhs


def quantitative_comparison(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    text = re.sub(r"\s+", " ", _norm(stem))
    if not (re.search(r"quantity a", text, re.I) and re.search(r"quantity b", text, re.I)):
        return None
    m = _QC.fullmatch(text)
    if (not m or "quantitative_comparison" not in cart.answer_formats
            or "algebraic_comparison" not in cart.skills):
        return REFUSE
    choices = choices or dict(QC_CHOICES)
    if not _qc_choices_ok(choices):
        return REFUSE
    letters = set(re.findall(r"(?<![a-z])[a-z](?![a-z])",
                             " ".join(filter(None, m.groups())), re.I))
    if len(letters) != 1:
        return REFUSE                    # one unknown; pure-number comparisons are not read
    v = letters.pop()
    sym = sp.Symbol(v, real=True)
    qa, qb = _parse(m["qa"], {v}), _parse(m["qb"], {v})
    conds = [c for c in re.split(r"\s+and\s+|\s*;\s*|,\s*", m["given"] or "") if c.strip()]
    rels = [_relation(c, {v}) for c in conds]
    if qa is None or qb is None or any(r is None for r in rels):
        return REFUSE
    eqs = [lhs - rhs for lhs, op, rhs in rels if op == "="]
    if not eqs:
        return REFUSE                    # inequalities alone leave infinitely many values
    try:
        candidates = sp.solve(eqs, sym, dict=True)
    except Exception:
        return REFUSE
    values = []
    for c in candidates:
        val = c.get(sym)
        if val is None or not (val.is_number and val.is_real):
            return REFUSE
        ok = True
        for lhs, op, rhs in rels:
            truth = {"=": sp.Eq, "<": sp.Lt, ">": sp.Gt, "<=": sp.Le,
                     ">=": sp.Ge}[op](lhs.subs(sym, val), rhs.subs(sym, val))
            if truth not in (sp.true, sp.false):
                return REFUSE
            ok = ok and truth == sp.true
        if ok:
            values.append(val)
    if not values or len(values) > 6:
        return REFUSE
    signs = set()
    for val in values:
        diff = sp.nsimplify(qa.subs(sym, val) - qb.subs(sym, val))
        if not diff.is_number:
            return REFUSE
        signs.add(sp.sign(diff))
    key = {frozenset({1}): "A", frozenset({-1}): "B", frozenset({0}): "C"}.get(
        frozenset(signs), "D")
    traps = []
    sq = re.fullmatch(rf"{v}\^2\s*=\s*(\d+)", (m["given"] or "").strip())
    if key == "D" and sq and sp.sqrt(int(sq[1])).is_Integer:
        positive = {sp.sign(sp.nsimplify(qa.subs(sym, x) - qb.subs(sym, x)))
                    for x in values if x > 0}
        wrong = {frozenset({1}): "A", frozenset({-1}): "B", frozenset({0}): "C"}.get(
            frozenset(positive))
        k = int(sp.sqrt(int(sq[1])))
        if wrong:
            traps.append({"misconception": "qc.assumed_positive", "choice": wrong,
                          "params": {"k": k, "k2": k * k}})
    shown = ", ".join(_fmt(x) for x in values)
    return _ex_letters([key], "quantitative_comparison", "algebraic_comparison", choices,
                       _numbers_in(stem), [f"{v} = {shown}", "Compare A and B for every "
                                           "allowed value."], "quantitative_comparison",
                       traps)


# ---------------------------------------------------------------------- median

_MEDIAN = re.compile(
    r"(?:what is|find) the median of (?:these|the following|the) (?:numbers|values|data)"
    r"(?: set)?\s*:?\s*(?P<list>\d+(?:\.\d+)?(?:\s*,\s*\d+(?:\.\d+)?)*(?:,?\s*and\s*"
    r"\d+(?:\.\d+)?)?)\s*\??")


def median(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    low = _low(stem)
    if "median" not in low:
        return None
    m = _MEDIAN.fullmatch(low)
    if not m:
        return None
    skill = _skill(cart, {"gre_quant": "median_mode_range", "sat_math": "center_spread",
                          "gmat_quant": "statistics", "act_math": "statistics"})
    raw = re.findall(r"\d+(?:\.\d+)?", m["list"])
    vals = [_r(x) for x in raw]
    if skill is None or len(vals) < 2:
        return REFUSE
    s = sorted(vals)
    n = len(s)
    if n % 2:
        value, m1, m2 = s[n // 2], s[n // 2], s[n // 2]
        unsorted = vals[n // 2]
    else:
        m1, m2 = s[n // 2 - 1], s[n // 2]
        value = (m1 + m2) / 2
        unsorted = (vals[n // 2 - 1] + vals[n // 2]) / 2
    shown = ", ".join(_fmt(x) for x in s)
    traps = []
    if n % 2 == 0:
        traps.append({"misconception": "median.even_one_middle", "value": m2,
                      "params": {"m1": _fmt(m1), "m2": _fmt(m2), "ans": _fmt(value)}})
    traps.append({"misconception": "median.unsorted", "value": unsorted,
                  "params": {"sorted": shown}})
    return _ex(value, skill, choices, raw,
               [f"Sorted: {shown}", f"Median = {_fmt(value)}"], "median", traps)


# ---------------------------------------------------------------------- successive percent

_DIR = r"increased|decreased|raised|reduced|discounted|marked up|marked down"
_SUCC = re.compile(
    rf"(?:a|an|the) (?P<thing>[a-z][a-z ]*?) is (?P<d1>{_DIR}) by (?P<p1>{_N})%,? and the new "
    rf"(?P=thing) is then (?P<d2>{_DIR}) by (?P<p2>{_N})%\. by what percent (?:has|did) the "
    rf"original (?P=thing) (?P<asked>changed?|increased?|decreased?) overall\?"
    rf"(?P<signed> \(use a negative number for a decrease\.?\))?")


def successive_percent(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    m = _SUCC.fullmatch(_low(stem))
    if not m:
        return None
    skill = _skill(cart, {"gre_quant": "fractions_percents", "sat_math": "percentages",
                          "gmat_quant": "percents", "act_math": "percentages"})
    up = lambda d: d in ("increased", "raised", "marked up")  # noqa: E731
    p1, p2 = _r(m["p1"]), _r(m["p2"])
    s1 = 1 if up(m["d1"]) else -1
    s2 = 1 if up(m["d2"]) else -1
    if skill is None or (s1 < 0 and p1 > 100) or (s2 < 0 and p2 > 100):
        return REFUSE
    f1, f2 = 1 + s1 * p1 / 100, 1 + s2 * p2 / 100
    change = (f1 * f2 - 1) * 100
    asked = m["asked"]
    if asked.startswith("increase"):
        if change <= 0:
            return REFUSE
        value, wrong = change, s1 * p1 + s2 * p2
    elif asked.startswith("decrease"):
        if change >= 0:
            return REFUSE
        value, wrong = -change, -(s1 * p1 + s2 * p2)
    else:
        if change < 0 and not m["signed"] and not choices:
            return REFUSE                # sign convention for a decrease not stated
        value, wrong = change, s1 * p1 + s2 * p2
    traps = [{"misconception": "pct.added_successive", "value": wrong,
              "params": {"f1": _fmt(f1), "f2": _fmt(f2), "net": _fmt(f1 * f2)}}]
    return _ex(value, skill, choices, (m["p1"], m["p2"]),
               [f"{_fmt(f1)} × {_fmt(f2)} = {_fmt(f1 * f2)}", f"change = {_fmt(change)}%"],
               "successive_percent", traps)


# ---------------------------------------------------------------------- circles

_CIRCLE_WORD = re.compile(r"\bcircle\b|\bcircular\b|\bround (?!to\b|your\b|the\b|off\b|down\b|"
                          r"up\b|each\b|it\b|answers?\b)")
_CIRCLE_OTHER = re.compile(
    r"semi|half|quarter|sector|\barc\b|shaded|inscribed|circumscribed|triangle|"
    r"\bsquare\b(?! (?:metres|meters|inches|feet|units|centimetres|centimeters|yards|miles|"
    r"kilometres|kilometers|cm|m|ft|in)\b)|"
    r"rectangle|\bring\b|annulus|inner|outer|\bpath\b|border|concentric|cylinder|sphere|cone|"
    r"volume|ratio|percent|%|increase|decrease|double|triple|two circles|each|both|"
    r"\bif\b|tangent|chord|\bwhose\b|nearest|approximately|\bcm\^2\b")


def circle(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    low = _low(stem)
    if not (_CIRCLE_WORD.search(low) and re.search(r"\barea\b|\bcircumference\b", low)):
        return None
    skill = _skill(cart, {"sat_math": "circles", "gre_quant": "circles",
                          "act_math": "area_volume"})
    nums = _numbers_in(low)
    if skill is None or _CIRCLE_OTHER.search(low) or len(nums) != 1:
        return REFUSE
    has_d = bool(re.search(r"\bdiameter\b|\bacross\b", low))
    has_r = bool(re.search(r"\bradius\b", low))
    n = re.escape(nums[0])
    stated = (re.search(rf"\b(?:diameter|radius) of {n}\b", low)
              or re.search(rf"\bis {n}(?: [a-z]+)? across\b", low)
              or re.search(rf"\b(?:diameter|radius) of (?:a|an|the) [a-z ]+? is {n}\b", low))
    asks_area = re.search(r"\bwhat is (?:its|the) area\b", low)
    asks_circ = re.search(r"\bwhat is (?:its|the) circumference\b", low)
    if has_d == has_r or not stated or bool(asks_area) == bool(asks_circ):
        return REFUSE
    if stated.start() > (asks_area or asks_circ).start():
        return REFUSE
    size = _r(nums[0])
    if size <= 0:
        return REFUSE
    r = size / 2 if has_d else size
    traps = []
    if asks_area:
        value = sp.pi * r ** 2
        params = {"r": _fmt(r), "ans": f"{_fmt(r ** 2)}π"}
        if has_d:
            traps.append({"misconception": "circle.diameter_as_radius",
                          "value": sp.pi * size ** 2, "params": params})
        traps.append({"misconception": "circle.used_circumference", "value": 2 * sp.pi * r,
                      "params": params})
        steps = [f"r = {_fmt(r)}", f"A = π × {_fmt(r)}² = {_fmt(r ** 2)}π"]
    else:
        value = 2 * sp.pi * r
        steps = [f"r = {_fmt(r)}", f"C = 2π × {_fmt(r)} = {_fmt(2 * r)}π"]
    return _ex(value, skill, choices, nums, steps, "circle", traps)


# ---------------------------------------------------------------------- right-triangle trig

_TRIG = re.compile(
    r"In (?:right )?triangle (?P<v>[A-Z]{3}), angle (?P<rt>[A-Z]) is (?:a |the )?right angle, "
    r"(?P<sides>[A-Z]{2} = \d+(?:\.\d+)?(?:(?:,| and|, and) [A-Z]{2} = \d+(?:\.\d+)?)*)\. "
    r"What is (?P<fn>sin|cos|tan) (?:of )?(?:angle )?(?P<at>[A-Z])\?")


def trig_ratio(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    text = re.sub(r"\s+", " ", _norm(stem))
    if not (re.search(r"\b(?:sin|cos|tan)\b", text) and "triangle" in text.lower()):
        return None
    m = _TRIG.fullmatch(text)
    if not m:
        return None
    skill = _skill(cart, {"sat_math": "trigonometry"})
    verts = m["v"]
    rt, at = m["rt"], m["at"]
    if skill is None or len(set(verts)) != 3 or rt not in verts or at not in verts or at == rt:
        return REFUSE
    sides: dict[frozenset, sp.Rational] = {}
    raw = re.findall(r"([A-Z]{2}) = (\d+(?:\.\d+)?)", m["sides"])
    for name, val in raw:
        key = frozenset(name)
        if len(key) != 2 or not key <= set(verts) or key in sides or _r(val) <= 0:
            return REFUSE
        sides[key] = _r(val)
    other = (set(verts) - {rt, at}).pop()
    hyp_k, opp_k, adj_k = frozenset({at, other}), frozenset({rt, other}), frozenset({at, rt})
    if len(sides) == 3:
        if sides[opp_k] ** 2 + sides[adj_k] ** 2 != sides[hyp_k] ** 2:
            return REFUSE                # the stated sides do not form a right triangle
    elif len(sides) == 2:
        if hyp_k not in sides:
            sides[hyp_k] = sp.sqrt(sides[opp_k] ** 2 + sides[adj_k] ** 2)
        else:
            missing = opp_k if opp_k not in sides else adj_k
            known = adj_k if missing == opp_k else opp_k
            if sides[hyp_k] <= sides[known]:
                return REFUSE
            sides[missing] = sp.sqrt(sides[hyp_k] ** 2 - sides[known] ** 2)
    else:
        return REFUSE
    opp, adj, hyp = sides[opp_k], sides[adj_k], sides[hyp_k]
    value = {"sin": opp / hyp, "cos": adj / hyp, "tan": opp / adj}[m["fn"]]
    traps = []
    if m["fn"] == "sin":
        params = {"opp": _fmt(opp), "hyp": _fmt(hyp)}
        traps = [{"misconception": "trig.adjacent_over_hyp", "value": adj / hyp,
                  "params": params},
                 {"misconception": "trig.opp_over_adj", "value": opp / adj, "params": params}]
    return _ex(value, skill, choices, [v for _, v in raw],
               [f"Opposite {at}: {''.join(sorted(opp_k))} = {_fmt(opp)}; adjacent: "
                f"{''.join(sorted(adj_k))} = {_fmt(adj)}; hypotenuse: "
                f"{''.join(sorted(hyp_k))} = {_fmt(hyp)}",
                f"{m['fn']} {at} = {_fmt(value)}"], "trig_ratio", traps)


# ---------------------------------------------------------------------- functions

_FDEF = re.compile(r"\b[a-z]\([a-z]\)\s*=")
_FCALL = re.compile(r"(?:if|given|let) (?P<defs>.+?),? (?:then )?(?:what is|find|evaluate) "
                    r"(?:the value of )?(?P<call>[a-z]\(.+\))\s*\??")


def function_value(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    low = _low(stem)
    if not _FDEF.search(low):
        return None
    m = _FCALL.fullmatch(low)
    if not m:
        return REFUSE
    funcs: dict[str, sp.Expr] = {}
    parts = [p for p in re.split(r"\s*,\s*and\s+|\s*,\s*|\s+and\s+", m["defs"]) if p]
    for part in parts:
        d = re.fullmatch(r"([a-z])\(([a-z])\)\s*=\s*(.+)", part.strip())
        if not d or d[1] in funcs or d[1] == d[2]:
            return REFUSE
        expr = _parse(d[3], {d[2]})
        if expr is None:
            return REFUSE
        funcs[d[1]] = expr.subs(sp.Symbol(d[2], real=True), sp.Symbol("_t"))
    chain, rest = [], m["call"]
    while True:
        c = re.fullmatch(r"([a-z])\((.+)\)", rest)
        if not c:
            break
        chain.append(c[1])
        rest = c[2]
    if not chain or len(chain) > 3 or not re.fullmatch(r"-?\d+(?:\.\d+)?", rest):
        return REFUSE
    if any(f not in funcs for f in chain):
        return REFUSE
    arg = _r(rest)
    t = sp.Symbol("_t")

    def apply(order: list[str]) -> sp.Expr | None:
        val = arg
        for f in reversed(order):
            val = sp.nsimplify(funcs[f].subs(t, val))
            if not (val.is_number and val.is_real and val.is_finite):
                return None
        return val

    value = apply(chain)
    if value is None:
        return REFUSE
    linear = all(sp.Poly(e, t).degree() <= 1 for e in funcs.values() if e.is_polynomial(t))
    skill = _skill(cart, {"act_math": "functions",
                          "sat_math": "linear_functions" if linear else "nonlinear_functions"})
    if skill is None or not all(e.is_polynomial(t) for e in funcs.values()):
        return REFUSE
    traps = []
    if len(chain) == 2 and chain[0] != chain[1]:
        inner = apply(chain[1:])
        backwards = apply(list(reversed(chain)))
        if backwards is not None and inner is not None:
            traps.append({"misconception": "func.composed_backwards", "value": backwards,
                          "params": {"k": _fmt(arg), "g": _fmt(inner), "ans": _fmt(value)}})
    if len(chain) == 1 and arg < 0:
        # "−3²" read as −9: every even power of the negative input taken as negative
        poly = sp.Poly(funcs[chain[0]], t)
        misread = sum(coef * (-(abs(arg) ** n) if n % 2 == 0 and n else arg ** n)
                      for (n,), coef in poly.terms())
        if misread != value:
            traps.append({"misconception": "func.negative_squared", "value": misread,
                          "params": {"k": _fmt(arg), "k2": _fmt(arg ** 2),
                                     "ans": _fmt(value)}})
    steps, val = [], arg
    for f in reversed(chain):
        new = sp.nsimplify(funcs[f].subs(t, val))
        steps.append(f"{f}({_fmt(val)}) = {_fmt(new)}")
        val = new
    return _ex(value, skill, choices, _numbers_in(stem), steps, "function_value", traps)


# ---------------------------------------------------------------------- slope

_SLOPE = re.compile(r"an? (?:line|straight line) (?:passes|goes) through the points "
                    r"\((?P<x1>-?\d+), ?(?P<y1>-?\d+)\) and \((?P<x2>-?\d+), ?(?P<y2>-?\d+)\)\. "
                    r"what is (?:its|the) slope(?: of the line)?\?")


def slope(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    m = _SLOPE.fullmatch(_low(stem))
    if not m:
        return None
    skill = _skill(cart, {"sat_math": "linear_functions"})
    x1, y1, x2, y2 = (int(m[k]) for k in ("x1", "y1", "x2", "y2"))
    if skill is None or x1 == x2:
        return REFUSE
    dx, dy = x2 - x1, y2 - y1
    value = sp.Rational(dy, dx)
    params = {"x1": x1, "y1": y1, "x2": x2, "y2": y2, "ans": _fmt(value)}
    traps = [{"misconception": "slope.sign_mismatch", "value": -value, "params": params}]
    if dy:
        traps.insert(0, {"misconception": "slope.inverted", "value": sp.Rational(dx, dy),
                         "params": params})
    return _ex(value, skill, choices, (x1, y1, x2, y2),
               [f"slope = ({y2} - {y1})/({x2} - {x1}) = {dy}/{dx}", f"slope = {_fmt(value)}"],
               "slope", traps)


# ---------------------------------------------------------------------- integer inequality

_INEQ = re.compile(r"what is the (?P<which>smallest|least|greatest|largest) integer "
                   r"(?:value of )?(?P<v>[a-z])(?: that)? (?:satisfies|satisfying|for which) "
                   r"(?:the inequality )?(?P<ineq>[^?]+?)\s*\?")


def integer_inequality(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    m = _INEQ.fullmatch(_low(stem))
    if not m:
        return None
    skill = _skill(cart, {"sat_math": "linear_inequalities", "gmat_quant":
                          "equations_inequalities", "act_math": "linear_equations",
                          "gre_quant": "linear_equations"})
    v = m["v"]
    rel = _relation(m["ineq"], {v})
    if skill is None or rel is None or rel[1] == "=":
        return REFUSE
    sym = sp.Symbol(v, real=True)
    lhs, op, rhs = rel
    diff = sp.expand(lhs - rhs)
    if not diff.is_polynomial(sym) or sp.Poly(diff, sym).degree() != 1:
        return REFUSE
    a = sp.Poly(diff, sym).coeff_monomial(sym)
    bound = sp.solve(sp.Eq(diff, 0), sym)[0]
    greater = (op in (">", ">=")) == (a > 0)          # solution set is v > bound (or >=)
    strict = op in (">", "<")
    smallest = m["which"] in ("smallest", "least")
    if smallest != greater:
        return REFUSE                    # unbounded in the asked direction
    if smallest:
        value = sp.floor(bound) + 1 if strict else sp.ceiling(bound)
    else:
        value = sp.ceiling(bound) - 1 if strict else sp.floor(bound)
    check = {"<": sp.Lt, ">": sp.Gt, "<=": sp.Le, ">=": sp.Ge}[op]
    if check(lhs.subs(sym, value), rhs.subs(sym, value)) != sp.true:
        return REFUSE
    traps = []
    if strict and bound.is_Integer:
        traps.append({"misconception": "ineq.boundary_included", "value": bound,
                      "params": {"k": _fmt(bound), "ans": _fmt(value)}})
    return _ex(value, skill, choices, _numbers_in(m["ineq"]),
               [f"{v} {'>' if greater else '<'}{'' if strict else '='} {_fmt(bound)}",
                f"{m['which']} integer: {_fmt(value)}"], "integer_inequality", traps)


# ---------------------------------------------------------------------- probability

_PROB = re.compile(
    r"an? (?:bag|box|jar|urn) (?:holds|contains|has) (?P<list>[^.]+?) (?:marbles|balls|beads|"
    r"tiles|chips|counters)(?: and nothing else)?\. one (?:marble|ball|bead|tile|chip|counter) "
    r"is (?:drawn|chosen|picked|selected) at random(?: from the (?:bag|box|jar|urn))?\. "
    r"what is the probability that it is (?P<neg>not )?(?P<col>[a-z]+)\?")


def probability(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    m = _PROB.fullmatch(_low(stem))
    if not m:
        return None
    skill = _skill(cart, {"sat_math": "probability", "gre_quant": "probability",
                          "act_math": "probability"})
    parts = [p for p in re.split(r"\s*,\s*(?:and\s+)?|\s+and\s+", m["list"]) if p]
    counts: dict[str, int] = {}
    for part in parts:
        c = re.fullmatch(r"(\d+) ([a-z]+)", part.strip())
        if not c or c[2] in counts or int(c[1]) <= 0:
            return REFUSE
        counts[c[2]] = int(c[1])
    if skill is None or len(counts) < 2 or m["col"] not in counts:
        return REFUSE
    total = sum(counts.values())
    k = counts[m["col"]]
    fav = total - k if m["neg"] else k
    value = sp.Rational(fav, total)
    traps = []
    if m["neg"]:
        traps = [{"misconception": "prob.forgot_complement", "value": sp.Rational(k, total),
                  "params": {"colour": m["col"], "p_event": f"{k}/{total}",
                             "ans": f"{fav}/{total}"}},
                 {"misconception": "prob.part_over_part", "value": sp.Rational(fav, k),
                  "params": {"fav": fav, "total": total}}]
    return _ex(value, skill, choices, list(counts.values()),
               [f"{'Not ' if m['neg'] else ''}{m['col']}: {fav} of {total}",
                f"P = {fav}/{total}"], "probability", traps)


# ---------------------------------------------------------------------- factors (multi-select)

_FACTORS = re.compile(r"which of the following (?:are|is) (?P<kind>factors|divisors|multiples) "
                      r"of (?P<n>\d+)\? (?:select|indicate) all (?:that apply|such numbers)\.?")


def factors_multi(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    m = _FACTORS.fullmatch(_low(stem))
    if not m:
        return None
    if ("multiple_choice_multi" not in cart.answer_formats or "primes_factors" not in cart.skills
            or len(choices) < 3):
        return REFUSE
    n = int(m["n"])
    vals = {}
    for k, v in choices.items():
        if not re.fullmatch(r"\d+", v.strip()) or int(v) <= 0:
            return REFUSE
        vals[k] = int(v)
    if n <= 0:
        return REFUSE
    factor = m["kind"] in ("factors", "divisors")
    keys = sorted(k for k, x in vals.items() if (n % x == 0 if factor else x % n == 0))
    if not keys:
        return REFUSE
    traps = []
    if factor:
        mult = sorted(k for k, x in vals.items() if x % n == 0 and x != n)
        if mult:
            traps.append({"misconception": "multi.picked_multiples", "choice": mult[0],
                          "params": {"n": n, "factors": ", ".join(
                              str(vals[k]) for k in keys)}})
    return _ex_letters(keys, "multiple_choice_multi", "primes_factors", choices,
                       [n, *vals.values()],
                       [f"{n} ÷ each option: " + ", ".join(
                           f"{vals[k]} {'divides' if k in keys else 'does not'}"
                           for k in sorted(vals))], "factors_multi", traps)


# ---------------------------------------------------------------------- conditional logic

_LR_BAD = re.compile(r"\b(?:no|never|none|neither|nor|some|all|most|every|any|only|unless|"
                     r"both|probably|might|could|may|usually|or|either|possible|if|then|"
                     r"because|so|therefore|but|not)\b")


def _clause(text: str) -> tuple[str, bool] | None:
    """'the guards are not on duty' -> ('the guards are on duty', False). Negation forms are
    undone one at a time; anything else unusual makes the clause unreadable (None)."""
    s = " " + re.sub(r"\s+", " ", text.strip().rstrip(".").lower()) + " "
    positive = True
    for _ in range(4):
        m = re.match(r" it is not the case that (.+)", s)
        if m:
            s, positive = " " + m[1], not positive
            continue
        for neg, pos in ((" is not ", " is "), (" are not ", " are "), (" was not ", " was "),
                         (" were not ", " were "), (" does not have ", " has "),
                         (" do not have ", " have "), (" cannot ", " can "),
                         (" will not ", " will ")):
            if neg in s:
                s, positive = s.replace(neg, pos, 1), not positive
                break
        else:
            m = re.search(r" does not ([a-z]+) ", s)
            if m:
                verb = m[1]
                third = verb + ("es" if re.search(r"(?:s|sh|ch|x|z|o)$", verb) else "s")
                s, positive = s.replace(m[0], f" {third} ", 1), not positive
                continue
            m = re.search(r" do not ([a-z]+) ", s)
            if m:
                s, positive = s.replace(m[0], f" {m[1]} ", 1), not positive
                continue
            break
    s = s.strip()
    if not s or _LR_BAD.search(s) or not re.fullmatch(r"[a-z' -]+", s):
        return None
    return s, positive


def conditional_logic(stem: str, choices: dict, cart: Cartridge, **_: Any) -> Any:
    """Propositional logic questions (must / could be true, translation, equivalence,
    necessary / sufficient, flaw, parallel reasoning): offbank_logic decides by truth table."""
    from prepzy_check import offbank_logic
    out = offbank_logic.read(_norm(stem), choices, cart)
    if out is None:
        return None
    if out is offbank_logic.REFUSE:
        return REFUSE
    key, skill, traps, steps = out
    return _ex_letters([key], "multiple_choice_one", skill, choices, [], steps,
                       "conditional_logic", traps)



# ---------------------------------------------------------------------- sum/product of roots

_ROOTS = re.compile(r"what is the (?P<op>sum|product) of the (?:solutions|roots) (?:of|to) "
                    r"(?:the equation )?(?P<eq>[^?]+?)\s*\?")


def root_sum(stem: str, choices: dict, cart: Cartridge, *, root_sums: bool = False,
             **_: Any) -> Any:
    if not root_sums:
        return None
    m = _ROOTS.fullmatch(_low(stem))
    if not m:
        return None
    skill = _skill(cart, {"gre_quant": "quadratic_equations", "sat_math": "quadratics",
                          "gmat_quant": "equations_inequalities", "act_math": "quadratics"})
    letters = set(re.findall(r"(?<![a-z])[a-z](?![a-z])", m["eq"]))
    if skill is None or len(letters) != 1:
        return REFUSE
    v = letters.pop()
    rel = _relation(m["eq"], {v})
    if rel is None or rel[1] != "=":
        return REFUSE
    sym = sp.Symbol(v, real=True)
    diff = sp.expand(rel[0] - rel[2])
    if not diff.is_polynomial(sym) or sp.Poly(diff, sym).degree() != 2:
        return REFUSE
    poly = sp.Poly(diff, sym)
    a, b, c = poly.all_coeffs()
    if b * b - 4 * a * c <= 0:
        return REFUSE                    # repeated or non-real roots: "the solutions" is ambiguous
    roots = sp.solve(diff, sym)
    if len(roots) != 2:
        return REFUSE
    value = sp.nsimplify(roots[0] + roots[1] if m["op"] == "sum" else roots[0] * roots[1])
    traps = []
    if m["op"] == "sum":
        traps.append({"misconception": "quad.sum_sign", "value": b / a,
                      "params": {"b": _fmt(b / a), "ans": _fmt(value)}})
    return _ex(value, skill, choices, _numbers_in(stem),
               [f"{m['eq']}", f"solutions: {', '.join(_fmt(r) for r in roots)}",
                f"{m['op']} = {_fmt(value)}"], "root_sum", traps)


SHAPES: list[Callable[..., Any]] = [
    quantitative_comparison, conditional_logic, factors_multi, function_value, ratio_split,
    markup, remainder, median, successive_percent, circle, trig_ratio, slope,
    integer_inequality, probability, root_sum,
]


def extract(stem: str, choices: dict[str, str], cartridge: Cartridge, *,
            root_sums: bool = False) -> Any:
    """The first shape that recognises the question decides: an Extraction, REFUSE, or None
    when no shape applies. An unexpected error inside a shape is an abstention."""
    for shape in SHAPES:
        try:
            out = shape(stem, choices, cartridge, root_sums=root_sums)
        except Exception:
            return REFUSE
        if out is not None:
            return out
    return None


# v0.16 shapes (SAT Advanced Math, ACT Statistics/Geometry/Number and Quantity) extend SHAPES
from prepzy_check import offbank_shapes_v16  # noqa: E402,F401
