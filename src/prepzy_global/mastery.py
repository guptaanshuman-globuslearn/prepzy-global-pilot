from __future__ import annotations
from dataclasses import dataclass
from math import exp

@dataclass
class MasteryState:
    probability: float = 0.35
    attempts: int = 0
    correct: int = 0
    last_error: str | None = None

@dataclass(frozen=True)
class MasteryUpdate:
    skill_id: str
    previous: float
    posterior: float
    observation: float
    confidence: float


def update_mastery(state: MasteryState, *, correct: bool, evidence_confidence: float = 1.0,
                   slip_penalty: float = 0.06) -> MasteryUpdate:
    """Conservative Bayesian-style update.

    It is deliberately not presented as a calibrated BKT implementation. A real
    release must fit transition/slip/guess parameters on representative student data.
    """
    c = max(0.0, min(1.0, evidence_confidence))
    prior = max(0.001, min(0.999, state.probability))
    obs = 1.0 if correct else 0.0
    # Evidence strength shrinks updates when the scoring evidence is weak.
    learning_rate = 0.12 + 0.18 * c
    if correct:
        posterior = prior + learning_rate * (1.0 - prior)
        state.correct += 1
    else:
        posterior = prior - (learning_rate + slip_penalty * c) * prior
    posterior = max(0.001, min(0.999, posterior))
    state.probability = posterior
    state.attempts += 1
    return MasteryUpdate("", prior, posterior, obs, c)


def recommend_skill(states: dict[str, MasteryState], candidate_skill_ids: list[str], *,
                    target: float = 0.80) -> str | None:
    """Choose the lowest-mastery candidate, with an exploration bonus for unseen skills."""
    if not candidate_skill_ids:
        return None
    def key(skill_id: str) -> tuple[float, int, str]:
        s = states.get(skill_id, MasteryState())
        gap = target - s.probability
        # Unseen skills first only when their expected gap is comparable.
        return (gap, s.attempts, skill_id)
    return max(candidate_skill_ids, key=key)
