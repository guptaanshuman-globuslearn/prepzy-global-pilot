"""What a line of exam working means for checking, without changing what the student wrote (docs/55 R2, R3).

The engine was built for CBSE school maths, where `30°` inside trigonometry means 30·π/180. On SAT, ACT, GRE
and GMAT every angle is in degrees, and a degree sign after an answer (`3x = 135°`) is a unit label. Read as
radians it made the engine "prove" correct working wrong (measured 14 Nov 2026, docs/55 D1). This module
gives the checker a checkable form of each line; the line shown to the student is never changed.

  * A degree mark after a number (°, ^\\circ, ^o, `degrees`, `deg`) is a unit label unless the line has a
    trigonometric function, where the engine's degree handling is right.
  * A unit or a noun after the last number of a line (`240 miles`, `24 sq units`, `6 students`) is a label.
    Nouns count only when they are units or words from the question, never a letter used as a variable.
  * A line with a percent sign is left unchecked: `0.25 = 25%` and `x = 25%` (when the answer is 25) need
    opposite readings of `%`, so no line containing one can be proven wrong. It can still give the answer.
"""

from __future__ import annotations

import re

_TRIG = re.compile(r"\b(?:a?sin|a?cos|a?tan|sec|csc|cot|arcsin|arccos|arctan)\b", re.I)
_DEGREE = re.compile(r"(\d(?:[\d.,]*\d)?)\s*(?:°|\^\s*\{?\\circ\}?|\\circ|\^\s*o\b|\bdeg(?:ree)?s?\b\.?)")
UNITS = {
    "mm", "cm", "m", "km", "in", "inch", "inches", "ft", "foot", "feet", "yd", "yard", "yards", "mile", "miles",
    "meter", "meters", "metre", "metres", "centimeters", "kilometers", "g", "kg", "mg", "lb", "lbs", "pound",
    "pounds", "oz", "ounce", "ounces", "l", "ml", "liter", "liters", "litre", "litres", "gallon", "gallons",
    "s", "sec", "secs", "second", "seconds", "min", "mins", "minute", "minutes", "h", "hr", "hrs", "hour",
    "hours", "day", "days", "week", "weeks", "month", "months", "year", "years", "mph", "kph", "km/h", "m/s",
    "ft/s", "dollar", "dollars", "cent", "cents", "rupees", "rs", "unit", "units", "percent", "points",
}
_AREA = re.compile(r"\s*(?:sq\.?|square|cubic|cu\.?)\s+[A-Za-z]+\.?$|\s*[A-Za-z]{1,6}\^?\{?[23]\}?\.?$")
_TRAILING_WORDS = re.compile(r"(?<=[\d)])\s*((?:[A-Za-z/]+\.?\s*){1,2})$")


def question_words(question_text: str | None) -> set[str]:
    return {w.lower() for w in re.findall(r"[A-Za-z]{3,}", question_text or "")}


def checkable(line: str | None, question_text: str | None = None, *, variables: set[str] | None = None
              ) -> str | None:
    """The form of `line` the engine and the key checks see. None = do not check this line."""
    if line is None:
        return None
    text = line
    if "%" in text or "\\%" in text:
        return None
    if not _TRIG.search(text):
        text = _DEGREE.sub(r"\1", text)
    text = _strip_trailing_label(text, question_words(question_text), variables or set())
    return text


def _strip_trailing_label(text: str, nouns: set[str], variables: set[str]) -> str:
    stripped = text.rstrip()
    m = re.search(r"(?<=[\d)])(\s*(?:sq\.?|square|cubic|cu\.?)\s+[A-Za-z]+\.?)$", stripped)
    if m:
        return stripped[:m.start()].rstrip()
    m = re.search(r"(?<=\d)(\s*([A-Za-z]{1,6})\^?\{?[23]\}?\.?)$", stripped)      # cm^2, ft3
    if m and m.group(2).lower() in UNITS:
        return stripped[:m.start()].rstrip()
    m = _TRAILING_WORDS.search(stripped)
    if not m:
        return text
    words = m.group(1).split()
    if not words:
        return text
    if any(w in variables for w in words):
        return text
    ok = all(w.lower().rstrip(".") in UNITS or (len(w) >= 3 and w.lower().rstrip(".") in nouns) for w in words)
    if not ok:
        return text
    if len(words) == 1 and len(words[0].rstrip(".")) == 1 and m.group(1)[:1] != " ":
        return text                                        # "6x", "5m" written together: maybe a variable
    return stripped[:m.start()].rstrip()


def variables_in(lines: list[str]) -> set[str]:
    """Single letters the working uses as variables (on the left of `=` or next to a number)."""
    out: set[str] = set()
    for line in lines:
        out |= set(re.findall(r"(?<![A-Za-z])([A-Za-z])(?![A-Za-z])", line))
    return out


def strip_labels(line: str, question_text: str | None = None, variables: set[str] | None = None) -> str:
    """For finding the final answer: degree marks and trailing units removed; % kept (to_value reads it)."""
    text = line if _TRIG.search(line) else _DEGREE.sub(r"\1", line)
    return _strip_trailing_label(text, question_words(question_text), variables or set())
