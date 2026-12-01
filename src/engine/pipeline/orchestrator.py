"""The check pipeline: combine symbolic verification, the model judge and a cross-check into
one decision, with an explicit confidence and a route to human review.

Decision table (first error = earliest wrong line):

| Symbolic layer            | Judge                  | Result                                   |
|---------------------------|------------------------|------------------------------------------|
| proves line k invalid     | flags line k           | error at k, confidence 0.97              |
| proves line k invalid     | silent or later        | error at k, confidence 0.90              |
| silent                    | flags k, k unchecked   | 0.70; cross-check agreement lifts to 0.90 |
| proves line k valid       | flags line k           | conflict, 0.45 -> teacher review          |
| judge flags j < k proven  | (conceptual earlier)   | error at j, 0.60; cross-check lifts 0.88  |
| no errors, all proven     | no errors              | all correct, 0.97                        |
| no errors, some unchecked | no errors              | all correct, 0.80; cross-check -> 0.92   |

Lines read with low confidence at or before the decisive line pause the check and ask the
student to confirm the transcription first.
"""

from __future__ import annotations

import re

import sympy as sp

from engine.config import Settings
from engine.domain.models import (
    ALGEBRA_SUBJECTS,
    GOAL_SUBJECTS,
    CheckOutcome,
    CheckStatus,
    EvidenceScores,
    FirstError,
    JudgeResult,
    ParsedWorking,
    Step,
    StepFeedback,
    SymbolicStatus,
    SymbolicVerdict,
    verdict_for,
)
from engine.domain.taxonomy import STUDENT_LABELS, ErrorType
from engine.pipeline.arithmetic import PREFIX as ARITHMETIC_PREFIX
from engine.pipeline.arithmetic import audit as arithmetic_audit
from engine.pipeline.disambiguate import TYPED_CONFIDENCE, plausible_misreading
from engine.pipeline.display import restore_names, stand_in_names
from engine.pipeline.evidence import find_evidence
from engine.pipeline.explain import explain
from engine.pipeline.goal import PREFIX as GOAL_PREFIX
from engine.pipeline.goal import track as track_goal
from engine.pipeline.judge import StepJudge
from engine.pipeline.notation import question_maths
from engine.pipeline.verifier import (
    CHAIN_PREFIX,
    EXTRANEOUS_PREFIX,
    PROVEN_CALCULATION_MSG,
    chain_audit,
    verify_working,
)
from engine.providers.base import ProviderError, UsageLog
from engine.version import versions

GENERIC_HINT = "Compare this line with the one above it. What changed, and is that change allowed?"


# One record per judge / cross-check / marking call (shared with the readers since 1.0.24)
PipelineUsage = UsageLog


def _opening_is_working(text: str | None) -> bool:
    """The opening line is written working (an equation, formula or reaction), not prose."""
    from engine.pipeline.latex import looks_like_prose

    if not text or text.lstrip().startswith("?"):
        return False
    return not looks_like_prose(re.sub(r"\\[A-Za-z]+", "", text))


def _first_symbolic_error(verdicts: list[SymbolicVerdict]) -> SymbolicVerdict | None:
    wrong = [v for v in verdicts if v.status == SymbolicStatus.NOT_EQUIVALENT]
    # On the same line, prefer the line-to-line verdict (it classifies the slip: sign,
    # arithmetic...) over the question-level one, which only knows the line broke the task.
    return min(wrong, key=lambda v: (v.to_index, v.detail.startswith(GOAL_PREFIX),
                                     v.from_index)) if wrong else None


def _is_complex_task(question: str | None) -> bool:
    from engine.pipeline.topics import extract as extract_topic

    task = extract_topic(question) if question else None
    return task is not None and task.kind.startswith("complex")


def _imaginary_unit(text: str | None) -> str | None:
    return re.sub(r"(?<![A-Za-z_])i(?![A-Za-z_])", "IMAG", text) if text else text


_POWER_OF_I = re.compile(r"(?<![A-Za-z_])i\s*\^\s*\(?\d")


_COMPLEX_NUMBER = re.compile(r"\d\s*[+-]\s*\d*\s*i\b(?![A-Za-z_])")


def _uses_complex_numbers(working: ParsedWorking) -> bool:
    """i² (or i³, i⁴ …) in the working, or a number like 2 − 3i in the question: i is the
    imaginary unit even when the question does not say "complex" (1.0.18; "(2 + 3i)/13" was
    checked with i as an unknown)."""
    return (any(_POWER_OF_I.search(s.sympy or s.latex or "") for s in working.steps)
            or bool(_COMPLEX_NUMBER.search(working.question_text or "")))


def _is_molar_mass_line(text: str) -> bool:
    lowered = text.lower()
    return bool(re.search(r"\bm\s*\(", lowered)) or "molar mass" in lowered


def _apply_question_conventions(working: ParsedWorking, subject: str) -> ParsedWorking:
    """Apply only explicit, question-grounded notation conventions before symbolic parsing.

    Bare trig arguments are converted to radians only when the question says degrees. Bare
    `log` is converted to base 10 only for an explicit base-10 question.
    We do not globally redefine log or trigonometric notation.
    """
    question = (working.question_text or "").lower()
    degree_mode = bool(re.search(r"\bdegrees?\b|°", question))
    base10_mode = bool(re.search(r"\bbase\s*[- ]?10\b", question))
    if not degree_mode and not base10_mode:
        return working
    steps: list[Step] = []
    for step in working.steps:
        text = step.sympy or step.latex
        if not text:
            steps.append(step)
            continue
        if degree_mode:
            # sin 30, sin(30), cos 60 -> explicit radian arguments; skip already marked units.
            text = re.sub(r"\b(sin|cos|tan|cot|sec|csc)\s*\(\s*(\d+(?:\.\d+)?)\s*\)",
                          r"\1((\2*pi/180))", text, flags=re.I)
            text = re.sub(r"\b(sin|cos|tan|cot|sec|csc)\s+(\d+(?:\.\d+)?)(?!\s*(?:°|deg))",
                          r"\1((\2*pi/180))", text, flags=re.I)
        if base10_mode:
            text = re.sub(r"\blog10\s*\(([^()]*)\)", r"log(\1,10)", text, flags=re.I)
            text = re.sub(r"\blog\s*\(([^(),]+)\)", r"log(\1,10)", text, flags=re.I)
            # log(0.001, 10) as an exact fraction: from the decimal, SymPy gets 6.9077…/log(10),
            # not 3, and "pH = −log(0.001) → pH = 3" was called wrong (1.0.17)
            text = re.sub(r"\blog\((\d*\.\d+),10\)",
                          lambda m: f"log({sp.Rational(m.group(1))},10)", text)
        steps.append(step.model_copy(update={"sympy": text}))
    return working.model_copy(update={"steps": steps})


# Whole-question goal tracking (solving the question itself) in a worker thread's child process.
GOAL_TIME_LIMIT_SECONDS = 8.0


def _goal_analysis_worker_safe(text: str) -> bool:
    """Avoid unbounded high-level SymPy work on worker threads for compact exotic inputs."""
    has_advanced_function = bool(re.search(
        r"\b(?:sqrt|root|log|log10|ln|sin|cos|tan|cot|sec|csc|exp|factorial|binomial|ff|"
        r"integrate|limit|derivative|integral)\s*\(", text, re.I))
    has_expensive_task = bool(re.search(r"\b(?:integrate|integration|limit)\b", text, re.I))
    has_large_power = bool(re.search(r"\^\s*(?:1[3-9]|[2-9]\d|\d{3,})\b", text))
    operators = len(re.findall(r"[+\-*/^=<>]", text))
    return (len(text) <= 1800 and operators <= 65 and not has_advanced_function
            and not has_large_power and not has_expensive_task)


_CJK = re.compile(r"[\u3000-\u303f\u4e00-\u9fff\uff00-\uffef]")
_GLUED = re.compile(r"\^\d{2,}|\d\s+\d|=\s*$|/\s*$")


_INSTRUCTIONS = {"solve", "simplify", "expand", "factorise", "factorize", "find", "evaluate",
                 "differentiate", "integrate", "calculate", "work", "out", "show", "prove",
                 "the", "and", "for", "value", "of"}


def _worded_question(question: str | None) -> bool:
    """More than a one-line instruction around the maths ("Examine whether the function f given
    by … is continuous at x = 0"), so reading the question is itself an interpretation."""
    if not question:
        return False
    words = [w for w in re.findall(r"[A-Za-z]{3,}", re.sub(r"\\[A-Za-z]+", " ", question))
             if w.lower() not in _INSTRUCTIONS and w.lower() not in ("sin", "cos", "tan", "log")]
    return bool(_CJK.search(question)) or len(words) >= 3


def _word_problem(question: str | None) -> bool:
    """A question told in words (or in a script the parser does not read), where context such
    as "a length" or "the price falls" can rule out a root or change what a line means."""
    if not question:
        return False
    return bool(_CJK.search(question)) or len(re.findall(r"[A-Za-z]{3,}", question)) >= 8


def _line_number(text: str) -> sp.Expr | None:
    """The number a line ends on ("a - b = 14.68 - 26.25" -> -11.57), or None."""
    from engine.pipeline.verifier import UnsafeExpressionError, parse_line

    try:
        line = parse_line(text)
    except (UnsafeExpressionError, ValueError, TypeError, IndexError, SyntaxError):
        return None
    value = line.rhs if line.kind == "eq" and line.rhs is not None else (
        line.expr if line.kind == "expr" else None)
    if value is None or value.free_symbols or not value.is_number:
        return None
    return value


def _size_of_negative(before: str, after: str) -> bool:
    """The line before ends on a negative number and the next one is exactly its size."""
    first, second = _line_number(before), _line_number(after)
    if first is None or second is None:
        return False
    try:
        return bool(first < 0) and abs(float(first + second)) < 1e-9
    except TypeError:
        return False


def _interpretation_doubt(error_index: int | None, sym_error: SymbolicVerdict | None,
                          working: ParsedWorking,
                          symbolic: list[SymbolicVerdict] | None = None) -> str | None:
    """Why a proven error still rests on an interpretation, or None when it does not."""
    if error_index is None or sym_error is None or sym_error.to_index != error_index:
        return None
    if sym_error.detail.startswith("formula: the formula is"):
        return None                       # a wrong formula involves no reading of the question
    # The same line also wrong against the line before: judge by that proof, not the question
    line_proof = next((v for v in symbolic or [] if v.to_index == error_index
                       and v.from_index >= 0 and v.status == SymbolicStatus.NOT_EQUIVALENT
                       and not v.detail.startswith("goal: ")), None)
    if line_proof is not None and sym_error.from_index < 0:
        sym_error = line_proof
    detail = sym_error.detail or ""
    if (sym_error.from_index < 0 and detail == "does not follow from the question"
            and _worded_question(working.question_text)):
        # Not a mis-copy of the question (that is "does not match the question"): the reading
        # of the question decides it ("x = 0" for "is f continuous at x = 0?")
        return "a first line judged against the question's reading; teacher review"
    if sym_error.from_index < 0 and _word_problem(working.question_text):
        return "the error is against a word problem's reading of the question; teacher review"
    if _word_problem(working.question_text) and (
            "also a solution" in detail or "missing case" in detail or "keeps only" in detail):
        return "a dropped root may be ruled out by the question's context; teacher review"
    lines = {s.index: (s.sympy or s.latex or "") for s in working.steps}
    from engine.pipeline.arithmetic import _split_statements
    from engine.pipeline.verifier import _solved

    for index in (error_index, sym_error.from_index):
        text = lines.get(index, "")
        if text and (_GLUED.search(text) or len(_split_statements(text)) > 1):
            return f"line {index + 1} may be two lines read as one; teacher review"
    if _word_problem(working.question_text) and sym_error.from_index >= 0:
        before, after = _solved(lines.get(sym_error.from_index, "")), _solved(
            lines.get(error_index, ""))
        if (before is not None and after is not None and after.values
                and after.values < before.values):
            return "a dropped root may be ruled out by the question's context; teacher review"
    if _word_problem(working.question_text) and sym_error.from_index >= 0 and _size_of_negative(
            lines.get(sym_error.from_index, ""), lines.get(error_index, "")):
        # 1.0.29 (ScratchMath development set): "14.68 − 26.25" then "= 11.57" for "how far
        # apart are they?": a word problem's difference is often meant as a size, not a sign
        return (f"line {error_index + 1} is the size of a negative result; the question may ask "
                "for a difference; teacher review")
    # 1.0.21, from released false alarms on the ScratchMath development set (not the holdout):
    step = next((s for s in working.steps if s.index == error_index), None)
    texts = [t for t in (lines.get(error_index, ""), step.latex if step else "") if t]
    if any(_OPERATOR_START.match(t) for t in texts):
        # column working: "+23 = 29" adds to a number written on an earlier line, or not at all
        return (f"line {error_index + 1} starts with an operator, so the number it works on is "
                "not on the line; teacher review")
    if any(_improper_mixed(t) for t in texts):
        return (f"line {error_index + 1} has a whole number written next to a fraction (a "
                "mixed number or a product?); teacher review")
    if any(_DIVIDED_PRODUCT.search(t) for t in texts):
        # "8√15 / 2√3" or "a / 16(m − n)⁶": divided by the whole product, or by 16 and then
        # multiplied? Students mean the first; the parser reads the second
        return (f"line {error_index + 1} divides by a number written next to a bracket or "
                "letter, which can be read two ways; teacher review")
    previous = lines.get(sym_error.from_index, "") if sym_error.from_index >= 0 else ""
    if any(t.lstrip().startswith("=") for t in texts) and _UNIT_FACT.match(previous):
        # "1 m = 10 dm" then "= 0.8": a new converted value, not a continuation of the fact
        return (f"line {error_index + 1} follows a unit conversion fact, not a calculation; "
                "teacher review")
    return None


_DIVIDED_PRODUCT = re.compile(r"/\s*\d+(?:\.\d+)?\s*(?:\(|[A-Za-z])")
_OPERATOR_START = re.compile(r"^\s*(?:[+×÷*/]|\\times|\\div|\\cdot)\s*\d")
_UNIT_FACT = re.compile(r"^\s*1\s*[A-Za-z]{1,4}\s*=\s*\d+(?:\.\d+)?\s*[A-Za-z]{1,4}\s*$")
_MIXED_SYMPY = re.compile(r"\d\s*\(\(\s*(\d+)\s*\)\s*/\s*\(\s*(\d+)\s*\)\)")
_MIXED_LATEX = re.compile(r"\d\s*\\[dt]?frac\s*\{\s*(\d+)\s*\}\s*\{\s*(\d+)\s*\}")


def _improper_mixed(text: str) -> bool:
    """'3 12/6' as written: a mixed number with an improper fraction, or 3 × 12/6? Proper
    fractions after a whole number are read as mixed numbers already."""
    return any(int(m.group(1)) >= int(m.group(2)) > 0
               for pattern in (_MIXED_SYMPY, _MIXED_LATEX) for m in pattern.finditer(text))


def _written_answer(working: ParsedWorking) -> bool:
    """Mostly sentences rather than working: a written (theory) answer."""
    from engine.pipeline.latex import looks_like_prose

    lines = [s.sympy or s.latex or "" for s in working.steps]
    lines = [t for t in lines if t.strip()]
    if not lines:
        return False
    prose = sum(1 for t in lines if looks_like_prose(re.sub(r"\\[A-Za-z]+", "", t))
                and len(re.findall(r"[A-Za-z]{3,}", t)) >= 4)
    return prose / len(lines) >= 0.5


def _machine_readable(working: ParsedWorking, index: int) -> bool:
    from engine.pipeline.verifier import UnsafeExpressionError, parse_line

    step = next((s for s in working.steps if s.index == index), None)
    text = (step.sympy or "") if step else ""
    if not text or "\\" in text:
        return False
    try:
        parse_line(text)
        return True
    except (UnsafeExpressionError, ValueError, TypeError, IndexError, SyntaxError):
        return False


def _segmentation_score(working: ParsedWorking, steps: list[Step]) -> float | None:
    if not steps:
        return None
    from engine.pipeline.arithmetic import _split_statements

    doubtful = sum(1 for s in steps if (s.sympy or "") and (
        _GLUED.search(s.sympy or "") or len(_split_statements(s.sympy or "")) > 1))
    return round(1 - doubtful / len(steps), 3)


def _clarification(doubt: str, error_index: int | None) -> str:
    """What to ask the student when a result is held for a reading doubt."""
    line = (error_index or 0) + 1
    if "two lines read as one" in doubt:
        return (f"Line {line} looks like two steps written together. Is it one step or two? "
                "If two, put each on its own line and check again.")
    if "dropped root" in doubt:
        return (f"On line {line} one solution was left out. If the question rules it out (for "
                "example, a length cannot be negative), write that reason next to it.")
    return (f"We are not sure we read the question the way you did. Check that line {line} "
            "matches what the question asks; a teacher will confirm.")


def _statement_audit(steps: list[Step]) -> list[SymbolicVerdict]:
    from engine.pipeline.latex import latex_statements, number_claims

    verdicts: list[SymbolicVerdict] = []
    for step in steps:
        source = step.latex or ""
        readable = step.sympy and "\\" not in step.sympy
        if readable or "=" not in source:
            continue
        # Whole statements first; then the number = number claims of a line that could not be
        # read as a whole because of a word or a remark (1.0.27). One mistake per line.
        found = None
        for statement in [*latex_statements(source), *number_claims(source)]:
            found = next(iter(arithmetic_audit([step.model_copy(update={"sympy": statement})])),
                         None)
            if found is not None:
                verdicts.append(found)
                break
    return verdicts


MISSING_CONSTANT_NOTE = ("Remember + C: an indefinite integral has a constant of integration, "
                         "and examiners usually take a mark off without it.")


def _missing_constant(working: ParsedWorking) -> bool:
    """The question asks for an indefinite integral and the last line has no constant."""
    from engine.pipeline.goal import extract_task

    task = extract_task(working.question_text)
    if task is None or task.kind != "integrate" or not working.steps:
        return False
    last = max(working.steps, key=lambda s: s.index)
    text = (last.sympy or last.latex or "").split("=")[-1]
    return "Integral" not in text and not re.search(r"\b(?:C|c|K|k|C_?1|A)\b", text)


def _first_judged_error(result: JudgeResult) -> int | None:
    # An uncertain verdict is neither evidence of correctness nor evidence of an error.
    wrong = sorted(s.index for s in result.steps if not s.uncertain and not s.correct)
    return wrong[0] if wrong else None


class CheckPipeline:
    def __init__(self, settings: Settings, judge: StepJudge,
                 crosscheck: StepJudge | None = None) -> None:
        self._settings = settings
        self._judge = judge
        self._crosscheck = crosscheck

    def run(self, working: ParsedWorking, *, subject: str = "mathematics", board: str = "SAT"
            ) -> tuple[CheckOutcome, PipelineUsage]:
        usage = PipelineUsage()
        trace: list[str] = []

        low_read = [s.index for s in working.steps
                    if s.read_confidence < self._settings.read_confirm_threshold]

        if subject in ALGEBRA_SUBJECTS and (_is_complex_task(working.question_text)
                                            or _uses_complex_numbers(working)):
            # In a complex-numbers question, i means the square root of -1 on every line
            working = working.model_copy(update={"steps": [
                s.model_copy(update={"sympy": _imaginary_unit(s.sympy or s.latex)})
                for s in working.steps]})
            question_for_lines = _imaginary_unit(working.question_text)
        else:
            question_for_lines = working.question_text
        working = _apply_question_conventions(working, subject)
        symbolic = verify_working(working.steps, question_for_lines)
        if subject in GOAL_SUBJECTS:
            # Goal tracking contains higher-level SymPy solving beyond the adjacent-line guard.
            # In worker threads, route unusually large inputs away from this heuristic rather
            # than risk an unbounded solve. The adjacent-line checker and AI judge still run.
            goal_text = " ".join([working.question_text or ""] + [
                step.sympy or step.latex or "" for step in working.steps])
            goal_is_bounded = _goal_analysis_worker_safe(goal_text)
            if goal_is_bounded:
                symbolic.extend(track_goal(working.steps, working.question_text).verdicts)
            else:
                # Functions, calculus or large powers (most Class 11-12 questions): run the goal
                # tracker in a warm, killable child rather than skipping it (skipping sent
                # correct trig/calculus answers to review). This applies on the main thread too:
                # goal tracking has no signal timer of its own, so the inline runner and the
                # benchmark could hang on one expression (external review of 1.0.13).
                from engine.pipeline.isolation import IsolationError, run_isolated

                try:
                    found = run_isolated(
                        "goal", ([s.model_dump(mode="json") for s in working.steps],
                                 working.question_text), timeout=GOAL_TIME_LIMIT_SECONDS)
                    symbolic.extend(SymbolicVerdict.model_validate(v) for v in found)
                except IsolationError:
                    trace.append("goal tracker stopped: exceeded its isolated time budget; "
                                 "judge/review fallback retained")
        # Every number-only line must be true, in any subject ("3 × 14 = 44" is wrong anywhere,
        # "₹500 + ₹300 = ₹900" in economics, "75:25 = 4:1" in a genetics ratio).
        symbolic.extend(arithmetic_audit(working.steps))
        # A line the converter could not read as one statement may hold several ("x = … = 8,
        # \\quad y = … = 3"): each statement's own arithmetic is still checked (1.0.19)
        symbolic.extend(_statement_audit(working.steps))
        if subject in ALGEBRA_SUBJECTS:
            # The parts of one line must agree with each other, not only with the line before
            symbolic.extend(chain_audit(working.steps))
        verdicts_by_line: dict[int, list[SymbolicVerdict]] = {}
        for verdict in symbolic:
            verdicts_by_line.setdefault(verdict.to_index, []).append(verdict)
        # A line is proven valid when some check proves it and none refutes it. "Could not
        # check" (UNKNOWN) is not evidence against a line, so it does not undo a proof.
        proven_valid = {index for index, group in verdicts_by_line.items()
                        if any(v.status == SymbolicStatus.EQUIVALENT for v in group)
                        and not any(v.status == SymbolicStatus.NOT_EQUIVALENT for v in group)}
        # A correct calculation is not an answer to the question (1.0.18): when the last line's
        # only proof is that its own arithmetic is right ("2 × 6 = 12" for a counting question,
        # "90 = 2 × 5 × 3 × 3" for "is 90 a perfect square?"), nothing ties it to what was
        # asked, so the judge (or a teacher) still decides. It can still never be called wrong.
        if working.steps:
            last = max(s.index for s in working.steps)
            proofs = [v for v in verdicts_by_line.get(last, [])
                      if v.status == SymbolicStatus.EQUIVALENT]
            if proofs and all(v.detail == PROVEN_CALCULATION_MSG for v in proofs):
                proven_valid.discard(last)
        q_context = (working.question_text or "").lower()
        context_sensitive = (bool(re.search(r"\b(?:approx(?:imate|imation)?|round(?:ed|ing)?|"
                                               r"degrees?|base\s*10|pi|π|length|width|height|"
                                               r"side|hypotenuse|radius|diameter|distance|mass|"
                                               r"volume|area|perimeter)\b", q_context)))
        soft_goal_errors = [v for v in symbolic
                            if context_sensitive
                            and v.status == SymbolicStatus.NOT_EQUIVALENT
                            and v.detail.startswith(GOAL_PREFIX)]
        hard_symbolic = [v for v in symbolic if v not in soft_goal_errors]
        sym_error = _first_symbolic_error(hard_symbolic)
        trace.append(f"symbolic: {len(symbolic)} transitions, {len(proven_valid)} proven valid, "
                     f"first invalid={sym_error.to_index if sym_error else None}")

        # The AI judge is only needed where the deterministic engines leave a deciding line
        # unsettled. When every line up to the decisive one is proven (valid, or the proven
        # error), the result is final without it: faster, cheaper, and nothing to second-guess.
        decisive_line = sym_error.to_index if sym_error else None
        deciding_lines = [s.index for s in working.steps
                          if decisive_line is None or s.index <= decisive_line]
        settled_lines = set(proven_valid) | ({decisive_line} if decisive_line is not None
                                             else set())
        engine_settled = bool(deciding_lines) and all(i in settled_lines for i in deciding_lines)
        # 1.0.19: internally consistent is not the same as correct. For a worded question, "all
        # correct" from the engine alone needs something tying the working to the question (a
        # goal or first-line check, the question's values in a formula); otherwise the judge
        # (or a teacher) decides. "1397 + 1397 = 2794" for "1397 × 1397" was released as
        # correct. Errors the engine proves are unaffected.
        anchored = any(v.status == SymbolicStatus.EQUIVALENT
                       and (v.from_index < 0 or v.detail.startswith(GOAL_PREFIX))
                       and v.detail not in (PROVEN_CALCULATION_MSG,) for v in symbolic)
        if (engine_settled and sym_error is None and not anchored
                and _worded_question(working.question_text)):
            engine_settled = False
            trace.append("release gate: consistent working, but nothing ties it to the "
                         "question; the judge decides")
        judged: JudgeResult | None = None
        if engine_settled:
            trace.append("judge skipped: every deciding line settled by the engines")
        else:
            try:
                judged, judge_usage = self._judge.judge(working, subject=subject, board=board)
                judge_usage.role = judge_usage.role or "judge"
                usage.calls.append(judge_usage)
            except ProviderError as exc:
                trace.append(f"judge unavailable: {exc}")
                # A missing judge is an infrastructure failure, not a low-confidence answer.
                # Do not turn provider downtime into a teacher-review ticket or a guessed result.
                # check_service converts this to verification_provider_unavailable for the UI.
                raise ProviderError("verification judge is temporarily unavailable") from exc
        judge_first = _first_judged_error(judged) if judged else None
        trace.append(f"judge first error={judge_first}")

        if engine_settled:
            # Proven by the engines line by line: the strongest evidence there is
            error_index = decisive_line
            confidence, needs_crosscheck = 0.97, False
            trace.append("rule: every deciding line proven by the deterministic engines")
        else:
            error_index, confidence, needs_crosscheck = self._decide(
                sym_error, judge_first, proven_valid, judged is not None, symbolic, trace)

        goal_only_review = False
        if soft_goal_errors and sym_error is None:
            goal_index = min(v.to_index for v in soft_goal_errors)
            if judge_first != goal_index:
                # The question parser may have missed a domain restriction, rounding or
                # convention. A goal-only negative verdict is provisional unless a judge flags
                # the same first line. Do not convert silence into proof of student error.
                error_index = None
                confidence = min(confidence, 0.4)
                needs_crosscheck = False
                goal_only_review = True
                trace.append("release safety: question-level finding not independently confirmed; "
                             "no student error asserted")

        if needs_crosscheck and self._crosscheck is not None:
            try:
                second, second_usage = self._crosscheck.judge(working, subject=subject,
                                                              board=board)
                second_usage.role = second_usage.role or "crosscheck"
                usage.calls.append(second_usage)
                second_usable = second.complete and not any(v.uncertain for v in second.steps)
                agrees = second_usable and _first_judged_error(second) == error_index
                trace.append(f"cross-check first error={_first_judged_error(second)}, "
                             f"complete={second.complete}, agrees={agrees}")
                if agrees:
                    confidence = 0.92 if error_index is None else max(confidence + 0.2, 0.88)
                else:
                    confidence = min(confidence, 0.4)
            except ProviderError as exc:
                trace.append(f"cross-check failed: {exc}")

        decisive = error_index if error_index is not None else max(
            (s.index for s in working.steps), default=0)
        to_confirm = [i for i in low_read if i <= decisive]
        # Ask before blaming: if the line about to be marked wrong could be a misreading of a
        # look-alike symbol, and that reading would be correct, ask which the student wrote.
        reading_choices: dict[int, list[str]] = {}
        # Readers disagreed on what a line says: the student picks before anything is checked
        for step in working.steps:
            if len(step.alternatives) >= 2 and step.index in to_confirm:
                reading_choices[step.index] = step.alternatives[:3]
        # The line in doubt: the first proven error, or else the first line that could not be
        # checked at all (an unreadable "x2" is often a misread x²)
        doubtful = sym_error or next((v for v in sorted(symbolic, key=lambda v: v.to_index)
                                      if v.status == SymbolicStatus.UNKNOWN), None)
        if doubtful is not None:
            by_index = {s.index: s for s in working.steps}
            wrong = by_index.get(doubtful.to_index)
            if wrong is not None and wrong.sympy and wrong.read_confidence < TYPED_CONFIDENCE:
                ordered = sorted(i for i, s in by_index.items() if s.sympy)
                position = ordered.index(wrong.index)
                previous = by_index[ordered[position - 1]].sympy if position > 0 else None
                following = by_index[ordered[position + 1]].sympy \
                    if position + 1 < len(ordered) else None
                alternative = plausible_misreading(previous, wrong.sympy, following,
                                                   wrong.read_confidence)
                if alternative is not None and wrong.index not in reading_choices:
                    reading_choices[wrong.index] = [wrong.sympy, alternative]
                    if wrong.index not in to_confirm:
                        to_confirm.append(wrong.index)
                    trace.append(f"line {wrong.index} may be a misreading of '{alternative}': "
                                 "asking the student before marking it wrong")

        first_error = self._build_first_error(working, error_index, sym_error, judged)
        if first_error is not None and sym_error is not None \
                and sym_error.to_index == first_error.step_index:
            first_error.evidence = restore_names(
                self._evidence(working, sym_error),
                stand_in_names([t for s in working.steps for t in (s.sympy or "", s.latex or "")]))
        judged_by_index = {v.index: v for v in judged.steps} if judged else {}
        steps_feedback = []
        for step in sorted(working.steps, key=lambda s: s.index):
            if error_index is not None and step.index > error_index:
                continue
            line_verdict = judged_by_index.get(step.index)
            uncertain = line_verdict is None or line_verdict.uncertain
            if error_index is not None and step.index < error_index:
                # Earlier steps can be shown as correct when proved by the symbolic verifier or
                # explicitly judged correct. Otherwise show uncertainty, not an invented pass.
                established = step.index in proven_valid or (line_verdict is not None
                                                              and line_verdict.correct
                                                              and not line_verdict.uncertain)
                uncertain = not established
                correct = established
            elif error_index is not None and step.index == error_index:
                uncertain = False
                correct = False
            else:
                uncertain = line_verdict is None or line_verdict.uncertain
                correct = bool(line_verdict and line_verdict.correct
                               and not line_verdict.uncertain)
                if step.index in proven_valid and not uncertain:
                    correct = True
            steps_feedback.append(StepFeedback(index=step.index, correct=correct,
                                               machine_checked=step.index in proven_valid,
                                               uncertain=uncertain))

        marks = None  # examiner marking was removed from this reference

        # Release gate. The judge must be complete and certain about the lines that DECIDE the
        # result: every line up to the first error (all lines if none), except lines the maths
        # engine has already settled (proven valid, or the proven error itself). Lines after the
        # error, and lines with a proof, cannot change the verdict, so the judge's doubt about
        # them must not send a proven result to a teacher.
        settled = set(proven_valid)
        if sym_error is not None and error_index == sym_error.to_index:
            settled.add(sym_error.to_index)
        last_deciding = error_index if error_index is not None else max(
            (s.index for s in working.steps), default=-1)
        deciding = [s.index for s in working.steps
                    if s.index <= last_deciding and s.index not in settled]
        if judged is None:
            judge_unresolved = bool(deciding)
        else:
            by_line = {v.index: v for v in judged.steps}
            judge_unresolved = any(i not in by_line or by_line[i].uncertain for i in deciding)
            if judge_unresolved:
                missing = [i for i in deciding if i not in by_line or by_line[i].uncertain]
                trace.append(f"judge uncertain or silent on deciding lines {missing}")
            # "First wrong step" is a claim about every earlier line. If the judge passed a line
            # the engine proved wrong, its "correct" on earlier unchecked lines is not evidence:
            # the real first mistake may be one of them (often a prose step the engine cannot
            # read). Release only when the engine itself settled every earlier line.
            judge_missed_proof = (sym_error is not None and error_index == sym_error.to_index
                                  and judge_first != sym_error.to_index)
            # The opening line ("a = F/m", "a_n = a + (n - 1)d", "H2 + O2 -> H2O") has nothing
            # before it to be proved from; when it is working, it is the method, not an unread
            # step.
            # A prose opening line stays in: planted and real errors hide in prose.
            first = min(working.steps, key=lambda s: s.index, default=None)
            opening = first.sympy or first.latex if first is not None else None
            unanchored = ({first.index} if first is not None and _opening_is_working(opening)
                          else set())
            unproven_before = [i for i in deciding if i not in unanchored]
            if (judge_missed_proof and sym_error is not None and unproven_before
                    and not judge_unresolved):
                judge_unresolved = True
                trace.append(f"judge passed proven error line {sym_error.to_index}; its verdicts "
                             f"on unchecked earlier lines {unproven_before} cannot settle them")
        clarification: str | None = None
        judge_only_unread = (error_index is not None and sym_error is None
                             and not _machine_readable(working, error_index))
        written = _written_answer(working)
        if to_confirm:
            status = CheckStatus.NEEDS_READING_CONFIRMATION
        elif written and not self._settings.written_answer_auto_release:
            status = CheckStatus.NEEDS_REVIEW
            trace.append("release gate: a written answer; teacher-assisted until the written-"
                         "answer benchmark meets its gate")
            clarification = ("This is a written answer. A teacher checks written answers, so "
                             "your result will come from them.")
        elif goal_only_review:
            status = CheckStatus.NEEDS_REVIEW
            trace.append("release gate: contextual maths interpretation requires review")
        elif (doubt := _interpretation_doubt(error_index, sym_error, working,
                                             hard_symbolic)) is not None:
            # 1.0.18: an uncertain reading of the question or of the lines must never become a
            # confident "you are wrong" (external review of 1.0.17; ScratchMath false alarms)
            status = CheckStatus.NEEDS_REVIEW
            trace.append(f"release gate: {doubt}")
            clarification = _clarification(doubt, error_index)
        elif judge_only_unread:
            # 1.0.19: an error only the AI judge saw, on a line the engine could not read as
            # maths, is never released as certain: low extraction, so ask instead
            status = CheckStatus.NEEDS_REVIEW
            trace.append("release gate: judge-only error on a line not read as maths")
            clarification = (f"We could not read line {(error_index or 0) + 1} clearly as maths. "
                             "Could you type that line, or retake the photo of it?")
        elif judge_unresolved:
            # Never auto-release an incomplete or ambiguous set of line verdicts, even when a
            # numerical confidence score was lifted by a separate check.
            status = CheckStatus.NEEDS_REVIEW
            trace.append("release gate: deciding lines not settled by the maths engine or a "
                         "certain judge verdict")
        elif confidence >= self._settings.auto_release_threshold:
            status = CheckStatus.VERIFIED
        else:
            status = CheckStatus.NEEDS_REVIEW

        notes: list[str] = []
        if subject in ALGEBRA_SUBJECTS and _missing_constant(working):
            notes.append(MISSING_CONSTANT_NOTE)
        follow_through = False
        if error_index is not None:
            after = [v for v in symbolic if v.from_index >= error_index]
            follow_through = bool(after) and all(v.status == SymbolicStatus.EQUIVALENT
                                                 for v in after)
            if follow_through:
                notes.append("Every line after the mistake follows correctly from it, so fixing "
                             "that one line should fix your answer.")

        deciding_all = [s for s in working.steps if s.index <= last_deciding]
        if error_index is None:
            localisation = "none"
        elif sym_error is not None and sym_error.to_index == error_index:
            localisation = "engine_and_judge" if judge_first == error_index else "engine"
        else:
            localisation = "judge"
        evidence = EvidenceScores(
            reading=round(min((s.read_confidence for s in deciding_all), default=1.0), 3)
            if deciding_all else None,
            maths_settled=round(sum(s.index in settled for s in deciding_all)
                                / len(deciding_all), 3) if deciding_all else None,
            localisation=localisation,
            release=round(confidence, 3),
            extraction=round(sum(_machine_readable(working, s.index) for s in deciding_all)
                             / len(deciding_all), 3) if deciding_all else None,
            segmentation=_segmentation_score(working, deciding_all),
            context="question_read" if any(v.from_index < 0 and v.status
                                           == SymbolicStatus.NOT_EQUIVALENT for v in symbolic)
            else "not_used",
        )
        outcome = CheckOutcome(
            status=status,
            confidence=round(confidence, 3),
            evidence=evidence,
            all_correct=(error_index is None and status == CheckStatus.VERIFIED
                         and not judge_unresolved),
            first_error=first_error,
            steps=steps_feedback,
            lines_to_confirm=sorted(to_confirm),
            reading_choices=reading_choices,
            concept_tags=judged.concept_tags if judged else [],
            decision_trace=trace,
            marks=marks,
            follow_through=follow_through,
            notes=notes,
        )
        outcome.clarification = clarification
        outcome.verdict = verdict_for(outcome).value
        outcome.versions = versions()
        return outcome, usage

    @staticmethod
    def _decide(sym_error: SymbolicVerdict | None, judge_first: int | None,
                proven_valid: set[int], judge_ran: bool, symbolic: list[SymbolicVerdict],
                trace: list[str]) -> tuple[int | None, float, bool]:
        """Return (error index or None, confidence, whether a cross-check would help)."""
        if not judge_ran:
            if sym_error:
                trace.append("rule: symbolic error, judge unavailable")
                return sym_error.to_index, 0.8, False
            trace.append("rule: judge unavailable, nothing proven wrong")
            return None, 0.3, False

        if sym_error and judge_first == sym_error.to_index:
            trace.append("rule: symbolic and judge agree")
            return sym_error.to_index, 0.97, False
        if sym_error and (judge_first is None or judge_first > sym_error.to_index):
            trace.append("rule: symbolic proof outranks a silent judge")
            return sym_error.to_index, 0.90, False
        if judge_first is not None and judge_first in proven_valid:
            trace.append("rule: judge flags a line the symbolic layer proved valid")
            return judge_first, 0.45, True
        if sym_error and judge_first is not None and judge_first < sym_error.to_index:
            trace.append("rule: judge flags an earlier, likely conceptual, error")
            return judge_first, 0.60, True
        if judge_first is not None:
            trace.append("rule: judge-only error on an unchecked line")
            return judge_first, 0.70, True
        all_proven = bool(symbolic) and all(v.status == SymbolicStatus.EQUIVALENT
                                            for v in symbolic)
        if all_proven:
            trace.append("rule: no errors, every transition proven")
            return None, 0.97, False
        trace.append("rule: no errors found, some lines unchecked")
        return None, 0.80, True

    @staticmethod
    def _evidence(working: ParsedWorking, verdict: SymbolicVerdict) -> str | None:
        if verdict.detail.startswith(ARITHMETIC_PREFIX):
            return verdict.detail.removeprefix(ARITHMETIC_PREFIX)
        if verdict.detail.startswith(EXTRANEOUS_PREFIX):
            return verdict.detail.removeprefix(EXTRANEOUS_PREFIX)
        if verdict.detail.startswith(CHAIN_PREFIX):
            return "Within this line, " + verdict.detail.removeprefix(CHAIN_PREFIX) + "."
        if verdict.detail.startswith(GOAL_PREFIX):
            # A worked number is the strongest proof; otherwise the goal tracker's explanation
            lines = {s.index: s.sympy for s in working.steps}
            after, before = lines.get(verdict.to_index), question_maths(working.question_text)
            worked = find_evidence(before, after, "the question") if before and after else None
            return worked or verdict.detail.removeprefix(GOAL_PREFIX)
        lines = {s.index: s.sympy for s in working.steps}
        after = lines.get(verdict.to_index)
        if not after:
            return None
        if verdict.from_index < 0:
            before = question_maths(working.question_text)
            label = "the question"
        else:
            before, label = lines.get(verdict.from_index), "the line before"
        return find_evidence(before, after, label) if before else None

    @staticmethod
    def _build_first_error(working: ParsedWorking, error_index: int | None,
                           sym_error: SymbolicVerdict | None,
                           judged: JudgeResult | None) -> FirstError | None:
        if error_index is None:
            return None
        step = next(s for s in working.steps if s.index == error_index)
        judge_view = next((s for s in judged.steps if s.index == error_index), None) \
            if judged else None
        if judge_view and not judge_view.correct and judge_view.error_type:
            error_type = judge_view.error_type
        elif sym_error and sym_error.to_index == error_index and sym_error.error_type:
            error_type = sym_error.error_type
        else:
            error_type = ErrorType.OTHER
        engine_reason = None
        if sym_error is not None and sym_error.to_index == error_index:
            # The engine proved this line wrong: say why in its own numbers, so the explanation
            # cannot disagree with the proof (a judge's wording can).
            engine_reason = explain({s.index: s.sympy or "" for s in working.steps}, sym_error)
        reason = (engine_reason
                  or (judge_view.reason if judge_view and judge_view.reason else None)
                  or f"Line {error_index + 1} does not follow from the line before it.")
        hint = judge_view.hint if judge_view and judge_view.hint else GENERIC_HINT
        names = stand_in_names([t for s in working.steps for t in (s.sympy or "", s.latex or "")])
        return FirstError(step_index=error_index, error_type=error_type,
                          student_label=STUDENT_LABELS[error_type],
                          reason=restore_names(reason, names) or reason,
                          hint=restore_names(hint, names) or hint, bbox=step.bbox)
