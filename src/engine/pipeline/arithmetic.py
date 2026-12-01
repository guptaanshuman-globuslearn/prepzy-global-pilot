"""The arithmetic audit: every line that is pure arithmetic must be true.

"3 × 14 = 44", "2/6 = 1/2", "√49 = 8", "(5 + 3)/2 = 3" are wrong in any topic: probability,
statistics, geometry, mensuration, word problems, physics numericals. A line with no unknowns on
either side of "=" (or a chain "a = b = c") is checked exactly, allowing for the rounding the
student wrote. This needs no understanding of the question, so it applies everywhere.
"""

from __future__ import annotations

import math
import re

import sympy as sp

from engine.domain.models import Step, SymbolicStatus, SymbolicVerdict
from engine.domain.taxonomy import ErrorType
from engine.pipeline import mathparse as mp
from engine.pipeline.evidence import show
from engine.pipeline.notation import without_line_label
from engine.pipeline.quantities import align_units

PREFIX = "arithmetic: "


def _truncates_to(exact: float, written: float, places: int) -> bool:
    """True when `written` is `exact` cut (not rounded) to `places` decimals."""
    scale = 10 ** places
    cut = math.floor(abs(exact) * scale + 1e-9) / scale
    return abs(math.copysign(cut, exact) - written) <= 1e-9 * max(1.0, abs(written))


def _close_enough(left: sp.Expr, right: sp.Expr, places: int) -> bool:
    """Rounded or truncated to `places` decimals. Complex values are compared exactly only."""
    try:
        a, b = float(sp.N(left)), float(sp.N(right))
    except (TypeError, ValueError):
        return False
    return (abs(a - b) <= 0.5 * 10 ** -places + 1e-12
            or _truncates_to(a, b, places) or _truncates_to(b, a, places))


_CURRENCY = re.compile(r"(?:₹|\bRs\.?|\bINR\b)\s*")
_RATIO = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*:\s*(\d+(?:\.\d+)?)\s*$")
_TIMES_100 = re.compile(r"[*×x]\s*100\b|\b100\s*[*×x]")


_STATEMENT_BREAK = re.compile(r"(?<=[\w)%])\s+(?=[(\d][^=]*=)")
_BARE_WHOLE = re.compile(r"^\s*-?\d+\s*(?:[a-zA-Z]{1,3}(?:\^\d)?)?\s*$")


def _split_statements(raw: str) -> list[str]:
    """Split only where both pieces are statements of their own (each has an '=')."""
    pieces = [p.strip() for p in _STATEMENT_BREAK.split(raw)]
    if len(pieces) < 2 or not all("=" in p and not p.startswith("=")
                                  and p.count("(") == p.count(")") for p in pieces):
        return [raw]
    return pieces


def _bare_whole(part: str) -> bool:
    return _BARE_WHOLE.match(part) is not None


def _ratio_as_fraction(part: str) -> tuple[str, bool]:
    """'75:25' -> '(75)/(25)' so 75:25 = 3:1 can be checked; a ratio is a quotient."""
    match = _RATIO.match(part)
    return (f"({match.group(1)})/({match.group(2)})", True) if match else (part, False)


def _show_ratio(value: sp.Expr) -> str:
    fraction = sp.nsimplify(value)
    top, bottom = sp.fraction(fraction)
    return f"{show(top)}:{show(bottom)}"


# 1.0.27: a line that opens with an operation ("+40000 m² = 70000 m²", "× 3/5 =") has lost
# its first operand (a split or partly read line): its "=" is not a claim about what is shown.
FRAGMENT = re.compile(r"^\s*[+*/×÷]")

# 1.0.27: "(2400 − 2109) m² = 219 m²": the same unit after every part. The parts are equal
# exactly when the numbers are, so the unit is dropped from all of them (it hid the slip).
_SAME_UNIT_NAMES = ("km", "m", "dm", "cm", "mm", "kg", "g", "mg", "L", "mL", "ml", "min", "h",
                    "hr", "s", "sec", "km/h", "km/hr", "m/s", "kmph", "units")
_TRAILING_UNIT = re.compile(r"(?<=[\d)\s])\s*(" + "|".join(
    re.escape(u) for u in sorted(_SAME_UNIT_NAMES, key=len, reverse=True))
    + r")\s*(?:\^\s*\(?([23])\)?|([²³]))?\s*$")


def _without_shared_unit(parts: list[str]) -> list[str] | None:
    """The parts without their unit when every number-valued part ends in the same unit
    (a leading label such as "Area" may have none); None otherwise."""
    found = [_TRAILING_UNIT.search(p) for p in parts]
    units = {(m.group(1), m.group(2) or m.group(3) or "") for m in found if m}
    if len(units) != 1:
        return None
    out = []
    for index, (part, match) in enumerate(zip(parts, found, strict=True)):
        if match:
            value = part[:match.start()].strip()
            if re.search(r"[A-Za-z]", value.replace("sqrt", "").replace("pi", "")):
                return None                          # "3 m + 2 m": units inside, not after
            out.append(value)
        elif index == 0 and re.search(r"[A-Za-z]", part):
            out.append(part)                         # a label: never a number
        else:
            return None
    return out


_DECIMAL_RESULT = re.compile(r"^\s*\(?\s*-?\d*\.\d+\s*\)?\s*%?\s*$")
_SPLIT_DIVISOR =re.compile(r"/\s*(\d+(?:\.\d+)?)\s*[*×]\s*(\d+(?:\.\d+)?)")
_IMPROPER_MIXED = re.compile(r"(?<![\w.)])(\d+)\s*\(\((\d+)\)/\((\d+)\)\)")


def ambiguous_readings(text: str) -> list[str]:
    """Other readings of notation students write both ways (1.0.27, ScratchMath):
    "1140 × 2 / 4 × 7" for 1140 × 2 / (4 × 7) (a fraction bar over a product), and
    "3 12/6" for the mixed number 3 + 12/6 (an improper fraction part is still a mixed
    number in working, "−(3 12/6) = −5"). A slip that disappears under one of these readings
    is not called wrong: the line is left undecided."""
    readings = []
    divisor = _SPLIT_DIVISOR.sub(r"/(\1*\2)", text)
    if divisor != text:
        readings.append(divisor)
    mixed = _IMPROPER_MIXED.sub(r"(\1+(\2)/(\3))", text)
    if mixed != text:
        readings.append(mixed)
    return readings


def _equal_under_some_reading(left: str, right: str) -> bool:
    for a, b in [(r, right) for r in ambiguous_readings(left)] + \
            [(left, r) for r in ambiguous_readings(right)]:
        x, y = mp.parse(a), mp.parse(b)
        if x is None or y is None or x.free_symbols or y.free_symbols:
            continue
        try:
            if sp.simplify(sp.nsimplify(x) - sp.nsimplify(y)) == 0:
                return True
        except (TypeError, ValueError):
            continue
    return False


def audit(steps: list[Step]) -> list[SymbolicVerdict]:
    verdicts: list[SymbolicVerdict] = []
    for step in sorted(steps, key=lambda s: s.index):
        raw = step.sympy or step.latex or ""
        if raw.count("=") < 1 or any(op in raw for op in ("<", ">", "≤", "≥")):
            continue
        if "\\" in raw:
            continue                      # LaTeX that could not be converted: not read reliably
        raw = without_line_label(raw)     # "(2)63 ÷ 7 = 9": the label is not a factor
        if raw.startswith("? ") or FRAGMENT.match(raw):
            continue
        # Money: "₹500 + ₹300 = ₹900" is checked as 500 + 300 = 900 (1.0.17, economics)
        raw = _CURRENCY.sub("", raw)
        statements = _split_statements(raw)
        if len(statements) > 1:
            # "1m=10dm 1.2m=12dm": two statements on one line, checked one at a time (1.0.18)
            verdicts.extend(audit([step.model_copy(update={"sympy": part, "latex": part})
                                   for part in statements]))
            continue
        # "12 kg = 12000 g": compare in one unit (stripping units said "12, not 12000")
        written = [p.strip() for p in raw.split("=")]
        shared = _without_shared_unit(written)
        aligned = None if shared else align_units([raw])
        raw = aligned[0] if aligned else raw
        parts = shared or [p.strip() for p in raw.split("=")]
        # "01 min": a leading zero is still the number 1 (Python refused to parse it)
        parts = [re.sub(r"(?<![\d.])0+(?=\d)", "", p) for p in parts]
        converted = [_ratio_as_fraction(p) for p in parts]
        ratios = [is_ratio for _p, is_ratio in converted]
        values = [mp.parse(p) for p, _r in converted]
        # Check each neighbouring pair of number-only parts ("P = 2/6 = 1/2" checks 2/6 = 1/2)
        for index in range(len(parts) - 1):
            left, right = values[index], values[index + 1]
            if left is None or right is None or left.free_symbols or right.free_symbols:
                continue
            if not (left.is_number and right.is_number):
                continue
            if _bare_whole(parts[index]) and _bare_whole(parts[index + 1]):
                # "24 = 22", "2 h = 14 h": no calculation on either side, so not an arithmetic
                # claim; usually two labels or answers joined when reading (1.0.18)
                continue
            # The rounding allowed is the rounding of a written result: a side that is one
            # decimal number. Decimals inside a calculation are inputs, not a rounding: with
            # them "(282 − 3.2 × 10)/40 = 252/40" passed as "rounded to 1 place" (1.0.27).
            places = max((mp.decimals(p) for p in (parts[index], parts[index + 1])
                          if _DECIMAL_RESULT.match(p)), default=0)
            exact = sp.simplify(sp.nsimplify(left) - sp.nsimplify(right)) == 0
            # Correctly rounded, or truncated: 8√5 = 17.888... may be written 17.89 or 17.88
            # (FERMAT img_234). A whole unit of slack (1.0.12) also passed real rounding slips
            # such as π = 3.15 and 1/3 = 0.34, so only these two readings are accepted.
            rounded = bool(places) and not exact and _close_enough(left, right, places)
            # "(120 − 100)/100 × 100 = 20%": the ×100 already made it a percentage, so the
            # % sign labels the number; it does not divide it by 100 again (1.0.17).
            percent_label = (not exact and parts[index + 1].rstrip().endswith("%")
                             and any(_TIMES_100.search(p) for p in parts[:index + 1])
                             and sp.simplify(sp.nsimplify(left) - 100 * sp.nsimplify(right)) == 0)
            if (not exact and not rounded and not percent_label
                    and _equal_under_some_reading(converted[index][0],
                                                  converted[index + 1][0])):
                break                    # true as the notation is often meant: undecided
            if not exact and not rounded and not percent_label:
                if aligned and len(written) == len(parts):
                    # Units were converted to compare: quote what the student wrote
                    detail = (f"{written[index]} is not the same as {written[index + 1]} "
                              "(compared in the same unit).")
                elif ratios[index] or ratios[index + 1]:
                    detail = (f"{parts[index]} = {_show_ratio(left)} in its simplest form, "
                              f"not {parts[index + 1]}.")
                else:
                    detail = (f"{parts[index]} = {show(sp.nsimplify(left))}, "
                              f"not {parts[index + 1]}.")
                verdicts.append(SymbolicVerdict(
                    from_index=step.index, to_index=step.index,
                    status=SymbolicStatus.NOT_EQUIVALENT, error_type=ErrorType.ARITHMETIC,
                    detail=PREFIX + detail))
                break
    return verdicts
