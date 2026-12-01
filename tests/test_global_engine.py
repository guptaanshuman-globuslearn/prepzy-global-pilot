from prepzy_global.mastery import MasteryState, update_mastery, recommend_skill
from prepzy_global.taxonomy import Exam, EXAM_SKILLS
from prepzy_global.student import StudentModel


def test_all_global_exams_have_skills():
    assert set(EXAM_SKILLS) == set(Exam)
    assert all(EXAM_SKILLS[e] for e in Exam)


def test_mastery_moves_in_expected_direction():
    s = MasteryState()
    first = s.probability
    update_mastery(s, correct=True, evidence_confidence=1)
    assert s.probability > first
    after_correct = s.probability
    update_mastery(s, correct=False, evidence_confidence=1)
    assert s.probability < after_correct


def test_next_skill_prefers_lower_mastery():
    states = {"a": MasteryState(0.8), "b": MasteryState(0.2)}
    assert recommend_skill(states, ["a", "b"]) == "b"


def test_student_model_records_recurring_errors():
    m = StudentModel("s1")
    m.observe("sat.rw.craft_structure", correct=False, error_type="inference")
    m.observe("sat.rw.craft_structure", correct=False, error_type="inference")
    assert m.error_counts["inference"] == 2
    assert m.mastery["sat.rw.craft_structure"].attempts == 2
