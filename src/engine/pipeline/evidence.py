"""Proof by example: a concrete number that shows a step is wrong.

When the maths engine proves a line does not follow, a hint can still feel like an opinion.
A worked number is a proof the student can check with a calculator:

    "Try x = 1: the line before gives 4, but this line gives 10."
    "x = 2 makes the line before true, but not this line."
    "With F = 12 and m = 4, the line before gives a = 3, but this line gives a = 1/3."

Everything here is computed by SymPy, never by an AI model, so it cannot be made up.
"""

from __future__ import annotations

import itertools

import sympy as sp

from engine.pipeline.verifier import (
    ParsedLine,
    UnsafeExpressionError,
    _has_unknown_functions,
    _is_zero,
    _real_solutions,
    _time_limit,
    _Timeout,
    parse_line,
)

TRIAL_VALUES = [1, 2, -1, 3, -2, 4]
INEQUALITY_POINTS = [0, 1, -1, 2, -2, 3, -3, 5, -5, sp.Rational(1, 2), sp.Rational(-1, 2), 10, -10]
TIME_LIMIT_SECONDS = 2.0


def show(value: sp.Basic) -> str:
    """How a value is written for a student: 1/3, −2, 2.65, x², 3x."""
    from engine.pipeline.display import show as display

    return display(value)


def _assignment_text(point: dict[sp.Symbol, sp.Basic]) -> str:
    return ", ".join(f"{s} = {show(v)}" for s, v in sorted(point.items(), key=lambda i: i[0].name))


def _evaluate(expr: sp.Expr, point: dict[sp.Symbol, sp.Basic]) -> sp.Expr | None:
    try:
        value = sp.simplify(expr.subs(point))
    except Exception:  # noqa: BLE001
        return None
    if not value.is_number or value.has(sp.zoo, sp.nan, sp.oo, -sp.oo) or value.is_real is False:
        return None
    return value


def _expressions(before: sp.Expr, after: sp.Expr, label: str) -> str | None:
    symbols = sorted((before.free_symbols | after.free_symbols), key=lambda s: s.name)
    if not symbols or len(symbols) > 3:
        return None
    for values in itertools.product(TRIAL_VALUES, repeat=len(symbols)):
        point = dict(zip(symbols, values, strict=True))
        b, a = _evaluate(before, point), _evaluate(after, point)
        if b is None or a is None:
            continue
        if abs(float(b - a)) > 1e-9:
            return (f"Try {_assignment_text(point)}: {label} gives {show(b)}, "
                    f"but this line gives {show(a)}.")
    return None


def _solutions_of(line: ParsedLine, symbol: sp.Symbol) -> list[sp.Expr] | None:
    if line.kind == "set":
        return list(line.values)
    if line.kind == "eq":
        return _real_solutions(line, symbol)
    return None


def _sides(line: ParsedLine, symbol: sp.Symbol, value: sp.Basic) -> str | None:
    if line.lhs is None or line.rhs is None:
        return None
    left = _evaluate(line.lhs, {symbol: value})
    right = _evaluate(line.rhs, {symbol: value})
    if left is None or right is None:
        return None
    return f"the left side gives {show(left)} and the right side gives {show(right)}"


def _equations(before: ParsedLine, after: ParsedLine, label: str) -> str | None:
    symbols = before.expr.free_symbols | after.expr.free_symbols
    if after.kind == "set" and after.symbol is not None:
        symbols = {after.symbol} | before.expr.free_symbols
    if len(symbols) == 1:
        (x,) = symbols
        true = _solutions_of(before, x)
        stated = _solutions_of(after, x)
        if true is None or stated is None:
            return None
        extra = [v for v in stated if all(sp.simplify(v - t) != 0 for t in true)]
        missing = [t for t in true if all(sp.simplify(t - v) != 0 for v in stated)]
        if missing and after.kind != "set":
            value = missing[0]
            if all(any(sp.simplify(v - t) == 0 for t in true) for v in stated):
                return (f"{x} = {show(value)} is also a solution of {label}, but this line "
                        "loses it.")
            return f"{x} = {show(value)} makes {label} true, but not this line."
        if extra:
            value = extra[0]
            detail = _sides(before, x, value)
            if after.kind == "set":
                return (f"{x} = {show(value)} is not a solution: put it into {label} and "
                        f"{detail}." if detail else
                        f"{x} = {show(value)} does not make {label} true.")
            return f"{x} = {show(value)} makes this line true, but not {label}."
        if missing:
            value = missing[0]
            if after.kind == "set":
                return f"{x} = {show(value)} is also a solution of {label}, but it is missing here."
            return f"{x} = {show(value)} makes {label} true, but not this line."
        return None
    # Formula rearranged: compare the isolated quantity for sample values of the others.
    if after.kind == "eq" and after.lhs is not None and after.lhs.is_Symbol and \
            after.rhs is not None and not _has_unknown_functions(before.expr):
        target = after.lhs
        try:
            candidates = sp.solve(before.expr, target)
        except Exception:  # noqa: BLE001
            return None
        if len(candidates) != 1:
            return None
        others = sorted((symbols - {target}), key=lambda s: s.name)
        if not others or len(others) > 3:
            return None
        for values in itertools.product([12, 4, 3, 2, 5], repeat=len(others)):
            point = dict(zip(others, values, strict=True))
            should, got = _evaluate(candidates[0], point), _evaluate(after.rhs, point)
            if should is None or got is None:
                continue
            if abs(float(should - got)) > 1e-9:
                return (f"With {_assignment_text(point)}, {label} gives {target} = {show(should)}, "
                        f"but this line gives {target} = {show(got)}.")
    return None


def _inequalities(before: ParsedLine, after: ParsedLine, label: str) -> str | None:
    symbols = before.expr.free_symbols | after.expr.free_symbols
    if len(symbols) != 1 or before.relation is None or after.relation is None:
        return None
    (x,) = symbols
    for point in INEQUALITY_POINTS:
        try:
            b = bool(before.relation.subs(x, point))
            a = bool(after.relation.subs(x, point))
        except TypeError:
            continue
        if b and not a:
            return f"{x} = {show(point)} makes {label} true, but not this line."
        if a and not b:
            return f"{x} = {show(point)} makes this line true, but not {label}."
    return None


def find_evidence(before_text: str, after_text: str, label: str = "the line before"
                  ) -> str | None:
    """A sentence with a concrete number showing why `after` does not follow from `before`,
    or None if no simple example is found. Only call it for steps already proven wrong."""
    try:
        before, after = parse_line(before_text), parse_line(after_text)
    except UnsafeExpressionError:
        return None
    try:
        with _time_limit(TIME_LIMIT_SECONDS):
            return _find(before, after, label)
    except _Timeout:
        return None
    except Exception:  # noqa: BLE001 - evidence is a bonus; never fail a check over it
        return None


def _find(before: ParsedLine, after: ParsedLine, label: str) -> str | None:
    if after.kind == "chain":
        for left, right in zip(after.segments, after.segments[1:], strict=False):
            if _is_zero(left - right) is False:
                found = _expressions(left, right, "the part before the equals sign")
                return found.replace("but this line gives", "but the part after it gives") \
                    if found else None
        return _expressions(before.expr, after.segments[0], label)
    if before.kind == "chain":
        before = ParsedLine(kind="expr", expr=before.expr)
    if before.kind == "expr" and after.kind == "eq" and after.lhs is not None \
            and after.rhs is not None and _is_zero(before.expr - after.lhs) is True:
        found = _expressions(after.lhs, after.rhs, "the left side")
        return found.replace("but this line gives", "but the right side gives") if found else None
    if before.kind == after.kind == "expr":
        return _expressions(before.expr, after.expr, label)
    if before.kind == after.kind == "ineq":
        return _inequalities(before, after, label)
    if before.kind in ("eq", "set") and after.kind in ("eq", "set"):
        return _equations(before, after, label)
    return None
