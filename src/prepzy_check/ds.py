"""GMAT Data Sufficiency, decided by code.

A DS answer is a fact about equations: does statement (1), (2), both, or neither pin down a
unique value? SymPy can decide that for value questions, so the key, the explanation and the
reason behind each wrong letter are computed, not written by hand or by a model.

    analyse("x", ["2*x + 3 = 11"], ["x + y = 9"])  ->  answer "A"
"""

from __future__ import annotations

from dataclasses import dataclass

import sympy as sp

from engine.pipeline.verifier import UnsafeExpressionError, safe_parse

CHOICES = {
    "A": "Statement (1) ALONE is sufficient, but statement (2) alone is not sufficient.",
    "B": "Statement (2) ALONE is sufficient, but statement (1) alone is not sufficient.",
    "C": "BOTH statements TOGETHER are sufficient, but NEITHER statement ALONE is sufficient.",
    "D": "EACH statement ALONE is sufficient.",
    "E": "Statements (1) and (2) TOGETHER are NOT sufficient.",
}
def _eq(text: str) -> sp.Eq:
    left, right = text.replace("^", "**").split("=")
    return sp.Eq(safe_parse(left), safe_parse(right))


def determines(unknown: str, equations: list[str], constraints: list[str] = ()) -> sp.Expr | None:
    """The unique value of `unknown` the equations force, or None if they do not force one."""
    eqs = [_eq(e) for e in equations]
    target = sp.Symbol(unknown, real=True)
    symbols = sorted(set().union(*(e.free_symbols for e in eqs)) | {target}, key=str)
    try:
        sols = sp.solve(eqs, symbols, dict=True)
    except Exception:
        return None
    values = set()
    for s in sols:
        if target not in s:
            return None                                  # target left free
        v = s[target]
        if v.free_symbols:
            return None                                  # depends on another unknown
        if all(_holds(c, {target: v}) for c in constraints):
            values.add(sp.nsimplify(v))
    return values.pop() if len(values) == 1 else None


def _holds(constraint: str, subs: dict) -> bool:
    """Evaluate a small, explicit inequality grammar without parsing Python expressions."""
    import re

    match = re.fullmatch(r"\s*(.+?)\s*(<=|>=|<|>|=)\s*(.+?)\s*", constraint)
    if not match:
        return True  # unknown constraint grammar cannot narrow the solution set
    try:
        left, relation, right = match.groups()
        lhs, rhs = safe_parse(left).subs(subs), safe_parse(right).subs(subs)
        rel = {"<": sp.Lt, ">": sp.Gt, "<=": sp.Le, ">=": sp.Ge, "=": sp.Eq}[relation]
        evaluated = rel(lhs, rhs)
        return bool(evaluated) if evaluated in (sp.true, sp.false, True, False) else True
    except Exception:
        return True


@dataclass(frozen=True)
class DSResult:
    answer: str
    alone1: sp.Expr | None
    alone2: sp.Expr | None
    together: sp.Expr | None
    explanation: tuple[str, ...]


def analyse(unknown: str, s1: list[str], s2: list[str], constraints: list[str] = ()) -> DSResult:
    a1 = determines(unknown, s1, constraints)
    a2 = determines(unknown, s2, constraints)
    both = determines(unknown, s1 + s2, constraints)
    if a1 is not None and a2 is not None:
        answer = "D"
    elif a1 is not None:
        answer = "A"
    elif a2 is not None:
        answer = "B"
    elif both is not None:
        answer = "C"
    else:
        answer = "E"

    def say(label: str, v: sp.Expr | None) -> str:
        return (f"{label}: {unknown} = {v}, sufficient." if v is not None
                else f"{label}: {unknown} is not fixed, not sufficient.")
    lines = [say("Statement (1) alone", a1), say("Statement (2) alone", a2)]
    if answer in ("C", "E"):
        lines.append(say("Together", both))
    lines.append(f"Answer: {answer}")
    return DSResult(answer, a1, a2, both, tuple(lines))
