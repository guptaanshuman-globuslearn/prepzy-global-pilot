"""Symbolic step verifier.

Decides, with SymPy, whether each line of working follows validly from the previous one.
It returns UNKNOWN whenever the question is outside what it can decide (prose lines,
integration steps, multi-variable physics rearrangements); those steps are left to the
model judge. A verifier that says UNKNOWN is safe; one that says NOT_EQUIVALENT wrongly
destroys student trust, so every decision here errs towards UNKNOWN.

Security: SymPy's parser evaluates Python. Input comes from a model reading a student's
photo, so it is untrusted. `safe_parse` whitelists characters and identifiers before parsing.
"""

from __future__ import annotations

import ast
import functools
import math
import random
import re
import signal
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from functools import lru_cache

import sympy as sp
from sympy.core.function import AppliedUndef

from engine.domain.models import Step, SymbolicStatus, SymbolicVerdict
from engine.domain.taxonomy import ErrorType
from engine.pipeline.notation import (
    decimals_in,
    normalise,
    question_maths,
    split_units,
    without_line_label,
)
from engine.pipeline.quantities import align_units
from engine.pipeline.transitions import (
    CONVERSION_FACT_MSG,
    FRAGMENT_MSG,
    MESSAGES,
    Decision,
    Transition,
)
from engine.pipeline.transitions import classify as classify_transition


MAX_INPUT_CHARS = 400
MAX_OPS = 150
NUMERIC_TRIALS = 7
TOLERANCE = 1e-7

_FUNCTIONS: dict[str, object] = {
    "sin": sp.sin, "cos": sp.cos, "tan": sp.tan, "cot": sp.cot, "sec": sp.sec, "csc": sp.csc,
    "asin": sp.asin, "acos": sp.acos, "atan": sp.atan,
    "sinh": sp.sinh, "cosh": sp.cosh, "tanh": sp.tanh,
    "exp": sp.exp, "log": sp.log, "ln": sp.log, "sqrt": sp.sqrt, "Abs": sp.Abs, "abs": sp.Abs,
    # 1.0.18: I and E are letters (a current, an integral, an energy), not the imaginary unit
    # and Euler's number: "I = 12/4" read as "i = 3" in every physics current calculation.
    # The imaginary unit is IMAG, written in only when the work is about complex numbers.
    "pi": sp.pi, "IMAG": sp.I, "oo": sp.oo,
    "Derivative": sp.Derivative, "Integral": sp.Integral, "Rational": sp.Rational,
    "factorial": sp.factorial, "binomial": sp.binomial, "ff": sp.ff, "floor": sp.floor,
    "ceiling": sp.ceiling, "acot": sp.acot, "asec": sp.asec, "acsc": sp.acsc,
}
_GREEK = {
    "alpha", "beta", "gamma", "delta", "epsilon", "theta", "lambda_", "mu", "nu", "rho",
    "sigma", "tau", "phi", "omega", "Delta", "Omega",
}
_IDENTIFIER = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
_ALLOWED_CHARS = re.compile(r"^[A-Za-z0-9_\s\+\-\*/\^\(\)\.,=<>]*$")
_FORBIDDEN = ("__", "import", "lambda", "exec", "eval", "open", "getattr", "globals")
# A single letter applied to a single variable, e.g. y(x) or f(t), is an unknown function.
# Anything else, e.g. x(x - 2) or 3(x + 1), is multiplication, as students write it.
_FUNCTION_CALL = re.compile(r"\b([A-Za-z])\s*\(\s*[A-Za-z]\s*\)")
_PROSE_WORD = re.compile(
    r"\b(?:and|or|but|so|then|hence|thus|since|because|both|we|let|where|when|if|is|are|not)\b",
    re.IGNORECASE)
_DERIVATIVE_OF_NAME = re.compile(r"Derivative\(\s*[A-Za-z_][A-Za-z0-9_]*\s*,")


class UnsafeExpressionError(ValueError):
    """Raised when a model-produced string is not plain mathematics."""


@dataclass(frozen=True)
class ParsedLine:
    kind: str                      # "expr", "eq", "ineq", "set" (x = 2 or 3) or "chain" (a = b = c)
    expr: sp.Expr                  # the expression, lhs - rhs, or the chain's last segment
    lhs: sp.Expr | None = None
    rhs: sp.Expr | None = None
    relation: sp.Basic | None = None              # for "ineq": the SymPy relation
    symbol: sp.Symbol | None = None               # for "set": the variable
    values: tuple[sp.Expr, ...] = ()              # for "set": the stated solutions
    segments: tuple[sp.Expr, ...] = ()            # for "chain": every segment in order
    decimals: int = 0                             # decimal places written (rounding tolerance)
    units: str | None = None                      # units written after a final value


def _local_names(text: str) -> dict[str, object]:
    names: dict[str, object] = dict(_FUNCTIONS)
    function_letters = {m.group(1) for m in _FUNCTION_CALL.finditer(text)}
    for token in set(_IDENTIFIER.findall(text)):
        if token in names:
            continue
        if token in function_letters and len(token) == 1:
            names[token] = sp.Function(token)
        elif (len(token) <= 2 or token in _GREEK
              or re.fullmatch(r"[A-Za-z]_?\d|[A-Za-z]_[A-Za-z0-9]{1,3}", token)):
            names[token] = sp.Symbol(token, real=True)
        else:
            raise UnsafeExpressionError(f"identifier not allowed: {token}")
    return names


def _split_letter_products(text: str) -> str:
    """Students write 4ab for 4·a·b. Split short runs of letters that are not a known function,
    Greek letter or subscripted name (x_1, a_n) into a product of single letters."""
    def split(match: re.Match[str]) -> str:
        word = match.group(0)
        if (word in _FUNCTIONS or word in _GREEK or "_" in word or not word.isalpha()
                or not word.islower()):  # KE, PE, Fn: names, not products
            return word
        return "*".join(word) if 2 <= len(word) <= 4 else word
    return _IDENTIFIER.sub(split, text)


# --- magnitude guard -------------------------------------------------------------------
# Reject expressions that could build enormous symbolic objects before the restricted AST
# interpreter runs. This is defence in depth; parse_expr is deliberately not used anywhere.
# Rejected lines come back UNKNOWN rather than being evaluated.
MAX_LITERAL_DIGITS = 15
MAX_EXPONENT = 1000
MAX_FACTORIAL_ARG = 2000
_INT_LITERAL = re.compile(r"\d+")
_EXPONENT_LITERAL = re.compile(r"\^\s*\(?\s*(\d+(?:\.\d+)?)")
_BIG_FUNCTION = re.compile(r"\b(?:factorial|binomial|ff)\b")
_BIG_CALL = re.compile(r"\b(?:factorial|binomial|ff)\s*\(([^()]{1,40})\)")
_SYMBOLIC_ARG = re.compile(r"[A-Za-z0-9_+\-*/ ]+")
_TOWER = re.compile(r"\^\s*\(?\s*[A-Za-z0-9_.]*\s*\^")


def _numeric_group_powered_twice(text: str) -> bool:
    """True for a digits-only bracket that holds a power and is itself raised: (9^999)^999."""
    stack: list[int] = []
    for index, char in enumerate(text):
        if char == "(":
            stack.append(index)
        elif char == ")" and stack:
            start = stack.pop()
            inner = text[start + 1:index]
            if "^" in inner and not re.search(r"[A-Za-z]", inner) \
                    and re.match(r"\s*\^", text[index + 1:]):
                return True
    return False


def _guard_magnitude(text: str) -> None:
    text = text.replace("**", "^")
    if any(len(m.group(0)) > MAX_LITERAL_DIGITS for m in _INT_LITERAL.finditer(text)):
        raise UnsafeExpressionError("number too large")
    if any(float(m.group(1)) > MAX_EXPONENT for m in _EXPONENT_LITERAL.finditer(text)):
        raise UnsafeExpressionError("exponent too large")
    if _TOWER.search(text) or _numeric_group_powered_twice(text):
        raise UnsafeExpressionError("nested powers are not machine-checked")
    calls = list(_BIG_FUNCTION.finditer(text))
    if calls:
        valid = list(_BIG_CALL.finditer(text))
        if len(valid) != len(calls):
            raise UnsafeExpressionError("nested or oversized factorial/binomial")
        for call in valid:
            for arg in call.group(1).split(","):
                arg = arg.strip()
                if re.search(r"[A-Za-z]", arg):
                    # symbolic, e.g. (n+1)! or binomial(n, r-1): nothing is evaluated, but
                    # keep it linear and small
                    if not _SYMBOLIC_ARG.fullmatch(arg) or "^" in arg:
                        raise UnsafeExpressionError("unsupported factorial argument")
                elif not arg.isdigit() or int(arg) > MAX_FACTORIAL_ARG:
                    raise UnsafeExpressionError("factorial argument too large or not a number")


_SAFE_TOKEN = re.compile(r"(?:\d+(?:\.\d*)?|\.\d+)|(?:[A-Za-z_][A-Za-z0-9_]*)|(?:\*\*|[()+\-*/,^])")
_SAFE_FUNCTIONS = {name: value for name, value in _FUNCTIONS.items()
                   if callable(value) and name not in {"Derivative", "Integral"}}
_MAX_AST_NODES = 100
_MAX_AST_DEPTH = 24
_MAX_POWER_RESULT_DIGITS = 3000


def _safe_tokens(text: str) -> tuple[list[str], set[str]]:
    """Tokenise maths and add only conventional implicit multiplication.

    Unlike SymPy's parse_expr, this never compiles or evaluates user-controlled Python.
    """
    tokens: list[str] = []
    pos = 0
    while pos < len(text):
        if text[pos].isspace():
            pos += 1
            continue
        match = _SAFE_TOKEN.match(text, pos)
        if match is None:
            raise UnsafeExpressionError("unsupported mathematical token")
        tokens.append(match.group(0))
        pos = match.end()
    function_letters = {m.group(1) for m in _FUNCTION_CALL.finditer(text)}
    names = set(_IDENTIFIER.findall(text))

    def kind(token: str) -> str:
        if token == "(":
            return "LP"
        if token == ")":
            return "RP"
        if token == ",":
            return "COMMA"
        if token in {"+", "-", "*", "/", "^", "**"}:
            return "OP"
        if re.fullmatch(r"(?:\d+(?:\.\d*)?|\.\d+)", token):
            return "NUM"
        return "NAME"

    out: list[str] = []
    for token in tokens:
        if out:
            prev = out[-1]
            pk, ck = kind(prev), kind(token)
            prev_ends_value = pk in {"NUM", "NAME", "RP"}
            next_starts_value = ck in {"NUM", "NAME", "LP"}
            function_call = (pk == "NAME" and ck == "LP" and
                             (prev in _FUNCTIONS and callable(_FUNCTIONS[prev]) or
                              prev in function_letters))
            # Do not silently treat two adjacent numeric literals as multiplication. All other
            # ambiguous adjacency follows the notation already used by the product: 2x, 3(...),
            # (x+1)(x-1), and x(x-1) are products unless x is an explicit f(x) name.
            if prev_ends_value and next_starts_value and not function_call \
                    and not (pk == "NUM" and ck == "NUM"):
                out.append("*")
        out.append(token.replace("^", "**"))
    return out, function_letters


def _ast_to_sympy(node: ast.AST, function_letters: set[str], *, depth: int = 0,
                  budget: list[int] | None = None) -> sp.Expr:
    """Interpret a tiny arithmetic AST; no Python evaluation, attributes or indexing."""
    if budget is None:
        budget = [_MAX_AST_NODES]
    budget[0] -= 1
    if budget[0] < 0 or depth > _MAX_AST_DEPTH:
        raise UnsafeExpressionError("expression is too complex")

    def child(n: ast.AST) -> sp.Expr:
        return _ast_to_sympy(n, function_letters, depth=depth + 1, budget=budget)

    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise UnsafeExpressionError("only numeric literals are allowed")
        if isinstance(node.value, int):
            if len(str(abs(node.value))) > MAX_LITERAL_DIGITS:
                raise UnsafeExpressionError("number too large")
            return sp.Integer(node.value)
        return sp.Rational(str(node.value))

    if isinstance(node, ast.Name):
        if node.id in _FUNCTIONS:
            value = _FUNCTIONS[node.id]
            if isinstance(value, sp.Expr):
                return value
            raise UnsafeExpressionError(f"function {node.id} needs parentheses")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", node.id):
            raise UnsafeExpressionError("invalid identifier")
        return sp.Symbol(node.id, real=True)

    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        value = child(node.operand)
        return value if isinstance(node.op, ast.UAdd) else -value

    if isinstance(node, ast.BinOp):
        left, right = child(node.left), child(node.right)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div):
            if right == 0:
                raise UnsafeExpressionError("division by zero")
            return left / right
        if isinstance(node.op, ast.Pow):
            if right.is_number:
                try:
                    exponent = float(right)
                except (TypeError, ValueError, OverflowError):
                    raise UnsafeExpressionError("unsupported exponent") from None
                if not math.isfinite(exponent) or abs(exponent) > MAX_EXPONENT:
                    raise UnsafeExpressionError("exponent too large")
                if left.is_Integer and right.is_Integer and int(right) >= 0:
                    base_digits = max(1, len(str(abs(int(left)))))
                    if base_digits * int(right) > _MAX_POWER_RESULT_DIGITS:
                        raise UnsafeExpressionError("power result would be too large")
            return left ** right
        raise UnsafeExpressionError("operator not allowed")

    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
        name = node.func.id
        args = [child(arg) for arg in node.args]
        if name == "Derivative":
            return sp.Derivative(*args, evaluate=False)
        if name == "Integral":
            return sp.Integral(*args)
        function = _SAFE_FUNCTIONS.get(name)
        if function is not None:
            return function(*args)
        # Only the explicit one-letter y(x), f(t) notation denotes an unknown function.
        if name in function_letters and len(args) == 1 and isinstance(node.args[0], ast.Name):
            return sp.Function(name)(*args)
        raise UnsafeExpressionError(f"function call not allowed: {name}")

    # No Attribute, Subscript, Lambda, comprehensions, containers, comparisons, or statements.
    raise UnsafeExpressionError(f"syntax not allowed: {type(node).__name__}")


def safe_parse(text: str) -> sp.Expr:
    # "1^2 = 1 and (-1)^2 = 1" is a sentence: "and" would otherwise become a*n*d.
    if _PROSE_WORD.search(text):
        raise UnsafeExpressionError("contains words, not only maths")
    # Derivative(v, x) of a plain letter is silently 0 in SymPy; the line means dv/dx.
    if _DERIVATIVE_OF_NAME.search(text):
        raise UnsafeExpressionError("derivative of a named quantity")
    text = _split_letter_products(text.strip())
    # "3j" is Python's imaginary literal (3·i): a number followed by j is 3 times j.
    text = re.sub(r"(\d)\s*([jJ])(?![A-Za-z0-9])|(\d)\s*([jJ])(?=_)", lambda m:
                  f"{m.group(1) or m.group(3)}*{m.group(2) or m.group(4)}", text)
    if not text or len(text) > MAX_INPUT_CHARS:
        raise UnsafeExpressionError("empty or too long")
    # "lambda_" is the Greek letter λ (eigenvalues); only the Python keyword is refused.
    screened = re.sub(r"\blambda_(?![A-Za-z0-9])", "L", text)
    if not _ALLOWED_CHARS.match(text) or any(bad in screened for bad in _FORBIDDEN):
        raise UnsafeExpressionError("characters or keywords not allowed")
    _guard_magnitude(text)
    try:
        tokens, function_letters = _safe_tokens(text)
        # Validate names before constructing any symbolic object.
        _local_names(text)
        python_expression = " ".join(tokens)
        tree = ast.parse(python_expression, mode="eval")
        parsed = _ast_to_sympy(tree.body, function_letters)
    except UnsafeExpressionError:
        raise
    except Exception as exc:
        raise UnsafeExpressionError(f"could not parse: {type(exc).__name__}") from exc
    if not isinstance(parsed, sp.Expr):
        raise UnsafeExpressionError("not an expression")
    return parsed


_RELATION = re.compile(r"(<=|>=|<|>)")
_SET_SPLIT = re.compile(r"\s*(?:\bor\b|\band\b|,|;)\s*")


def _parse_solution_set(text: str) -> ParsedLine | None:
    """Parse explicit solution sets, including a ±/+- inside a formula.

    Examples: x = 2 or x = 3; x = ±5; x = (5 ± 1)/2.
    A ± expression denotes two branches; it is never parsed as ordinary addition.
    """
    match = re.fullmatch(r"\s*([A-Za-z])\s*=\s*(.+)\s*", text)
    if not match or "Derivative" in text:
        return None
    name, rest = match.group(1), match.group(2).strip()
    symbol = sp.Symbol(name, real=True)

    # One +/- operator in the right-hand expression yields two explicit branches.
    pm = re.search(r"±|\+\s*-", rest)
    if pm:
        if len(re.findall(r"±|\+\s*-", rest)) != 1:
            return None  # leave nested/multiple signs to the judge
        left = rest[:pm.start()].rstrip()
        right = rest[pm.end():].lstrip()
        # Support `±5` and `5 ± 1`; in both cases form the two mathematical branches.
        branches = [f"{left}+{right}" if left else right,
                    f"{left}-{right}" if left else f"-({right})"]
        try:
            branch_values = tuple(safe_parse(branch) for branch in branches)
        except UnsafeExpressionError:
            return None
        if any(symbol in value.free_symbols for value in branch_values):
            return None
        return ParsedLine(kind="set", expr=symbol - branch_values[0], symbol=symbol,
                          values=branch_values)

    if not re.search(r"\bor\b|\band\b|,|;", rest):
        return None
    values: list[sp.Expr] = []
    for part in _SET_SPLIT.split(rest):
        part = re.sub(rf"^\s*{name}\s*=\s*", "", part).strip()
        if not part:
            continue
        value = safe_parse(part)
        if symbol in value.free_symbols:
            return None
        values.append(value)
    if len(values) < 2:
        return None
    return ParsedLine(kind="set", expr=symbol - values[0], symbol=symbol,
                      values=tuple(values))


def parse_line(text: str) -> ParsedLine:
    # "= 4 - 6" continues the previous line's calculation: it states an expression
    text = normalise(text).lstrip()
    if text.startswith("=") and not text.startswith("=="):
        text = text[1:].lstrip()
    text, units = split_units(text)
    decimals = decimals_in(text)
    solution_set = _parse_solution_set(text)
    if solution_set is not None:
        return ParsedLine(**{**solution_set.__dict__, "decimals": decimals, "units": units})
    relation = _RELATION.search(text)
    if relation and "=" not in text.replace("<=", "").replace(">=", ""):
        left, right = text[: relation.start()], text[relation.end():]
        lhs, rhs = safe_parse(left), safe_parse(right)
        builder = {"<": sp.Lt, ">": sp.Gt, "<=": sp.Le, ">=": sp.Ge}[relation.group(1)]
        return ParsedLine(kind="ineq", expr=lhs - rhs, lhs=lhs, rhs=rhs,
                          relation=builder(lhs, rhs, evaluate=False), decimals=decimals,
                          units=units)
    parts = text.split("=")
    if len(parts) == 1:
        return ParsedLine(kind="expr", expr=safe_parse(parts[0]), decimals=decimals, units=units)
    if len(parts) == 2:
        lhs, rhs = safe_parse(parts[0]), safe_parse(parts[1])
        return ParsedLine(kind="eq", expr=lhs - rhs, lhs=lhs, rhs=rhs, decimals=decimals,
                          units=units)
    segments = tuple(safe_parse(part) for part in parts)
    # "AB = √(9 + 1 + 4) = √14": AB names the quantity; it is a label, not a value to compare
    # with the numbers (FERMAT img_62). Dropped when every later part is a plain number.
    first = segments[0]
    # "x = 12/2 = 6": a single unknown heading a chain of numbers is a claim about x, not a
    # label. Dropping it (1.0.12) made "2x = 10" then "x = 4 + 2 = 6" pass. Compare x with the
    # final value; the arithmetic audit still checks 12/2 = 6 inside the line.
    if first.is_Symbol and len(str(first)) == 1 and all(not s.free_symbols
                                                         for s in segments[1:]):
        return ParsedLine(kind="eq", expr=first - segments[-1], lhs=first, rhs=segments[-1],
                          decimals=decimals, units=units)
    if ((first.is_Symbol or (first.is_Mul and all(f.is_Symbol for f in first.args)))
            and all(not s.free_symbols for s in segments[1:])):
        segments = segments[1:]
        if len(segments) == 2:
            return ParsedLine(kind="eq", expr=segments[0] - segments[1], lhs=segments[0],
                              rhs=segments[1], decimals=decimals, units=units)
    return ParsedLine(kind="chain", expr=segments[-1], segments=segments, decimals=decimals,
                      units=units)


def _tolerance(decimals: int) -> float:
    return 0.5 * 10 ** (-decimals) * 1.0001 if decimals else 0.0


def _values_match(true_values: list[sp.Expr], stated: list[sp.Expr], decimals: int
                  ) -> tuple[bool, bool]:
    """(match, rounded). Exact match, or within the rounding of the decimals the student wrote."""
    try:
        if sp.FiniteSet(*true_values) == sp.FiniteSet(*stated):
            return True, False
        if any(v.atoms(sp.Float) for v in true_values) and \
                len(set(true_values)) == len(set(stated)):
            # Decimal coefficients (0.5x^2 = 2) give float roots (2.0); an exact answer that
            # equals them is not a rounding, it is the same value.
            a = sorted(float(sp.N(v)) for v in set(true_values))
            b = sorted(float(sp.N(v)) for v in set(stated))
            if all(abs(x - y) <= 1e-9 * max(1.0, abs(x)) for x, y in zip(a, b, strict=True)):
                return True, False
        if not decimals or len(set(true_values)) != len(set(stated)):
            return False, False
        a = sorted(float(sp.N(v)) for v in set(true_values))
        b = sorted(float(sp.N(v)) for v in set(stated))
    except (TypeError, ValueError):
        return False, False
    tol = _tolerance(decimals)
    ok = all(abs(x - y) <= tol for x, y in zip(a, b, strict=True))
    return ok, ok


def _real_solutions(line: ParsedLine, symbol: sp.Symbol) -> list[sp.Expr] | None:
    if _has_unknown_functions(line.expr) or line.expr.free_symbols - {symbol}:
        return None
    try:
        solutions = sp.solveset(line.expr, symbol, domain=sp.S.Reals)
    except Exception:  # noqa: BLE001
        return None
    if isinstance(solutions, sp.FiniteSet):
        return list(solutions)
    if solutions == sp.S.EmptySet:
        return []
    return None


def _inequalities_equivalent(a: ParsedLine, b: ParsedLine) -> bool | None:
    symbols = a.expr.free_symbols | b.expr.free_symbols
    if len(symbols) != 1 or a.relation is None or b.relation is None:
        return None
    (x,) = symbols
    try:
        s1 = sp.solveset(a.relation, x, domain=sp.S.Reals)
        s2 = sp.solveset(b.relation, x, domain=sp.S.Reals)
    except Exception:  # noqa: BLE001
        return None
    return bool(s1 == s2)


def _too_big(*exprs: sp.Expr) -> bool:
    return any(sp.count_ops(e) > MAX_OPS for e in exprs)


def _has_unknown_functions(expr: sp.Expr) -> bool:
    return bool(expr.atoms(AppliedUndef)) or bool(expr.atoms(sp.Derivative))


def _nonzero_somewhere(expr: sp.Expr) -> bool:
    """True when expr is clearly nonzero at one of the deterministic real test points, so it
    is not identically zero (symbols here are real). Exact rational substitution, so no
    rounding can fake a nonzero value."""
    symbols = sorted(expr.free_symbols, key=lambda s: s.name)
    rng = random.Random(1729)  # noqa: S311 - deterministic test points, not security
    for _ in range(NUMERIC_TRIALS):
        point = {s: sp.Rational(rng.randint(-29, 29), rng.randint(1, 7)) + sp.Rational(1, 11)
                 for s in symbols}
        try:
            value = complex(expr.subs(point).evalf())
        except (TypeError, ValueError, ZeroDivisionError):
            continue
        if value != value:  # NaN
            continue
        if abs(value) > TOLERANCE:
            return True
    return False


@functools.lru_cache(maxsize=4096)
def _is_zero(expr: sp.Expr) -> bool | None:
    """True if expr is identically zero, False if definitely not, None if undecided.

    1.0.21: the cheap numeric test runs first. A nonzero value at a real point already proves
    the line does not follow, so the expensive simplify() is needed only when the expression
    looks zero (to prove it) or cannot be evaluated. Verdicts are unchanged; it is faster."""
    expr = expr.doit()
    if _too_big(expr):
        return None
    if not _has_unknown_functions(expr) and _nonzero_somewhere(expr):
        return False
    try:
        # exact and cheap for polynomials and fractions: cancel() of an identically-zero
        # rational expression is 0; anything else still goes to simplify()
        if sp.cancel(expr) == 0 or sp.simplify(expr) == 0:
            return True
    except Exception:  # noqa: BLE001 - simplify can fail on exotic input
        return None
    return None


def _ratio_varies(num: sp.Expr, den: sp.Expr) -> bool:
    """True when num/den takes clearly different values at two real points, so the ratio is
    not a constant (and simplify(num/den) cannot be a number)."""
    if _has_unknown_functions(num) or _has_unknown_functions(den):
        return False
    symbols = sorted(num.free_symbols | den.free_symbols, key=lambda s: s.name)
    if not symbols:
        return False
    rng = random.Random(4242)  # noqa: S311 - deterministic test points
    values: list[complex] = []
    for _ in range(NUMERIC_TRIALS):
        point = {s: sp.Rational(rng.randint(-29, 29), rng.randint(1, 7)) + sp.Rational(1, 13)
                 for s in symbols}
        try:
            top, bottom = complex(num.subs(point).evalf()), complex(den.subs(point).evalf())
        except (TypeError, ValueError, ZeroDivisionError):
            continue
        if top != top or bottom != bottom or abs(bottom) < 1e-6:
            continue
        values.append(top / bottom)
        if len(values) == 2:
            a, b = values
            return abs(a - b) > 1e-6 * max(1.0, abs(a), abs(b))
    return False


def _unknowns(expr: sp.Expr) -> set[sp.Basic]:
    """What the student is solving for: undefined functions if present, else all symbols."""
    functions = expr.atoms(AppliedUndef)
    return set(functions) if functions else set(expr.free_symbols)


def _nonzero_factor(ratio: sp.Expr, unknowns: set[sp.Basic]) -> bool:
    if ratio.has(*unknowns) if unknowns else False:
        return False
    if ratio.is_number:
        return bool(ratio != 0) and ratio.is_finite is not False
    return ratio.is_nonzero is True


def _equations_equivalent(a: ParsedLine, b: ParsedLine) -> bool | None:
    e1, e2 = a.expr.doit(), b.expr.doit()
    if _too_big(e1, e2):
        return None
    unknowns = _unknowns(e1) | _unknowns(e2)
    # 1.0.21: skip the costly simplify when the ratio visibly changes from point to point
    plain = unknowns == (e1.free_symbols | e2.free_symbols)
    if e1 != 0 and not (plain and _ratio_varies(e2, e1)):
        try:
            ratio = sp.simplify(e2 / e1)
        except Exception:  # noqa: BLE001
            ratio = None
        if ratio is not None and _nonzero_factor(ratio, unknowns):
            return True
    symbols = e1.free_symbols | e2.free_symbols
    if len(symbols) == 1 and not _has_unknown_functions(e1) and not _has_unknown_functions(e2):
        (x,) = symbols
        try:
            s1 = sp.solveset(e1, x, domain=sp.S.Reals)
            s2 = sp.solveset(e2, x, domain=sp.S.Reals)
        except Exception:  # noqa: BLE001
            return None
        decidable = (sp.FiniteSet, type(sp.S.EmptySet))
        if isinstance(s1, decidable) and isinstance(s2, decidable):
            return bool(s1 == s2)
    return None


def _proportional(target: sp.Expr, candidate: sp.Expr) -> bool:
    if candidate == 0:
        return False
    if _ratio_varies(target, candidate):  # 1.0.21: not a constant multiple; no simplify
        return False
    try:
        ratio = sp.simplify(target / candidate)
    except Exception:  # noqa: BLE001
        return False
    return bool(ratio.is_number and ratio != 0)


def _signed_terms(line: ParsedLine) -> list[sp.Expr]:
    """Terms as they contribute to `expr` (rhs terms carry a minus sign)."""
    if line.kind == "expr":
        return list(sp.Add.make_args(line.expr))
    assert line.lhs is not None and line.rhs is not None
    return list(sp.Add.make_args(line.lhs)) + [-t for t in sp.Add.make_args(line.rhs)]


def classify_slip(a: ParsedLine, b: ParsedLine) -> ErrorType:
    """Best-effort label for an invalid step. The judge may refine it."""
    e1, e2 = sp.expand(a.expr.doit()), sp.expand(b.expr.doit())
    # Terms as written, then the terms of the expanded line (catches slips made while expanding)
    terms = _signed_terms(a)
    terms += [t for t in sp.Add.make_args(e1) if t not in terms]
    match_target = _proportional if a.kind == "eq" else (
        lambda t, c: not _nonzero_somewhere(t - c) and sp.simplify(t - c) == 0)
    for term in terms:
        if term != 0 and match_target(e2, sp.expand(e1 - 2 * term)):
            return ErrorType.SIGN
    for term in terms:
        if term != 0 and len(terms) > 1 and match_target(e2, sp.expand(e1 - term)):
            return ErrorType.DROPPED_TERM
    diff = sp.expand(e2 - e1)
    if diff.is_number and diff != 0:
        return ErrorType.ARITHMETIC
    symbols = e1.free_symbols | e2.free_symbols
    if a.kind == "eq" and len(symbols) == 1:
        (x,) = symbols
        try:
            p1, p2 = sp.Poly(e1, x), sp.Poly(e2, x)
            if p1.degree() == p2.degree() and p1.LC() != 0:
                scaled = sp.expand(e2 - (p2.LC() / p1.LC()) * e1)
                if scaled.is_number and scaled != 0:
                    return ErrorType.ARITHMETIC
        except sp.PolynomialError:
            pass
    return ErrorType.ALGEBRAIC


Comparison = tuple[SymbolicStatus, ErrorType | None, str]
EQUIVALENT_MSG = "follows from the previous line"


def _as_expression(line: ParsedLine) -> ParsedLine:
    """A chain 'a = b = c' continues as its last segment."""
    return ParsedLine(kind="expr", expr=line.expr, decimals=line.decimals) \
        if line.kind == "chain" else line


def _verdict(result: bool | None, a: ParsedLine, b: ParsedLine, rounded: bool = False,
             note: str = "") -> Comparison:
    if result is True:
        return SymbolicStatus.EQUIVALENT, None, ("follows, allowing for rounding" if rounded
                                                  else EQUIVALENT_MSG)
    if result is False:
        error_type = classify_slip(a, b) if a.kind in ("expr", "eq") and b.kind in ("expr", "eq") \
            else ErrorType.ALGEBRAIC
        return SymbolicStatus.NOT_EQUIVALENT, error_type, note or "does not follow"
    return SymbolicStatus.UNKNOWN, None, "outside symbolic checking"


def _compare_parsed(a: ParsedLine, b: ParsedLine) -> Comparison:
    # A chain must be valid within itself before it can follow from anything.
    if b.kind == "chain":
        for left, right in zip(b.segments, b.segments[1:], strict=False):
            if left.free_symbols != right.free_symbols:
                continue      # "5x = 5 × 4": a value put in, checked against known values
            if _is_zero(left - right) is False:
                inner_a = ParsedLine(kind="expr", expr=left)
                inner_b = ParsedLine(kind="expr", expr=right)
                return (SymbolicStatus.NOT_EQUIVALENT, classify_slip(inner_a, inner_b),
                        "two parts of this line are not equal")
        first = ParsedLine(kind="expr", expr=b.segments[0], decimals=b.decimals)
        prev = _as_expression(a)
        if prev.kind != "expr":
            return SymbolicStatus.UNKNOWN, None, "outside symbolic checking"
        return _verdict(_is_zero(prev.expr - first.expr), prev, first)
    a = _as_expression(a)

    if b.kind == "set" and b.symbol is not None:
        stated = list(b.values)
        if a.kind == "set":
            ok, rounded = _values_match(list(a.values), stated, b.decimals)
            return _verdict(ok, a, b, rounded)
        if a.kind == "eq":
            true = _real_solutions(a, b.symbol)
            if true is None:
                return SymbolicStatus.UNKNOWN, None, "outside symbolic checking"
            ok, rounded = _values_match(true, stated, b.decimals)
            if ok:
                return _verdict(True, a, b, rounded)
            if set(stated) < set(true):
                return SymbolicStatus.NOT_EQUIVALENT, ErrorType.ALGEBRAIC, "a solution is missing"
            if sp.FiniteSet(*[-v for v in stated]) == sp.FiniteSet(*true):
                return SymbolicStatus.NOT_EQUIVALENT, ErrorType.SIGN, "the signs are reversed"
            return SymbolicStatus.NOT_EQUIVALENT, ErrorType.ARITHMETIC, "the solutions are wrong"
        return SymbolicStatus.UNKNOWN, None, "outside symbolic checking"

    if a.kind == "ineq" or b.kind == "ineq":
        if a.kind == b.kind == "ineq":
            return _verdict(_inequalities_equivalent(a, b), a, b)
        return SymbolicStatus.UNKNOWN, None, "outside symbolic checking"

    # "3x + 5 - 2x = x + 5" restates the previous expression and simplifies it
    if (a.kind == "expr" and b.kind == "eq" and b.lhs is not None and b.rhs is not None
            and _is_zero(a.expr - b.lhs) is True):
            return _compare_parsed(a, ParsedLine(kind="chain", expr=b.rhs,
                                                 segments=(b.lhs, b.rhs), decimals=b.decimals))
    if a.kind != b.kind:
        return SymbolicStatus.UNKNOWN, None, NOT_COMPARABLE_MSG

    if a.kind == "expr":
        result = _is_zero(a.expr - b.expr)
        if result is False and b.decimals and (a.expr - b.expr).is_number:
            ok = abs(float(sp.N(a.expr - b.expr))) <= _tolerance(b.decimals)
            return _verdict(True, a, b, rounded=True) if ok else _verdict(False, a, b)
        return _verdict(result, a, b)

    result = _equations_equivalent(a, b)
    if result is False and b.decimals:
        symbols = a.expr.free_symbols | b.expr.free_symbols
        if len(symbols) == 1:
            (x,) = symbols
            exact, written = _real_solutions(a, x), _real_solutions(b, x)
            if exact is not None and written is not None:
                ok, rounded = _values_match(exact, written, b.decimals)
                if ok:
                    return _verdict(True, a, b, rounded)
    return _verdict(result, a, b)


class _Timeout(Exception):
    pass


@contextmanager
def _time_limit(seconds: float) -> Iterator[None]:
    """Stops a comparison that runs too long (SymPy can stall on unusual input).

    Uses a timer signal, which only works in the main thread on Unix: the worker runs checks
    there. Elsewhere (tests, the inline development runner) the size limits still apply.
    """
    usable = (hasattr(signal, "setitimer")
              and threading.current_thread() is threading.main_thread())
    if not usable:
        yield
        return

    def handler(signum: int, frame: object) -> None:
        raise _Timeout

    previous = signal.signal(signal.SIGALRM, handler)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


COMPARE_TIME_LIMIT_SECONDS = 4.0


_NONNEGATIVE_CONTEXT = re.compile(
    r"\b(length|width|height|side|hypotenuse|radius|diameter|distance|mass|volume|"
    r"area|perimeter|age|number of (?:people|students|children|items|objects|cars|books))\b",
    re.I)


def _positive_domain(question_text: str | None) -> bool:
    return bool(question_text and _NONNEGATIVE_CONTEXT.search(question_text))


def _physical_root_reduction(a: ParsedLine, b: ParsedLine, question_text: str | None) -> bool:
    """A missing negative algebraic root is not an error when the question asks for a
    physical quantity whose domain is non-negative (e.g. a side, length or hypotenuse)."""
    if not _positive_domain(question_text) or a.kind != "eq":
        return False
    symbol: sp.Symbol | None = None
    stated: list[sp.Expr] = []
    if b.kind == "set" and b.symbol is not None:
        symbol, stated = b.symbol, list(b.values)
    elif b.kind == "eq" and b.lhs is not None and isinstance(b.lhs, sp.Symbol) \
            and b.rhs is not None and b.lhs not in b.rhs.free_symbols:
        symbol, stated = b.lhs, [b.rhs]
    if symbol is None or not stated:
        return False
    true = _real_solutions(a, symbol)
    if true is None:
        return False
    missing = set(true) - set(stated)
    return bool(missing) and all(v.is_negative is True for v in missing) \
        and all(v.is_nonnegative is True for v in stated)


def _approximation_sensitive(prev_text: str, next_text: str, a: ParsedLine,
                             b: ParsedLine) -> bool:
    """Avoid hard accusations when a mismatch can be a conventional approximation.

    π substitutions and near-standard g approximations require question/mark-scheme context;
    this low-level comparator does not have enough information to declare them wrong.
    """
    joined = f"{prev_text} {next_text}".lower().replace("π", "pi")
    if "pi" in joined:
        if any(token in joined for token in ("3.14", "22/7", "3.14159")):
            return True
        # Students commonly use 22/7 or 3.14 without writing the approximation beside the
        # final numeric value (e.g. pi*7^2 -> 154). Defer only a very close numeric match;
        # this is uncertainty, not blanket acceptance of arbitrary near answers.
        try:
            va = a.rhs if a.kind == "eq" else a.expr if a.kind == "expr" else None
            vb = b.rhs if b.kind == "eq" else b.expr if b.kind == "expr" else None
            if va is not None and vb is not None and va.is_number and vb.is_number:
                x, y = float(sp.N(va)), float(sp.N(vb))
                scale = max(abs(x), abs(y), 1e-12)
                if abs(x-y)/scale <= 0.01:
                    return True
        except (TypeError, ValueError, OverflowError):
            return True
    # g = 9.8, 9.81 or 10: only when g is in the working ("10" alone is not a sign of it; it
    # deferred "x + 1 = 10 → x = 10" as an approximation, found by the property tests)
    g_written = re.search(r"(?<!\d)(?:9\.8|9\.81)(?!\d)", joined) or (
        re.search(r"(?<![\w.])g(?![\w(])", joined) and re.search(r"(?<!\d)10(?!\d)", joined))
    if g_written:
        try:
            va = a.rhs if a.kind == "eq" else a.expr if a.kind == "expr" else None
            vb = b.rhs if b.kind == "eq" else b.expr if b.kind == "expr" else None
            if va is not None and vb is not None and va.is_number and vb.is_number:
                x, y = float(sp.N(va)), float(sp.N(vb))
                scale = max(abs(x), abs(y), 1e-12)
                if x != y and abs(x-y)/scale <= 0.025:
                    return True
        except (TypeError, ValueError, OverflowError):
            return True
    return False


def _compare_core(prev_text: str, next_text: str,
                  question_text: str | None = None) -> Comparison:
    a, b = parse_line(prev_text), parse_line(next_text)
    with _time_limit(COMPARE_TIME_LIMIT_SECONDS):
        result = _compare_parsed(a, b)
    if result[0] == SymbolicStatus.NOT_EQUIVALENT:
        if _physical_root_reduction(a, b, question_text):
            return SymbolicStatus.EQUIVALENT, None, "valid non-negative physical solution"
        if _approximation_sensitive(prev_text, next_text, a, b):
            return SymbolicStatus.UNKNOWN, None, "approximation convention needs context"
    return result


def _requires_isolation(prev_text: str, next_text: str) -> bool:
    combined = f"{prev_text} {next_text}"
    # Keep ordinary school algebra fast in the worker thread. Functions can invoke expensive
    # simplification/solving even in short strings, and large powers are deceptively compact;
    # both are isolated just like long/high-operator expressions.
    advanced_function = re.search(
        r"\b(?:sqrt|root|log|log10|ln|sin|cos|tan|cot|sec|csc|exp|factorial|binomial|ff|"
        r"integrate|limit|derivative|integral)\s*\(",
        combined, re.I)
    large_power = re.search(r"\^\s*(?:1[3-9]|[2-9]\d|\d{3,})\b", combined)
    return (len(combined) > 180
            or len(re.findall(r"[+\-*/^=<>]", combined)) > 22
            or bool(advanced_function)
            or bool(large_power))


def _compare_isolated(prev_text: str, next_text: str,
                      question_text: str | None) -> Comparison:
    """The comparison in this thread's warm, killable child (engine.pipeline.isolation)."""
    from engine.pipeline.isolation import IsolationError, run_isolated

    try:
        status_value, error_value, detail = run_isolated(
            "compare", (prev_text, next_text, question_text),
            timeout=COMPARE_TIME_LIMIT_SECONDS + 1.0)
    except IsolationError:
        return SymbolicStatus.UNKNOWN, None, "isolated symbolic check exceeded its time budget"
    return (SymbolicStatus(status_value), ErrorType(error_value) if error_value else None,
            detail)


def compare_lines(prev_text: str, next_text: str,
                  question_text: str | None = None) -> Comparison:
    try:
        # SIGALRM cannot interrupt a non-main Python thread. For potentially expensive inputs,
        # use spawn isolation with an enforceable parent-side deadline; on failure return UNKNOWN.
        if (threading.current_thread() is not threading.main_thread()
                and _requires_isolation(prev_text, next_text)):
            return _compare_isolated(prev_text, next_text, question_text)
        return _compare_core(prev_text, next_text, question_text)
    except UnsafeExpressionError as exc:
        return SymbolicStatus.UNKNOWN, None, f"not machine-checkable: {exc}"
    except _Timeout:
        return SymbolicStatus.UNKNOWN, None, "took too long to check"
    except Exception:  # noqa: BLE001 - never let an exotic SymPy failure break a check
        return SymbolicStatus.UNKNOWN, None, "outside symbolic checking"


def check_first_line(question_text: str | None, first_line: str) -> Comparison | None:
    """Compares the first line of working with the question, to catch copying slips.

    Returns None when the question has no extractable maths, or when the check cannot decide.
    """
    maths = question_maths(question_text)
    if maths is None:
        return None
    # "P(A) = 0.3 … find P(not A)" then "P(not A) = 1 − 0.3": the first line is about another
    # quantity than the maths in the question, so it cannot be a copy of it (1.0.18)
    if _different_quantities(maths, first_line):
        return None
    status, error_type, detail = compare_lines(maths, first_line)
    if status != SymbolicStatus.NOT_EQUIVALENT:
        return None if status == SymbolicStatus.UNKNOWN else (status, error_type, detail)
    from difflib import SequenceMatcher

    def squash(text: str) -> str:
        return re.sub(r"[\s*]", "", normalise(text))

    similar = SequenceMatcher(None, squash(maths), squash(first_line)).ratio() >= 0.75
    return (SymbolicStatus.NOT_EQUIVALENT, ErrorType.COPYING if similar else error_type,
            "this line does not match the question" if similar
            else "does not follow from the question")


def _different_quantities(question: str, line: str) -> bool:
    try:
        asked, written = parse_line(question), parse_line(line)
    except (UnsafeExpressionError, ValueError, TypeError, IndexError, SyntaxError):
        return False
    a = {str(s) for s in asked.expr.free_symbols}
    b = {str(s) for s in written.expr.free_symbols}
    return bool(b) and not (a & b)


def final_value_without_units(steps: list[Step]) -> bool:
    """True when the last line states a numeric value (e.g. a = 3) with no units written."""
    lines = [s for s in sorted(steps, key=lambda s: s.index) if s.sympy]
    if not lines:
        return False
    try:
        last = parse_line(lines[-1].sympy or "")
    except UnsafeExpressionError:
        return False
    return (last.kind == "eq" and last.units is None and isinstance(last.lhs, sp.Symbol)
            and last.rhs is not None and last.rhs.is_number)


# ------------------------------------------------------------- one-way steps, extraneous roots
# Squaring both sides, clearing a variable denominator or combining logarithms are valid
# methods that can ADD solutions. The step is not a mistake; keeping the extra solution in the
# final answer is. Comparing solution sets line by line would blame the method instead.
EXTRANEOUS_PREFIX = "extraneous: "
ONE_WAY_MSG = "follows (this step can add extra solutions; they must be checked at the end)"
REJECTS_MSG = "follows: the extra solution is correctly rejected"
PARTIAL_SET_MSG = "partial solution set; completeness checked at final answer"


@dataclass(frozen=True)
class _Solved:
    symbol: sp.Symbol
    values: frozenset[sp.Expr]
    line: ParsedLine


def _same_degree_polynomials(before: _Solved, after: _Solved) -> bool:
    """Both lines are polynomial equations in the same unknown with the same degree (so the
    step cannot be squaring, multiplying by a factor or another one-way method)."""
    if before.line.kind != "eq" or after.line.kind != "eq":
        return False
    try:
        degrees = [sp.Poly(sp.expand(s.line.expr), before.symbol).degree()
                   for s in (before, after)]
    except (sp.PolificationFailed, sp.GeneratorsNeeded, ValueError, TypeError):
        return False
    return degrees[0] == degrees[1] and degrees[0] > 0


def _admissible(line: ParsedLine, symbol: sp.Symbol, value: sp.Expr) -> bool:
    """Every logarithm has a positive argument, every even root a non-negative one, no
    denominator is zero, and both sides are finite real numbers at this value."""
    sides = [s for s in (line.lhs, line.rhs) if s is not None] or [line.expr]
    for side in sides:
        for node in sp.preorder_traversal(side):
            if isinstance(node, sp.log):
                arg = sp.N(node.args[0].subs(symbol, value))
                if not (arg.is_real and arg > 0):
                    return False
            elif isinstance(node, sp.Pow):
                if node.exp.is_Rational and not node.exp.is_integer and node.exp.q % 2 == 0:
                    base = sp.N(node.base.subs(symbol, value))
                    if not (base.is_real and base >= 0):
                        return False
                if node.exp.is_negative and _is_zero(node.base.subs(symbol, value)) is True:
                    return False
        evaluated = sp.N(side.subs(symbol, value))
        if not (evaluated.is_real and evaluated.is_finite):
            return False
    return True


def _restricts_domain(line: ParsedLine) -> bool:
    """A root, absolute value, logarithm or variable denominator: removing it (squaring,
    multiplying through, combining logs) legitimately widens the solution set."""
    for node in sp.preorder_traversal(line.expr):
        if isinstance(node, (sp.log, sp.Abs)):
            return True
        if isinstance(node, sp.Pow) and node.base.free_symbols and (
                node.exp.is_negative or (node.exp.is_Rational and not node.exp.is_integer)):
            return True
    return False


@lru_cache(maxsize=4096)  # each line is solved as 'after', then again as 'before'
def _solved(text: str) -> _Solved | None:
    """The real solutions of a one-variable equation or stated answer, or None if undecidable."""
    try:
        line = parse_line(text)
    except UnsafeExpressionError:
        return None
    if line.kind == "set" and line.symbol is not None:
        if any(v.free_symbols for v in line.values):
            return None
        return _Solved(line.symbol, frozenset(line.values), line)
    if line.kind != "eq" or _has_unknown_functions(line.expr) or _too_big(line.expr):
        return None
    symbols = line.expr.free_symbols
    if len(symbols) != 1:
        return None
    (x,) = symbols
    try:
        with _time_limit(COMPARE_TIME_LIMIT_SECONDS):
            found = sp.solveset(line.expr, x, domain=sp.S.Reals)
            if not isinstance(found, sp.FiniteSet) and found != sp.S.EmptySet:
                return None
            values = frozenset(v for v in found if _admissible(line, x, v))
    except Exception:  # noqa: BLE001 - undecidable is always a safe answer
        return None
    return _Solved(x, values, line)


def _show(value: sp.Expr) -> str:
    return str(value).replace("-", "−").replace("sqrt", "√").replace("*", "")


def _extraneous_proof(origin: _Solved, extra: sp.Expr) -> str:
    x, line = origin.symbol, origin.line
    name = f"{x} = {_show(extra)}"
    if line.lhs is None or line.rhs is None:
        return f"{name} does not satisfy the original equation."
    try:
        left, right = (sp.nsimplify(sp.N(s.subs(x, extra), 12)) for s in (line.lhs, line.rhs))
        if left.is_real and right.is_real and left.is_finite and right.is_finite:
            return (f"{name} does not satisfy the original equation: the left side gives "
                    f"{_show(left)}, the right side {_show(right)}.")
    except Exception:  # noqa: BLE001 - an exotic value: the plain statement is still true
        return f"{name} does not satisfy the original equation."
    return f"{name} is not allowed in the original equation (it makes it undefined)."


NOT_COMPARABLE_MSG = "expression and equation are not directly comparable"
KNOWN_VALUE_MSG = "uses the value found earlier"


def _known_value_verdict(text: str, known: dict[sp.Symbol, sp.Expr]
                         ) -> tuple[SymbolicStatus, ErrorType | None, str] | None:
    """'5x = 5 × 4 = 20' after the working proved x = 4: put the value in and check the
    result. Before 1.0.16 this was compared with 'x = 4' as a rewrite and called wrong."""
    if not known or text.lstrip().startswith("="):
        return None
    try:
        line = parse_line(text)
    except (UnsafeExpressionError, ValueError, TypeError, IndexError, SyntaxError):
        return None
    # Only an explicit substitution chain ("5x = 5 × 4 = 20"): a two-sided equation such as
    # "3x = 9" may be a new equation to solve, not a claim about the value found.
    parts = list(line.segments) if line.kind == "chain" else []
    if len(parts) < 3 or not parts[0].free_symbols or parts[-1].free_symbols:
        return None
    if not parts[0].free_symbols <= set(known) or parts[0].is_Symbol:
        return None
    value = parts[0].subs(known)
    result = _is_zero(value - parts[-1])
    if result is True:
        return SymbolicStatus.EQUIVALENT, None, KNOWN_VALUE_MSG
    if result is False:
        names = ", ".join(f"{s} = {known[s]}" for s in sorted(parts[0].free_symbols, key=str))
        return (SymbolicStatus.NOT_EQUIVALENT, ErrorType.ARITHMETIC,
                f"with {names}, {parts[0]} is {sp.nsimplify(value)}, not {parts[-1]}")
    return None
_TOP_LEVEL_EQUALS = re.compile(r"(?<![<>=!])=(?!=)")


def _continuation_verdict(prev_text: str, next_text: str, question_text: str | None
                          ) -> tuple[SymbolicStatus, ErrorType | None, str] | None:
    """'(1400 - 3)^2 = 1960000 - 8400 + 9' then '= 1960000 - 8200 + 9': a line that opens with
    '=' continues the right-hand side of the line before. Comparing it with the whole equation
    was 'not comparable', so the most common way of writing working was never checked.

    Only when the continuation keeps every unknown of that right-hand side: '= 3(2) + 2' after
    'y = 3x + 2' substitutes a value (a new claim), and stays undecided."""
    if not next_text.lstrip().startswith("=") or any(op in prev_text for op in "<>≤≥"):
        return None
    if _unevaluated(prev_text) or _unevaluated(next_text):
        return None
    parts = _TOP_LEVEL_EQUALS.split(prev_text)
    if len(parts) < 2 or not parts[-1].strip():
        return None
    base = parts[-1].strip()
    try:
        base_expr = safe_parse(normalise(base, line=False))
        next_expr = safe_parse(normalise(_TOP_LEVEL_EQUALS.split(next_text, maxsplit=1)[1]
                                         .split("=")[0], line=False))
    except (UnsafeExpressionError, ValueError, TypeError, IndexError, SyntaxError):
        return None
    if not base_expr.free_symbols <= next_expr.free_symbols:
        return None
    status, error_type, detail = compare_lines(base, next_text, question_text)
    if status == SymbolicStatus.UNKNOWN:
        return None
    return status, error_type, detail


AMBIGUOUS_NOTATION_MSG = ("true when the notation is read the other common way (a ÷ b × c "
                          "as a ÷ (b × c), or a mixed number): not called wrong")


def _ambiguous_notation(prev_text: str, next_text: str, question_text: str | None) -> bool:
    """The step holds under another common reading of the notation (1.0.27, ScratchMath):
    "47.5 × 24 × 2 / 4 × 7" then "= 1140 × 2 / 4 / 7" (a fraction bar over 4 × 7)."""
    from engine.pipeline.arithmetic import ambiguous_readings

    pairs = ([(r, next_text) for r in ambiguous_readings(prev_text)]
             + [(prev_text, r) for r in ambiguous_readings(next_text)])
    for before, after in pairs:
        status = compare_lines(before, after, question_text)[0]
        if status != SymbolicStatus.EQUIVALENT:
            status = (_continuation_verdict(before, after, question_text)
                      or (status,))[0]
        if status == SymbolicStatus.EQUIVALENT:
            return True
    return False


def _numeric_continuation(prev_text: str, next_text: str
                          ) -> tuple[SymbolicStatus, ErrorType | None, str] | None:
    """'= (2994/14.5) × (1/10)' then '= 172/10 = 17.2': a continuation whose first part is a
    number checked against the value it continues, by the arithmetic audit's own rules
    (exact, or within the rounding written). Numbers only: anything else stays undecided
    (1.0.27, FERMAT)."""
    from engine.pipeline import arithmetic
    from engine.pipeline import mathparse as mp

    if not next_text.lstrip().startswith("=") or any(op in prev_text for op in "<>≤≥"):
        return None
    base = _TOP_LEVEL_EQUALS.split(prev_text)[-1].strip()
    first = _TOP_LEVEL_EQUALS.split(next_text)[1].strip()
    if not base or not first:
        return None
    for part in (base, first):
        value = mp.parse(part)
        if value is None or value.free_symbols or not value.is_number:
            return None
    claim = f"{base} = {first}"
    found = arithmetic.audit([Step(index=0, latex=claim, sympy=claim)])
    if found:
        return (SymbolicStatus.NOT_EQUIVALENT, ErrorType.ARITHMETIC,
                found[0].detail.removeprefix(arithmetic.PREFIX))
    try:
        exact = sp.simplify(sp.nsimplify(mp.parse(base)) - sp.nsimplify(mp.parse(first))) == 0
    except (TypeError, ValueError):
        return None
    return (SymbolicStatus.EQUIVALENT, None, "the continuation has the same value") if exact \
        else None


# An integral, derivative, limit or sum equals its worked value only up to the method (and
# "+ C"): not an equality the engine compares part by part.
_UNEVALUATED_RE = re.compile(r"\b(?:Integral|Derivative|Limit|Sum|integrate|diff|limit)\b"
                             r"|\+\s*C\b")


def _unevaluated(text: str) -> bool:
    return bool(_UNEVALUATED_RE.search(text))


CHAIN_PREFIX = "within the line: "
# "\\log (\\sin x)^{\\sin x}" converts to log(sin(x))^(sin(x)): is the power on the log or on
# its argument? Writers mean the argument; the parser reads the log. Not compared part by part.
_AMBIGUOUS_POWER = re.compile(
    r"\b(?:log|ln|sin|cos|tan|cot|sec|csc|exp)\((?:[^()]|\([^()]*\))*\)\s*\^")


def chain_audit(steps: list[Step]) -> list[SymbolicVerdict]:
    """Check the parts of one line against each other: 'x^2 + 2x + 1 = (x + 1)^2 = x^2 + 1'.

    Before 1.0.14 a chain was only compared with the line before, so a slip between its own
    parts was never caught unless every part was a number (the arithmetic audit). Many written
    solutions put several steps on one line. Only neighbouring parts with the same unknowns are
    compared: 'y = 3x + 2 = 3(2) + 2' substitutes a value and is a new claim, and a lone name
    ('y', 'AB') heading the chain is what it computes, not a value to compare. Number-only pairs
    stay with the arithmetic audit (with its rounding rules)."""
    verdicts: list[SymbolicVerdict] = []
    for step in sorted(steps, key=lambda s: s.index):
        text = step.sympy or ""
        if not text or text.lstrip().startswith("?") or any(op in text for op in "<>≤≥"):
            continue
        text = without_line_label(text)
        if text.startswith("? "):
            continue
        text = (align_units([text]) or [text])[0]
        if _unevaluated(text) or _AMBIGUOUS_POWER.search(text):
            continue
        parts = [p.strip() for p in _TOP_LEVEL_EQUALS.split(text)]
        if parts and not parts[0]:
            parts = parts[1:]           # "= a = b": a continuation, its own parts still checked
        if len(parts) < 3 and not text.lstrip().startswith("="):
            continue                    # "a = b" is an equation to solve, not a chain of values
        try:
            exprs = [safe_parse(normalise(p, line=False)) for p in parts]
        except (UnsafeExpressionError, ValueError, TypeError, IndexError, SyntaxError):
            continue
        for (left, right), (a, b) in zip(zip(parts, parts[1:], strict=False),
                                         zip(exprs, exprs[1:], strict=False), strict=False):
            if (not a.free_symbols or a.free_symbols != b.free_symbols or a.is_Symbol
                    or b.is_Symbol):
                continue
            status, _, _ = compare_lines(left, right, None)
            if status == SymbolicStatus.NOT_EQUIVALENT:
                verdicts.append(SymbolicVerdict(
                    from_index=step.index, to_index=step.index,
                    status=SymbolicStatus.NOT_EQUIVALENT, error_type=ErrorType.ALGEBRAIC,
                    detail=f"{CHAIN_PREFIX}{left} is not equal to {right}"))
                break
    return verdicts


SUBSTITUTION_MSG = "values substituted into a formula: not a rewrite of the line before"
OWN_CALCULATION_MSG = "a new calculation: checked within the line, not against the line before"


def _own_calculation(text: str) -> bool:
    """A line that is its own number-only calculation ('5 × 2 = 7 + 3 = 10'), not a
    continuation ('= 10')."""
    if not text or text.lstrip().startswith("=") or "=" not in text:
        return False
    parts = [p for p in _TOP_LEVEL_EQUALS.split(text) if p.strip()]
    if len(parts) < 3:
        return False                  # two-part lines were already left undecided
    try:
        return all(not safe_parse(normalise(p, line=False)).free_symbols for p in parts)
    except (UnsafeExpressionError, ValueError, TypeError, IndexError, SyntaxError):
        return False


def _substitutes_into_formula(prev_text: str, next_text: str) -> bool:
    """'S = (a + b)h ÷ 2' then 'h = S × 2 ÷ (a + b) = 330 × 2 ÷ 55 = 12': a formula in several
    letters, then one letter's value from numbers. The numbers come from the question, so the
    two lines are not equivalent equations and must not be compared as a rewrite."""
    try:
        before = parse_line(prev_text)
        after = parse_line(next_text)
    except (UnsafeExpressionError, ValueError, TypeError, IndexError, SyntaxError):
        return False
    if before.kind != "eq" or len(before.expr.free_symbols) < 2:
        return False
    parts = [p.strip() for p in _TOP_LEVEL_EQUALS.split(next_text)]
    if len(parts) < 2 or not re.fullmatch(r"[A-Za-z]", parts[0]):
        return False
    try:
        value = safe_parse(normalise(parts[-1], line=False))
    except (UnsafeExpressionError, ValueError, TypeError, IndexError, SyntaxError):
        return False
    return after.kind in ("eq", "chain") and not value.free_symbols


NEW_QUANTITY_MSG = "a new quantity: not derived from the line before"
# "AB = ...", and subscripted names ("M_12 = ...", "Q_JK = ..." for a worded label)
_LEADING_NAME = re.compile(r"^\s*([A-Za-z]{1,3}(?:_[A-Za-z0-9]{1,3})?)\s*=(?!=)")


def _new_quantity(prev_text: str, next_text: str) -> bool:
    """'AB = √14' then 'BC = 2√14': the second line computes something else (FERMAT img_62).

    True when the new line is 'name = value', its name uses a letter the line before does not
    contain, and the value does not mention the name. Its own arithmetic is still audited; only
    the comparison with the previous line is skipped. 'x = 2' after '2x = 4' is unaffected.
    """
    named = _LEADING_NAME.match(normalise(next_text))
    if not named:
        return _new_left_side(prev_text, next_text)
    letters = set(named.group(1))
    try:
        before = parse_line(prev_text)
        value = safe_parse(normalise(next_text)[named.end():].split("=")[0])
    except UnsafeExpressionError:
        return False
    previous_name = _LEADING_NAME.match(normalise(prev_text))
    if (previous_name and previous_name.group(1) != named.group(1)
            and "_" in named.group(1)
            and named.group(1) not in {str(s) for s in before.expr.free_symbols}):
        return True       # "A_12 = …" then "A_21 = …": another entry, not the same one (1.0.18)
    known = {str(s) for s in before.expr.free_symbols} | set(
        previous_name.group(1) if previous_name else "")
    # Read from the text: parsing drops a leading name that labels a chain of numbers.
    return bool(letters - known) and not (letters & {str(s) for s in value.free_symbols})


def _new_left_side(prev_text: str, next_text: str) -> bool:
    """'ax² + bx + c' then 'α + β = −3 = −b/a': the new line is about other quantities (its
    left side shares no letter with the line before), so it is not a rewrite (1.0.18)."""
    parts = _TOP_LEVEL_EQUALS.split(next_text)
    if len(parts) < 2 or not parts[0].strip():
        return False
    try:
        left = safe_parse(normalise(parts[0], line=False))
        before = parse_line(prev_text)
    except (UnsafeExpressionError, ValueError, TypeError, IndexError, SyntaxError):
        return False
    names_left = {str(s) for s in left.free_symbols}
    names_before = {str(s) for s in before.expr.free_symbols}
    return bool(names_left) and bool(names_before) and not (names_left & names_before)


def verify_working(steps: list[Step], question_text: str | None = None) -> list[SymbolicVerdict]:
    """Compare each machine-readable line with the previous machine-readable line, and the
    first line with the question when the question's maths can be read.

    One-variable equations are also followed through the whole working: a step that only adds
    solutions after a root, log, |…| or variable denominator is a valid one-way step, and the
    final answer must then match the solutions of the original equation."""
    verdicts: list[SymbolicVerdict] = []
    ordered = [s for s in sorted(steps, key=lambda s: s.index)
               if s.sympy and not _connecting_prose(s.sympy)]
    if ordered and _numbers_line_true(ordered[0].sympy or ""):
        # An opening calculation whose every "=" is exactly true ("TR = 100 × 20 = 2000")
        verdicts.append(SymbolicVerdict(from_index=-1, to_index=ordered[0].index,
                                        status=SymbolicStatus.EQUIVALENT, error_type=None,
                                        detail=PROVEN_CALCULATION_MSG))
    if ordered and question_text:
        first = check_first_line(question_text, ordered[0].sympy or "")
        if first is not None:
            status, error_type, detail = first
            verdicts.append(SymbolicVerdict(from_index=-1, to_index=ordered[0].index,
                                            status=status, error_type=error_type, detail=detail))
    last_index = max((s.index for s in steps), default=None)
    origin: _Solved | None = None   # the equation being solved, before any one-way step
    widened = False                 # a one-way step has happened since `origin`
    branch_parent: _Solved | None = None   # the line whose cases are being listed
    listed: set[sp.Expr] = set()            # the cases of branch_parent written so far
    dropped_at: int | None = None           # position in `verdicts` of the first partial line
    known: dict[sp.Symbol, sp.Expr] = {}   # values the working has established ("x = 4")
    from engine.pipeline import calculus_steps

    defs: dict[sp.Symbol, sp.Expr] = {}    # substitutions defined in the working ("u = x^2")
    anchor: Step | None = None              # the line a substitution was defined from
    names = _names(ordered[0].sympy or "") if ordered else set()
    for previous, step in zip(ordered, ordered[1:], strict=False):
        base = anchor or previous
        defined = calculus_steps.definition(step.sympy or "", names)
        if defined is not None:
            defs[defined[0]] = defined[1]
            names.add(defined[0].name)
            verdicts.append(SymbolicVerdict(
                from_index=base.index, to_index=step.index, status=SymbolicStatus.EQUIVALENT,
                error_type=None, detail=f"{calculus_steps.DEFINES_PREFIX}defines "
                                        f"{defined[0]} = {sp.sstr(defined[1])}"))
            anchor = base
            continue
        differential = calculus_steps.differential(step.sympy or "", defs) if defs else None
        if differential is not None:
            verdicts.append(SymbolicVerdict(from_index=base.index, to_index=step.index,
                                            status=differential[0], error_type=differential[1],
                                            detail=differential[2]))
            anchor = base
            continue
        previous, anchor = base, None
        names |= _names(step.sympy or "")
        # "=4000 g" then "=4 kg": both lines in the first unit written, or as they are.
        # Kinds of unit differ between the lines (cm³ then g): each line in its own units.
        prev_raw, step_raw = previous.sympy or "", step.sympy or ""
        prev_text, step_text = align_units([prev_raw, step_raw]) or (
            (align_units([prev_raw]) or [prev_raw])[0], (align_units([step_raw]) or [step_raw])[0])
        prev_text, step_text = _percent_as_label(prev_text, step_text)
        decision = classify_transition(prev_text, step_text, prev_raw)
        written_unit = re.fullmatch(r"\s*=?\s*-?\d+(?:\.\d+)?\s*([A-Za-z]{1,3}(?:\^\d)?)\s*",
                                    step_raw)
        previous_unit = re.search(r"\d\s*([A-Za-z]{1,3}(?:\^\d)?)\s*$", prev_raw)
        if (decision.transition in (Transition.UNCLEAR, Transition.CALCULATION) and written_unit
                and decision.message not in (FRAGMENT_MSG, CONVERSION_FACT_MSG)
                and previous_unit and written_unit.group(1) != previous_unit.group(1)):
            # "= 4000 g" then "= 5 kg": a change of unit claims a conversion: compare it.
            # The same unit again ("= 8 dm", "= 7 dm") is a new value: still unclear.
            decision = Decision(Transition.CONTINUATION)
        if decision.transition == Transition.NEW_PART:
            _close_case_list(verdicts, branch_parent, listed, dropped_at, ordered, previous,
                             question_text)
            origin, widened, branch_parent, dropped_at = None, False, None, None
            listed = set()
            known.clear()                    # values found in part (i) mean nothing in (ii)
        substituted = (_known_value_verdict(step_text, known)
                       if decision.transition != Transition.NEW_PART else None)
        if substituted is not None:
            status, error_type, detail = substituted
            verdicts.append(SymbolicVerdict(from_index=previous.index, to_index=step.index,
                                            status=status, error_type=error_type, detail=detail))
            continue
        if not decision.compared:
            # A new calculation of numbers only whose every "=" is exactly true is proven as a
            # line in itself (1.0.18); how it relates to the line before is not claimed.
            own = (decision.transition in (Transition.CALCULATION, Transition.NEW_QUANTITY)
                   and _numbers_line_true(step_text))
            verdicts.append(SymbolicVerdict(
                from_index=previous.index, to_index=step.index,
                status=SymbolicStatus.EQUIVALENT if own else SymbolicStatus.UNKNOWN,
                error_type=None, detail=PROVEN_CALCULATION_MSG if own else decision.message))
            continue
        status, error_type, detail = compare_lines(prev_text, step_text, question_text)
        if status == SymbolicStatus.UNKNOWN and detail == NOT_COMPARABLE_MSG:
            continued = (_continuation_verdict(prev_text, step_text, question_text)
                         or _numeric_continuation(prev_text, step_text))
            if continued is not None:
                status, error_type, detail = continued
        if status == SymbolicStatus.NOT_EQUIVALENT and _ambiguous_notation(prev_text, step_text,
                                                                           question_text):
            status, error_type, detail = SymbolicStatus.UNKNOWN, None, AMBIGUOUS_NOTATION_MSG
        if status != SymbolicStatus.EQUIVALENT:
            # Integrals, substitutions and limit evaluation: a fuller check than comparing the
            # two lines as they stand (it accounts for + C, du and the limit point).
            ruled = (calculus_steps.compare(prev_text, step_text, defs)
                     or calculus_steps.limit_evaluation(prev_text, step_text, question_text))
            if ruled is not None:
                status, error_type, detail = ruled
        before, after = _solved(previous.sympy or ""), _solved(step.sympy or "")
        same_unknown = (before is not None and after is not None
                        and before.symbol.name == after.symbol.name)
        if origin is None and before is not None:
            origin = before
        if same_unknown and before is not None and after is not None:
            # A partial root list in intermediate working is not yet a final omission. The
            # question-aware goal tracker checks completeness on the final answer; accusing
            # this line would reject valid methods such as x = sqrt(25), then x = ±5.
            # Any sign, any order: "x = 3" then "x = 2" from (x - 2)(x - 3) = 0 is as valid as
            # the reverse. Completeness is checked once the cases stop (_close_case_list).
            if (after.values and after.values < before.values and step.index != last_index):
                status, error_type, detail = SymbolicStatus.UNKNOWN, None, PARTIAL_SET_MSG
            # Judged on domain-checked solutions: SymPy alone counts x = −2 as a root of
            # log x + log(x − 3) = log 10, so it calls the log-combining step "equivalent".
            gained = before.values < after.values
            if (detail != PARTIAL_SET_MSG and gained and status != SymbolicStatus.UNKNOWN
                    and _restricts_domain(before.line)):
                status, error_type, detail = SymbolicStatus.EQUIVALENT, None, ONE_WAY_MSG
                widened = True
            elif (detail != "partial solution set; completeness checked at final answer"
                  and status == SymbolicStatus.NOT_EQUIVALENT and gained
                  and not _same_degree_polynomials(before, after)):
                # Valid logic, but not a recognised method (2x = 4 -> x² = 4): not provably a
                # mistake, so the judge (and, if unsure, a teacher) decides. A rewrite of the
                # same polynomial degree that gains a root ((x + 3)² = 0 written as
                # (x - 3)(x + 3) = 0) cannot be such a step: it stays a mistake.
                status, error_type, detail = (SymbolicStatus.UNKNOWN, None,
                                              "adds solutions; method left to the judge")
            elif (detail != "partial solution set; completeness checked at final answer"
                  and status == SymbolicStatus.NOT_EQUIVALENT and widened and origin is not None
                  and after.values == origin.values and after.values < before.values):
                status, error_type, detail = SymbolicStatus.EQUIVALENT, None, REJECTS_MSG
                widened = False
            elif (detail != "partial solution set; completeness checked at final answer"
                  and status == SymbolicStatus.EQUIVALENT and widened and origin is not None
                  and step.index == last_index and origin.values < after.values):
                extra = min(after.values - origin.values, key=lambda v: float(sp.N(v)))
                status, error_type = SymbolicStatus.NOT_EQUIVALENT, ErrorType.CONCEPTUAL
                detail = EXTRANEOUS_PREFIX + _extraneous_proof(origin, extra)
        if (status == SymbolicStatus.EQUIVALENT and after is not None
                and len(after.values) == 1 and branch_parent is None):
            known[after.symbol] = next(iter(after.values))
        if detail == PARTIAL_SET_MSG and before is not None and branch_parent is None:
            branch_parent = before          # "x = 2" from "(x - 2)(x + 3) = 0": cases follow
            dropped_at = len(verdicts)
            listed = set()
        in_cases = (branch_parent is not None and after is not None
                    and after.symbol == branch_parent.symbol and bool(after.values)
                    and after.values <= branch_parent.values)
        if in_cases and branch_parent is not None and after is not None:
            repeated = (detail != PARTIAL_SET_MSG and _states_values(after.line)
                        and after.values <= listed)
            if repeated:
                # "x = 2" twice: not wrong in itself, but no new case. The missing root is
                # reported on the line that first dropped it, when the cases stop.
                status, error_type, detail = SymbolicStatus.UNKNOWN, None, REPEATED_CASE_MSG
            elif status == SymbolicStatus.NOT_EQUIVALENT:
                # "x = -3" after "x = 2": the next case of the line both came from, not a
                # rewrite of "x = 2" (roots and |x| cases written one per line).
                status, error_type = SymbolicStatus.UNKNOWN, None
                detail = MESSAGES[Transition.ALTERNATIVE]
            listed |= after.values
        if status == SymbolicStatus.NOT_EQUIVALENT and not detail.startswith(EXTRANEOUS_PREFIX):
            origin, widened = after, False  # a real slip: follow the student's own line now
            branch_parent, dropped_at, listed = None, None, set()
        verdicts.append(SymbolicVerdict(from_index=previous.index, to_index=step.index,
                                        status=status, error_type=error_type, detail=detail))
    if ordered:
        _close_case_list(verdicts, branch_parent, listed, dropped_at, ordered, ordered[-1],
                         question_text)
    return verdicts


_CONNECTOR = re.compile(r"^[\s(]*(?:we\s+have|we\s+get|clearly|hence|thus|therefore|so|"
                        r"i\.?\s?e\.?|that\s+is|now|then|simplifying|solving|"
                        r"on\s+simplifying|which\s+gives|this\s+gives)[\s,:.;)]*$", re.I)


def _connecting_prose(text: str) -> bool:
    """'We have', 'Clearly,', 'i.e.,': a connector between two maths lines, with no maths of
    its own. Skipped, so the next line is compared with the last maths line (1.0.17); before,
    it broke the chain and the line after it was compared with nothing. Lines with '=' or a
    part label ("For b = -2:", "(ii)") are never skipped: they can start a new case."""
    # "B", "Option C": an answer option on its own line is not maths (1.0.19, FERMAT)
    return bool(_CONNECTOR.match(text.strip())) or bool(
        re.fullmatch(r"\s*(?:\(?[A-E]\)?|Option\s+[A-E])\s*[.:)]?\s*", text))


PROVEN_CALCULATION_MSG = "a calculation; every step of it is exactly right"


def _numbers_line_true(text: str) -> bool:
    """'= 114 ÷ 3 = 38', '12 × 12 × 12 = 1728': numbers only, at least one '=', every
    neighbouring pair exactly equal. A bare calculation with no '=' proves nothing."""
    from engine.pipeline import mathparse as mp

    body = text.strip().lstrip("=").strip()
    # "increase = 1000 − 800 = 200": a name, then a calculation; the name is not checked
    body = re.sub(r"^\s*[A-Za-z][A-Za-z0-9_]{0,5}\s*=(?!=)", "", normalise(body)).strip()
    parts = [p.strip() for p in _TOP_LEVEL_EQUALS.split(body) if p.strip()]
    if len(parts) < 2:
        return False
    values = [mp.parse(p) for p in parts]
    if any(v is None or not v.is_number for v in values):
        return False
    try:
        return all(sp.simplify(sp.nsimplify(a) - sp.nsimplify(b)) == 0
                   for a, b in zip(values, values[1:], strict=False))
    except Exception:  # noqa: BLE001
        return False


_ENDS_IN_PERCENT = re.compile(r"(\d+(?:\.\d+)?)\s*%\s*$")
_TIMES_HUNDRED = re.compile(r"[*×]\s*100\b|\b100\s*[*×]")


def _percent_as_label(prev_text: str, step_text: str) -> tuple[str, str]:
    """'… = (200/1000) × 100' then '… = 20%': the × 100 made it a percentage, so '%' labels
    the number (as within one line, 1.0.17). Read as 20/100 it called the step wrong."""
    if _TIMES_HUNDRED.search(prev_text) and _ENDS_IN_PERCENT.search(step_text):
        step_text = _ENDS_IN_PERCENT.sub(r"\1", step_text)
    return prev_text, step_text


def _names(text: str) -> set[str]:
    try:
        return {s.name for s in parse_line(text).expr.free_symbols}
    except (UnsafeExpressionError, ValueError, TypeError, AttributeError):
        return set()


REPEATED_CASE_MSG = "repeats a case already written; completeness checked when the cases end"
MISSING_CASE_PREFIX = "missing case: "


def _states_values(line: ParsedLine) -> bool:
    """'x = 2', 'x = ±5', 'x ∈ {2, 3}': a line that only states values of the unknown."""
    if line.kind == "set":
        return True
    return (line.kind == "eq" and isinstance(line.lhs, sp.Symbol) and line.rhs is not None
            and not line.rhs.free_symbols)


def _close_case_list(verdicts: list[SymbolicVerdict], parent: _Solved | None,
                     listed: set[sp.Expr], dropped_at: int | None, ordered: list[Step],
                     last: Step, question_text: str | None) -> None:
    """The cases of a line have stopped (end of the part, or of the working). If the working
    ends on that unknown with some solutions never written, the first line that dropped them
    is the mistake, whatever their sign or order. A non-negative quantity in the question
    (a length, a mass) excuses only missing negative roots."""
    if parent is None or dropped_at is None or dropped_at >= len(verdicts):
        return
    missing = parent.values - listed
    if not missing:
        return
    ending = _solved(last.sympy or "")
    if ending is None or ending.symbol.name != parent.symbol.name:
        return                       # the working moved on to something else: left to the judge
    if _positive_domain(question_text) and all(v.is_negative is True for v in missing):
        return
    shown = ", ".join(f"{parent.symbol} = {sp.sstr(v)}"
                      for v in sorted(missing, key=lambda v: float(sp.N(v))))
    kept = ", ".join(f"{parent.symbol} = {sp.sstr(v)}"
                     for v in sorted(listed or set(), key=lambda v: float(sp.N(v))))
    old = verdicts[dropped_at]
    verdicts[dropped_at] = SymbolicVerdict(
        from_index=old.from_index, to_index=old.to_index, status=SymbolicStatus.NOT_EQUIVALENT,
        error_type=ErrorType.INCOMPLETE,
        detail=(f"{MISSING_CASE_PREFIX}{shown} is also a solution, and the working never "
                f"gives it" + (f" (only {kept})" if kept else "")))
