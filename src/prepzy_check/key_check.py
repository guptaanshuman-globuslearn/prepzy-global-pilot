"""Proofs that come from the cartridge's answer key (no model involved).

The maths engine proves a line wrong when it does not follow from the line before. That misses
a wrong SETUP: in "0.2 × 40 = 8, 40 + 8 = 48" every line is true arithmetic, yet the working is
wrong from line 1. The cartridge knows the answer, which gives more deterministic checks:

1. Key values. The cartridge gives the unknowns' values at the answer (`key_values`,
   e.g. {"P": 50} or {"f(3)": 5}). An equation in those unknowns must be true at those values.
   "0.8P = 42" is false at P = 50, so it is proven wrong, and the proof is a number the student
   can check: "with P = 50, the left side is 40 but the right side is 42".

   Only names the cartridge declares (and their `aliases`) are substituted. A student who
   writes x for something else is never "proven" wrong by a guess about what x means. A line
   that IS true at the key values is on a correct path for this question; the checker uses
   that to settle earlier lines (see checker._decide).

2. Identities. For "which expression is equivalent to ...?" questions (`identity_lines`),
   each "A = B" line claims A and B are the same expression, so it must hold for every x.

3. Numeric truth. A line with no unknowns ("60 - 47 = 13", "4 > 2") is true or false.

4. Known traps. Each trap (a wrong answer and the mistake behind it) lists numbers that appear
   only on that wrong path. The first line producing one is where the working left the right
   path. This is a match against curated data, not a proof, and the result says so
   (`basis="known_trap"`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import sympy as sp

from engine.pipeline.notation import normalise
from engine.pipeline.verifier import UnsafeExpressionError, safe_parse
from prepzy_check.answers import to_number
from prepzy_check.cartridge import Question

_NUMBER = re.compile(r"(?<![A-Za-z_\d.])\d*\.?\d+(?:/\d+)?")
_RELATION = re.compile(r"<=|>=|≤|≥|=|<|>")
_PARSE_ERRORS = (UnsafeExpressionError, sp.SympifyError, SyntaxError, TypeError, ValueError,
                 AttributeError)


@dataclass(frozen=True)
class KeyFinding:
    line: int              # index into the lines that were checked
    basis: str             # "answer_key" (a proof) or "known_trap" (a curated match)
    reason: str
    evidence: str | None = None
    trap: int | None = None
    error_type: str = "concept"   # a false calculation is a "slip"; a false setup a "concept"


@dataclass(frozen=True)
class KeyValueCheck:
    wrong: list[KeyFinding]      # lines proven false, in line order
    true_lines: set[int]         # lines proven true


def _fmt(value: sp.Expr) -> str:
    number = sp.nsimplify(value, rational=False)
    if number.is_Integer:
        return str(int(number))
    try:
        return f"{float(number):.6g}"
    except TypeError:
        return str(number)


def _symbol_map(question: Question) -> dict[str, float]:
    values = dict(question.key_values)
    for name, aliases in question.aliases.items():
        if name in question.key_values:
            for alias in aliases:
                values[alias] = question.key_values[name]
    return values


def _sides(text: str) -> tuple[list[sp.Expr], list[str]] | None:
    """'a = b = c' or 'a < b' -> parsed sides and the relations between them."""
    # Normalise the whole line, then split: on its own, "a" in "a = 16" reads as the word "a"
    text = normalise(text)
    relations = _RELATION.findall(text)
    parts = _RELATION.split(text)
    if not relations or any(not p.strip() for p in parts):
        return None
    try:
        return [safe_parse(p) for p in parts], relations
    except _PARSE_ERRORS:
        return None


def _holds(left: sp.Expr, right: sp.Expr, relation: str) -> bool | None:
    try:
        lv, rv = sp.nsimplify(left), sp.nsimplify(right)
        if not (lv.is_number and rv.is_number):
            return None
        if relation == "=":
            return bool(sp.simplify(lv - rv) == 0)
        lf, rf = float(lv), float(rv)
        return {"<": lf < rf, ">": lf > rf, "<=": lf <= rf, ">=": lf >= rf, "≤": lf <= rf,
                "≥": lf >= rf}[relation]
    except (TypeError, ValueError, ZeroDivisionError, KeyError):
        return None


def _substitute_function_values(text: str, values: dict[str, float]) -> tuple[str, list[str]]:
    """Replace declared function values ("f(3)", "g(-2)") with their numbers, as text: the
    parser does not know f is a function. Spaces inside are ignored ("f( 3 )")."""
    used = []
    for name, value in values.items():
        if "(" not in name:
            continue
        pattern = r"\s*".join(re.escape(ch) for ch in name.replace(" ", ""))
        if re.search(pattern, text):
            text = re.sub(pattern, f"({sp.Rational(str(value))})", text)
            used.append(name)
    return text, used


def check_key_values(question: Question, lines: list[str | None]) -> KeyValueCheck:
    """Substitute the answer's values into every equation that uses only declared unknowns."""
    values = _symbol_map(question)
    wrong: list[KeyFinding] = []
    true_lines: set[int] = set()
    if not values:
        return KeyValueCheck(wrong, true_lines)
    for index, text in enumerate(lines):
        if not text or "=" not in text or re.search(r"[<>≤≥≠]", text):
            continue
        text, used = _substitute_function_values(text, values)
        parsed = _sides(text)
        if parsed is None:
            continue
        exprs, relations = parsed
        symbols = {s for e in exprs for s in e.free_symbols}
        names = {s.name for s in symbols} | set(used)
        if not names or not {s.name for s in symbols} <= set(values):
            continue               # no unknown, or an unknown the cartridge does not define
        # substitute by name: the engine's parser may give symbols assumptions (real=True)
        subs = {s: sp.Rational(str(values[s.name])) for s in symbols}
        at = ", ".join(f"{n} = {_fmt(sp.Rational(str(values[n])))}" for n in sorted(names))
        verdict = True
        for left, right, relation in zip(exprs, exprs[1:], relations, strict=False):
            ok = _holds(left.subs(subs), right.subs(subs), relation)
            if ok is None:
                verdict = None
                break
            if not ok:
                wrong.append(KeyFinding(
                    line=index, basis="answer_key",
                    reason=f"This line is not true for the answer ({at}).",
                    evidence=f"With {at}, the left side is {_fmt(left.subs(subs))} but the "
                             f"right side is {_fmt(right.subs(subs))}."))
                verdict = False
                break
        if verdict:
            true_lines.add(index)
    return KeyValueCheck(wrong, true_lines)


def _rounded(exact: sp.Expr, written: str) -> bool:
    """'5/12 = 0.4167': a decimal written to d places that is the exact value rounded (or cut)
    to d places is accepted, as an examiner would."""
    match = re.fullmatch(r"\s*-?\d*\.(\d+)\s*", written)
    if not match:
        return False
    places = len(match.group(1))
    try:
        return abs(float(exact) - float(written)) < 10 ** (-places)
    except (TypeError, ValueError):
        return False


def check_numeric(lines: list[str | None]) -> KeyValueCheck:
    """Lines with no unknowns: '60 - 47 = 13' is true, '7 × 8 = 54' is false, '4 > 2' true."""
    wrong: list[KeyFinding] = []
    true_lines: set[int] = set()
    for index, text in enumerate(lines):
        if not text:
            continue
        parsed = _sides(text)
        if parsed is None:
            continue
        exprs, relations = parsed
        if any(e.free_symbols for e in exprs):
            continue
        raw_parts = _RELATION.split(text)
        results: list[bool | None] = []
        for i, (a, b, r) in enumerate(zip(exprs, exprs[1:], relations, strict=False)):
            ok = _holds(a, b, r)
            if ok is False and r == "=" and _rounded(a, raw_parts[i + 1]):
                ok = True
            results.append(ok)
        if all(results):
            true_lines.add(index)
        elif False in results:
            position = results.index(False)
            wrong.append(KeyFinding(
                line=index, basis="answer_key", reason="This calculation is not right.",
                evidence=f"{_fmt(exprs[position])} is not {relations[position]} "
                         f"{_fmt(exprs[position + 1])}.", error_type="slip"))
    return KeyValueCheck(wrong, true_lines)


def check_identities(lines: list[str | None]) -> KeyValueCheck:
    """For "which expression is equivalent to ...?" questions: each "A = B" line claims A and B
    are the same expression, so it must hold for EVERY value of the variable, not just one.
    A line that fails is proven wrong with a value the student can try."""
    wrong: list[KeyFinding] = []
    true_lines: set[int] = set()
    for index, text in enumerate(lines):
        if not text or "=" not in text or re.search(r"[<>≤≥]", text):
            continue
        parsed = _sides(text)
        if parsed is None:
            continue
        exprs, _relations = parsed
        symbols = sorted({s for e in exprs for s in e.free_symbols}, key=str)
        if len(symbols) != 1:
            continue
        x = symbols[0]
        holds = True
        for left, right in zip(exprs, exprs[1:], strict=False):
            if sp.simplify(sp.expand(left - right)) == 0:
                continue
            holds = False
            for trial in (0, 1, 2, -1, 3, 5):
                lv, rv = left.subs(x, trial), right.subs(x, trial)
                if lv.is_number and rv.is_number and sp.simplify(lv - rv) != 0:
                    wrong.append(KeyFinding(
                        line=index, basis="answer_key",
                        reason="The two sides are not the same expression.",
                        evidence=f"At {x} = {trial}, the left side is {_fmt(lv)} but the right "
                                 f"side is {_fmt(rv)}."))
                    break
            break
        if holds:
            true_lines.add(index)
    return KeyValueCheck(wrong, true_lines)


def merge(*checks: KeyValueCheck) -> KeyValueCheck:
    wrong: dict[int, KeyFinding] = {}
    for check in checks:
        for finding in check.wrong:
            wrong.setdefault(finding.line, finding)
    true_lines = set().union(*(c.true_lines for c in checks)) - set(wrong)
    return KeyValueCheck(sorted(wrong.values(), key=lambda f: f.line), true_lines)


def _numbers(text: str) -> list[sp.Expr]:
    found = []
    for raw in _NUMBER.findall(text.replace(",", "")):
        value = to_number(raw)
        if value is not None:
            found.append(value)
    return found


def trap_location(question: Question, trap_index: int, lines: list[str]) -> KeyFinding | None:
    """The first line producing a number that only appears on the trap's wrong path."""
    trap = question.traps[trap_index]
    if not trap.trap_values:
        return None
    wanted = {sp.Rational(str(v)) for v in trap.trap_values}
    for index, text in enumerate(lines):
        # the right-hand side is what the line produced; numbers on the left were inputs.
        # Its value counts too: "12 + 7" produces 19 even before "= 19" is written.
        produced = text.split("=")[-1] if "=" in text else text
        found = set(_numbers(produced))
        value = to_number(produced)
        if value is not None:
            found.add(value)
        if any(w == f for w in wanted for f in found):
            return KeyFinding(line=index, basis="known_trap", reason=trap.why, trap=trap_index)
    return None
