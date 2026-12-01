"""Confidence bounds and calibrated thresholds. Every reported rate carries its bound.

"0 false alarms in 40 cases" is not "0%": the 95% upper bound is about 7%. Production
claims must use the confidence bound, not the point estimate. For a 0.005% target, zero observed
errors still require about 60,000 representative cases at 95% confidence.
"""

from __future__ import annotations

from dataclasses import dataclass

from scipy.stats import beta


@dataclass(frozen=True)
class Rate:
    hits: int
    n: int
    confidence: float = 0.95

    @property
    def value(self) -> float | None:
        return self.hits / self.n if self.n else None

    @property
    def upper(self) -> float:
        """One-sided Clopper-Pearson upper bound."""
        if self.n == 0:
            return 1.0
        if self.hits >= self.n:
            return 1.0
        return float(beta.ppf(self.confidence, self.hits + 1, self.n - self.hits))

    @property
    def lower(self) -> float:
        if self.n == 0 or self.hits == 0:
            return 0.0
        return float(beta.ppf(1 - self.confidence, self.hits, self.n - self.hits + 1))

    def show(self) -> str:
        if not self.n:
            return "n/a (0 cases)"
        return (f"{100 * self.value:.1f}% ({self.hits}/{self.n}; 95% bounds "
                f"{100 * self.lower:.1f}-{100 * self.upper:.1f}%)")


def cases_needed(target: float, confidence: float = 0.95) -> int:
    """Error-free cases needed before the upper bound falls under `target`."""
    n = 1
    while Rate(0, n, confidence).upper >= target:
        n = int(n * 1.2) + 1
    lo, hi = max(1, int(n / 1.2) - 1), n
    while lo < hi:
        mid = (lo + hi) // 2
        if Rate(0, mid, confidence).upper < target:
            hi = mid
        else:
            lo = mid + 1
    return lo


def calibrate_threshold(scores: list[float], correct: list[bool], max_error: float,
                        confidence: float = 0.95, min_accepted: int = 30) -> float | None:
    """The lowest score threshold whose accepted cases have an error rate whose UPPER bound is
    below `max_error`. Use it for the read-confidence and question-match thresholds instead of
    hand-set constants. None = no threshold is safe yet: collect more labelled cases."""
    pairs = sorted(zip(scores, correct, strict=True), reverse=True)
    best = None
    errors = 0
    for i, (score, ok) in enumerate(pairs, 1):
        errors += 0 if ok else 1
        if i >= min_accepted and Rate(errors, i, confidence).upper < max_error:
            best = score
    return best
