"""Never let an unverified LLM solution reach a student, or the cache.

The solver agent is an LLM. When the answer key is known (a Prepzy Check handoff, or a bank
question), the solution's final answer must equal it, else the reference solution is used.
Only verified solutions are written to the shared cache: an unverified wrong solution, once
cached, would be served to every later student with the same question.
"""

from __future__ import annotations

import re
from typing import Any

import sympy as sp

_FINAL = re.compile(r"(?:answer|=)\s*(?:is\s*)?\(?([A-E])\)?\b|(?:answer|=)\s*(?:is\s*)?"
                    r"(-?\d+(?:\.\d+)?(?:/\d+)?)", re.I)


def final_answer(steps: list[dict[str, Any]]) -> str | None:
    for step in reversed(steps):
        text = f"{step.get('title', '')} {step.get('explanation', '')}"
        matches = _FINAL.findall(text)
        if matches:
            letter, number = matches[-1]
            return letter.upper() or number
    return None


def agrees(steps: list[dict[str, Any]], key: str | None) -> bool:
    """Does the solution end on the key? key like 'C ($50)', 'B', '7' or '25/3'."""
    if not key:
        return False
    got = final_answer(steps)
    if got is None:
        return False
    letter = re.match(r"\s*([A-E])\b", key)
    if got.isalpha():
        return bool(letter) and got == letter.group(1)
    numbers = re.findall(r"-?\d+(?:\.\d+)?(?:/\d+)?", key.replace("$", "").replace(",", ""))
    try:
        return any(sp.nsimplify(got) == sp.nsimplify(n) for n in numbers)
    except Exception:
        return False


def guard(steps: list[dict[str, Any]], key: str | None,
          reference: list[str] | None) -> tuple[list[dict[str, Any]], bool]:
    """(solution to use, verified?)."""
    if agrees(steps, key):
        return steps, True
    if reference:
        return ([{"step_no": i + 1, "title": f"Step {i + 1}", "explanation": t}
                 for i, t in enumerate(reference)], True)
    return steps, False

# The student-facing exam tutor uses a stricter text guard than the legacy graph's
# step-list guard. It never tries to prove prose semantically; it rejects explicit answer
# claims that differ from the key and any numeric token not present in the verified record.
_NUMBER = re.compile(r"(?<![A-Za-z])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:/\d+)?%?")
_ANSWER_CLAIM = re.compile(
    r"\b(?:(?:the\s+)?(?:(?:correct|final|right)\s+)?)?(?:answer|choice|option)"
    r"\s*(?:is|=|:|should\s+be)\s*(?:option\s*)?([^.!?;\n]{1,100})",
    re.I,
)
_EQUATION = re.compile(r"(?<![A-Za-z0-9])([0-9][0-9,.\s()+*/-]*)\s*=\s*([0-9][0-9,.\s()+*/-]*)(?![A-Za-z0-9])")
_WORD_UNITS = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
               "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
               "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
               "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
               "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
               "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
               "ninety": 90}
_WORD_NUMBER = re.compile(
    r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|"
    r"thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[- ](?:one|two|three|four|"
    r"five|six|seven|eight|nine))?(?:\s+(?:hundred|thousand|million))?"
    r"(?:\s+and\s+(?:one|two|three|four|five|six|seven|eight|nine))?\b|"
    r"\b(?:hundred|thousand|million)\b", re.I)


def _num_norm(value: str) -> str:
    return value.replace(",", "").replace("%", "").strip()


def _word_number_value(raw: str) -> int | None:
    words = raw.casefold().replace("-", " ").split()
    total = 0
    current = 0
    for word in words:
        if word == "and":
            continue
        if word in _WORD_UNITS:
            current += _WORD_UNITS[word]
        elif word == "hundred":
            current = max(current, 1) * 100
        elif word == "thousand":
            total += max(current, 1) * 1000
            current = 0
        elif word == "million":
            total += max(current, 1) * 1_000_000
            current = 0
        else:
            return None
    return total + current


def _numeric_tokens(text: str) -> set[str]:
    """Return numeric literals, cardinal numbers and simple ordinals in digit form."""
    values = {_num_norm(x) for x in _NUMBER.findall(text or "")}
    for match in _WORD_NUMBER.finditer(text or ""):
        raw = match.group(0)
        # Avoid treating ordinary tutoring idioms as quantities.
        tail = (text[match.end():match.end() + 32] or "").lstrip().casefold()
        if raw.casefold() == "one" and re.match(
            r"(?:step|idea|thing|way|reason|example|question|point|time|another)\b", tail
        ):
            continue
        parsed = _word_number_value(raw)
        if parsed is not None:
            values.add(str(parsed))
    return values


def _key_choice(key: str | None) -> str | None:
    if not key:
        return None
    match = re.match(r"\s*([A-E])\s*(?:\(|$)", key, re.I)
    return match.group(1).upper() if match else None


def _same_key_value(candidate: str, key: str | None) -> bool:
    if not key:
        return False
    candidate = candidate.strip().strip(". ").strip('"\'')
    norm = lambda value: " ".join(value.casefold().strip().strip(". ").split())
    if norm(candidate) == norm(key):
        return True

    # Support single- and multi-select keys such as "B (9)" and "E, F".
    key_choices = re.findall(r"\b([A-F])\b", key.upper())
    candidate_choices = re.findall(r"\b([A-F])\b", candidate.upper())
    if key_choices and candidate_choices:
        return set(candidate_choices) == set(key_choices)
    choice = _key_choice(key)
    if choice and re.fullmatch(r"(?:option\s*)?[A-F]", candidate, re.I):
        return candidate.upper().replace("OPTION", "").strip() == choice
    if re.fullmatch(r"[-+]?\d+(?:\.\d+)?(?:/\d+)?%?", candidate):
        numbers = re.findall(r"[-+]?\d+(?:\.\d+)?(?:/\d+)?", key.replace(",", ""))
        try:
            return any(sp.nsimplify(_num_norm(candidate)) == sp.nsimplify(n) for n in numbers)
        except Exception:
            return False
    # Number-word final answers ("nine") are normalized using the same parser as prose.
    candidate_numbers = _numeric_tokens(candidate)
    key_numbers = _numeric_tokens(key)
    return bool(candidate_numbers) and candidate_numbers == key_numbers


def fallback_tutor_message(payload: dict[str, Any]) -> str:
    """A static explanation made only from the server's checked key and stored solution."""
    key = str(payload.get("correct_answer") or payload.get("answer_key") or "")
    steps = [str(x).strip() for x in payload.get("reference_solution") or [] if str(x).strip()]
    corrected = str(payload.get("corrected_step") or "").strip()
    body = ["Let's use the verified solution from this question bank."]
    if key:
        body.append(f"The verified answer is {key}.")
    if corrected and corrected not in steps:
        body.append(f"The corrected step is: {corrected}")
    if steps:
        body.append("Here is the worked solution:")
        body.extend(f"{i}. {step}" for i, step in enumerate(steps, 1))
    return "\n\n".join(body)


def guard_tutor_reply(payload: dict[str, Any], message: str,
                      final_answer_value: str | None = None) -> tuple[str, bool, str]:
    """Return (student-facing text, accepted, reason); fail closed to the stored solution.

    All numeric tokens must occur in the question, stimulus, verified solution, corrected step,
    or answer key. The student's wrong response is deliberately excluded from that allow-list.
    Any explicit final-answer claim must agree with the server-derived key. This is a conservative
    lexical guard, not a semantic verifier for every natural-language proposition.
    """
    key = str(payload.get("correct_answer") or payload.get("answer_key") or "")
    reference = payload.get("reference_solution") or []
    if not key or not reference:
        return fallback_tutor_message(payload), False, "missing_verified_key_or_solution"
    if not isinstance(message, str) or not message.strip():
        return fallback_tutor_message(payload), False, "empty_model_reply"
    if final_answer_value not in (None, "") and not _same_key_value(str(final_answer_value), key):
        return fallback_tutor_message(payload), False, "final_answer_mismatch"

    for match in _ANSWER_CLAIM.finditer(message or ""):
        claim = match.group(1).strip()
        # Keep only the compact claimed answer; explanatory text after a comma is unsafe
        # unless it exactly matches the stored key, so the default is deliberately fail-closed.
        if not _same_key_value(claim, key):
            return fallback_tutor_message(payload), False, "answer_claim_mismatch"

    # Numeric claims are constrained by the server-verified record. Include the question
    # and visible stimulus as sources for given values, but deliberately exclude the student's
    # wrong response and all distractor choices. The exact-sentence check below then prevents
    # number substitution (e.g. turning "12 members" into "12 absent members").
    question_text = str(payload.get("question") or "")
    stimulus = payload.get("stimulus") or {}
    stimulus_text = " ".join(str(v) for v in stimulus.values() if isinstance(v, (str, int, float)))
    trusted_text = " ".join([
        question_text, stimulus_text, str(payload.get("corrected_step") or ""), key,
        " ".join(str(x) for x in reference),
    ])
    trusted_numbers = _numeric_tokens(trusted_text)
    message_numbers = _numeric_tokens(message)
    unsupported = sorted(message_numbers - trusted_numbers)
    if unsupported:
        return fallback_tutor_message(payload), False, f"unsupported_number:{unsupported[0]}"

    # Numeric equations are checked for arithmetic consistency before the sentence check,
    # so a false equation using only known numbers gets a specific and actionable rejection.
    for equation in _EQUATION.finditer(message or ""):
        left, right = equation.group(1), equation.group(2)
        try:
            lhs = sp.sympify(left.replace(",", ""), evaluate=True)
            rhs = sp.sympify(right.replace(",", ""), evaluate=True)
            if lhs.is_number and rhs.is_number and sp.simplify(lhs - rhs) != 0:
                return fallback_tutor_message(payload), False, "incorrect_numeric_equation"
        except Exception:
            return fallback_tutor_message(payload), False, "unparseable_numeric_equation"

    # Numeric statements must reuse an exact number-bearing sentence from the verified
    # solution/key or question. Merely reusing a number that happens to occur in the solution
    # is not sufficient: "12 members were absent" must not pass because the source says
    # "A club has 12 members". A compact final-answer claim is separately checked above.
    sentence = re.compile(r"[^.!?\n]+(?:[.!?]|$)")
    trusted_sentences = {
        " ".join(part.casefold().strip().strip(". ").split())
        for part in sentence.findall(trusted_text) if _numeric_tokens(part)
    }
    for part in sentence.findall(message or ""):
        if not _numeric_tokens(part):
            continue
        normalized = " ".join(part.casefold().strip().strip(". ").split())
        answer_claim = _ANSWER_CLAIM.search(part)
        answer_sentence = bool(answer_claim and _same_key_value(answer_claim.group(1), key))
        if normalized not in trusted_sentences and not answer_sentence:
            return fallback_tutor_message(payload), False, "numeric_sentence_not_in_verified_solution"
    return message.strip(), True, "verified"
