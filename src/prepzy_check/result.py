"""What a check returns. Plain Pydantic models, serialised as the API's JSON response.

The student-facing answer is `verdict`:

    correct           the final answer matches the key and no step is proven wrong
    incorrect         a step is proven wrong, or the final answer is wrong (proven by the key)
    confirm_reading   some lines were read with low confidence: confirm them first
    no_answer         no final answer found in the working
    needs_review      nothing could be decided without guessing (held back, not answered)

`first_wrong_step.basis` says how sure the location is, and the UI words it accordingly:

    proof         the engine or the answer key proved this line wrong -> "This step is wrong"
    known_trap    the working matches a known wrong path from the cartridge
                  -> "This is where your working left the right path"
    ai_suggestion only a model thinks so -> "Take another look at this step"
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class LineResult(BaseModel):
    index: int                      # 0-based
    text: str
    read_confidence: float = 1.0
    status: str                     # "ok" (proven) | "wrong" | "look_again" | "unchecked" |
    #                                 "answer" | "after_error"


class FirstWrongStep(BaseModel):
    index: int                      # 0-based line index
    line_number: int                # 1-based, for display
    text: str
    basis: str                      # proof | known_trap | ai_suggestion
    error_type: str | None = None   # concept | slip | misread | strategy
    engine_error_type: str | None = None  # the engine's finer label (sign, arithmetic, ...)
    reason: str
    evidence: str | None = None     # a worked number the student can check
    hint: str | None = None
    misconception: str | None = None  # mistake-library id, when a known one matched


class Explanation(BaseModel):
    what_went_wrong: str | None = None
    corrected_step: str | None = None
    correct_answer: str | None = None
    full_solution: list[str] = Field(default_factory=list)
    faster_method: str | None = None


class MistakeRemediation(BaseModel):
    """A repeatable, fully automated correction path for one verified mistake."""

    line_number: int
    misconception_id: str | None = None
    title: str
    diagnosis: str
    repair: str
    guided_practice: list[str] = Field(default_factory=list)
    mastery_check: str


class QuestionRef(BaseModel):
    cartridge: str
    question_id: str | None
    matched_by: str                 # "id" | "search" | "none"
    match_score: float | None = None
    exam: str | None = None
    content_area: str | None = None
    skill: str | None = None
    skill_name: str | None = None
    answer_format: str | None = None
    question: str | None = None
    choices: dict[str, str] = Field(default_factory=dict)


class CheckResult(BaseModel):
    check_id: str
    verdict: str
    headline: str                   # one sentence for the student
    question: QuestionRef
    lines: list[LineResult]
    student_answer: str | None = None
    answer_status: str              # correct | incorrect | no_answer | no_key
    # Backward-compatible pointer to the earliest issue. The student experience uses the
    # plural `mistakes` list and receives one remediation path for every proven error.
    first_wrong_step: FirstWrongStep | None = None
    mistakes: list[FirstWrongStep] = Field(default_factory=list)
    possible_mistakes: list[FirstWrongStep] = Field(default_factory=list)
    remediation: list[MistakeRemediation] = Field(default_factory=list)
    explanation: Explanation | None = None
    lines_to_confirm: list[int] = Field(default_factory=list)
    notes: list[str] = Field(default_factory=list)
    # "code_only": a bank question checked by proofs and the answer key alone, with no outside AI (a student whose
    # consent for outside AI is not in place yet, for example a minor waiting for a guardian). None: the usual path.
    checked_by: str | None = None
    doubt_solver: dict[str, Any] | None = None   # the handoff, when the verdict is incorrect
    decision_trace: list[str] = Field(default_factory=list)
    engine: dict[str, Any] = Field(default_factory=dict)
    coaching: list[str] = Field(default_factory=list)   # speed / method notes (speed.py)
    misconception: str | None = None   # the mistake-library id behind the error, if known
    profile: dict[str, Any] | None = None   # skill-profile summary, when a student is signed in
    attempt_id: int | None = None            # persisted check attempt, when it maps to a bank item
    # v0.19: set when the AI was refused for this check (budget_daily | budget_monthly | paused) and the
    # result therefore comes from the code-only path: proofs and, for a bank question, the answer key
    ai_paused: str | None = None
    # Task 6 (docs/59 section 4d): Checker v2's five separate outputs, only for a check it judged: answer_correct,
    # transformations (each line), first_wrong_step (proved), possible_misconception (suspected) and
    # diagnosis_confidence, plus the model ids and the prompt and rule versions behind them
    v2: dict[str, Any] | None = None
