from __future__ import annotations
from dataclasses import dataclass
from enum import StrEnum

class Exam(StrEnum):
    SAT = "sat"
    GRE = "gre"
    GMAT = "gmat"
    IELTS = "ielts"
    TOEFL = "toefl"

class Domain(StrEnum):
    QUANT = "quant"
    VERBAL = "verbal"
    READING = "reading"
    WRITING = "writing"
    LISTENING = "listening"
    SPEAKING = "speaking"
    DATA_INSIGHTS = "data_insights"

@dataclass(frozen=True)
class Skill:
    id: str
    name: str
    domain: Domain
    exam: Exam
    parent: str | None = None

EXAM_SKILLS: dict[Exam, tuple[Skill, ...]] = {
    Exam.SAT: (
        Skill("sat.math.algebra", "Algebra", Domain.QUANT, Exam.SAT),
        Skill("sat.math.advanced_math", "Advanced Math", Domain.QUANT, Exam.SAT),
        Skill("sat.math.problem_solving", "Problem-Solving and Data Analysis", Domain.QUANT, Exam.SAT),
        Skill("sat.math.geometry_trig", "Geometry and Trigonometry", Domain.QUANT, Exam.SAT),
        Skill("sat.rw.information_ideas", "Information and Ideas", Domain.READING, Exam.SAT),
        Skill("sat.rw.craft_structure", "Craft and Structure", Domain.READING, Exam.SAT),
        Skill("sat.rw.standard_conventions", "Standard English Conventions", Domain.VERBAL, Exam.SAT),
        Skill("sat.rw.expression_ideas", "Expression of Ideas", Domain.WRITING, Exam.SAT),
    ),
    Exam.GRE: (
        Skill("gre.quant.arithmetic", "Arithmetic", Domain.QUANT, Exam.GRE),
        Skill("gre.quant.algebra", "Algebra", Domain.QUANT, Exam.GRE),
        Skill("gre.quant.geometry", "Geometry", Domain.QUANT, Exam.GRE),
        Skill("gre.quant.data_analysis", "Data Analysis", Domain.QUANT, Exam.GRE),
        Skill("gre.verbal.text_completion", "Text Completion", Domain.VERBAL, Exam.GRE),
        Skill("gre.verbal.sentence_equivalence", "Sentence Equivalence", Domain.VERBAL, Exam.GRE),
        Skill("gre.verbal.reading_comprehension", "Reading Comprehension", Domain.READING, Exam.GRE),
        Skill("gre.awa.argument", "Analyze an Argument", Domain.WRITING, Exam.GRE),
    ),
    Exam.GMAT: (
        Skill("gmat.quant.arithmetic", "Arithmetic", Domain.QUANT, Exam.GMAT),
        Skill("gmat.quant.algebra", "Algebra", Domain.QUANT, Exam.GMAT),
        Skill("gmat.quant.word_problems", "Problem Solving", Domain.QUANT, Exam.GMAT),
        Skill("gmat.di.data_sufficiency", "Data Sufficiency", Domain.DATA_INSIGHTS, Exam.GMAT),
        Skill("gmat.di.data_analysis", "Data Analysis", Domain.DATA_INSIGHTS, Exam.GMAT),
        Skill("gmat.verbal.reading_comprehension", "Reading Comprehension", Domain.READING, Exam.GMAT),
        Skill("gmat.verbal.critical_reasoning", "Critical Reasoning", Domain.VERBAL, Exam.GMAT),
    ),
    Exam.IELTS: (
        Skill("ielts.reading", "Reading", Domain.READING, Exam.IELTS),
        Skill("ielts.listening", "Listening", Domain.LISTENING, Exam.IELTS),
        Skill("ielts.writing.task1", "Writing Task 1", Domain.WRITING, Exam.IELTS),
        Skill("ielts.writing.task2", "Writing Task 2", Domain.WRITING, Exam.IELTS),
        Skill("ielts.speaking", "Speaking", Domain.SPEAKING, Exam.IELTS),
    ),
    Exam.TOEFL: (
        Skill("toefl.reading", "Reading", Domain.READING, Exam.TOEFL),
        Skill("toefl.listening", "Listening", Domain.LISTENING, Exam.TOEFL),
        Skill("toefl.writing.build_sentence", "Build a Sentence", Domain.WRITING, Exam.TOEFL),
        Skill("toefl.writing.email", "Write an Email", Domain.WRITING, Exam.TOEFL),
        Skill("toefl.writing.discussion", "Academic Discussion", Domain.WRITING, Exam.TOEFL),
        Skill("toefl.speaking.repeat", "Listen and Repeat", Domain.SPEAKING, Exam.TOEFL),
        Skill("toefl.speaking.interview", "Take an Interview", Domain.SPEAKING, Exam.TOEFL),
    ),
}

def skills_for_exam(exam: Exam) -> tuple[Skill, ...]:
    return EXAM_SKILLS[exam]
