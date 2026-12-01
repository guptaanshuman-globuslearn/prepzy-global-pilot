"""Pydantic models shared by the pipeline, the API and the benchmark."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field

from engine.domain.taxonomy import ErrorType


class Subject(StrEnum):
    """Subjects a check can be for. How much the engine can prove differs by subject (1.0.17,
    docs/SUBJECTS.md): every number-only line is checked in all of them; algebra and goal
    tracking in mathematics and statistics; units in physics and chemistry; balancing in
    chemistry. Biology and economics explanations and theory answers rest on the AI judge and
    the marking scheme, so they are released only when the judge is certain."""

    MATHEMATICS = "mathematics"
    STATISTICS = "statistics"
    PHYSICS = "physics"
    CHEMISTRY = "chemistry"
    BIOLOGY = "biology"
    ECONOMICS = "economics"


# Subjects whose working is algebra: line-to-line rewrites and question goals are checked
ALGEBRA_SUBJECTS = frozenset({"mathematics", "statistics"})
# Subjects whose questions are numeric tasks the goal tracker can read (percentage change,
# statistics, solve…): economics joins in 1.0.18. Physics, chemistry and biology questions
# are read too unreliably to accuse a student on them.
GOAL_SUBJECTS = frozenset({"mathematics", "statistics", "economics"})


class Verdict(StrEnum):
    """What the student is told, kept separate from how sure the engine is (1.0.17).

    error_found: a mistake shown with its explanation. suspected_error: a possible mistake,
    shown only as "check this line" until a teacher (or the student's clarification) confirms
    it. cannot_read: the handwriting must be confirmed first; never a maths error.
    """

    ERROR_FOUND = "error_found"
    SUSPECTED_ERROR = "suspected_error"
    NO_ERROR = "no_error"
    INCOMPLETE = "incomplete"
    CANNOT_READ = "cannot_read"
    UNDETERMINED = "undetermined"


class CheckMode(StrEnum):
    HOMEWORK = "homework"   # find the first wrong step and coach the fix
    EXAMINER = "examiner"   # award marks against a marking scheme
    REVISION = "revision"   # an attempt at a revision question (not counted in free limits)


class BoundingBox(BaseModel):
    """Position of a line on the uploaded page, as fractions (0-1) of width and height."""

    page: int = 0
    x: float = Field(ge=0, le=1)
    y: float = Field(ge=0, le=1)
    w: float = Field(ge=0, le=1)
    h: float = Field(ge=0, le=1)


class Step(BaseModel):
    """One line of the student's working, as read from the page."""

    index: int
    latex: str = Field(description="What the student wrote, as LaTeX, for display")
    sympy: str | None = Field(
        default=None,
        description="Machine-checkable form (SymPy syntax) or None if the line is prose",
    )
    bbox: BoundingBox | None = None
    read_confidence: float = Field(default=1.0, ge=0, le=1)
    alternatives: list[str] = Field(
        default_factory=list, description="Different meanings readers saw; the student picks one")
    reading_method: str | None = Field(
        default=None, description="single | unanimous | majority | adjudicated | ask")
    readers: dict[str, str] = Field(default_factory=dict, description="What each reader read")


class ParsedWorking(BaseModel):
    question_text: str | None = None
    steps: list[Step]
    final_answer: str | None = None


class SymbolicStatus(StrEnum):
    EQUIVALENT = "equivalent"
    NOT_EQUIVALENT = "not_equivalent"
    UNKNOWN = "unknown"          # outside what SymPy can decide; defer to the judge


class SymbolicVerdict(BaseModel):
    from_index: int
    to_index: int
    status: SymbolicStatus
    error_type: ErrorType | None = None
    detail: str = ""


class JudgeStepVerdict(BaseModel):
    index: int
    correct: bool
    uncertain: bool = False
    error_type: ErrorType | None = None
    reason: str = ""
    hint: str = ""


class JudgeResult(BaseModel):
    steps: list[JudgeStepVerdict]
    concept_tags: list[str] = Field(default_factory=list)
    # False means at least one expected line lacked one valid, unique model verdict.
    # This must never be interpreted as an implicit "correct".
    complete: bool = True


class CheckStatus(StrEnum):
    PROCESSING = "processing"
    VERIFIED = "verified"            # released to the student automatically
    NEEDS_REVIEW = "needs_review"    # waiting for a teacher
    NEEDS_READING_CONFIRMATION = "needs_reading_confirmation"
    FAILED = "failed"


class FirstError(BaseModel):
    step_index: int
    error_type: ErrorType
    student_label: str
    reason: str
    hint: str
    bbox: BoundingBox | None = None
    evidence: str | None = Field(
        default=None, description="A worked number proving the step is wrong (maths engine)")
    subcategory: str | None = Field(
        default=None, description="What the mistake was about (taxonomy-2): fraction, root, ...")
    misconception: str | None = Field(
        default=None, description="The idea behind the mistake and the rule to use (1.0.19)")
    hint_ladder: list[str] = Field(
        default_factory=list,
        description="Help revealed one rung at a time: where, what kind, proof, how to fix")


class StepFeedback(BaseModel):
    index: int
    correct: bool
    machine_checked: bool
    uncertain: bool = False


class QuestionResult(BaseModel):
    """The result for one question of a multi-question script."""

    number: int
    question_text: str | None = None
    status: CheckStatus
    all_correct: bool
    confidence: float
    first_error: FirstError | None = None
    follow_through: bool = False
    notes: list[str] = Field(default_factory=list)
    marks: MarkingResult | None = None   # 1.0.22: this question's marks in an exam paper
    lines: list[int] = Field(default_factory=list, description="Global line indices")


class EvidenceScores(BaseModel):
    """The separate kinds of evidence behind a result (external review of 1.0.15).

    These are heuristic EVIDENCE SCORES, not probabilities: none is calibrated yet. Calibrate
    each against teacher-adjudicated holdout data (the benchmark reports accuracy by score band,
    expected calibration error and risk-coverage) before treating any as a likelihood.
    """

    reading: float | None = Field(
        default=None, ge=0, le=1,
        description="Lowest reader confidence among the lines that decide the result")
    maths_settled: float | None = Field(
        default=None, ge=0, le=1,
        description="Share of deciding lines settled by the maths engine (proved valid, or the "
                    "proven error) rather than by the AI judge or not at all")
    localisation: str = Field(
        default="none",
        description="What located the first error: engine_and_judge, engine, judge or none")
    release: float = Field(
        ge=0, le=1, description="The release score compared with AUTO_RELEASE_THRESHOLD "
                                "(the same number as `confidence`)")
    # 1.0.19: one measure per stage (external review): extraction, segmentation, context
    extraction: float | None = Field(
        default=None, ge=0, le=1,
        description="Share of deciding lines read as maths the engine can check")
    segmentation: float | None = Field(
        default=None, ge=0, le=1,
        description="1 when every deciding line is one clear statement; lower when a line may "
                    "be two lines read as one, a fragment, or prose")
    context: str = Field(
        default="not_used",
        description="not_used, or question_read when a verdict rests on reading the question")


class CheckOutcome(BaseModel):
    """Everything the pipeline decided about one submission."""

    status: CheckStatus
    confidence: float = Field(ge=0, le=1)
    evidence: EvidenceScores | None = None
    all_correct: bool
    first_error: FirstError | None = None
    steps: list[StepFeedback] = Field(default_factory=list)
    reading_choices: dict[int, list[str]] = Field(
        default_factory=dict,
        description="Lines that may have been misread: [as read, look-alike reading]. The student "
                    "picks one before the line is marked wrong")
    lines_to_confirm: list[int] = Field(default_factory=list)
    concept_tags: list[str] = Field(default_factory=list)
    decision_trace: list[str] = Field(default_factory=list)
    marks: MarkingResult | None = None
    follow_through: bool = Field(
        default=False, description="Every line after the first error follows correctly from it")
    notes: list[str] = Field(default_factory=list, description="Advice that is not an error")
    versions: dict[str, str] = Field(
        default_factory=dict, description="Engine, taxonomy and rule versions (1.0.17)")
    clarification: str | None = Field(
        default=None,
        description="A question for the student when the result is held because of a doubt "
                    "about how their working was read (1.0.19)")
    verdict: str | None = Field(
        default=None,
        description="Plain outcome for the student (1.0.17): error_found | suspected_error | "
                    "no_error | incomplete | cannot_read | undetermined")
    topic: str | None = None
    pattern_tags: list[str] = Field(default_factory=list)
    questions: list[QuestionResult] = Field(
        default_factory=list, description="Per-question results when a script answers several")


class CriterionKind(StrEnum):
    METHOD = "method"
    ACCURACY = "accuracy"
    FINAL_ANSWER = "final_answer"
    UNITS = "units"


class Criterion(BaseModel):
    id: str
    description: str
    marks: float = Field(gt=0)
    kind: CriterionKind
    depends_on: list[str] = Field(
        default_factory=list,
        description="Criterion IDs that must be awarded first (no accuracy marks without method)",
    )


class MarkingScheme(BaseModel):
    question_id: str
    board: str = "CBSE"
    subject: str = "mathematics"
    class_level: int | None = None
    title: str = ""
    question_text: str = ""
    total_marks: float = Field(gt=0)
    criteria: list[Criterion]


class CriterionAward(BaseModel):
    criterion_id: str
    awarded: bool
    evidence: str = ""


class CriterionScore(BaseModel):
    criterion_id: str
    marks_available: float
    marks_awarded: float
    reason: str


class MarkingResult(BaseModel):
    question_id: str
    total_available: float
    total_awarded: float
    breakdown: list[CriterionScore]


QuestionResult.model_rebuild()
CheckOutcome.model_rebuild()


def verdict_for(outcome: CheckOutcome) -> Verdict:
    """The student-facing outcome of a check, from its status and first error."""
    if outcome.status == CheckStatus.NEEDS_READING_CONFIRMATION:
        return Verdict.CANNOT_READ
    error = outcome.first_error
    if outcome.status == CheckStatus.VERIFIED:
        if error is None:
            return Verdict.NO_ERROR if outcome.all_correct else Verdict.UNDETERMINED
        from engine.domain.taxonomy import ErrorType

        return Verdict.INCOMPLETE if error.error_type == ErrorType.INCOMPLETE \
            else Verdict.ERROR_FOUND
    return Verdict.SUSPECTED_ERROR if error is not None else Verdict.UNDETERMINED
