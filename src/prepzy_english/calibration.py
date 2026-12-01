from __future__ import annotations

from dataclasses import dataclass
from math import ceil, log
from statistics import mean
from typing import Mapping

try:
    from scipy.stats import beta
except ImportError:  # pragma: no cover - scipy is a project dependency
    beta = None


@dataclass(frozen=True)
class CalibrationEvidence:
    """Immutable evidence required before an autonomous score can be released.

    Overall accuracy alone is insufficient: a model can compensate for a weak rubric criterion
    with a strong one. Criterion-level error evidence is therefore mandatory for production
    release when `criteria` is supplied.
    """

    task: str
    model_version: str
    calibration_version: str
    n: int
    mae: float
    exact_error: float
    confidence: float = 0.95
    target_error: float = 0.00005
    criteria: Mapping[str, "CriterionEvidence"] | None = None

    @property
    def eligible(self) -> bool:
        if self.n < minimum_zero_error_cases(self.target_error, self.confidence):
            return False
        if self.mae > 0.25:
            return False
        if upper_error_bound(self.exact_error, self.n, self.confidence) > self.target_error:
            return False
        if self.criteria:
            return all(c.eligible for c in self.criteria.values())
        # Legacy evidence without criterion-level evidence is deliberately not production-eligible.
        return False


@dataclass(frozen=True)
class CriterionEvidence:
    n: int
    mae: float
    exact_error: float
    confidence: float = 0.95
    target_error: float = 0.00005

    @property
    def eligible(self) -> bool:
        return (
            self.n >= minimum_zero_error_cases(self.target_error, self.confidence)
            and self.mae <= 0.25
            and upper_error_bound(self.exact_error, self.n, self.confidence) <= self.target_error
        )


@dataclass(frozen=True)
class CalibrationGate:
    """Conservative release gate for autonomous English scoring."""

    minimum_cases: int = 60000
    max_mae: float = 0.25
    max_exact_error: float = 0.00005
    confidence: float = 0.95

    def evaluate(self, predicted: list[float], gold: list[float]) -> tuple[bool, dict[str, float | int]]:
        if len(predicted) != len(gold):
            raise ValueError("predicted and gold must have the same length")
        n = len(gold)
        if n == 0:
            return False, {"n": 0, "mae": 1.0, "exact_error": 1.0, "upper_error_bound": 1.0}
        mae = mean(abs(a - b) for a, b in zip(predicted, gold, strict=True))
        errors = sum(a != b for a, b in zip(predicted, gold, strict=True))
        exact_error = errors / n
        required = max(self.minimum_cases, minimum_zero_error_cases(self.max_exact_error, self.confidence))
        upper = upper_error_bound(exact_error, n, self.confidence)
        ok = n >= required and mae <= self.max_mae and upper <= self.max_exact_error
        return ok, {"n": n, "mae": mae, "exact_error": exact_error,
                    "upper_error_bound": upper, "required_n": required}


def build_evidence(task: str, model_version: str, calibration_version: str,
                   predicted: list[float], gold: list[float],
                   criterion_predictions: Mapping[str, list[float]] | None = None,
                   criterion_gold: Mapping[str, list[float]] | None = None,
                   *, confidence: float = 0.95,
                   target_error: float = 0.00005) -> CalibrationEvidence:
    if len(predicted) != len(gold):
        raise ValueError("overall predicted and gold lengths differ")
    n = len(gold)
    if n == 0:
        raise ValueError("calibration requires at least one gold case")
    errors = sum(a != b for a, b in zip(predicted, gold, strict=True))
    evidence: dict[str, CriterionEvidence] | None = None
    if criterion_predictions is not None or criterion_gold is not None:
        if criterion_predictions is None or criterion_gold is None:
            raise ValueError("criterion_predictions and criterion_gold must be supplied together")
        if set(criterion_predictions) != set(criterion_gold):
            raise ValueError("criterion prediction/gold keys differ")
        evidence = {}
        for name in sorted(criterion_predictions):
            p, g = criterion_predictions[name], criterion_gold[name]
            if len(p) != len(g) or len(g) != n:
                raise ValueError(f"criterion {name!r} has the wrong number of cases")
            e = sum(a != b for a, b in zip(p, g, strict=True))
            evidence[name] = CriterionEvidence(
                n=n, mae=mean(abs(a - b) for a, b in zip(p, g, strict=True)),
                exact_error=e / n, confidence=confidence, target_error=target_error)
    return CalibrationEvidence(
        task=task, model_version=model_version, calibration_version=calibration_version,
        n=n, mae=mean(abs(a - b) for a, b in zip(predicted, gold, strict=True)),
        exact_error=errors / n, confidence=confidence, target_error=target_error,
        criteria=evidence)


def upper_error_bound(observed_error: float, n: int, confidence: float = 0.95) -> float:
    """One-sided Clopper-Pearson upper confidence bound for a binomial error rate."""
    if n <= 0:
        return 1.0
    if not 0 <= observed_error <= 1:
        raise ValueError("observed_error must be between 0 and 1")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between 0 and 1")
    errors = min(n, max(0, round(observed_error * n)))
    if errors == n:
        return 1.0
    if errors == 0:
        return 1 - (1 - confidence) ** (1 / n)
    if beta is None:  # pragma: no cover
        raise RuntimeError("scipy is required for non-zero Clopper-Pearson bounds")
    return float(beta.ppf(confidence, errors + 1, n - errors))


def minimum_zero_error_cases(target_error: float = 0.00005, confidence: float = 0.95) -> int:
    if not 0 < target_error < 1:
        raise ValueError("target_error must be between 0 and 1")
    if not 0 < confidence < 1:
        raise ValueError("confidence must be between 0 and 1")
    return ceil(log(1 - confidence) / log(1 - target_error))
