"""Line-to-line rules for calculus working (1.0.17).

The goal tracker (goal.py) checks each "dy/dx = ..." or antiderivative line against the question.
These rules check the steps in between, which were previously "not comparable":

- substitution: "u = x^2" defines u; "du = 2x dx" must be its differential; later lines are
  compared after putting u = x^2 back ("∫cos u du" from "∫2x cos(x^2) dx", "sin(x^2) + C" from
  "sin u + C");
- integration: an integral and its antiderivative are compared by differentiating, so the
  constant of integration and equivalent antiderivatives (sin²x vs −cos²x/2... + C) are accepted;
- limits: "x + 1" then "2" while finding the limit as x → 1 evaluates the limit; it is not a
  claim that x + 1 equals 2.

Every rule returns None when it does not apply or cannot decide, so the line falls back to the
existing checks. A rule only proves a line wrong when both sides were evaluated exactly.
"""

from __future__ import annotations

import re

import sympy as sp

from engine.domain.models import SymbolicStatus
from engine.domain.taxonomy import ErrorType
from engine.pipeline.verifier import (
    COMPARE_TIME_LIMIT_SECONDS,
    UnsafeExpressionError,
    _is_zero,
    _time_limit,
    _Timeout,
    parse_line,
)

RULES_VERSION = "calculus-steps-1"
CONSTANT_NAMES = {"C", "c", "K", "k", "C1", "C_1", "A"}
SUBSTITUTION_NAMES = {"u", "t", "v", "w", "z", "p", "theta", "θ"}
DEFINES_PREFIX = "substitution: "
INTEGRATES_MSG = "integration step checked by differentiating (constant of integration allowed)"
LIMIT_MSG = "evaluates the limit at the point the question gives"

Comparison = tuple[SymbolicStatus, ErrorType | None, str]


def _expr(text: str) -> sp.Expr | None:
    try:
        line = parse_line(text)
    except (UnsafeExpressionError, ValueError, TypeError):
        return None
    return line.expr if line.kind in ("expr", "chain") else None


def definition(text: str, earlier: set[str]) -> tuple[sp.Symbol, sp.Expr] | None:
    """'u = x^2 + 1': a new letter defined from letters already in the working."""
    try:
        line = parse_line(text)
    except (UnsafeExpressionError, ValueError, TypeError):
        return None
    if line.kind != "eq" or not isinstance(line.lhs, sp.Symbol) or line.rhs is None:
        return None
    name = line.lhs.name
    used = {s.name for s in line.rhs.free_symbols}
    if (name not in SUBSTITUTION_NAMES or name in earlier or not used or name in used
            or not used <= earlier):
        return None
    return line.lhs, line.rhs


def differential(text: str, defs: dict[sp.Symbol, sp.Expr]) -> Comparison | None:
    """'du = 2*x*dx' (or 'du/dx = 2x') after 'u = x^2'."""
    compact = text.replace(" ", "")
    for symbol, value in defs.items():
        name = symbol.name
        match = (re.match(rf"^d{name}/d([a-z])=(.+)$", compact)
                 or re.match(rf"^d{name}=(.+?)\*?d([a-z])$", compact))
        if not match:
            continue
        if compact.startswith(f"d{name}/d"):
            var, rhs = match.group(1), match.group(2)
        else:
            rhs, var = match.group(1), match.group(2)
        written = _expr(rhs)
        if written is None:
            return None
        variable = next((s for s in value.free_symbols if s.name == var), None)
        if variable is None:
            return None
        written = written.subs({s: variable for s in written.free_symbols if s.name == var})
        same = _is_zero(sp.diff(value, variable) - written)
        if same is True:
            return SymbolicStatus.EQUIVALENT, None, f"{DEFINES_PREFIX}d{name} from {name} = " \
                                                     f"{sp.sstr(value)}"
        if same is False:
            return (SymbolicStatus.NOT_EQUIVALENT, ErrorType.ARITHMETIC,
                    f"{DEFINES_PREFIX}if {name} = {sp.sstr(value)}, then d{name}/d{var} = "
                    f"{sp.sstr(sp.diff(value, variable))}, not {sp.sstr(written)}")
        return None
    return None


def _without_constants(expr: sp.Expr) -> sp.Expr:
    return expr.subs({s: 0 for s in expr.free_symbols if s.name in CONSTANT_NAMES})


def _evaluate(expr: sp.Expr, defs: dict[sp.Symbol, sp.Expr]) -> sp.Expr | None:
    out = expr.subs(defs) if defs else expr
    if out.has(sp.Integral):
        out = out.doit()
        if out.has(sp.Integral):
            return None
    return out


def compare(prev_text: str, next_text: str,
            defs: dict[sp.Symbol, sp.Expr]) -> Comparison | None:
    """Both lines are expressions, at least one an integral or using a substitution letter."""
    before, after = _expr(prev_text), _expr(next_text)
    if before is None or after is None:
        return None
    involves_integral = before.has(sp.Integral) or after.has(sp.Integral)
    used = {s for s in (before.free_symbols | after.free_symbols) if s in defs}
    if not involves_integral and not used:
        return None
    # ∫f(u) du after ∫g(x) dx: change the variable back before integrating, so that the du
    # is accounted for (∫cos u du = sin u; with u = x², d/dx sin(x²) = 2x cos(x²)).
    try:
        with _time_limit(COMPARE_TIME_LIMIT_SECONDS):
            a, b = _evaluate(before, defs), _evaluate(after, defs)
            if a is None or b is None:
                return None
            a, b = _without_constants(a), _without_constants(b)
            difference = sp.simplify(a - b)
            if difference == 0:
                same: bool | None = True
            else:
                variables = [s for s in difference.free_symbols if s.name not in CONSTANT_NAMES]
                # Antiderivatives may differ by a constant (sin²x and −cos²x).
                derivative_zero = [_is_zero(sp.diff(difference, v)) for v in variables]
                if involves_integral and variables and all(z is True for z in derivative_zero):
                    same = True
                elif any(z is False for z in derivative_zero) or (not variables
                                                                   and difference.is_number):
                    same = False
                else:
                    same = None
    except _Timeout:
        return None
    except Exception:  # noqa: BLE001 - an exotic integral defers, never accuses
        return None
    if same is True:
        detail = INTEGRATES_MSG if involves_integral else (
            "follows after substituting " + ", ".join(
                f"{s} = {sp.sstr(defs[s])}" for s in sorted(used, key=str)))
        return SymbolicStatus.EQUIVALENT, None, detail
    if same is False:
        shown = sp.sstr(sp.simplify(a))
        return (SymbolicStatus.NOT_EQUIVALENT, ErrorType.ALGEBRAIC,
                f"the line before works out to {shown} (up to a constant), but this line does not")
    return None


def limit_evaluation(prev_text: str, next_text: str, question_text: str | None
                     ) -> Comparison | None:
    """In a limit question, an expression followed by a number: is it the limit there?"""
    if not question_text:
        return None
    from engine.pipeline.goal import extract_task

    task = extract_task(question_text)
    if task is None or task.kind != "limit" or task.symbol is None or task.point is None:
        return None
    before, after = _expr(prev_text), _expr(next_text)
    if before is None or after is None or after.free_symbols:
        return None
    variable = next((s for s in before.free_symbols if s.name == task.symbol.name), None)
    if variable is None:
        return None
    try:
        with _time_limit(COMPARE_TIME_LIMIT_SECONDS):
            value = sp.limit(before, variable, task.point)
    except _Timeout:
        return None
    except Exception:  # noqa: BLE001
        return None
    same = _is_zero(value - after)
    if same is True:
        return SymbolicStatus.EQUIVALENT, None, LIMIT_MSG
    if same is False:
        return (SymbolicStatus.NOT_EQUIVALENT, ErrorType.ARITHMETIC,
                f"as {variable} → {sp.sstr(task.point)}, {sp.sstr(before)} tends to "
                f"{sp.sstr(value)}, not {sp.sstr(after)}")
    return None
