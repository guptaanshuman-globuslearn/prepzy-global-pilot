"""Item response theory for practice: who is ready for which question.

Model (3PL with a known guessing floor): P(correct) = c + (1 - c) / (1 + exp(-(theta - b)))
  theta  student ability on a skill (and on the whole exam), in logits
  b      item difficulty, in logits
  c      guessing floor: 1/number of choices for multiple choice, 0 for typed answers

Online estimation (Elo-style stochastic gradient, the method behind most adaptive practice
platforms): after each attempt both theta and b move by K * (outcome - P). K shrinks with the
evidence behind each estimate (1/sqrt(n)), so new students and new items move fast and settled
ones stay put. Item b starts from the content prior (easy -1, medium 0, hard +1) and becomes
measured difficulty as students answer.

Selection: practice aims for about 70% success, the "desirable difficulty" zone where students
learn most and keep going, rather than the 50% that a test uses to measure. Among items near
that target it randomises (top-k), which spreads exposure and stops the same items repeating.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

PRIOR_B = {"easy": -1.0, "medium": 0.0, "hard": 1.0}
TARGET_SUCCESS = 0.70


def guess_floor(n_choices: int) -> float:
    return 1.0 / n_choices if n_choices >= 2 else 0.0


def p_correct(theta: float, b: float, c: float = 0.0) -> float:
    return c + (1.0 - c) / (1.0 + math.exp(-(theta - b)))


def k_factor(n: int, base: float = 0.8, floor: float = 0.08) -> float:
    return max(floor, base / math.sqrt(1 + n))


@dataclass
class Estimate:
    value: float
    n: int


def update(theta: Estimate, item: Estimate, correct: bool, c: float = 0.0
           ) -> tuple[Estimate, Estimate]:
    """One attempt: returns the new (theta, b)."""
    p = p_correct(theta.value, item.value, c)
    err = (1.0 if correct else 0.0) - p
    # gradient of the 3PL log-likelihood is scaled by (1 - c)/P on the logistic part; a correct
    # guess on multiple choice is weaker evidence than a correct typed answer
    weight = (p - c) / p if correct and p > 0 else 1.0
    new_theta = theta.value + k_factor(theta.n) * err * weight
    new_b = item.value - k_factor(item.n, base=0.4, floor=0.03) * err * weight
    return Estimate(max(-4, min(4, new_theta)), theta.n + 1), \
        Estimate(max(-4, min(4, new_b)), item.n + 1)


def target_b(theta: float, c: float = 0.0, success: float = TARGET_SUCCESS) -> float:
    """The difficulty at which this student succeeds with probability `success`."""
    s = (success - c) / (1 - c) if success > c else 0.5
    s = min(0.95, max(0.05, s))
    return theta - math.log(s / (1 - s))


def choose(theta: float, candidates: list[tuple[str, float, float]], *, k: int = 4,
           rng: random.Random | None = None) -> str | None:
    """candidates: (item_id, b, c). Picks randomly among the k items closest to the target."""
    if not candidates:
        return None
    rng = rng or random.Random()
    ranked = sorted(candidates, key=lambda x: abs(x[1] - target_b(theta, x[2])))
    return rng.choice(ranked[:k])[0]
