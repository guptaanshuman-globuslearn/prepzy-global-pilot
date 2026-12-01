from __future__ import annotations

from .models import EnglishTask

RUBRICS: dict[EnglishTask, tuple[str, ...]] = {
    EnglishTask.IELTS_WRITING_TASK1_ACADEMIC: ("task_achievement", "coherence_cohesion", "lexical_resource", "grammatical_range_accuracy"),
    EnglishTask.IELTS_WRITING_TASK1_GENERAL: ("task_achievement", "coherence_cohesion", "lexical_resource", "grammatical_range_accuracy"),
    EnglishTask.IELTS_WRITING_TASK2: ("task_response", "coherence_cohesion", "lexical_resource", "grammatical_range_accuracy"),
    EnglishTask.IELTS_SPEAKING: ("fluency_coherence", "lexical_resource", "grammatical_range_accuracy", "pronunciation"),
    EnglishTask.TOEFL_WRITE_EMAIL: ("content", "organization", "language_use"),
    EnglishTask.TOEFL_ACADEMIC_DISCUSSION: ("content", "organization", "language_use"),
    EnglishTask.TOEFL_TAKE_INTERVIEW: ("delivery", "language_use", "topic_development"),
    EnglishTask.TOEFL_LISTEN_AND_REPEAT: ("delivery", "language_use"),
}

SCORE_BOUNDS: dict[EnglishTask, tuple[float, float]] = {
    **{t: (0.0, 9.0) for t in (
        EnglishTask.IELTS_WRITING_TASK1_ACADEMIC, EnglishTask.IELTS_WRITING_TASK1_GENERAL,
        EnglishTask.IELTS_WRITING_TASK2, EnglishTask.IELTS_SPEAKING)},
    **{t: (1.0, 6.0) for t in (
        EnglishTask.TOEFL_WRITE_EMAIL, EnglishTask.TOEFL_ACADEMIC_DISCUSSION,
        EnglishTask.TOEFL_TAKE_INTERVIEW, EnglishTask.TOEFL_LISTEN_AND_REPEAT)},
}

MIN_WORDS: dict[EnglishTask, int] = {
    EnglishTask.IELTS_WRITING_TASK1_ACADEMIC: 150,
    EnglishTask.IELTS_WRITING_TASK1_GENERAL: 150,
    EnglishTask.IELTS_WRITING_TASK2: 250,
    EnglishTask.TOEFL_WRITE_EMAIL: 50,
    EnglishTask.TOEFL_ACADEMIC_DISCUSSION: 100,
}

SPEAKING_TASKS = {EnglishTask.IELTS_SPEAKING, EnglishTask.TOEFL_LISTEN_AND_REPEAT, EnglishTask.TOEFL_TAKE_INTERVIEW}
OBJECTIVE_TASKS = {EnglishTask.IELTS_READING, EnglishTask.IELTS_LISTENING, EnglishTask.TOEFL_READING, EnglishTask.TOEFL_LISTENING}
WRITING_TASKS = set(MIN_WORDS)
