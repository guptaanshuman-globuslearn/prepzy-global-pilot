"""Deterministic checks for the rest of school mathematics (SymPy; no AI).

Each extractor reads a question it fully understands and computes the exact expected result, plus
a per-line check where one exists. Questions it cannot read are left to the general step checker
and, only if still undecided, the judge. Covered here (goal.py covers simplify, expand, factorise,
polynomial equations, derivatives, indefinite integrals and limits):

matrices · systems of linear equations · any one-variable equation (logarithmic, exponential,
radical, rational, trigonometric in an interval or as a general solution) · inequalities ·
definite integrals and areas · differential equations · identity proofs ("prove/show that") ·
complex numbers · vectors · permutations and combinations · statistics (raw and grouped data) ·
coordinate geometry · conic sections and circles · arithmetic and geometric progressions ·
mensuration · evaluating expressions (trigonometric values, logarithms, surds).
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import sympy as sp

from engine.pipeline import mathparse as mp
from engine.pipeline.evidence import show
from engine.pipeline.notation import normalise
from engine.pipeline.verifier import _is_zero

Check = Callable[[str], tuple["bool | None", str]]
X, Y, N = sp.Symbol("x", real=True), sp.Symbol("y", real=True), sp.Symbol("n", integer=True)


@dataclass
class TopicTask:
    kind: str
    expected: Any
    final: Check                      # checks the final line
    line: Check | None = None         # checks every line (invariant), when one exists
    shown: str = ""


def _value_check(expected: sp.Expr, approximations: bool = False, complex_i: bool = False,
                 what: str = "answer") -> Check:
    def check(raw: str) -> tuple[bool | None, str]:
        text = mp.final_value_text(raw)
        value = mp.parse(text, complex_i=complex_i)
        if value is None:
            return None, ""
        ok = mp.close(expected, value, text, approximations)
        return ok, "" if ok is not False else f"the {what} is {show(expected)}, not {show(value)}"
    return check


def _same_value_line(source: sp.Expr, complex_i: bool = False) -> Check:
    """Every expression line (and each side of a chain) still equals the source."""
    def check(raw: str) -> tuple[bool | None, str]:
        parts = [p for p in raw.split("=") if p.strip()]
        for part in parts:
            value = mp.parse(part, complex_i=complex_i)
            if value is None or value.free_symbols - source.free_symbols:
                return None, ""
            same = _is_zero(sp.expand(source - value))
            if same is False:
                return False, f"{part.strip()} is not equal to {show(source)}"
        return (True, "") if parts else (None, "")
    return check


# ----------------------------------------------------------------- matrices
def _matrices(q: str, ql: str) -> TopicTask | None:
    named = mp.named_matrices(q)
    if not named:
        return None
    a = named.get("A") or next(iter(named.values()))
    b = named.get("B")
    try:
        if re.search(r"\bdet|determinant|\|\s*a\s*\|", ql):
            expected, kind = a.det(), "determinant"
        elif re.search(r"inverse|a\s*\^\s*-\s*1|a⁻¹", ql):
            expected, kind = a.inv(), "inverse"
        elif re.search(r"adjoint|\badj\b", ql):
            expected, kind = a.adjugate(), "adjoint"
        elif re.search(r"transpose|a\s*\^\s*t\b|a'", ql):
            expected, kind = a.T, "transpose"
        elif re.search(r"\brank\b", ql):
            expected, kind = sp.Integer(a.rank()), "rank"
        elif b is not None and re.search(r"\bab\b|a\s*[×*·]\s*b|product", ql):
            expected, kind = a * b, "product"
        elif b is not None and re.search(r"a\s*\+\s*b|\bsum\b", ql):
            expected, kind = a + b, "sum"
        elif b is not None and re.search(r"a\s*-\s*b", ql):
            expected, kind = a - b, "difference"
        elif (power := re.search(r"a\s*\^\s*(\d)", ql)):
            expected, kind = a ** int(power.group(1)), "power"
        else:
            return None
    except (ValueError, sp.matrices.common.NonInvertibleMatrixError):
        return None

    def final(raw: str) -> tuple[bool | None, str]:
        if isinstance(expected, sp.MatrixBase):
            text = raw[raw.find("["):] if "[" in raw else ""
            written = mp.matrix(text) if text else None
            if written is None:
                return None, ""
            if written.shape != expected.shape:
                rows, cols = expected.shape
                return False, f"the {kind} should be a {rows}×{cols} matrix"
            same = all(_is_zero(e - w) is True for e, w in zip(expected, written, strict=True))
            return same, "" if same else f"the {kind} is {expected.tolist()}"
        return _value_check(expected, what=kind)(raw)
    return TopicTask(kind=f"matrix {kind}", expected=expected, final=final)


# ----------------------------------------------------------------- linear systems
def _linear_system(q: str, ql: str) -> TopicTask | None:
    if not re.match(r"\s*solve", ql):
        return None
    body = re.sub(r"^\s*solve\s*(?:the\s+(?:system|equations|pair of (?:linear )?equations)\s*)?"
                  r"(?:of equations)?\s*:?\s*", "", q, flags=re.I)
    pieces = [p for p in re.split(r"\s*(?:,|;|\band\b)\s*", body) if "=" in p]
    if len(pieces) < 2:
        return None
    equations = []
    for piece in pieces:
        left, _, right = piece.partition("=")
        lhs, rhs = mp.parse(left), mp.parse(right)
        if lhs is None or rhs is None:
            return None
        equations.append(lhs - rhs)
    symbols = sorted(set().union(*(e.free_symbols for e in equations)), key=lambda s: s.name)
    if not 2 <= len(symbols) <= 3 or any(sp.Poly(e, *symbols).total_degree() > 1
                                         for e in equations):
        return None
    solutions = sp.linsolve(equations, symbols)
    if not isinstance(solutions, sp.FiniteSet) or len(solutions) != 1:
        return None
    solution = dict(zip(symbols, next(iter(solutions)), strict=True))
    if any(v.free_symbols for v in solution.values()):
        return None
    names = {s.name: s for s in symbols}

    def line(raw: str) -> tuple[bool | None, str]:
        if raw.count("=") != 1:
            return None, ""
        left, _, right = raw.partition("=")
        lhs, rhs = mp.parse(left), mp.parse(right)
        if lhs is None or rhs is None:
            return None, ""
        expr = lhs - rhs
        if not expr.free_symbols or not {s.name for s in expr.free_symbols} <= set(names):
            return None, ""
        value = expr.subs({s: solution[names[s.name]] for s in expr.free_symbols})
        ok = _is_zero(value)
        return ok, "" if ok is not False else \
            "this equation is not true for the system's solution: something changed here"

    def final(raw: str) -> tuple[bool | None, str]:
        stated = mp.assignments(raw)
        if not stated:
            point = mp.points(raw)
            if point and len(point[0]) == len(symbols):
                stated = {s.name: v for s, v in zip(symbols, point[0], strict=True)}
        if set(stated) != set(names):
            return line(raw) if raw.count("=") == 1 and len(stated) <= 1 else (None, "")
        wrong = [n for n in sorted(names) if _is_zero(stated[n] - solution[names[n]]) is False]
        expected = ", ".join(f"{n} = {show(solution[names[n]])}" for n in sorted(names))
        return (not wrong), "" if not wrong else f"the solution is {expected}"
    return TopicTask(kind="linear system", expected=solution, final=final, line=line)


# ----------------------------------------------------------------- one-variable equations
def _valid_real_root(lhs: sp.Expr, rhs: sp.Expr, symbol: sp.Symbol, value: sp.Expr) -> bool:
    """A root counts only if every logarithm has a positive argument, every square root a
    non-negative one, and no denominator is zero (the classic "reject x = -2")."""
    for side in (lhs, rhs):
        for node in sp.preorder_traversal(side):
            if isinstance(node, sp.log):
                argument = node.args[0].subs(symbol, value)
                if not (argument.is_number and sp.N(argument) > 0):
                    return False
            if isinstance(node, sp.Pow) and node.exp.is_Rational and not node.exp.is_integer:
                base = node.base.subs(symbol, value)
                if node.exp.q % 2 == 0 and not (base.is_number and sp.N(base) >= 0):
                    return False
            if (isinstance(node, sp.Pow) and node.exp.is_negative
                    and _is_zero(node.base.subs(symbol, value)) is True):
                return False
        evaluated = sp.N(side.subs(symbol, value))
        if not evaluated.is_real or not evaluated.is_finite:
            return False
    return True


_INTERVAL = re.compile(r"(-?[\d.]+\s*(?:pi|π|°)?|0)\s*(<=|<|≤)\s*([a-z])\s*(<=|<|≤)\s*"
                       r"([\d.]*\s*(?:pi|π)|[\d.]+\s*°?)")


def _general_equation(q: str, ql: str) -> TopicTask | None:
    match = re.match(r"\s*solve\s*(?:for\s+([a-z])\s*:?)?\s*(.+?)(?:,?\s*(?:for|where|in|when)\s+"
                     r"(.+))?[.?]?$", q, re.I)
    if not match or match.group(2).count("=") != 1:
        return None
    left, _, right = match.group(2).partition("=")
    lhs, rhs = mp.parse(left), mp.parse(right)
    if lhs is None or rhs is None:
        return None
    free = (lhs - rhs).free_symbols
    if len(free) != 1:
        return None
    (symbol,) = free
    domain: sp.Set = sp.S.Reals
    window = None
    if match.group(3) and (interval := _INTERVAL.search(normalise(match.group(3)))):
        low, high = mp.parse(interval.group(1)), mp.parse(interval.group(5))
        if low is None or high is None:
            return None
        domain = sp.Interval(low, high, interval.group(2) == "<", interval.group(4) == "<")
    try:
        expected = sp.solveset(lhs - rhs, symbol, domain=domain)
    except Exception:  # noqa: BLE001
        return None
    general = isinstance(expected, (sp.ImageSet, sp.Union)) and not isinstance(expected,
                                                                                sp.FiniteSet)
    if general:
        window = sp.Interval(-4 * sp.pi, 4 * sp.pi)
        expected = sp.solveset(lhs - rhs, symbol, domain=window)
    if not isinstance(expected, sp.FiniteSet) or len(expected) > 40:
        return None
    expected = sp.FiniteSet(*[v for v in expected if _valid_real_root(lhs, rhs, symbol, v)])
    expected_values = sorted(float(sp.N(v)) for v in expected)

    def written_values(raw: str) -> list[float] | None:
        text = re.sub(r"\bwhere\b.*$", "", raw)
        text = re.sub(r"\b(?:n|k)\s*(?:∈|in)\s*[Zz].*$", "", text)
        candidates: list[float] = []
        for part in re.split(r"\bor\b|,", text):
            if "=" not in part:
                continue
            value = mp.parse(part.split("=", 1)[1].replace("±", "+-"))
            if value is None:
                return None
            if "+-" in part.replace("±", "+-"):
                head, _, tail = part.split("=", 1)[1].replace("±", "+-").partition("+-")
                a, b = mp.parse(head or "0"), mp.parse(tail)
                if a is None or b is None:
                    return None
                pair = [a + b, a - b]
            else:
                pair = [value]
            for item in pair:
                extra = item.free_symbols - {symbol}
                if extra and general:
                    integer = next(iter(extra))
                    for k in range(-30, 31):
                        number = float(sp.N(item.subs(integer, k)))
                        if window is not None and window.contains(number):
                            candidates.append(number)
                elif not extra:
                    candidates.append(float(sp.N(item)))
                else:
                    return None
        return sorted(set(round(c, 9) for c in candidates)) if candidates else None

    def final(raw: str) -> tuple[bool | None, str]:
        found = written_values(raw)
        if found is None:
            return None, ""
        if general and window is not None:
            found = [f for f in found if float(window.start) <= f <= float(window.end)]
        same = len(found) == len(expected_values) and all(
            abs(a - b) < 1e-7 for a, b in zip(found, expected_values, strict=True))
        missing = [e for e in expected_values if all(abs(e - f) > 1e-7 for f in found)]
        extra = [f for f in found if all(abs(e - f) > 1e-7 for e in expected_values)]
        if same:
            return True, ""
        if extra:
            return False, f"{symbol} = {extra[0]:.4g} does not satisfy the equation"
        return False, f"a solution is missing ({len(missing)} not given)"
    return TopicTask(kind="equation", expected=expected, final=final)


# ----------------------------------------------------------------- inequalities
def _inequality(q: str, ql: str) -> TopicTask | None:
    match = re.match(r"\s*solve\s*(?:the inequality)?\s*:?\s*(.+?)[.?]?$", normalise(q), re.I)
    if not match:
        return None
    relation = re.search(r"(<=|>=|<|>)", match.group(1))
    if not relation or "=" in match.group(1).replace("<=", "").replace(">=", ""):
        return None
    left, right = match.group(1)[:relation.start()], match.group(1)[relation.end():]
    lhs, rhs = mp.parse(left), mp.parse(right)
    if lhs is None or rhs is None or len((lhs - rhs).free_symbols) != 1:
        return None
    (symbol,) = (lhs - rhs).free_symbols
    builder = {"<": sp.Lt, ">": sp.Gt, "<=": sp.Le, ">=": sp.Ge}[relation.group(1)]
    try:
        expected = sp.solveset(builder(lhs, rhs), symbol, domain=sp.S.Reals)
    except Exception:  # noqa: BLE001
        return None

    def compare(raw: str, final_line: bool) -> tuple[bool | None, str]:
        text = mp.final_value_text(raw) if "∈" in raw or " in " in raw else raw
        written = mp.interval_set(text, symbol)
        if written is None and not final_line:
            line = normalise(raw)
            rel = re.search(r"(<=|>=|<|>)", line)
            if not rel:
                return None, ""
            a, b = mp.parse(line[:rel.start()]), mp.parse(line[rel.end():])
            if a is None or b is None or (a - b).free_symbols != {symbol}:
                return None, ""
            try:
                b_builder = {"<": sp.Lt, ">": sp.Gt, "<=": sp.Le, ">=": sp.Ge}[rel.group(1)]
                written = sp.solveset(b_builder(a, b), symbol, domain=sp.S.Reals)
            except Exception:  # noqa: BLE001
                return None, ""
        if written is None:
            return None, ""
        same = written == expected
        return same, "" if same else f"the solution set is {show(expected)}"
    return TopicTask(kind="inequality", expected=expected,
                     final=lambda raw: compare(raw, True), line=lambda raw: compare(raw, False))


# ----------------------------------------------------------------- definite integrals and area
def _definite_integral(q: str, ql: str) -> TopicTask | None:
    text = normalise(q)
    match = (re.search(r"(?:∫|\\int)\s*_\{?([^}\s^]+)\}?\s*\^\{?([^}\s]+)\}?\s*(.+?)\s*d\s*([a-z])",
                       text) or
             re.search(r"(?:integrate|evaluate|find)\s+(?:the\s+integral\s+of\s+)?(.+?)\s*"
                       r"(?:d([a-z]))?\s+from\s+([^\s]+)\s+to\s+([^\s,.?]+)", text, re.I))
    area = re.search(r"area\s+(?:under|bounded by|enclosed by)\s+(?:the\s+curve\s+)?y\s*=\s*(.+?)"
                     r"\s*,?\s*(?:the\s+)?x-?axis.*?x\s*=\s*([^\s,]+)\s*(?:and|to)\s*x\s*=\s*"
                     r"([^\s,.?]+)", text, re.I)
    if area:
        integrand, var, low, high = area.group(1), "x", area.group(2), area.group(3)
    elif match and match.re.pattern.startswith("(?:∫"):
        low, high, integrand, var = match.groups()
    elif match:
        integrand, var, low, high = match.group(1), match.group(2) or "x", match.group(3), \
            match.group(4)
    else:
        return None
    f, a, b = mp.parse(integrand), mp.parse(low), mp.parse(high)
    if f is None or a is None or b is None:
        return None
    symbol = next((s for s in f.free_symbols if s.name == var), sp.Symbol(var, real=True))
    try:
        expected = sp.integrate(sp.Abs(f) if area else f, (symbol, a, b))
    except Exception:  # noqa: BLE001
        return None
    if expected.has(sp.Integral) or not expected.is_finite:
        return None
    return TopicTask(kind="area" if area else "definite integral", expected=expected,
                     final=_value_check(sp.nsimplify(expected), approximations=True,
                                        what="area" if area else "value of the integral"))


# ----------------------------------------------------------------- differential equations
def _ode(q: str, ql: str) -> TopicTask | None:
    if "differential equation" not in ql and not re.search(r"solve\s*:?\s*dy\s*/\s*dx", ql):
        return None
    if "differential equation" in ql:
        body = re.split(r"differential equation\s*:?", q, maxsplit=1, flags=re.I)[-1].strip()
    else:
        body = re.sub(r"^\s*solve\s*:?\s*", "", q, flags=re.I)
    condition = re.search(r"y\s*\(\s*([^)]+)\)\s*=\s*([^\s,.;]+)", body)
    body = re.split(r",?\s*(?:given|if|when|with)\b", body)[0]
    if "=" not in body:
        return None
    left, _, right = normalise(body).partition("=")
    lhs, rhs = mp.parse(left), mp.parse(right)
    if lhs is None or rhs is None:
        return None
    y = sp.Function("y")
    ode = sp.Eq(lhs, rhs)
    if not ode.has(sp.Derivative):
        return None

    def final(raw: str) -> tuple[bool | None, str]:
        text = normalise(raw)
        if "=" not in text:
            return None, ""
        left_s, _, right_s = text.partition("=")
        a, b = mp.parse(left_s), mp.parse(right_s)
        if a is None or b is None:
            return None, ""
        xs = next((s for s in (ode.free_symbols | a.free_symbols) if s.name == "x"), X)
        swap = {s: sp.Symbol(s.name) for s in (a.free_symbols | b.free_symbols)}
        a, b = a.xreplace(swap), b.xreplace(swap)
        x_plain, y_plain = sp.Symbol("x"), sp.Symbol("y")
        target = ode.xreplace({s: sp.Symbol(s.name) for s in ode.free_symbols})
        target = target.subs(y(xs), y(x_plain)).subs(y(sp.Symbol("x")), y(x_plain))
        try:
            if a == y_plain and y_plain not in b.free_symbols:
                solution = sp.Eq(y(x_plain), b)
                ok = sp.checkodesol(target, solution)[0]
                if ok and condition:
                    at, value = mp.parse(condition.group(1)), mp.parse(condition.group(2))
                    if at is not None and value is not None and \
                            b.free_symbols - {x_plain}:
                        return None, ""  # constant left unevaluated with a condition given
                    if at is not None and value is not None:
                        ok = _is_zero(b.subs(x_plain, at) - value) is True
                return ok, "" if ok else "this does not satisfy the differential equation"
            implicit = a - b
            if y_plain not in implicit.free_symbols:
                return None, ""
            slope = -sp.diff(implicit, x_plain) / sp.diff(implicit, y_plain)
            derivative_side = sp.solve(target, sp.Derivative(y(x_plain), x_plain))
            if len(derivative_side) != 1:
                return None, ""
            needed = derivative_side[0].subs(y(x_plain), y_plain)
            ok = sp.simplify(slope - needed) == 0
            return ok, "" if ok else "this does not satisfy the differential equation"
        except Exception:  # noqa: BLE001
            return None, ""
    return TopicTask(kind="differential equation", expected=ode, final=final)


# ----------------------------------------------------------------- identities ("prove that")
def _identity(q: str, ql: str) -> TopicTask | None:
    match = re.match(r"\s*(?:prove|show|verify)\s+(?:that\s+)?:?\s*(.+?)[.]?$", q, re.I)
    if not match or match.group(1).count("=") != 1:
        return None
    left, _, right = match.group(1).partition("=")
    lhs, rhs = mp.parse(left), mp.parse(right)
    if lhs is None or rhs is None or _is_zero(lhs - rhs) is not True:
        return None
    lhs_text, rhs_text = left.strip(), right.strip()

    def substitute(raw: str) -> str:
        raw = re.sub(r"\bL\.?\s*H\.?\s*S\.?", f"({lhs_text})", raw)
        return re.sub(r"\bR\.?\s*H\.?\s*S\.?", f"({rhs_text})", raw)

    invariant = _same_value_line(lhs)

    def final(raw: str) -> tuple[bool | None, str]:
        ok, why = invariant(substitute(raw))
        if ok is False:
            return ok, why
        last = mp.parse(substitute(raw).split("=")[-1])
        if last is None:
            return None, ""
        reached = sp.srepr(sp.simplify(last)) == sp.srepr(sp.simplify(rhs)) or \
            re.sub(r"\s", "", mp.final_value_text(raw)) in (re.sub(r"\s", "", rhs_text), "RHS",
                                                             "R.H.S", "R.H.S.")
        return (True, "") if reached else (False, "the working stops before it reaches the "
                                                  "right-hand side")
    return TopicTask(kind="identity proof", expected=rhs, final=final,
                     line=lambda raw: invariant(substitute(raw)))


# ----------------------------------------------------------------- complex numbers
def _complex(q: str, ql: str) -> TopicTask | None:
    if not re.search(r"(?<![a-z])i(?![a-z])|complex|modulus|argument|conjugate|a\s*\+\s*ib", ql):
        return None
    match = re.search(r"(simplify|express|evaluate|find|write)\s+(?:in the form a\s*\+\s*ib\s*)?"
                      r"(?:the\s+)?(modulus|argument|conjugate|multiplicative inverse|polar form)?"
                      r"\s*(?:of\s+)?(.+?)(?:\s+in the form.*)?[.?]?$", q, re.I)
    if not match:
        return None
    z = mp.parse(match.group(3), complex_i=True)
    if z is None or not z.has(sp.I) or z.free_symbols:
        return None
    what = (match.group(2) or "value").lower()
    expected = {"modulus": sp.Abs(z), "argument": sp.arg(z), "conjugate": sp.conjugate(z),
                "multiplicative inverse": 1 / z}.get(what, z)
    expected = sp.nsimplify(sp.expand_complex(sp.simplify(expected)))
    line = _same_value_line(z, complex_i=True) if what == "value" else None
    return TopicTask(kind=f"complex {what}", expected=expected,
                     final=_value_check(expected, complex_i=True, what=what), line=line)


# ----------------------------------------------------------------- vectors
def _vectors(q: str, ql: str) -> TopicTask | None:
    found = {name: vec for name, text in re.findall(
        r"\b(?:vector\s+)?([a-z])(?:\s*vec)?\s*=\s*([^,;]+?)(?=,|;|\band\b|\.\s|$)", q)
        if (vec := mp.vector(text)) is not None and re.search(r"[ijk(<]", text)}
    if len(found) == 0:
        return None
    names = list(found)
    a = found[names[0]]
    b = found[names[1]] if len(names) > 1 else None
    if b is not None and re.search(r"cross|×|vector product", ql):
        expected, kind = a.cross(b), "cross product"
    elif b is not None and re.search(r"dot|scalar product|·", ql):
        expected, kind = a.dot(b), "dot product"
    elif b is not None and re.search(r"angle", ql):
        expected, kind = sp.acos(sp.nsimplify(a.dot(b) / (a.norm() * b.norm()))), "angle"
    elif b is not None and re.search(r"projection", ql):
        expected, kind = sp.nsimplify(a.dot(b) / b.norm()), "projection"
    elif re.search(r"unit vector", ql):
        expected, kind = a / a.norm(), "unit vector"
    elif re.search(r"magnitude|modulus|\|", ql):
        expected, kind = a.norm(), "magnitude"
    else:
        return None

    def final(raw: str) -> tuple[bool | None, str]:
        text = mp.final_value_text(raw)
        if isinstance(expected, sp.MatrixBase):
            written = mp.vector(text)
            if written is None:
                return None, ""
            same = all(_is_zero(sp.nsimplify(e) - w) is True for e, w in
                       zip(expected, written, strict=True))
            return same, "" if same else f"the {kind} is {list(expected)}"
        if kind == "angle" and re.search(r"cos\s*θ|cos\s*theta|cos\s*\(", raw.split("=")[0]):
            return _value_check(sp.cos(expected), what="cosine of the angle")(raw)
        return _value_check(expected, what=kind)(raw)
    return TopicTask(kind=f"vector {kind}", expected=expected, final=final)


# ----------------------------------------------------------------- counting
def _counting(q: str, ql: str) -> TopicTask | None:
    word = re.search(r"letters of the word\s+['\"]?([A-Za-z]+)", q)
    if word and re.search(r"arrange|permutation|ways|words", ql):
        letters = word.group(1).upper()
        expected = sp.factorial(len(letters))
        for count in {letters.count(c) for c in set(letters)} if False else \
                [letters.count(c) for c in set(letters)]:
            expected /= sp.factorial(count)
        return TopicTask(kind="arrangements", expected=expected,
                         final=_value_check(expected, what="number of arrangements"))
    choose = re.search(r"(?:choose|select|chosen|selected|committee of|team of)\s+(\d+).*?"
                       r"(?:from|out of|among)\s+(\d+)", ql) or \
        re.search(r"(\d+)\s+.*?(?:chosen|selected)\s+from\s+(\d+)", ql)
    if choose and "arrange" not in ql:
        r, n = int(choose.group(1)), int(choose.group(2))
        expected = sp.binomial(n, r)
        return TopicTask(kind="combinations", expected=expected,
                         final=_value_check(expected, what="number of ways"))
    arrange = re.search(r"(?:arrange|arrangements of)\s+(\d+).*?(?:taken\s+(\d+)|in a row)", ql)
    if arrange:
        n = int(arrange.group(1))
        r = int(arrange.group(2)) if arrange.group(2) else n
        expected = sp.ff(n, r)
        return TopicTask(kind="permutations", expected=expected,
                         final=_value_check(expected, what="number of arrangements"))
    return None


# ----------------------------------------------------------------- probability (1.0.27)
_COUNT_WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "1": 1, "2": 2,
                "3": 3, "4": 4, "both": 2}
_TIMES = {"once": 1, "twice": 2, "thrice": 3, "two times": 2, "three times": 3}
_RANKS = {"ace": "A", "king": "K", "queen": "Q", "jack": "J"}
_SUITS = {"heart": "H", "diamond": "D", "spade": "S", "club": "C"}
_NUM = r"(\d+)"


def _experiment(ql: str) -> tuple[str, list[tuple[Any, ...]]] | None:
    """The sample space of a standard experiment: coins, dice or one card from a pack of 52."""
    import itertools

    found: list[tuple[str, list[tuple[Any, ...]]]] = []
    coins = re.search(r"\b(a|one|two|three|four|[1-4])\s+(?:fair\s+|unbiased\s+)?coins?\s+"
                      r"(?:is|are)\s+(?:tossed|flipped)(?:\s+(once|twice|thrice|two times|"
                      r"three times))?", ql)
    if coins:
        n = _COUNT_WORDS[coins.group(1)] * _TIMES.get(coins.group(2) or "once", 1)
        if n <= 4:
            found.append(("coins", list(itertools.product("HT", repeat=n))))
    dice = re.search(r"\b(?:(a|one)\s+(?:fair\s+|unbiased\s+)?(?:die|dice)\s+is\s+"
                     r"(?:thrown|rolled|tossed)(?:\s+(once|twice))?|(two|2)\s+(?:fair\s+)?dice"
                     r"\s+are\s+(?:thrown|rolled|tossed)|a\s+pair\s+of\s+dice\s+is\s+"
                     r"(?:thrown|rolled|tossed))", ql)
    if dice:
        n = 2 if (dice.group(3) or "pair of dice" in dice.group(0)
                  or dice.group(2) == "twice") else 1
        found.append(("dice", list(itertools.product(range(1, 7), repeat=n))))
    if re.search(r"\b(?:a|one)\s+card\s+is\s+(?:drawn|picked|taken|selected)\b", ql) and \
            re.search(r"\b(?:pack|deck)\s+of\s+52\b|\b52\s+(?:playing\s+)?cards\b", ql):
        ranks = ["A", *map(str, range(2, 11)), "J", "Q", "K"]
        found.append(("card", [(r, suit) for r in ranks for suit in "HDSC"]))
    return found[0] if len(found) == 1 else None


def _coin_event(event: str, n: int) -> Callable[[tuple[Any, ...]], bool] | None:
    for face, letter in (("head", "H"), ("tail", "T")):
        if re.fullmatch(rf"(?:getting\s+)?(?:exactly\s+)?(?:one|a|1)\s+{face}\s+and\s+"
                        rf"(?:one|a|1)\s+(?:head|tail)", event) and n == 2:
            return lambda o: o.count("H") == 1
        m = re.fullmatch(rf"(?:getting\s+)?(at\s+least|at\s+most|exactly|no)?\s*"
                         rf"(one|two|three|four|[0-4]|all|both|an?)?\s*{face}s?", event)
        if not m:
            continue
        kind, word = m.group(1) or "", m.group(2) or ""
        if kind == "no":
            low, high = 0, 0
        else:
            if word in ("all", "both"):
                k = n
            elif word in ("a", "an", ""):
                if n != 1 and not kind.startswith("at"):
                    return None
                k = 1
            else:
                k = _COUNT_WORDS.get(word, int(word) if word.isdigit() else -1)
            if k < 0 or k > n:
                return None
            low = k if not kind.startswith("at most") else 0
            high = k if not kind.startswith("at least") else n
        return _count_between(letter, low, high)
    return None


def _count_between(letter: str, low: int, high: int) -> Callable[[tuple[Any, ...]], bool]:
    def test(outcome: tuple[Any, ...]) -> bool:
        return low <= outcome.count(letter) <= high
    return test


def _number_event(event: str) -> Callable[[int], bool] | None:
    tests: list[tuple[str, Callable[..., Callable[[int], bool]]]] = [
        (r"(?:an?\s+)?even(?:\s+number)?", lambda: lambda v: v % 2 == 0),
        (r"(?:an?\s+)?odd(?:\s+number)?", lambda: lambda v: v % 2 == 1),
        (r"(?:a\s+)?prime(?:\s+number)?", lambda: lambda v: sp.isprime(v)),
        (r"(?:a\s+)?multiple\s+of\s+" + _NUM, lambda k: lambda v: v % int(k) == 0),
        (r"(?:a\s+number\s+)?(?:greater|more)\s+than\s+" + _NUM, lambda k: lambda v: v > int(k)),
        (r"(?:a\s+number\s+)?less\s+than\s+" + _NUM, lambda k: lambda v: v < int(k)),
        (r"(?:a\s+number\s+)?at\s+least\s+" + _NUM, lambda k: lambda v: v >= int(k)),
        (r"(?:a\s+number\s+)?at\s+most\s+" + _NUM, lambda k: lambda v: v <= int(k)),
        (r"(?:the\s+number\s+|a\s+)?" + _NUM, lambda k: lambda v: v == int(k)),
        (r"a\s+six", lambda: lambda v: v == 6),
    ]
    event = re.sub(r"^(?:getting|obtaining|throwing)\s+", "", event)
    for pattern, make in tests:
        m = re.fullmatch(pattern, event)
        if m:
            return make(*m.groups())
    return None


def _dice_event(event: str, n: int) -> Callable[[tuple[int, ...]], bool] | None:
    if n == 1:
        test = _number_event(event)
        if test is None:
            return None
        single = test

        def one_die(outcome: tuple[int, ...]) -> bool:
            return single(outcome[0])
        return one_die
    event = re.sub(r"^(?:getting|obtaining)\s+", "", event)
    if re.fullmatch(r"(?:a\s+)?(?:doublet|double|the\s+same\s+number\s+on\s+both(?:\s+dice)?)",
                    event):
        return lambda o: o[0] == o[1]
    m = re.fullmatch(r"(?:a\s+|the\s+)?(sum|total|product)(?:\s+of\s+(?:the\s+)?numbers)?"
                     r"(?:\s+(?:on\s+the\s+(?:two\s+)?dice|obtained))?\s*(?:is|of|=|equal\s+to|"
                     r"as)?\s*(.+)", event)
    if not m:
        return None
    test = _number_event(m.group(2).strip())
    if test is None:
        return None
    if m.group(1) == "product":
        return lambda o: test(o[0] * o[1])
    return lambda o: test(o[0] + o[1])


def _card_event(event: str) -> Callable[[tuple[str, str]], bool] | None:
    event = re.sub(r"^(?:getting|drawing)\s+", "", event)
    m = re.fullmatch(r"(?:an?\s+)?(?:(red|black)\s+)?(?:(ace|king|queen|jack|face\s+card|card)"
                     r"s?)?(?:\s+of\s+(hearts?|diamonds?|spades?|clubs?))?|"
                     r"(?:an?\s+)?(hearts?|diamonds?|spades?|clubs?)(?:\s+card)?", event)
    if not m or not any(m.groups()) or m.group(0).strip() in ("card", "a card"):
        return None
    colour, rank, of_suit, suit_only = m.groups()
    suit_word = (of_suit or suit_only or "").rstrip("s")
    suit = _SUITS.get(suit_word) if suit_word else None

    def test(card: tuple[str, str]) -> bool:
        r, s = card
        if colour == "red" and s not in "HD":
            return False
        if colour == "black" and s not in "SC":
            return False
        if suit and s != suit:
            return False
        if rank and rank != "card":
            if rank.startswith("face"):
                return r in "JQK"
            return r == _RANKS[rank]
        return True
    return test


def _probability(q: str, ql: str) -> TopicTask | None:
    m = re.search(r"probability\s+(?:of|that)\s+(?:it\s+is\s+|we\s+get\s+|the\s+card\s+is\s+|"
                  r"the\s+number\s+(?:obtained\s+)?is\s+)?(.+?)\s*(?:[.?]\s*$|$)", ql)
    space = _experiment(ql)
    if not m or space is None:
        return None
    event = m.group(1).strip()
    if re.search(r"\b(?:not|or|neither|nor|given|if|either)\b|,", event):
        return None
    kind, outcomes = space
    if kind == "coins":
        test: Callable[[Any], bool] | None = _coin_event(event, len(outcomes[0]))
    elif kind == "dice":
        test = _dice_event(event, len(outcomes[0]))
    else:
        test = _card_event(event)
    if test is None:
        return None
    favourable = sum(1 for o in outcomes if test(o))
    expected = sp.Rational(favourable, len(outcomes))
    return TopicTask(kind=f"probability ({kind})", expected=expected,
                     final=_value_check(expected, what="probability"))


_P_NAME = r"P\s*\(\s*([^()]+?)\s*\)"


def _event_key(text: str) -> str | None:
    t = " ".join(text.replace("∩", " and ").replace("∪", " or ").replace("'", " not ")
                 .replace("′", " not ").replace("|", " given ").split()).lower()
    t = re.sub(r"\bnot\s+([ab])\b|\b([ab])\s+not\b", lambda m: "~" + (m.group(1) or m.group(2)), t)
    t = re.sub(r"\b(?:c|complement)\b", "", t).strip()
    return t if re.fullmatch(r"~?[ab](?:\s+(?:and|or|given)\s+~?[ab])?", t) else None


def _probability_rules(q: str, ql: str) -> TopicTask | None:
    """P(A), P(B) and P(A ∩ B) given: the complement, union, intersection (independent or
    mutually exclusive events) and conditional probability asked for."""
    given: dict[str, sp.Expr] = {}
    for name, value in re.findall(_P_NAME + r"\s*=\s*(\d*\.?\d+(?:\s*/\s*\d+)?)", q):
        key = _event_key(name)
        if key is None:
            return None
        given[key] = sp.nsimplify(value.replace(" ", ""))
    target = re.search(r"\b(?:find|calculate|what\s+is|determine)\s+" + _P_NAME, q, re.I)
    if not given or not target:
        return None
    want = _event_key(target.group(1))
    if want is None or want in given:
        return None
    a, b = given.get("a"), given.get("b")
    both = given.get("a and b")
    either = given.get("a or b")
    if both is None and a is not None and b is not None:
        if re.search(r"\bindependent\b", ql):
            both = a * b
        elif re.search(r"mutually\s+exclusive", ql):
            both = sp.Integer(0)
        elif either is not None:
            both = a + b - either
    expected: sp.Expr | None = None
    if want in ("~a", "~b"):
        base = given.get(want[1])
        expected = 1 - base if base is not None else None
    elif want == "a or b" and a is not None and b is not None and both is not None:
        expected = a + b - both
    elif want == "a and b":
        expected = both
    elif want == "a given b" and both is not None and b:
        expected = both / b
    elif want == "b given a" and both is not None and a:
        expected = both / a
    if expected is None or not (0 <= expected <= 1):
        return None
    expected = sp.nsimplify(expected)
    return TopicTask(kind="probability rule", expected=expected,
                     final=_value_check(expected, what="probability"))


# ----------------------------------------------------------------- statistics
def _solves_to(symbol_value: sp.Expr) -> Check:
    """A line that is an equation in one unknown whose solution is the expected value."""
    def check(raw: str) -> tuple[bool | None, str]:
        parts = raw.split("=")
        if len(parts) != 2:
            return None, ""
        left, right = mp.parse(parts[0]), mp.parse(parts[1])
        if left is None or right is None:
            return None, ""
        symbols = (left - right).free_symbols
        if len(symbols) != 1:
            return None, ""
        try:
            roots = sp.solve(left - right, next(iter(symbols)))
        except (NotImplementedError, TypeError, ValueError):
            return None, ""
        return (True, "") if len(roots) == 1 and _is_zero(roots[0] - symbol_value) else (None, "")
    return check


def _frequency_data(q: str) -> list[sp.Expr] | None:
    """'Marks 10, 20, 30 have frequencies 1, 2, 1' -> [10, 20, 20, 30]."""
    m = re.search(r"((?:-?\d+(?:\.\d+)?\s*,\s*)+-?\d+(?:\.\d+)?)\s*(?:\)\s*)?(?:,\s*)?"
                  r"(?:have|has|with|occur(?:ring)?\s+with)?\s*(?:the\s+)?(?:respective\s+)?"
                  r"frequenc(?:y|ies)\s*(?:are|of|:|=)?\s*((?:\d+\s*,\s*)+\d+)", q, re.I)
    if not m:
        return None
    values, counts = mp.numbers(m.group(1)), [int(c) for c in re.findall(r"\d+", m.group(2))]
    if len(values) != len(counts) or sum(counts) > 10_000 or sum(counts) < 2:
        return None
    return [v for v, c in zip(values, counts, strict=True) for _ in range(c)]


def _statistics_given(ql: str, what: str) -> TopicTask | None:
    """Standard deviation from a given variance and the reverse."""
    asked = re.search(r"\b(?:find|calculate|determine|what\s+is)\s+(?:the\s+|its\s+)?"
                      r"(variance|standard\s+deviation)\b", ql)
    if asked:
        what = " ".join(asked.group(1).split())
    var = re.search(r"\bvariance\b(?:(?!standard|\bs\.?d\b)[^.?])*?\b(?:is|=|of)\s*"
                    r"(\d+(?:\.\d+)?)", ql)
    sd = re.search(r"\b(?:standard\s+deviation|s\.?d\.?)\b(?:(?!variance)[^.?])*?\b(?:is|=|of)\s*"
                   r"(\d+(?:\.\d+)?)", ql)
    if what == "standard deviation" and var and not sd:
        expected = sp.sqrt(sp.nsimplify(var.group(1)))
    elif what == "variance" and sd and not var:
        expected = sp.nsimplify(sd.group(1)) ** 2
    else:
        return None
    return TopicTask(kind=what, expected=expected, final=_value_check(expected, what=what))


def _statistics(q: str, ql: str) -> TopicTask | None:
    measure = re.search(r"\b(mean|median|mode|range|variance|standard deviation)\b", ql)
    if not measure:
        return None
    what = measure.group(1)
    if (given := _statistics_given(ql, what)) is not None:
        return given
    # "the mean of 5, 7, x is 8": the mean is given and x is the unknown, so this is not
    # "find the mean" (1.0.18: the data list was read without x and 12 was called wrong)
    if re.search(r"\b(?:of|are)\s+[\d\s,.]*\b[a-z]\b", ql) and re.search(
            rf"\b{what}\b[^.?]*\b(?:is|=|was)\s*-?\d", ql):
        # 1.0.27: an equation in the unknown is proven when its solution is the right value
        # ("(5 + 7 + x)/3 = 8"); nothing is called wrong from here
        unknown = re.search(r"\bmean\s+of\s+((?:-?\d+(?:\.\d+)?\s*,\s*)+)(?:and\s+)?([a-z])\s+"
                            r"(?:is|=|was)\s*(-?\d+(?:\.\d+)?)\b", ql)
        if what == "mean" and unknown:
            known = mp.numbers(unknown.group(1))
            target = sp.nsimplify(unknown.group(3)) * (len(known) + 1) - sum(known)
            proven = _solves_to(target)

            def only_proof(raw: str) -> tuple[bool | None, str]:
                ok, _ = proven(raw)
                return (True, "") if ok else (None, "")
            return TopicTask(kind="mean (unknown value)", expected=target, final=only_proof,
                             line=only_proof)
        return None

    grouped = re.findall(r"(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)", q)
    freq = re.search(r"frequenc(?:y|ies)\s*:?\s*([\d,\s]+)", ql)
    if grouped and freq:
        f = [sp.Integer(v) for v in re.findall(r"\d+", freq.group(1))]
        if len(f) != len(grouped):
            return None
        lows = [sp.nsimplify(a) for a, _ in grouped]
        highs = [sp.nsimplify(b) for _, b in grouped]
        h = highs[0] - lows[0]
        mids = [(a + b) / 2 for a, b in zip(lows, highs, strict=True)]
        total = sum(f)
        if what == "mean":
            expected = sum(m * c for m, c in zip(mids, f, strict=True)) / total
        elif what == "median":
            cumulative, target = 0, total / 2
            for i, c in enumerate(f):
                if cumulative + c >= target:
                    expected = lows[i] + (target - cumulative) / c * h
                    break
                cumulative += c
        elif what == "mode":
            i = max(range(len(f)), key=lambda k: f[k])
            f0 = f[i - 1] if i > 0 else 0
            f2 = f[i + 1] if i + 1 < len(f) else 0
            if 2 * f[i] - f0 - f2 == 0:
                return None
            expected = lows[i] + (f[i] - f0) / (2 * f[i] - f0 - f2) * h
        else:
            return None
        return TopicTask(kind=f"grouped {what}", expected=sp.nsimplify(expected),
                         final=_value_check(sp.nsimplify(expected), what=what))
    data = _frequency_data(q)
    if data is None and re.search(r"frequenc", ql):
        return None              # a frequency table not read: never mix values and frequencies
    if data is None:
        data_text = q[measure.end():] if ":" not in q else q.split(":", 1)[1]
        data = mp.numbers(data_text)
    if len(data) < 2:
        return None
    from sympy.stats import FiniteRV, variance
    n = len(data)
    mean = sum(data) / n
    ordered = sorted(data)
    if what == "mean":
        expected = mean
    elif what == "median":
        expected = ordered[n // 2] if n % 2 else (ordered[n // 2 - 1] + ordered[n // 2]) / 2
    elif what == "mode":
        counts = {v: data.count(v) for v in set(data)}
        top = max(counts.values())
        modes = [v for v, c in counts.items() if c == top]
        if len(modes) != 1:
            return None
        expected = modes[0]
    elif what == "range":
        expected = ordered[-1] - ordered[0]
    else:
        rv = FiniteRV("D", {v: sp.Rational(data.count(v), n) for v in set(data)})
        population = variance(rv)
        expected = population if what == "variance" else sp.sqrt(population)
        sample = population * n / (n - 1)
        alternative = sample if what == "variance" else sp.sqrt(sample)
        primary = _value_check(sp.nsimplify(expected), what=what)
        secondary = _value_check(sp.nsimplify(alternative), what=what)

        def either(raw: str) -> tuple[bool | None, str]:
            ok, why = primary(raw)
            return (True, "") if ok or secondary(raw)[0] else (ok, why)
        return TopicTask(kind=what, expected=expected, final=either)
    sorted_data = sorted(data)

    def line(raw: str) -> tuple[bool | None, str]:
        # 1.0.27: the data written in order ("ordered: 1, 3, 5") is proven when it is exactly
        # the question's data sorted; a line with the answer's value is proven as before
        listed = re.match(r"\s*(?:ordered|arranged|in\s+(?:ascending\s+)?order|ascending|"
                          r"sorted|data)\s*(?:data)?\s*[:=]\s*(.+)$", raw, re.I)
        if listed:
            values = mp.numbers(listed.group(1))
            return (True, "") if values == sorted_data else (None, "")
        value = mp.parse(mp.final_value_text(raw))
        if value is None or not value.is_number:
            return None, ""
        return (True, "") if mp.close(sp.nsimplify(expected), value, raw) is True else (None, "")
    return TopicTask(kind=what, expected=sp.nsimplify(expected),
                     final=_value_check(sp.nsimplify(expected), what=what), line=line)


# ----------------------------------------------------------------- coordinate geometry
def _line_equation_check(p1: tuple, p2: tuple | None, slope: sp.Expr | None) -> Check:
    def check(raw: str) -> tuple[bool | None, str]:
        text = normalise(raw)
        if text.count("=") != 1:
            return None, ""
        left, _, right = text.partition("=")
        a, b = mp.parse(left), mp.parse(right)
        if a is None or b is None:
            return None, ""
        expr = a - b
        names = {s.name for s in expr.free_symbols}
        if not names <= {"x", "y"} or not names:
            return None, ""
        xs = next((s for s in expr.free_symbols if s.name == "x"), X)
        ys = next((s for s in expr.free_symbols if s.name == "y"), Y)
        ok = _is_zero(expr.subs({xs: p1[0], ys: p1[1]})) is True
        if p2 is not None:
            ok = ok and _is_zero(expr.subs({xs: p2[0], ys: p2[1]})) is True
        if slope is not None and ys in expr.free_symbols:
            ok = ok and _is_zero(-sp.diff(expr, xs) / sp.diff(expr, ys) - slope) is True
        try:
            degree = sp.Poly(expr, xs, ys).total_degree()
        except sp.PolynomialError:
            return None, ""
        ok = ok and degree == 1
        return ok, "" if ok else "this line does not pass through the given point(s) with the " \
                                 "required slope"
    return check


def _coordinate(q: str, ql: str) -> TopicTask | None:
    pts = mp.points(q)
    if not pts:
        return None
    if "distance" in ql and "line" in ql and len(pts) == 1:
        line = re.search(r"line\s+(.+?=\s*0)", normalise(q))
        if not line:
            return None
        left = mp.parse(line.group(1).split("=")[0])
        if left is None:
            return None
        xs = next((s for s in left.free_symbols if s.name == "x"), X)
        ys = next((s for s in left.free_symbols if s.name == "y"), Y)
        a, b = sp.diff(left, xs), sp.diff(left, ys)
        expected = sp.Abs(left.subs({xs: pts[0][0], ys: pts[0][1]})) / sp.sqrt(a ** 2 + b ** 2)
        return TopicTask(kind="distance from a line", expected=sp.nsimplify(expected),
                         final=_value_check(sp.nsimplify(expected), what="distance"))
    if len(pts) >= 2:
        (x1, y1, *z1), (x2, y2, *z2) = pts[0], pts[1]
        # "the set of points whose distances from A and B are equal" asks for an equation
        # (a locus), not the distance AB (FERMAT img_65).
        asks_for_equation = re.search(r"\b(equation|locus|set of (?:all )?points|equidistant|"
                                      r"distances? from .+ (?:are |is )?equal)\b", ql)
        if "distance" in ql and not asks_for_equation:
            expected = sp.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2 +
                               ((z2[0] - z1[0]) ** 2 if z1 and z2 else 0))
            return TopicTask(kind="distance", expected=expected,
                             final=_value_check(expected, what="distance"))
        ratio = re.search(r"ratio\s+(\d+)\s*:\s*(\d+)", ql)

        def point_check(target: tuple) -> Check:
            def check(raw: str) -> tuple[bool | None, str]:
                found = mp.points(mp.final_value_text(raw)) or mp.points(raw)
                if not found:
                    return None, ""
                same = all(_is_zero(sp.nsimplify(e) - w) is True
                           for e, w in zip(target, found[-1], strict=False))
                return same, "" if same else \
                    f"the point is ({', '.join(show(sp.nsimplify(v)) for v in target)})"
            return check
        if ratio:
            m, n = int(ratio.group(1)), int(ratio.group(2))
            sign = -1 if "external" in ql else 1
            target = ((m * x2 + sign * n * x1) / (m + sign * n),
                      (m * y2 + sign * n * y1) / (m + sign * n))
            return TopicTask(kind="section formula", expected=target, final=point_check(target))
        if "midpoint" in ql or "mid-point" in ql or "mid point" in ql:
            target = ((x1 + x2) / 2, (y1 + y2) / 2)
            return TopicTask(kind="midpoint", expected=target, final=point_check(target))
        if "slope" in ql or "gradient" in ql:
            if x1 == x2:
                return None
            expected = sp.nsimplify((y2 - y1) / (x2 - x1))
            return TopicTask(kind="slope", expected=expected,
                             final=_value_check(expected, what="slope"))
        if "equation" in ql and "line" in ql:
            return TopicTask(kind="line through two points", expected=(pts[0], pts[1]),
                             final=_line_equation_check(pts[0], pts[1], None))
        if "area" in ql and "triangle" in ql and len(pts) >= 3:
            (a1, b1, *_), (a2, b2, *_), (a3, b3, *_) = pts[:3]
            expected = sp.Abs(a1 * (b2 - b3) + a2 * (b3 - b1) + a3 * (b1 - b2)) / 2
            return TopicTask(kind="area of triangle", expected=expected,
                             final=_value_check(expected, what="area"))
        if "collinear" in ql and len(pts) >= 3:
            return None  # a yes/no proof: the arithmetic audit checks the area computation
    if len(pts) == 1 and "slope" in ql and "equation" in ql:
        slope_text = re.search(r"slope\s+(?:of\s+)?(-?[\d/.]+)", ql)
        if slope_text:
            gradient = mp.parse(slope_text.group(1))
            if gradient is not None:
                return TopicTask(kind="line with given slope", expected=gradient,
                                 final=_line_equation_check(pts[0], None, gradient))
    return None


# ----------------------------------------------------------------- conics and circles
def _conics(q: str, ql: str) -> TopicTask | None:
    asked = re.search(r"\b(focus|foci|vertex|vertices|directrix|latus rectum|eccentricity|"
                      r"centre|center|radius)\b", ql)
    equation = re.search(r"([^,;:]*\b[xy]\s*\^\s*2[^,;:]*=[^,;:?]+)", normalise(q))
    if not asked or not equation:
        return None
    left, _, right = equation.group(1).partition("=")
    lhs, rhs = mp.parse(re.sub(r"^.*\b[a-zA-Z]{3,}\b\s*", "", left)), mp.parse(right)
    if lhs is None or rhs is None:
        return None
    expr = sp.expand(lhs - rhs)
    xs = next((s for s in expr.free_symbols if s.name == "x"), X)
    ys = next((s for s in expr.free_symbols if s.name == "y"), Y)
    try:
        poly = sp.Poly(expr, xs, ys)
    except sp.PolynomialError:
        return None
    c = {m: poly.coeff_monomial(m) for m in (xs**2, ys**2, xs, ys, 1, xs*ys)}
    answers: dict[str, Any] = {}
    if c[xs*ys] != 0:
        return None
    if c[xs**2] != 0 and c[xs**2] == c[ys**2]:  # circle
        h, k = -c[xs] / (2 * c[xs**2]), -c[ys] / (2 * c[ys**2])
        r2 = h**2 + k**2 - c[1] / c[xs**2]
        answers = {"centre": (h, k), "radius": sp.sqrt(r2)}
    elif (c[xs**2] == 0) != (c[ys**2] == 0) and c[xs] == 0 or c[ys] == 0 and \
            (c[xs**2] == 0) != (c[ys**2] == 0):
        if c[ys**2] != 0 and c[xs] != 0:          # y^2 = 4ax
            a = -c[xs] / (4 * c[ys**2])
            answers = {"focus": (a, 0), "vertex": (0, 0), "directrix": ("x", -a),
                       "latus rectum": sp.Abs(4 * a)}
        elif c[xs**2] != 0 and c[ys] != 0:        # x^2 = 4ay
            a = -c[ys] / (4 * c[xs**2])
            answers = {"focus": (0, a), "vertex": (0, 0), "directrix": ("y", -a),
                       "latus rectum": sp.Abs(4 * a)}
    elif c[xs] == 0 and c[ys] == 0 and c[xs**2] != 0 and c[ys**2] != 0 and c[1] != 0:
        A, B = -c[xs**2] / c[1], -c[ys**2] / c[1]     # A x^2 + B y^2 = 1
        if A > 0 and B > 0:                           # ellipse
            a2, b2 = 1 / A, 1 / B
            major_x = a2 >= b2
            big, small = (a2, b2) if major_x else (b2, a2)
            ce = sp.sqrt(big - small)
            e = ce / sp.sqrt(big)
            answers = {"eccentricity": e, "latus rectum": 2 * small / sp.sqrt(big),
                       "foci": ((ce, 0), (-ce, 0)) if major_x else ((0, ce), (0, -ce)),
                       "vertices": ((sp.sqrt(big), 0), (-sp.sqrt(big), 0)) if major_x
                       else ((0, sp.sqrt(big)), (0, -sp.sqrt(big)))}
        elif A * B < 0:                                # hyperbola
            transverse_x = A > 0
            a2, b2 = (1 / A, -1 / B) if transverse_x else (1 / B, -1 / A)
            ce = sp.sqrt(a2 + b2)
            answers = {"eccentricity": ce / sp.sqrt(a2), "latus rectum": 2 * b2 / sp.sqrt(a2),
                       "foci": ((ce, 0), (-ce, 0)) if transverse_x else ((0, ce), (0, -ce)),
                       "vertices": ((sp.sqrt(a2), 0), (-sp.sqrt(a2), 0)) if transverse_x
                       else ((0, sp.sqrt(a2)), (0, -sp.sqrt(a2)))}
    asked_all = [m.replace("center", "centre") for m in re.findall(
        r"\b(focus|foci|vertex|vertices|directrix|latus rectum|eccentricity|centre|center|"
        r"radius)\b", ql)]
    keys = []
    for word in asked_all:
        key = {"focus": "foci" if "foci" in answers else "focus",
               "vertex": "vertices" if "vertices" in answers else "vertex"}.get(word, word)
        if key in answers and key not in keys:
            keys.append(key)
    if not keys:
        return None
    if len(keys) > 1:
        checks = {key: _conic_check(answers[key], key) for key in keys}

        def combined(raw: str) -> tuple[bool | None, str]:
            results = [checks[k](raw) for k in keys if _mentions(raw, k, answers[k])]
            if not results:
                return None, ""
            failed = [r for r in results if r[0] is False]
            if failed:
                return failed[0]
            return (True, "") if all(r[0] for r in results) else (None, "")
        return TopicTask(kind="conic " + " and ".join(keys), expected=answers, final=combined)
    return TopicTask(kind=f"conic {keys[0]}", expected=answers[keys[0]],
                     final=_conic_check(answers[keys[0]], keys[0]))


def _mentions(raw: str, key: str, expected: Any) -> bool:
    lowered = raw.lower()
    if key == "radius":
        return bool(re.search(r"\br\s*=|radius", lowered))
    if key == "eccentricity":
        return bool(re.search(r"\be\s*=|eccentricity", lowered))
    if key == "latus rectum":
        return "latus" in lowered or "lr" in lowered
    if key == "directrix":
        return "directrix" in lowered or bool(re.search(r"\b[xy]\s*=", lowered))
    return bool(mp.points(raw))


def _conic_check(expected: Any, what: str) -> Check:
    def final(raw: str) -> tuple[bool | None, str]:
        if isinstance(expected, tuple) and expected and isinstance(expected[0], str):
            axis, value = expected
            match = re.search(rf"\b{axis}\s*=\s*(.+)", normalise(raw))
            if not match:
                return None, ""
            written = mp.parse(match.group(1))
            if written is None:
                return None, ""
            ok = _is_zero(written - value) is True
            return ok, "" if ok else f"the directrix is {axis} = {show(value)}"
        if isinstance(expected, tuple):
            targets = expected if isinstance(expected[0], tuple) else (expected,)
            found = mp.points(raw)
            if not found:
                return None, ""
            def matches(target: tuple, point: tuple) -> bool:
                return all(_is_zero(sp.nsimplify(e) - w) is True
                           for e, w in zip(target, point, strict=False))
            ok = all(any(matches(t, f) for f in found) for t in targets)
            return ok, "" if ok else f"the {what} is {', '.join(str(t) for t in targets)}"
        if what == "radius" and re.search(r"\br\s*=", raw):
            raw = raw[re.search(r"\br\s*=", raw).start():]  # type: ignore[union-attr]
        return _value_check(sp.nsimplify(expected), what=what)(raw)
    return final


# ----------------------------------------------------------------- progressions
def _progression(q: str, ql: str) -> TopicTask | None:
    terms_text = re.search(r"(?:a\.?p\.?|g\.?p\.?|progression|sequence|series)\s*:?\s*"
                           r"((?:-?\d+(?:/\d+)?(?:\.\d+)?\s*,\s*){2,}-?\d+(?:/\d+)?(?:\.\d+)?)",
                           ql)
    if not terms_text:
        return None
    terms = [sp.nsimplify(t) for t in re.findall(r"-?\d+(?:/\d+)?(?:\.\d+)?",
                                                 terms_text.group(1))]
    d = terms[1] - terms[0]
    is_ap = all(terms[i + 1] - terms[i] == d for i in range(len(terms) - 1))
    r = terms[1] / terms[0] if terms[0] != 0 else None
    is_gp = r is not None and all(terms[i] != 0 and terms[i + 1] / terms[i] == r
                                  for i in range(len(terms) - 1))
    if not (is_ap or is_gp):
        return None
    a = terms[0]
    nth = re.search(r"(\d+)\s*(?:st|nd|rd|th)\s+term", ql)
    total = re.search(r"sum\s+of\s+(?:the\s+)?first\s+(\d+)\s+terms", ql)
    which = re.search(r"which\s+term.*?\bis\s+(-?[\d/.]+)", ql)
    if total:
        n = int(total.group(1))
        if is_ap:
            expected = n * (2 * a + (n - 1) * d) / 2
        else:
            ratio = sp.nsimplify(r)
            expected = a * (ratio**n - 1) / (ratio - 1)
        what = "sum"
    elif nth:
        n = int(nth.group(1))
        expected = a + (n - 1) * d if is_ap else a * r ** (n - 1)  # type: ignore[operator]
        what = f"{n}th term"
    elif which and is_ap:
        target = sp.nsimplify(which.group(1))
        expected = (target - a) / d + 1
        if not expected.is_integer or expected < 1:
            return None
        what = "term number"
    else:
        return None
    return TopicTask(kind=f"{'AP' if is_ap else 'GP'} {what}", expected=sp.nsimplify(expected),
                     final=_value_check(sp.nsimplify(expected), what=what))


# ----------------------------------------------------------------- mensuration
def _slant(d: dict) -> sp.Expr:
    return d.get("l", sp.sqrt(d["r"] ** 2 + d["h"] ** 2))


def _cuboid_area(d: dict) -> sp.Expr:
    return 2 * (d["l"] * d["b"] + d["b"] * d["h"] + d["h"] * d["l"])


_SHAPES = {
    "circle": {"area": lambda d: sp.pi * d["r"] ** 2,
               "circumference": lambda d: 2 * sp.pi * d["r"],
               "perimeter": lambda d: 2 * sp.pi * d["r"]},
    "semicircle": {"area": lambda d: sp.pi * d["r"] ** 2 / 2},
    "sphere": {"volume": lambda d: sp.Rational(4, 3) * sp.pi * d["r"] ** 3,
               "surface area": lambda d: 4 * sp.pi * d["r"] ** 2},
    "hemisphere": {"volume": lambda d: sp.Rational(2, 3) * sp.pi * d["r"] ** 3,
                   "curved surface area": lambda d: 2 * sp.pi * d["r"] ** 2,
                   "total surface area": lambda d: 3 * sp.pi * d["r"] ** 2},
    "cylinder": {"volume": lambda d: sp.pi * d["r"] ** 2 * d["h"],
                 "curved surface area": lambda d: 2 * sp.pi * d["r"] * d["h"],
                 "total surface area": lambda d: 2 * sp.pi * d["r"] * (d["r"] + d["h"])},
    "cone": {"volume": lambda d: sp.pi * d["r"] ** 2 * d["h"] / 3,
             "curved surface area": lambda d: sp.pi * d["r"] * _slant(d),
             "total surface area": lambda d: sp.pi * d["r"] * (_slant(d) + d["r"]),
             "slant height": lambda d: sp.sqrt(d["r"] ** 2 + d["h"] ** 2)},
    "cube": {"volume": lambda d: d["a"] ** 3, "surface area": lambda d: 6 * d["a"] ** 2,
             "total surface area": lambda d: 6 * d["a"] ** 2,
             "diagonal": lambda d: sp.sqrt(3) * d["a"]},
    "cuboid": {"volume": lambda d: d["l"] * d["b"] * d["h"],
               "surface area": _cuboid_area, "total surface area": _cuboid_area,
               "diagonal": lambda d: sp.sqrt(d["l"] ** 2 + d["b"] ** 2 + d["h"] ** 2)},
    "rectangle": {"area": lambda d: d["l"] * d["b"], "perimeter": lambda d: 2 * (d["l"] + d["b"])},
    "square": {"area": lambda d: d["a"] ** 2, "perimeter": lambda d: 4 * d["a"],
               "diagonal": lambda d: sp.sqrt(2) * d["a"]},
    "triangle": {"area": lambda d: d["base"] * d["h"] / 2 if "base" in d else
                 sp.sqrt(sp.Rational(sum(d["sides"]), 2) * sp.prod(
                     [sp.Rational(sum(d["sides"]), 2) - s for s in d["sides"]]))},
}


def _dimensions(ql: str) -> dict[str, Any]:
    number = r"(\d+(?:\.\d+)?)"
    found: dict[str, Any] = {}
    for key, pattern in (("r", rf"radius\s*(?:of\s*|is\s*|=\s*)?{number}"),
                         ("d", rf"diameter\s*(?:of\s*|is\s*|=\s*)?{number}"),
                         ("h", rf"(?:height|depth)\s*(?:of\s*|is\s*|=\s*)?{number}"),
                         ("l", rf"(?:slant height|length)\s*(?:of\s*|is\s*|=\s*)?{number}"),
                         ("b", rf"(?:breadth|width)\s*(?:of\s*|is\s*|=\s*)?{number}"),
                         ("a", rf"(?:side|edge)\s*(?:of\s*|is\s*|=\s*)?{number}"),
                         ("base", rf"base\s*(?:of\s*|is\s*|=\s*)?{number}")):
        match = re.search(pattern, ql)
        if match:
            found[key] = sp.nsimplify(match.group(1))
    if "d" in found and "r" not in found:
        found["r"] = found["d"] / 2
    sides = re.search(r"sides?\s+(?:are\s+|of\s+)?(\d+(?:\.\d+)?)\s*(?:cm|m)?\s*,\s*(\d+(?:\.\d+)?)"
                      r"\s*(?:cm|m)?\s*,?\s*and\s*(\d+(?:\.\d+)?)", ql)
    if sides:
        found["sides"] = [sp.nsimplify(s) for s in sides.groups()]
    return found


def _mensuration(q: str, ql: str) -> TopicTask | None:
    shape = next((s for s in sorted(_SHAPES, key=len, reverse=True) if re.search(rf"\b{s}\b", ql)),
                 None)
    if shape is None:
        return None
    quantity = next((m for m in sorted(_SHAPES[shape], key=len, reverse=True) if m in ql), None)
    if quantity is None:
        return None
    dims = _dimensions(ql)
    try:
        expected = _SHAPES[shape][quantity](dims)
    except (KeyError, TypeError):
        return None
    return TopicTask(kind=f"{quantity} of {shape}", expected=sp.nsimplify(expected),
                     final=_value_check(sp.nsimplify(expected), approximations=True,
                                        what=quantity))


# ----------------------------------------------------------------- evaluate
def _evaluate(q: str, ql: str) -> TopicTask | None:
    match = re.match(r"\s*(?:evaluate|find the value of|compute|calculate|find|simplify)\s*:?\s*"
                     r"(.+?)[.?]?$", q, re.I)
    if not match or re.search(r"∫|\bfrom\b|limit|determinant|\bmean\b|\bmedian\b", ql):
        return None
    source = mp.parse(match.group(1))
    if source is None or source.free_symbols:
        return None
    value = sp.nsimplify(sp.simplify(source))
    return TopicTask(kind="evaluate", expected=value, line=_same_value_line(source),
                     final=_value_check(value, what="value"), shown=match.group(1))


_CHANGE = re.compile(
    r"\b(?:rises?|rose|increases?|increased|grows?|grew|goes up|falls?|fell|decreases?|"
    r"decreased|drops?|dropped|goes down|changes?|changed)\s+from\s+(?:rs\.?|₹|inr)?\s*"
    r"(\d+(?:\.\d+)?)\s*(?:[a-z%]+\s*)?to\s+(?:rs\.?|₹|inr)?\s*(\d+(?:\.\d+)?)")


def _percentage_change(q: str, ql: str) -> TopicTask | None:
    """"Sales rise from ₹800 to ₹1000. Find the percentage increase." The change is taken on
    the starting value: (1000 − 800)/800 × 100 = 25% (1.0.18). One change in the question only,
    and the question must ask for a percentage."""
    if not re.search(r"percent(?:age)?|%", ql) or "elasticity" in ql:
        return None
    found = _CHANGE.findall(ql)
    if len(found) != 1:
        return None
    start, end = (sp.nsimplify(v) for v in found[0])
    if start == 0:
        return None
    expected = abs(end - start) / start * 100

    def final(raw: str) -> tuple[bool | None, str]:
        text = mp.final_value_text(raw)
        value = mp.parse(text)
        if value is None or not value.is_number:
            return None, ""
        # "25%" parses as 0.25; "25" after "× 100" is the percentage itself
        candidates = [abs(value), abs(value) * 100] if "%" in text else [abs(value)]
        if any(mp.close(expected, c, text) for c in candidates):
            return True, ""
        written = (f"{show(abs(value))}%" if "%" not in text else text.strip()) \
            if re.search(r"[-+*/×÷]", text.replace("%", "")) or "%" in text else text.strip()
        if "%" not in text and re.search(r"[*×]\s*100\b", raw):
            written = f"{show(abs(value))}%"
        return False, (f"the percentage change is {show(expected)}% (the change divided by "
                       f"the starting value, {show(start)}), not {written}")

    def line(raw: str) -> tuple[bool | None, str]:
        # Only lines that compute the percentage ("× 100" or "%"): "increase = 200" is a step
        if not re.search(r"%|[*×]\s*100\b", raw):
            return None, ""
        return final(raw)

    return TopicTask(kind="percentage-change", expected=expected, final=final, line=line)


EXTRACTORS: list[Callable[[str, str], TopicTask | None]] = [
    _percentage_change, _matrices, _definite_integral, _ode, _identity, _linear_system,
    _inequality, _complex, _vectors, _counting, _probability_rules, _probability, _statistics,
    _conics, _coordinate,
    _progression, _mensuration, _general_equation, _evaluate,
]


def extract(question: str | None) -> TopicTask | None:
    if not question:
        return None
    q = " ".join(question.strip().split())
    ql = q.lower()
    for extractor in EXTRACTORS:
        try:
            task = extractor(q, ql)
        except Exception:  # noqa: BLE001, S112 - an unreadable question defers, never accuses
            continue
        if task is not None:
            return task
    return None
