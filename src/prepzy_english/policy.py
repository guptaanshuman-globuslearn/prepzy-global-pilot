from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class AutonomousReleasePolicy:
    """No-human-in-the-loop policy shared by writing and speaking scoring.

    A score is released only after model calibration has passed and the input-quality checks
    have passed. Otherwise the product gives the student a useful retry state rather than a
    fabricated precise score.
    """
    require_calibration: bool = True
    require_input_quality: bool = True
    max_score_range_width: float = 1.0

    def can_release(self, *, calibrated: bool, input_quality: float, score_range_width: float) -> bool:
        if self.require_calibration and not calibrated:
            return False
        if self.require_input_quality and input_quality < 0.90:
            return False
        return score_range_width <= self.max_score_range_width
