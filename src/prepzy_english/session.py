from __future__ import annotations

from dataclasses import dataclass, field
from statistics import mean
from typing import Iterable

from .models import EnglishTask, ObjectiveItem, ObjectiveSectionScore
from .scoring import score_objective_section


@dataclass(frozen=True)
class AdaptiveItem:
    id: str
    difficulty: float
    domain: str


@dataclass
class AdaptiveSectionState:
    section: str
    administered: list[AdaptiveItem] = field(default_factory=list)
    responses: list[bool] = field(default_factory=list)

    @property
    def accuracy(self) -> float:
        return mean(self.responses) if self.responses else 0.0

    def next_difficulty(self) -> float:
        if not self.responses:
            return 0.5
        step = 0.08 if self.accuracy >= 0.70 else -0.08 if self.accuracy < 0.45 else 0.0
        last = self.administered[-1].difficulty if self.administered else 0.5
        return max(0.05, min(0.95, last + step))


class EnglishAdaptiveSession:
    """Exam-agnostic adaptive practice state; not an imitation of a proprietary test algorithm."""

    def __init__(self, exam: str, section: str) -> None:
        self.exam = exam
        self.state = AdaptiveSectionState(section=section)

    def record(self, item: AdaptiveItem, correct: bool) -> None:
        self.state.administered.append(item)
        self.state.responses.append(bool(correct))

    def target(self, bank: Iterable[AdaptiveItem], limit: int = 1) -> list[AdaptiveItem]:
        target = self.state.next_difficulty()
        candidates = sorted(bank, key=lambda x: (abs(x.difficulty - target), x.id))
        used = {x.id for x in self.state.administered}
        return [x for x in candidates if x.id not in used][:limit]

    def summary(self) -> dict[str, object]:
        return {"exam": self.exam, "section": self.state.section, "items": len(self.state.responses),
                "accuracy": round(self.state.accuracy, 4), "next_difficulty": round(self.state.next_difficulty(), 4)}


def score_objective_items(task: EnglishTask, responses: list[ObjectiveItem]) -> ObjectiveSectionScore:
    return score_objective_section(task, responses)
