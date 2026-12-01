from __future__ import annotations
from dataclasses import asdict, dataclass, field
from .mastery import MasteryState, update_mastery, recommend_skill

@dataclass
class StudentModel:
    student_id: str
    mastery: dict[str, MasteryState] = field(default_factory=dict)
    error_counts: dict[str, int] = field(default_factory=dict)

    def observe(self, skill_id: str, *, correct: bool, confidence: float = 1.0,
                error_type: str | None = None) -> dict[str, float | str | int]:
        state = self.mastery.setdefault(skill_id, MasteryState())
        update = update_mastery(state, correct=correct, evidence_confidence=confidence)
        if error_type and not correct:
            self.error_counts[error_type] = self.error_counts.get(error_type, 0) + 1
            state.last_error = error_type
        return {"skill_id": skill_id, "previous": update.previous,
                "posterior": update.posterior, "attempts": state.attempts}

    def next_skill(self, candidates: list[str]) -> str | None:
        return recommend_skill(self.mastery, candidates)

    def summary(self) -> dict[str, object]:
        return {
            "student_id": self.student_id,
            "mastery": {k: asdict(v) for k, v in self.mastery.items()},
            "error_counts": dict(self.error_counts),
        }
