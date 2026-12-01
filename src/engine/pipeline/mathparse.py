"""Readers for the answer forms school maths uses: values, matrices, vectors, points, intervals,
several unknowns, number lists. Everything goes through the verifier's whitelist parser; nothing
is evaluated as code. Each reader returns None when it cannot read the text safely."""

from __future__ import annotations

import re

import sympy as sp

from engine.pipeline.notation import normalise, split_units
from engine.pipeline.verifier import UnsafeExpressionError, _is_zero, safe_parse

_CONNECTIVE = re.compile(r"^\s*(?:therefore|hence|thus|so|∴|ans(?:wer)?\s*[:.-]?|required\s+\w+\s+"
                         r"(?:is|=))\s*", re.IGNORECASE)


def parse(text: str, complex_i: bool = False) -> sp.Expr | None:
    text = _CONNECTIVE.sub("", text.strip()).rstrip(" .;")
    if complex_i:
        text = re.sub(r"(?<![A-Za-z_])i(?![A-Za-z_])", "IMAG", text)
    text, _ = split_units(normalise(text, line=False))
    try:
        return safe_parse(text)
    except (UnsafeExpressionError, ValueError, TypeError, SyntaxError):
        return None


def final_value_text(line: str) -> str:
    """The value a line states: the text after its last '=' (or the whole line)."""
    line = _CONNECTIVE.sub("", line.strip())
    return line.rsplit("=", 1)[-1].strip() if "=" in line else line


def decimals(text: str) -> int:
    found = re.findall(r"\d+\.(\d+)", text)
    return max((len(d) for d in found), default=0)


def close(expected: sp.Expr, written: sp.Expr, written_text: str = "",
          approximations: bool = False) -> bool | None:
    """Equal exactly, or within the rounding the student wrote; with approximations, also when
    pi was taken as 22/7 or 3.14 (CBSE practice)."""
    exact = _is_zero(sp.nsimplify(expected) - written) if written.is_number and \
        expected.is_number else _is_zero(expected - written)
    if exact is True:
        return True
    if not (expected.is_number and written.is_number):
        return exact
    try:
        target, value = float(sp.N(expected)), float(sp.N(written))
    except (TypeError, ValueError):
        return exact
    places = decimals(written_text)
    if places and abs(target - value) <= 0.5 * 10 ** -places + 1e-12:
        return True
    if approximations:
        for pi_value in (sp.Rational(22, 7), sp.Float(3.14)):
            approx = float(sp.N(expected.subs(sp.pi, pi_value)))
            tolerance = 0.5 * 10 ** -places if places else 1e-9
            if abs(approx - value) <= tolerance + 1e-12 or (approx and abs(approx - value) /
                                                            abs(approx) < 5e-4):
                return True
    return False


def _split_top(text: str, separators: str = ",;") -> list[str]:
    parts, depth, current = [], 0, ""
    for char in text:
        depth += char in "([{" and 1 or (char in ")]}" and -1 or 0)
        if char in separators and depth == 0:
            parts.append(current)
            current = ""
        else:
            current += char
    parts.append(current)
    return [p.strip() for p in parts if p.strip()]


def matrix(text: str) -> sp.Matrix | None:
    """[[1, 2], [3, 4]] or [1 2; 3 4] or [[1 2],[3 4]] -> Matrix."""
    text = text.strip()
    start = text.find("[")
    if start < 0:
        return None
    body = text[start:]
    rows: list[list[sp.Expr]] = []
    if body.startswith("[["):
        for row in re.findall(r"\[([^\[\]]+)\]", body[1:]):
            rows.append([e for e in (parse(c) for c in (_split_top(row, ",") if "," in row
                                                        else row.split())) if e is not None])
    else:
        inner = body[1:body.rfind("]")]
        for row in inner.split(";"):
            cells = _split_top(row, ",") if "," in row else row.split()
            rows.append([e for e in (parse(c) for c in cells) if e is not None])
    if not rows or any(len(r) != len(rows[0]) or not r for r in rows):
        return None
    return sp.Matrix(rows)


def named_matrices(text: str) -> dict[str, sp.Matrix]:
    found: dict[str, sp.Matrix] = {}
    for match in re.finditer(r"\b([A-Z])\s*=\s*(\[)", text):
        depth, end = 0, None
        for index in range(match.start(2), len(text)):
            depth += {"[": 1, "]": -1}.get(text[index], 0)
            if depth == 0:
                end = index + 1
                break
        if end and (value := matrix(text[match.start(2):end])) is not None:
            found[match.group(1)] = value
    return found


def vector(text: str) -> sp.Matrix | None:
    """2i + 3j - k, (2, 3, -1), <2, 3, -1>, 2î+3ĵ−k̂ -> 3-component column."""
    cleaned = text.replace("î", "i").replace("ĵ", "j").replace("k̂", "k").replace("^", "")
    cleaned = normalise(cleaned).replace(" ", "")
    bracket = re.fullmatch(r"[(<\[]([^()<>\[\]]+)[)>\]]", cleaned)
    if bracket:
        parts = [parse(p) for p in _split_top(bracket.group(1), ",")]
        if all(p is not None for p in parts) and len(parts) in (2, 3):
            return sp.Matrix(parts + [sp.Integer(0)] * (3 - len(parts)))
        return None
    if not re.search(r"[ijk]", cleaned):
        return None
    components = {"i": sp.Integer(0), "j": sp.Integer(0), "k": sp.Integer(0)}
    for coefficient, unit in re.findall(r"([+-]?[^+\-ijk]*)([ijk])", cleaned):
        coefficient = coefficient.strip("*")
        if coefficient in ("", "+"):
            value: sp.Expr | None = sp.Integer(1)
        elif coefficient == "-":
            value = sp.Integer(-1)
        else:
            value = parse(coefficient)
        if value is None:
            return None
        components[unit] += value
    return sp.Matrix([components["i"], components["j"], components["k"]])


def points(text: str) -> list[tuple[sp.Expr, ...]]:
    out = []
    for body in re.findall(r"\(\s*([^()]+?,[^()]+?)\s*\)", normalise(text, line=False)):
        parts = [parse(p) for p in _split_top(body, ",")]
        if all(p is not None for p in parts) and len(parts) in (2, 3):
            out.append(tuple(parts))  # type: ignore[arg-type]
    return out


def numbers(text: str) -> list[sp.Expr]:
    return [sp.nsimplify(n) for n in re.findall(r"-?\d+(?:\.\d+)?", text)]


def assignments(text: str) -> dict[str, sp.Expr]:
    """'x = 2, y = -1 and z = 3' -> {'x': 2, 'y': -1, 'z': 3}."""
    out: dict[str, sp.Expr] = {}
    for name, value in re.findall(r"\b([a-z])\s*=\s*([^,;=]+?)(?=\s*(?:,|;|\band\b|$))", text):
        parsed = parse(value)
        if parsed is not None:
            out[name] = parsed
    return out


def interval_set(text: str, symbol: sp.Symbol) -> sp.Set | None:
    """'x < 2 or x > 3', '2 < x < 3', 'x ∈ (-∞, 2) ∪ (3, ∞)', '(-oo, 2] U [3, oo)' -> Set."""
    t = normalise(text).replace("∈", " in ").replace("∪", " U ").replace("∞", "oo")
    t = re.sub(r"\binfinity\b", "oo", t)
    if re.search(r"[\[(]\s*[^,\[\]()]+,\s*[^,\[\]()]+[\])]", t) and ("U" in t or " in " in t
                                                                    or t.strip()[0] in "[("):
        result: sp.Set = sp.EmptySet
        for left, a, b, right in re.findall(r"([\[(])\s*([^,\[\]()]+?)\s*,\s*([^,\[\]()]+?)\s*"
                                            r"([\])])", t):
            low, high = parse(a), parse(b)
            if low is None or high is None:
                return None
            result = result.union(sp.Interval(low, high, left == "(", right == ")"))
        return result
    result = sp.EmptySet
    for piece in re.split(r"\bor\b|\bU\b", t):
        piece = piece.strip()
        double = re.fullmatch(r"(.+?)\s*(<=|<)\s*([a-z])\s*(<=|<)\s*(.+)", piece)
        try:
            if double:
                low, high = parse(double.group(1)), parse(double.group(5))
                if low is None or high is None:
                    return None
                result = result.union(sp.Interval(low, high, double.group(2) == "<",
                                                  double.group(4) == "<"))
                continue
            relation = re.fullmatch(r"([a-z])\s*(<=|>=|<|>)\s*(.+)", piece)
            if not relation:
                return None
            bound = parse(relation.group(3))
            if bound is None:
                return None
            op = relation.group(2)
            result = result.union({"<": sp.Interval.open(-sp.oo, bound),
                                   "<=": sp.Interval(-sp.oo, bound),
                                   ">": sp.Interval.open(bound, sp.oo),
                                   ">=": sp.Interval(bound, sp.oo)}[op])
        except (TypeError, ValueError):
            return None
    return result
