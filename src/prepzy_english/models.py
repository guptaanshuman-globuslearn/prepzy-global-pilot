from __future__ import annotations

from enum import StrEnum
from pydantic import BaseModel, Field, ConfigDict


class EnglishTask(StrEnum):
    IELTS_READING = "ielts_reading"
    IELTS_LISTENING = "ielts_listening"
    IELTS_WRITING_TASK1_ACADEMIC = "ielts_writing_task1_academic"
    IELTS_WRITING_TASK1_GENERAL = "ielts_writing_task1_general"
    IELTS_WRITING_TASK2 = "ielts_writing_task2"
    IELTS_SPEAKING = "ielts_speaking"
    TOEFL_READING = "toefl_reading"
    TOEFL_LISTENING = "toefl_listening"
    TOEFL_COMPLETE_THE_WORDS = "toefl_complete_the_words"
    TOEFL_BUILD_A_SENTENCE = "toefl_build_a_sentence"
    TOEFL_WRITE_EMAIL = "toefl_write_email"
    TOEFL_ACADEMIC_DISCUSSION = "toefl_academic_discussion"
    TOEFL_LISTEN_AND_REPEAT = "toefl_listen_and_repeat"
    TOEFL_TAKE_INTERVIEW = "toefl_take_interview"


class EnglishSection(StrEnum):
    READING = "reading"
    LISTENING = "listening"
    WRITING = "writing"
    SPEAKING = "speaking"


class CriterionScore(BaseModel):
    name: str
    score: float
    evidence: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)


class EnglishScore(BaseModel):
    model_config = ConfigDict(extra="forbid")
    task: EnglishTask
    status: str  # released | abstain | invalid
    score: float | None = None
    score_scale: str
    score_range: tuple[float, float] | None = None
    criteria: list[CriterionScore] = Field(default_factory=list)
    deterministic_checks: dict[str, float | int | bool | str] = Field(default_factory=dict)
    reasons: list[str] = Field(default_factory=list)
    model_version: str | None = None
    calibration_version: str | None = None
    evidence_quality: float | None = Field(default=None, ge=0.0, le=1.0)


class ObjectiveItem(BaseModel):
    id: str
    correct: bool
    response: str | None = None
    expected: str | None = None
    domain: str | None = None


class ObjectiveSectionScore(BaseModel):
    section: EnglishSection
    raw_score: int
    max_score: int
    proportion: float
    reported_score: float | None = None
    score_scale: str
    items: list[ObjectiveItem] = Field(default_factory=list)


class AudioEvidence(BaseModel):
    media_type: str
    duration_seconds: float = Field(gt=0, le=900)
    sample_rate_hz: int = Field(ge=8000, le=192000)
    channels: int = Field(ge=1, le=2)
    transcript: str = Field(min_length=1, max_length=20000)
    transcript_confidence: float = Field(ge=0, le=1)
    speech_quality: float = Field(ge=0, le=1)
    silence_ratio: float = Field(ge=0, le=1)
