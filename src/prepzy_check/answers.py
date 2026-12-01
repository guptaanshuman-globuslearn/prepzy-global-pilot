"""Find the student's final answer in their working and compare it with the cartridge's key.

This is deterministic and needs no model: an answer is a choice letter (or several), or a
number. Values are compared exactly with SymPy ("3/4", "0.75" and ".75" are the same answer, and so
are "14π" and "14*pi"), unless the question sets a tolerance or lists accepted forms.

Answer formats (cartridge `answer_format`):

    multiple_choice, multiple_choice_one   one letter; a value equal to a choice also counts
    multiple_choice_multi                   every correct letter and no other
    quantitative_comparison                 A, B, C or D (GRE's fixed meanings)
    student_produced_response, numeric_entry   a number or fraction
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import sympy as sp

from engine.pipeline.notation import normalise
from engine.pipeline.verifier import UnsafeExpressionError, safe_parse
from prepzy_check.cartridge import Question

# "Answer: C", "ans = 50", "Final answer (B)", "=> D", "∴ x = 12"
_ANSWER_LINE = re.compile(
    r"^\s*(?:final\s+answer|answer|ans|choice|so|therefore|thus|∴|=>|⇒)\s*[:=]?\s*(.+?)\s*$",
    re.I)
_LETTERS = re.compile(r"^\(?([A-Ea-e])\)?(?:\s*(?:,|and|&)\s*\(?([A-Ea-e])\)?)*\s*\.?$")
_LETTER = re.compile(r"\(?([A-Ea-e])\)?")
_IS_VALUE = re.compile(r"\b(?:is|are|equals|was|would\s+be)\s+\$?\s*(-?\s*\d[\d,]*(?:\.\d+)?(?:\s*/\s*\d+)?"
                       r"(?:\s*[A-Za-z°%]+\.?)?)\s*\.?$", re.I)
_NUMBER = re.compile(r"[-−]?\s*(?:\d+(?:,\d{3})*(?:\.\d+)?|\.\d+)(?:\s*/\s*\d+(?:\.\d+)?)?")

# The left side of a final line that gives an answer: a name ("x", "P(blue)", "cos A",
# "median") or a calculation with no letters in it ("60*4")
_NAMES_A_QUANTITY = re.compile(r"^\s*(?:[A-Za-z][A-Za-z0-9_ ()\-]*|[^A-Za-z]+)\s*$")

QC_MEANING = {
    "A": "Quantity A is greater",
    "B": "Quantity B is greater",
    "C": "The two quantities are equal",
    "D": "The relationship cannot be determined from the information given",
}


def is_answer_line(text: str) -> bool:
    """A line that states the answer ("Answer: B") rather than doing maths."""
    stripped = text.strip()
    if _LETTERS.match(stripped):
        return True
    match = _ANSWER_LINE.match(stripped)
    # "Answer: 50" and "ans = C" state the answer; "so x = 5" is still maths to be checked
    return bool(match) and not re.search(r"[=<>]", match.group(1))


_UNITS = re.compile(r"\s*(?:degrees?|deg|°|\^\s*\{?\\circ\}?|\\circ|miles?|dollars?|cents?|units?|cm|km|m|hours?|"
                    r"minutes?|seconds?|days?|weeks?|years?|mph|kph|km/h|m/s|ft|feet|inch(?:es)?|"
                    r"meters?|metres?|percent|points?|(?:sq\.?|square|cubic)\s+[a-z]+|"
                    r"(?:cm|m|km|ft|in|mm)\^?\{?[23]\}?)\.?$", re.I)


def to_value(text: str) -> sp.Expr | None:
    """'50', '$1,200', '-3/4', '.75', '12.5%' (as 12.5), '14π', '5*sqrt(2)' -> an exact SymPy
    number; anything with an unknown in it, or not maths, -> None."""
    cleaned = text.replace("−", "-").replace("$", "").replace("%", "").replace(",", "").strip()
    cleaned = _UNITS.sub("", cleaned).strip().rstrip(".")
    if not cleaned:
        return None
    plain = _NUMBER.fullmatch(cleaned.replace(" ", ""))
    if plain:
        raw = plain.group(0).replace(" ", "")
        try:
            if "/" in raw:
                top, bottom = raw.split("/")
                return sp.Rational(top) / sp.Rational(bottom)
            return sp.Rational(raw)
        except (ValueError, ZeroDivisionError, TypeError):
            return None
    try:
        value = safe_parse(normalise(cleaned, line=False))
    except (UnsafeExpressionError, sp.SympifyError, SyntaxError, TypeError, ValueError):
        return None
    if value.free_symbols or not value.is_number:
        return None
    return value


to_number = to_value


def same_value(a: sp.Expr, b: sp.Expr, tolerance: float = 0.0) -> bool:
    try:
        if tolerance > 0:
            return abs(float(a - b)) <= tolerance
        return sp.simplify(a - b) == 0
    except (TypeError, ValueError):
        return False


@dataclass(frozen=True)
class StudentAnswer:
    line: int | None                     # the line it was found on (0-based), None if absent
    letters: frozenset[str] = frozenset()
    value: sp.Expr | None = None
    raw: str = ""
    # Taken from a last line like "4k = 80" whose left side is not just a name: it may be the
    # answer or an unfinished step ("3x + 5 = 20"). check_answer accepts it as the answer only
    # if its value is one the question knows (the key, a choice, a trap).
    tentative: bool = False

    @property
    def found(self) -> bool:
        return bool(self.letters) or self.value is not None


def find_answer(lines: list[str]) -> StudentAnswer:
    """The student's final answer: the last line that states one.

    Looks, from the bottom up, for an answer line ("Answer: C", "(B)", "ans = 50"); failing
    that, takes the right-hand side of the last line that ends in a number ("P = 50")."""
    for index in range(len(lines) - 1, -1, -1):
        text = lines[index].strip()
        if not text:
            continue
        match = _ANSWER_LINE.match(text)
        body = match.group(1) if match else text
        if _LETTERS.match(body):
            return StudentAnswer(line=index, letters=frozenset(
                m.upper() for m in _LETTER.findall(body)), raw=body)
        if match:
            rhs = body.split("=")[-1]
            value = to_number(rhs)
            if value is not None:
                return StudentAnswer(line=index, value=value, raw=rhs.strip())
            # "Answer: C (50)" or "Answer: 50 (C)"
            letter = re.search(r"\(([A-Ea-e])\)|^([A-Ea-e])\b", body)
            if letter:
                return StudentAnswer(line=index, letters=frozenset(
                    {(letter.group(1) or letter.group(2)).upper()}), raw=body)
        break
    # v0.22.1 (docs/55 R5): "the greatest integer is 6", "the larger angle is 135 degrees". Only a value
    # the question knows counts (tentative), so a sentence that merely mentions a number is never an answer.
    for index in range(len(lines) - 1, -1, -1):
        text = lines[index].strip()
        if not text:
            continue
        phrase = _IS_VALUE.search(text)
        if phrase and "=" not in text:
            value = to_number(phrase.group(1))
            if value is not None:
                return StudentAnswer(line=index, value=value, raw=phrase.group(1).strip(), tentative=True)
        break
    # No answer line: the last line's right-hand side, if it is a number. When the left side
    # names a quantity ("P = 50", "cos A = 4/5", "60 × 4 = 240") it is the answer; otherwise
    # ("4k = 80", "3x + 5 = 20") it is only tentative.
    for index in range(len(lines) - 1, -1, -1):
        text = lines[index].strip()
        if not text:
            continue
        if "≈" in text or "\\approx" in text:
            # "P = 5/12 ≈ 0.4167" or "≈ 0.4167": the exact value when it is written, else the rounded one
            parts = re.split(r"≈|\\approx", text)
            exact, approx = parts[0], parts[-1]
            value = to_number(exact.split("=")[-1]) if "=" in exact else None
            raw = exact.split("=")[-1].strip() if value is not None else approx.strip()
            value = value if value is not None else to_number(approx)
            if value is not None:
                left = exact.split("=")[0] if "=" in exact else ""
                return StudentAnswer(line=index, value=value, raw=raw,
                                     tentative=not (left.strip() and _NAMES_A_QUANTITY.match(left)))
        if "=" in text:
            value = to_number(text.split("=")[-1])
            if value is not None:
                left = text.split("=")[0]
                if not left.strip():
                    # "= 12" ends a chain: what it equals is the chain's first line ("g(-2) = ..." names a
                    # quantity; a bare calculation "(-2)^2 - 3(-2)" is its own quantity)
                    k = index - 1
                    while k >= 0 and lines[k].strip().startswith("="):
                        k -= 1
                    head = lines[k].strip() if k >= 0 else ""
                    left = head.split("=")[0] if "=" in head else (head if head and not re.search(
                        r"[A-Za-z]", head) else "")
                return StudentAnswer(line=index, value=value, raw=text.split("=")[-1].strip(),
                                     tentative=not (left.strip() and _NAMES_A_QUANTITY.match(left)))
        break
    return StudentAnswer(line=None)


@dataclass(frozen=True)
class AnswerCheck:
    status: str            # "correct" | "incorrect" | "no_answer" | "no_key"
    student: StudentAnswer
    matched_trap: int | None = None      # index into question.traps
    detail: str = ""


def check_answer(question: Question, student: StudentAnswer) -> AnswerCheck:
    """Compare the student's final answer with the key, and name the trap it fell into."""
    if not student.found or (student.tentative and not _known_value(question, student.value)):
        return AnswerCheck("no_answer", student, detail="No final answer found in the working.")
    letters = set(student.letters)
    value = student.value
    # A value given for a multiple-choice question counts as the choice with that value
    if value is not None and question.choices and not letters:
        for letter, text in question.choices.items():
            choice_value = to_number(text)
            if choice_value is not None and same_value(value, choice_value, question.tolerance):
                letters = {letter}
                break
    correct_letters = question.correct_choices
    if correct_letters:
        if not letters:
            return AnswerCheck("incorrect", student,
                               matched_trap=_trap_for(question, None, value),
                               detail=f"{student.raw} is not one of the answer choices.")
        ok = letters == correct_letters
        detail = "" if ok else (f"You chose {', '.join(sorted(letters))}; the answer is "
                                f"{question.display_answer()}.")
        return AnswerCheck("correct" if ok else "incorrect", student,
                           matched_trap=None if ok else _trap_for(question, letters, value),
                           detail=detail)
    key = to_number(question.correct_value or "")
    if key is None:
        return AnswerCheck("no_key", student, detail="The cartridge has no numeric key.")
    accepted = [key] + [n for n in (to_number(a) for a in question.answer.get("accept", []))
                        if n is not None]
    if value is None:
        return AnswerCheck("incorrect", student, detail="The answer should be a number.")
    ok = any(same_value(value, k, question.tolerance) for k in accepted)
    return AnswerCheck("correct" if ok else "incorrect", student,
                       matched_trap=None if ok else _trap_for(question, None, value),
                       detail="" if ok else f"Your answer is {student.raw}; the answer is "
                                            f"{question.display_answer()}.")


def _known_value(question: Question, value: sp.Expr | None) -> bool:
    """The value is the key, an accepted form, a choice's value or a trap's answer."""
    if value is None:
        return False
    known = [question.correct_value, *question.answer.get("accept", []),
             *question.choices.values(), *(t.answer for t in question.traps)]
    return any(k is not None and (n := to_number(str(k))) is not None
               and same_value(value, n, question.tolerance) for k in known)


def _trap_for(question: Question, letters: set[str] | None, value: sp.Expr | None
              ) -> int | None:
    for index, trap in enumerate(question.traps):
        if letters and trap.answer.upper() in letters and len(letters) == 1:
            return index
        trap_value = to_number(trap.answer)
        if value is not None and trap_value is not None and same_value(value, trap_value):
            return index
        # a trap written as a letter also matches the value of that choice
        if value is not None and trap.answer.upper() in question.choices:
            choice_value = to_number(question.choices[trap.answer.upper()])
            if choice_value is not None and same_value(value, choice_value):
                return index
    return None
