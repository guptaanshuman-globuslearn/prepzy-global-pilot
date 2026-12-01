"""Goal tracking: finds WHERE working went wrong by checking each line against the question.

Comparing neighbouring lines fails when one line cannot be read, and checking only the final
answer blames the last line for a mistake made earlier. This module instead tracks what must
stay true on every line of a recognised task:

- simplify / expand / factorise: every expression line still equals the question's expression;
- solve (one unknown, polynomial up to degree 4): every equation line keeps the question's real
  solutions, and the final answer states all of them;
- differentiate: every "dy/dx = ..." line equals the true derivative;
- integrate: every antiderivative line differentiates back to the integrand (+ C ignored);
- limit: the final value equals the true limit.

The first line that breaks the invariant is the first error; later lines that merely carry the
mistake forward are consequences, not new errors. Lines that cannot be parsed are skipped, never
guessed. Every verdict says what was checked ("goal: ...") so a teacher can audit it.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

import sympy as sp

from engine.domain.models import Step, SymbolicStatus, SymbolicVerdict
from engine.domain.taxonomy import ErrorType
from engine.pipeline.display import readable
from engine.pipeline.notation import normalise
from engine.pipeline.verifier import UnsafeExpressionError, _is_zero, parse_line, safe_parse

PREFIX = "goal: "
RESTATES = PREFIX + "restates the question"


@dataclass
class Task:
    # simplify | expand | factor | solve | differentiate | integrate | limit
    kind: str
    source: sp.Expr               # expression, integrand, or lhs - rhs of the equation
    symbol: sp.Symbol | None = None
    expected: sp.Expr | sp.Set | None = None
    point: sp.Expr | None = None
    shown: str = ""


@dataclass
class GoalReport:
    task: Task | None
    verdicts: list[SymbolicVerdict] = field(default_factory=list)
    first_violation: int | None = None


def _parse(text: str) -> sp.Expr | None:
    try:
        return safe_parse(normalise(text.strip().rstrip(" .?")))
    except (UnsafeExpressionError, ValueError, TypeError):
        return None


def _strip_dx(text: str) -> str:
    """'x^2 dx', '∫ x^2 dx', '(x^2) d x' -> 'x^2'."""
    text = re.sub(r"^\s*(?:∫|\\int)\s*", "", text)
    return re.sub(r"\s*\*?\s*d\s*([a-zA-Z])\s*$", "", text).strip()


def extract_task(question: str | None) -> Task | None:
    if not question:
        return None
    q = " ".join(question.strip().split())
    match = re.match(r"^(simplify|expand|factori[sz]e|factor)\s*:?\s*(.+?)[.?]?$", q, re.I)
    if match:
        source = _parse(match.group(2))
        if source is None:
            return None
        kind = match.group(1).lower()
        kind = "factor" if kind.startswith("factor") else kind
        return Task(kind=kind, source=source, shown=match.group(2))
    match = re.match(r"^(?:evaluate|find|calculate)?\s*(?:the\s+)?limit\s+(?:of\s+)?(.+?)\s+as\s+"
                     r"([a-zA-Z])\s*(?:->|→|tends to|approaches)\s*([^\s,;?]+)\s*[.?]?$", q, re.I)
    if match:
        source, point = _parse(match.group(1)), _parse(match.group(3))
        symbol = sp.Symbol(match.group(2), real=True)
        if (source is None or point is None or point.free_symbols
                or symbol not in source.free_symbols):
            return None
        try:
            expected = sp.limit(source, symbol, point)
        except Exception:  # noqa: BLE001
            return None
        if expected.has(sp.Limit) or expected in (sp.nan, sp.zoo) or not expected.is_finite:
            return None
        return Task(kind="limit", source=source, symbol=symbol, expected=expected, point=point)
    match = re.match(r"^solve\s+(?:for\s+([a-zA-Z])\s*:?\s*)?(.+?)[.?]?$", q, re.I)
    if match and match.group(2).count("=") == 1:
        lhs_text, rhs_text = match.group(2).split("=")
        lhs, rhs = _parse(lhs_text), _parse(rhs_text)
        if lhs is None or rhs is None:
            return None
        free = lhs.free_symbols | rhs.free_symbols
        symbol = sp.Symbol(match.group(1), real=True) if match.group(1) else \
            (next(iter(free)) if len(free) == 1 else None)
        if symbol is None or free != {symbol}:
            return None
        try:
            degree = sp.Poly(sp.expand(lhs - rhs), symbol).degree()
        except sp.PolynomialError:
            return None
        if not 1 <= degree <= 4:
            return None
        expected = sp.solveset(lhs - rhs, symbol, domain=sp.S.Reals)
        if not isinstance(expected, sp.FiniteSet):
            return None
        return Task(kind="solve", source=lhs - rhs, symbol=symbol, expected=expected,
                    shown=match.group(2))
    match = re.search(r"(?:integrate|find\s+(?:the\s+)?integral\s+of)\s+(.+?)"
                      r"(?:\s+with\s+respect\s+to\s+([a-zA-Z]))?\s*[.?]?$", q, re.I)
    if match:
        differential = re.search(r"d\s*([a-zA-Z])\s*$", match.group(1))
        variable = match.group(2) or (differential.group(1) if differential else "x")
        source = _parse(_strip_dx(match.group(1)))
        if source is None:
            return None
        return Task(kind="integrate", source=source, symbol=sp.Symbol(variable, real=True))
    match = re.search(r"(?:differentiate|find\s+(?:the\s+)?derivative\s+of)\s+(?:y\s*=\s*)?(.+?)"
                      r"(?:\s+(?:with\s+respect\s+to|w\.r\.t\.?)\s+([a-zA-Z]))?\s*[.?]?$", q, re.I)
    if match:
        source = _parse(match.group(1))
        if source is None:
            return None
        symbol = sp.Symbol(match.group(2) or "x", real=True)
        if symbol not in source.free_symbols:
            return None
        return Task(kind="differentiate", source=source, symbol=symbol,
                    expected=sp.diff(source, symbol))
    return None


def _show(value: object) -> str:
    from engine.pipeline.evidence import show

    return show(value)  # type: ignore[arg-type]


@dataclass(frozen=True)
class _Answer:
    """An explicitly stated answer set, retaining the decimal precision written by the student."""
    values: tuple[sp.Expr, ...]
    decimals: int = 0


def _show_set(values: sp.Set) -> str:
    items = sorted(values, key=lambda v: float(v) if v.is_real else 0)  # type: ignore[arg-type]
    return " and ".join(_show(v) for v in items) if items else "none"


def _line_value(step: Step, task: Task) -> sp.Expr | sp.Set | _Answer | None:
    """What this line claims, in the task's terms; None if it makes no checkable claim."""
    raw = step.sympy or step.latex or ""
    if task.kind == "differentiate":
        match = re.search(r"(?:dy\s*/\s*dx|y\s*'|f\s*'\s*\(\s*[a-zA-Z]\s*\))\s*=\s*(.+)$", raw)
        return _parse(match.group(1)) if match else None
    try:
        line = parse_line(normalise(raw))
    except (UnsafeExpressionError, ValueError, TypeError):
        return None
    if task.kind == "solve":
        if line.kind == "set" and line.symbol == task.symbol:
            return _Answer(tuple(line.values), line.decimals)
        if line.kind == "eq":
            if (line.lhs == task.symbol and line.rhs is not None
                    and task.symbol not in line.rhs.free_symbols):
                return _Answer((line.rhs,), line.decimals)
            if line.expr.free_symbols == {task.symbol}:
                try:
                    found = sp.solveset(line.expr, task.symbol, domain=sp.S.Reals)
                except Exception:  # noqa: BLE001
                    return None
                return found if isinstance(found, sp.FiniteSet) else None
        return None
    if line.kind in ("expr", "chain"):
        return line.expr
    if line.kind == "eq" and line.rhs is not None:
        # "10x² = 2·5·x·x" while factorising 10x² − 18x³ + 14x⁴: a true side calculation about
        # one term, not a claim about the whole expression (FERMAT img_136). Only a line whose
        # left side is the question's expression is held to it.
        source = getattr(task, "source", None)
        # Not for "∫x² dx = x³/3": an integral or derivative written on the left is the
        # question itself, so its right side is the answer (1.0.17; it was never checked).
        if (line.lhs is not None and source is not None
                and not line.lhs.has(sp.Integral, sp.Derivative)
                and _is_zero(line.lhs - line.rhs) is True
                and _is_zero(source - line.lhs) is not True):
            return None
        return line.rhs
    return None


def _holds(task: Task, value: sp.Expr | sp.Set | _Answer,
           is_final: bool) -> tuple[bool | None, str]:
    """(does this line keep the invariant?, explanation when it does not)."""
    if isinstance(value, _Answer) and task.kind != "solve":
        return None, ""  # an answer list ("x = 1 or 2") only means something for solve tasks
    if task.kind in ("simplify", "expand", "factor"):
        same = _is_zero(task.source - value)
        return same, "" if same is not False else \
            f"this line is no longer equal to {task.shown or _show(task.source)}"
    if task.kind == "solve":
        expected = task.expected
        assert isinstance(expected, sp.FiniteSet)
        stated = sp.FiniteSet(*value.values) if isinstance(value, _Answer) else value
        assert isinstance(stated, sp.FiniteSet)
        if stated == expected:
            return True, ""
        if isinstance(value, _Answer) and value.decimals:
            from engine.pipeline.verifier import _values_match
            matches, _rounded = _values_match(list(expected), list(stated), value.decimals)
            if matches:
                return True, ""
        if not isinstance(value, _Answer):  # an equation line with different solutions
            def described(values: sp.Set) -> str:
                return (f"the solution {_show_set(values)}" if len(values) == 1
                        else f"the solutions {_show_set(values)}")
            return False, (f"this equation has {described(value)}, but the question has "
                           f"{described(expected)}: something changed on this line")
        if not stated.is_subset(expected):
            wrong = next(iter(stated - expected))
            return False, f"{task.symbol} = {wrong} does not solve the question"
        if is_final:
            missing = _show_set(expected - stated)
            return False, (f"a solution is missing: {task.symbol} = {missing} also solves the "
                           "question")
        return True, ""  # a partial list mid-working (e.g. one factor solved first)
    if isinstance(value, _Answer):  # unreachable (guarded above); narrows the type below
        return None, ""
    if task.kind == "differentiate":
        same = _is_zero(value - task.expected)  # type: ignore[operator]
        return same, "" if same is not False else (
            f"the derivative of {_show(task.source)} is {_show(readable(task.expected))}, "
            f"not {_show(value)}")
    if task.kind == "integrate" and task.symbol is not None:
        names = {sym.name for sym in value.free_symbols}
        if names - {task.symbol.name, "C", "c", "K", "k"} or task.symbol.name not in names:
            return None, ""
        variable = next(sym for sym in value.free_symbols if sym.name == task.symbol.name)
        integrand = task.source.subs({sym: variable for sym in task.source.free_symbols
                                      if sym.name == task.symbol.name})
        has_constant = bool(names & {"C", "c", "K", "k"})
        if _is_zero(value - integrand) is True or (not has_constant and not is_final):
            return None, ""  # restating the integrand, or an intermediate line: not the answer
        same = _is_zero(sp.diff(value, variable) - integrand)
        return same, "" if same is not False else \
            f"differentiating this gives {_show(sp.diff(value, variable))}, not {_show(integrand)}"
    if task.kind == "limit":
        if not is_final or value.free_symbols:
            return None, ""
        same = _is_zero(value - task.expected)  # type: ignore[operator]
        return same, "" if same is not False else \
            f"the limit is {_show(task.expected)}, not {_show(value)}"
    return None, ""


def _form_problem(task: Task, value: sp.Expr, written: str) -> str | None:
    """Equal to the question but not in the form the question asks for."""
    if task.kind == "factor":
        factors = [f for f in sp.Mul.make_args(value) if f.free_symbols]
        if len(factors) < 2 and not (isinstance(value, sp.Pow) and value.exp != 1):
            return "this is equal to the question but not factorised yet"
    if task.kind == "expand" and sp.srepr(sp.expand(value)) != sp.srepr(value):
        return "this is equal to the question but not fully expanded yet"
    def squash(text: str) -> str:
        return re.sub(r"[\s*]", "", normalise(text)).rstrip(".")

    if task.kind == "simplify" and squash(written.split("=")[-1]) == squash(task.shown):
        return "this is the question's expression unchanged: it still needs simplifying"
    return None


def _sentence(text: str, task: Task) -> str:
    """Capitalise a message without turning a variable name like x into X."""
    starts_with_variable = task.symbol is not None and text.startswith(f"{task.symbol} ")
    text = text if starts_with_variable else text[0].upper() + text[1:]
    return text if text.endswith(".") else text + "."


def _same_quantity(topic: Any, raw: str) -> tuple[bool | None, str]:
    """For single-value tasks without a per-line rule (determinant, area, mean, ...): a working
    line whose value already equals the exact answer is proven ("= 4 - 6" for det = -2). A
    different number may be an intermediate quantity, so it is left undecided, never flagged."""
    from engine.pipeline import mathparse as mp

    expected = topic.expected
    if not isinstance(expected, sp.Expr) or not expected.is_number:
        return None, ""
    value = mp.parse(mp.final_value_text(raw))
    if value is None or not value.is_number:
        return None, ""
    return (True, "") if mp.close(expected, value, raw) is True else (None, "")


def _track_topic(steps: list[Step], topic: Any) -> GoalReport:
    """Same contract as track(), for the topics in app/pipeline/topics.py: every line is checked
    against the topic's invariant where one exists; the final line against the exact result."""
    report = GoalReport(task=Task(kind=topic.kind, source=sp.Integer(0)))
    ordered = sorted(steps, key=lambda s: s.index)
    for position, step in enumerate(ordered):
        raw = step.sympy or step.latex or ""
        is_final = position == len(ordered) - 1
        try:
            holds, why = topic.final(raw) if is_final else (
                topic.line(raw) if topic.line else _same_quantity(topic, raw))
            if is_final and holds is None and topic.line:
                holds, why = topic.line(raw)
        except Exception:  # noqa: BLE001, S112 - an exotic line defers, never accuses
            continue
        if holds is None:
            continue
        if holds:
            report.verdicts.append(SymbolicVerdict(
                from_index=-1, to_index=step.index, status=SymbolicStatus.EQUIVALENT,
                error_type=None, detail=PREFIX + f"line consistent with the question "
                                                  f"({topic.kind})"))
            continue
        if "missing" in why or "stops before" in why:
            error_type = ErrorType.INCOMPLETE
        elif "does not satisfy" in why:  # an extra root kept: a method slip, not arithmetic
            error_type = ErrorType.CONCEPTUAL
        else:
            error_type = ErrorType.ARITHMETIC if is_final else ErrorType.ALGEBRAIC
        # "x = 2 does not satisfy ..." keeps its lower-case variable; other messages are sentences
        names_a_variable = re.match(r"[a-z]\s*=", why) is not None
        text = why if names_a_variable else why[0].upper() + why[1:]
        index = step.index
        if is_final:
            index = _first_same_claim(ordered[:position], raw, index)
        report.verdicts.append(SymbolicVerdict(
            from_index=-1, to_index=index, status=SymbolicStatus.NOT_EQUIVALENT,
            error_type=error_type, detail=PREFIX + text.rstrip(".") + "."))
        report.first_violation = index
        break
    return report


def _first_same_claim(before: list[Step], final_raw: str, final_index: int) -> int:
    """1.0.27: a wrong final answer was already claimed, for the same quantity, on the lines
    just before it ("P = 1/2 + 1/2", then "P = 1"): the first of those lines is the mistake."""
    from engine.pipeline import mathparse as mp

    def claim(raw: str) -> tuple[str, sp.Expr] | None:
        if raw.count("=") != 1:
            return None
        name, _, value_text = raw.partition("=")
        name = re.sub(r"\s+", "", name)
        value = mp.parse(value_text)
        if not name or value is None or not value.is_number or value.free_symbols:
            return None
        return name, value

    final = claim(final_raw)
    if final is None:
        return final_index
    first = final_index
    for step in reversed(before):
        earlier = claim(step.sympy or step.latex or "")
        if earlier is None or earlier[0] != final[0] or _is_zero(earlier[1] - final[1]) is not True:
            break
        first = step.index
    return first


def track(steps: list[Step], question_text: str | None) -> GoalReport:
    if steps and question_text:
        from engine.pipeline.topics import extract as extract_topic

        topic = extract_topic(question_text)
        # Complex numbers first: in "Simplify (2 + 3i)(1 - i)", i is the imaginary unit
        if topic is not None and topic.kind.startswith("complex"):
            return _track_topic(steps, topic)
    task = extract_task(question_text)
    if task is None and steps and question_text:
        from engine.pipeline.topics import extract as extract_topic

        topic = extract_topic(question_text)
        if topic is not None:
            return _track_topic(steps, topic)
    report = GoalReport(task=task)
    if task is None or not steps:
        return report
    ordered = sorted(steps, key=lambda s: s.index)
    if _restates(ordered[0], task):
        # "y = x³ + 2x" for "Differentiate x³ + 2x": the opening line is the question itself,
        # so it is settled; it used to keep correct calculus held for review (1.0.17).
        report.verdicts.append(SymbolicVerdict(
            from_index=-1, to_index=ordered[0].index, status=SymbolicStatus.EQUIVALENT,
            error_type=None, detail=RESTATES))
    listed: list[sp.Expr] = []      # answers stated on consecutive lines so far ("x = 2", "x = -3")
    for position, step in enumerate(ordered):
        is_final = position == len(ordered) - 1
        try:
            value = _line_value(step, task)
            if value is None:
                continue
            if task.kind == "solve" and isinstance(value, _Answer):
                # Roots written one per line form the final answer together: judging only the
                # last line called "x = 2", "x = -3" incomplete (1.0.16).
                listed.extend(v for v in value.values if v not in listed)
                value = _Answer(values=tuple(listed), decimals=value.decimals)
            else:
                listed = []
            holds, why = _holds(task, value, is_final)
        except Exception:  # noqa: BLE001, S112 - an exotic expression defers, never accuses
            continue
        if holds is None:
            continue
        if holds and is_final and task.kind in ("simplify", "expand", "factor"):
            problem = _form_problem(task, value,  # type: ignore[arg-type]
                                    step.sympy or step.latex or "")
            if problem:
                holds, why = False, problem
                report.verdicts.append(SymbolicVerdict(
                    from_index=-1, to_index=step.index, status=SymbolicStatus.NOT_EQUIVALENT,
                    error_type=ErrorType.INCOMPLETE, detail=PREFIX + _sentence(why, task)))
                report.first_violation = report.first_violation if \
                    report.first_violation is not None else step.index
                break
        if holds:
            report.verdicts.append(SymbolicVerdict(
                from_index=-1, to_index=step.index, status=SymbolicStatus.EQUIVALENT,
                error_type=None,
                detail=PREFIX + f"line consistent with the question ({task.kind})"))
            continue
        error_type = ErrorType.INCOMPLETE if why.startswith("a solution is missing") else \
            ErrorType.SIGN if task.kind in ("differentiate",) and value is not None and \
            _is_zero(value + task.expected) is True else ErrorType.ALGEBRAIC  # type: ignore[operator]
        report.verdicts.append(SymbolicVerdict(
            from_index=-1, to_index=step.index, status=SymbolicStatus.NOT_EQUIVALENT,
            error_type=error_type, detail=PREFIX + _sentence(why, task)))
        report.first_violation = step.index
        break  # later lines are consequences of this one
    return report


def decisive_verdict(report: GoalReport) -> list[SymbolicVerdict]:
    """One verdict summarising the task: the first violation, or the last line that held.
    (The opening-line "restates the question" verdict is in report.verdicts, not here.)"""
    verdicts = [v for v in report.verdicts if v.detail != RESTATES]
    wrong = [v for v in verdicts if v.status == SymbolicStatus.NOT_EQUIVALENT]
    if wrong:
        return [wrong[0]]
    return [verdicts[-1]] if verdicts else []


_FUNCTION_NAME = re.compile(r"^\s*(?:y|f\s*\(\s*[a-z]\s*\)|[a-z]\s*\(\s*[a-z]\s*\))\s*=\s*(.+)$")


def _restates(step: Step, task: Task) -> bool:
    """The line is the question's expression: "y = …", "f(x) = …", the bare expression, or
    the integral / limit as written. Only for calculus tasks, where the first line otherwise
    has nothing to be compared with."""
    if task.kind not in ("differentiate", "integrate", "limit"):
        return False
    raw = (step.sympy or step.latex or "").strip()
    named = _FUNCTION_NAME.match(raw)
    text = named.group(1) if named else raw
    if "=" in text:
        return False
    value = _parse(_strip_dx(text))
    if value is None:
        return False
    if isinstance(value, sp.Integral):
        if task.kind != "integrate" or len(value.limits) != 1 or len(value.limits[0]) != 1:
            return False
        value = value.function
    elif isinstance(value, sp.Limit):
        value = value.args[0]
    names = {sym.name: sym for sym in value.free_symbols}
    source = task.source.subs({sym: names[sym.name] for sym in task.source.free_symbols
                               if sym.name in names})
    return _is_zero(value - source) is True
