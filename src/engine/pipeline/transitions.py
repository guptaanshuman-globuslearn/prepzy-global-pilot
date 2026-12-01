"""What a line is, and how it relates to the line before: one place for these decisions.

Before 1.0.16 the line-to-line checker compared every machine-readable line with the one before
it, and each exception was a separate rule added where a false alarm was found (new quantities,
substitutions, separate calculations, continuations). The external review of 1.0.15 asked for a
structured step-transition layer instead. Every pair of consecutive lines now gets exactly one
`Transition`; only REWRITE and CONTINUATION are compared as "this line follows from that one".

    REWRITE        the same statement rewritten ("2x + 3 = 11" -> "2x = 8"): compared
    CONTINUATION   "= ..." continues the previous line's value: compared with its right side
    NEW_PART       a new labelled part of the question ("(ii) 3x = 9"): not compared
    NEW_QUANTITY   "BC = ..." after "AB = ...": a different quantity, not compared
    SUBSTITUTION   values put into a formula ("S = (a+b)h/2" -> "h = ... = 12"): not compared
    CALCULATION    its own number-only chain ("5 × 2 = 7 + 3 = 10"): checked within itself
    ALTERNATIVE    another case of an earlier line ("x = 2", then "x = -3" after
                   "(x - 2)(x + 3) = 0"): decided in `verify_working`, where the solution sets
                   are known

Lines that are not compared are still checked on their own (arithmetic audit, chain audit,
goal tracking), and an earlier line can still be compared with the question.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum

import sympy as sp


class Transition(StrEnum):
    REWRITE = "rewrite"
    CONTINUATION = "continuation"
    NEW_PART = "new_part"
    NEW_QUANTITY = "new_quantity"
    SUBSTITUTION = "substitution"
    CALCULATION = "calculation"
    ALTERNATIVE = "alternative"
    UNCLEAR = "unclear"           # a new value with no working ("= 54", then "= 5400")


COMPARED = {Transition.REWRITE, Transition.CONTINUATION}

MESSAGES = {
    Transition.NEW_PART: "a new part of the question: not compared with the line before",
    Transition.NEW_QUANTITY: "a new quantity: not derived from the line before",
    Transition.SUBSTITUTION: "values substituted into a formula: not a rewrite of the line "
                             "before",
    Transition.CALCULATION: "a new calculation: checked within the line, not against the line "
                            "before",
    Transition.ALTERNATIVE: "another case of an earlier line: checked against that line",
    Transition.UNCLEAR: "a new value with no working shown: how it relates to the line before "
                        "is unclear, so it is not called wrong",
}


@dataclass(frozen=True)
class Decision:
    transition: Transition
    message: str = ""

    @property
    def compared(self) -> bool:
        return self.transition in COMPARED


def classify(prev_text: str, next_text: str, prev_raw: str | None = None) -> Decision:
    """The transition from one machine-readable line to the next (texts already in one unit;
    `prev_raw` is the line before as written, with its units)."""
    from engine.pipeline.arithmetic import FRAGMENT

    decision = _classify(prev_text, next_text)
    if not decision.compared:
        return decision
    stripped = next_text.strip()
    taken_before = _TAKE_AWAY.match(prev_text)
    if FRAGMENT.match(prev_text) or FRAGMENT.match(stripped) or (
            taken_before and float(taken_before.group(1)) != -float(taken_before.group(2))):
        # "+40000 m² = 70000 m²", "× 3/5 =": a line that opens with an operation has lost its
        # first operand, so neither "follows from" nor "leads to" can be judged; "−600 ha =
        # 1700 ha", false on its own, is the column form of 2300 − 600 = 1700 (1.0.27)
        return Decision(Transition.UNCLEAR, FRAGMENT_MSG)
    if stripped.startswith("=") and _conversion_fact(prev_raw or ""):
        # "100 min = 1 h 40 min" then "= 4 h 80 min − 1 h 40 min": a unit fact written beside
        # the working; the "=" continues the calculation, not the fact (1.0.27, ScratchMath)
        return Decision(Transition.UNCLEAR, CONVERSION_FACT_MSG)
    return decision


def _classify(prev_text: str, next_text: str) -> Decision:
    # Imported here: verifier imports this module.
    from engine.pipeline.notation import without_line_label
    from engine.pipeline.verifier import (
        _new_quantity,
        _own_calculation,
        _substitutes_into_formula,
    )

    stripped = next_text.strip()
    if stripped and not stripped.startswith("?") and without_line_label(stripped) != stripped:
        return Decision(Transition.NEW_PART, MESSAGES[Transition.NEW_PART])
    if _derivative_order(prev_text) != _derivative_order(next_text) and None not in (
            _derivative_order(prev_text), _derivative_order(next_text)):
        # "dy/dx = …" then "d²y/dx² = …": the next derivative, a new quantity (1.0.18)
        return Decision(Transition.NEW_QUANTITY, MESSAGES[Transition.NEW_QUANTITY])
    if _new_quantity(prev_text, next_text):
        return Decision(Transition.NEW_QUANTITY, MESSAGES[Transition.NEW_QUANTITY])
    if _substitutes_into_formula(prev_text, next_text):
        return Decision(Transition.SUBSTITUTION, MESSAGES[Transition.SUBSTITUTION])
    if _own_calculation(next_text):
        return Decision(Transition.CALCULATION, MESSAGES[Transition.CALCULATION])
    # 1.0.18 (ScratchMath false alarms): what a line after a finished result means
    if _lone_value_after_equation(prev_text, stripped):
        # "V = ⅓πr²h = … = 7546 cm³" then "22/7", "… = 6(e^2x + e^3x)" then "e^x": a value or
        # remark on its own line, not a claim that it equals the line before (1.0.18)
        return Decision(Transition.UNCLEAR, MESSAGES[Transition.UNCLEAR])
    # Only after a line of plain numbers: "2x + 3 = 11" then "= 8" is still a continuation
    finished = None if _has_variables(prev_text) else _final_value(prev_text)
    if finished is not None:
        taken = _TAKE_AWAY.match(stripped)
        if taken and abs(finished[1] - float(taken.group(1)) - float(taken.group(2))) <= 1e-9 * \
                max(1.0, abs(finished[1])):
            # "23 km² = 2300 ha" then "−600 ha = 1700 ha": the next operation on the result
            # (2300 − 600 = 1700), written in column; not a claim that −600 = 2300 (1.0.27)
            return Decision(Transition.UNCLEAR, FRAGMENT_MSG)
        if (not stripped.startswith("=") and _is_calculation(stripped)
                and not _same_value(stripped, finished)):
            # "= 173" then "396 ÷ 4 × 7": a new calculation, not a claim that 173 = 693
            return Decision(Transition.CALCULATION, MESSAGES[Transition.CALCULATION])
        if stripped.startswith("="):
            rest = stripped[1:].strip()
            if _is_calculation(rest) and not _same_value(rest, finished) \
                    and not _uses_value(rest, finished):
                # "= (2994/14.5)(1/10)" then "= 172/10 = 17.2": a new value that does not use
                # the result is not proven as "its own calculation" (1.0.27): it may be a
                # slip in continuing the chain, so it stays undecided
                return Decision(Transition.UNCLEAR, MESSAGES[Transition.UNCLEAR])
            if _is_calculation(rest) and not _same_value(rest, finished):
                # "126 − 12 = 114" then "= 114 ÷ 3": after a finished result, "=" means "next"
                # (common in Chinese and Indian working), so a new calculation; its own
                # arithmetic is still checked
                return Decision(Transition.CALCULATION, MESSAGES[Transition.CALCULATION])
            if _bare_number(rest) is not None and _bare_number(rest) != finished[1]:
                # "= 54" then "= 5400": no working, perhaps a unit change; never "wrong"
                return Decision(Transition.UNCLEAR, MESSAGES[Transition.UNCLEAR])
    if stripped.startswith("="):
        return Decision(Transition.CONTINUATION)
    return Decision(Transition.REWRITE)


FRAGMENT_MSG = ("the line opens with an operation, so part of it is missing: not compared with "
                "the line before")
CONVERSION_FACT_MSG = ("a unit fact written beside the working: what follows is not compared "
                       "with it")
_UNIT_ALT = (r"(?:km|dm|cm|mm|m|kg|mg|g|t|h|hr|min|s|sec|mL|ml|L|ha|yuan|元|角|分|"
             r"hectares?)")
# A unit or a stand-in label after the number, never a variable ("−6x = −5" is algebra)
_TAG_AFTER = r"(?:\s*(?:Q_[A-Z]{2}\b|(?<=\s)" + _UNIT_ALT + r"(?:\^\d)?(?![A-Za-z])))?"
_TAKE_AWAY = re.compile(r"^\s*-\s*(\d+(?:\.\d+)?)" + _TAG_AFTER + r"\s*=\s*(-?\d+(?:\.\d+)?)"
                        + _TAG_AFTER + r"\s*$")
_QUANTITY_SIDE = re.compile(r"^(?:\s*\d+(?:\.\d+)?\s*" + _UNIT_ALT
                            + r"(?:\s*\^\s*\(?[23]\)?|[²³])?)+\s*$")


def _conversion_fact(raw: str) -> bool:
    """'1 kg = 1000 g', '100 min = 1 h 40 min', '1m = 10dm': two measured quantities, in
    different units, and nothing else."""
    sides = raw.split("=")
    if len(sides) != 2 or not all(_QUANTITY_SIDE.match(s) for s in sides):
        return False
    units = [set(re.findall(r"[A-Za-z元角分]+", s)) for s in sides]
    return units[0] != units[1]


_NUMBER = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*(?:[a-zA-Z]{1,3}(?:\^\d)?)?\s*$")
_OPERATOR = re.compile(r"\d\s*[-+*/×÷^]\s*[\d(]|\)\s*[-+*/×÷]|[*/×÷]\s*\(")


def _bare_number(text: str) -> float | None:
    """'5400', '7.25 L', '182 m': a number, perhaps with a unit, and nothing else."""
    match = _NUMBER.match(text.replace(" ", " "))
    return float(match.group(1)) if match else None


def _final_value(text: str) -> tuple[str, float] | None:
    """The finished result of a line ('… = 114', '= 1356.48 cm^3'), as written and as a number;
    None when the line does not end in a plain number."""
    if "=" not in text:
        return None
    last = text.rsplit("=", 1)[1].strip()
    value = _bare_number(last)
    if value is None:
        # "= ((2)/(3))", "= (1)": a single number in another form (no operation on numbers)
        from engine.pipeline import mathparse as mp

        if re.search(r"[a-zA-Z]", re.sub(r"[a-zA-Z]{1,3}(?:\^\d)?\s*$", "", last)) or \
                re.search(r"\d\s*[-+*×÷^]\s*\(?\d", last):
            return None
        parsed = mp.parse(last)
        if parsed is None or not parsed.is_number:
            return None
        try:
            value = float(parsed)
        except (TypeError, ValueError):
            return None
    written = re.match(r"-?\d+(?:\.\d+)?", last.strip(" ()"))
    return (written.group(0) if written else last), value


def _is_calculation(text: str) -> bool:
    """Numbers and at least one operation, no letters other than a trailing unit."""
    body = re.sub(r"\s*[a-zA-Z]{1,3}(?:\^\d)?\s*$", "", text)
    if not body or re.search(r"[a-zA-Z]", body.replace("sqrt", "")):
        return False
    return bool(_OPERATOR.search(body))


def _uses_value(text: str, finished: tuple[str, float]) -> bool:
    return re.search(rf"(?<![\d.]){re.escape(finished[0])}(?![\d.])", text) is not None


def _same_value(text: str, finished: tuple[str, float]) -> bool:
    """The new line's value (its first part) equals the finished result: then it is an
    ordinary rewrite and is compared, so it can be proven."""
    from engine.pipeline import mathparse as mp

    value = mp.parse(text.split("=")[0])
    if value is None or not value.is_number:
        return False
    try:
        return abs(float(value) - finished[1]) <= 1e-9 * max(1.0, abs(finished[1]))
    except (TypeError, ValueError):
        return False


def _has_variables(text: str) -> bool:
    """Letters other than a unit after a number, a function name or a stand-in label."""
    body = re.sub(r"\bQ_[A-Z]{2}\b|\b(?:sqrt|sin|cos|tan|log|pi)\b", " ", text)
    body = re.sub(r"(?<=[\d)])\s*[a-zA-Z]{1,3}(?:\^\d)?\b", " ", body)
    return bool(re.search(r"[a-zA-Z]", body))


def _lone_value_after_equation(prev_text: str, next_text: str) -> bool:
    """The new line has no '=' and is a single term (a number, a fraction, or one product),
    after a line that states an equation; or a fraction already in lowest terms followed by a
    different one ("1/15" then "1/20": two values, not a wrong simplification)."""
    from engine.pipeline.notation import normalise
    from engine.pipeline.verifier import UnsafeExpressionError, safe_parse

    if "=" in next_text or not next_text:
        return False
    try:
        value = safe_parse(normalise(next_text, line=False))
    except (UnsafeExpressionError, ValueError, TypeError, IndexError, SyntaxError):
        return False
    single_term = not isinstance(value, sp.Add)
    if "=" in prev_text:
        return single_term and len(next_text) <= 40
    try:
        before = safe_parse(normalise(prev_text, line=False))
    except (UnsafeExpressionError, ValueError, TypeError, IndexError, SyntaxError):
        return False
    if isinstance(before, sp.Rational) and isinstance(value, sp.Rational) and before != value:
        written = re.fullmatch(r"\s*\(*\s*(\d+)\s*\)*\s*/\s*\(*\s*(\d+)\s*\)*\s*", prev_text)
        if written and sp.gcd(int(written.group(1)), int(written.group(2))) == 1:
            return True
    return False


_DERIVATIVE = re.compile(r"^\s*\(*\s*\(*\s*d\s*(?:\^\s*[({]?\s*(\d)\s*[)}]?|(\d))?\s*y\s*\)?\s*/\s*"
                         r"\(?\s*d\s*x\s*(?:\^\s*[({]?\s*\d\s*[)}]?|\d)?|^\s*y\s*('+)")


def _derivative_order(text: str) -> int | None:
    """1 for "dy/dx = …" or "y' = …", 2 for "d²y/dx²", "d^2y/dx^2", "d2y/dx2" or "y'' = …";
    None otherwise. (Before 1.0.29 the superscript and bare-digit forms gave None.)"""
    match = _DERIVATIVE.match(text.replace("²", "^2").replace("³", "^3"))
    if not match:
        return None
    if match.group(3):
        return len(match.group(3))
    return int(match.group(1) or match.group(2) or 1)
