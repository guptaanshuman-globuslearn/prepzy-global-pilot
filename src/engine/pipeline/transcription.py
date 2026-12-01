"""Makes every reader's output checkable, and catches readers that "fix" a student's mistake.

Any reader (a vision model, Mathpix, a self-hosted OCR model) returns LaTeX for each line, and a
vision model also returns a plain machine-checkable form. The rule (v0.22.1): what the maths engine
checks is derived from the LaTeX, the literal reading, by the faithful converter. Never from the
model's own plain form, which is the model's interpretation:

1. LaTeX converts: the converted literal is checked. The model's plain form, if it is different, is
   recorded in the report and dropped. For a continuation line ("= 2x + 6") a model may write a
   completed statement ("y = 2x + 6") with a left-hand side the student never wrote on that line;
   the engine checks "= 2x + 6" as a continuation instead.
   Unless the two forms are proven to say the same thing, the confidence is lowered so the student is
   asked to confirm the line: proven different means the reader misread or "repaired" it, and a
   difference the engine cannot settle (v0.22.1) is treated as uncertainty, not as agreement.
2. LaTeX does not convert but the model gave a plain form: that form is the only machine-readable
   version, so it is kept, but its confidence is lowered so the student confirms it before it is
   trusted. It is never passed on silently.
3. No plain form: derived from the LaTeX, as before.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from engine.domain.models import ParsedWorking, Step, SymbolicStatus
from engine.pipeline.latex import latex_to_checkable
from engine.pipeline.verifier import compare_lines

DISAGREEMENT_CONFIDENCE = 0.5


@dataclass
class TranscriptionReport:
    derived_from_latex: list[int] = field(default_factory=list)
    disagreements: list[int] = field(default_factory=list)          # proven to say different things
    unresolved: list[int] = field(default_factory=list)             # different, and not proven either way
    # step index -> the model's plain form that was NOT used (it differed from the literal reading)
    model_interpretations: dict[int, str] = field(default_factory=dict)
    # LaTeX did not convert; the model's plain form is used, at lowered confidence
    model_form_only: list[int] = field(default_factory=list)


def _same_line(a: str, b: str) -> bool | None:
    """True if two transcriptions of ONE line mean the same thing (both directions follow)."""
    if a.replace(" ", "") == b.replace(" ", ""):
        return True
    forward, _, _ = compare_lines(a, b)
    if forward == SymbolicStatus.UNKNOWN:
        return None
    if forward == SymbolicStatus.NOT_EQUIVALENT:
        return False
    backward, _, _ = compare_lines(b, a)
    return backward == SymbolicStatus.EQUIVALENT if backward != SymbolicStatus.UNKNOWN else None


def _compact(text: str) -> str:
    return text.replace(" ", "").replace("**", "^")


def reconcile(working: ParsedWorking) -> tuple[ParsedWorking, TranscriptionReport]:
    report = TranscriptionReport()
    steps: list[Step] = []
    for step in working.steps:
        literal = latex_to_checkable(step.latex) if step.latex else None
        model_form = (step.sympy or "").strip() or None
        if literal is not None:
            update: dict = {"sympy": literal}   # what the student wrote, not what the model thinks they meant
            if model_form is None:
                report.derived_from_latex.append(step.index)
            elif _compact(model_form) != _compact(literal):
                report.model_interpretations[step.index] = model_form
                same = _same_line(literal, model_form)
                if same is not True:          # proven different, or not proven the same: ask the student
                    update["read_confidence"] = min(step.read_confidence, DISAGREEMENT_CONFIDENCE)
                    (report.disagreements if same is False else report.unresolved).append(step.index)
            step = step.model_copy(update=update)
        elif model_form is not None:
            step = step.model_copy(update={
                "read_confidence": min(step.read_confidence, DISAGREEMENT_CONFIDENCE)})
            report.model_form_only.append(step.index)
        steps.append(step)
    return working.model_copy(update={"steps": steps}), report
