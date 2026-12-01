"""Engine settings: only the three numbers the check pipeline reads.

In the original Prepzy Check these lived in a 300-line Settings class next to database, SMS,
payment and provider keys. None of that is needed to check working, so it is not here.

The defaults are the ones Prepzy Check shipped with. Replace them with thresholds measured
on labelled cases (for example, read_confirm_threshold from labelled photos).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    # A result at or above this confidence is released to the student; below it, held for review
    auto_release_threshold: float = 0.85
    # A line read below this confidence is shown back to the student to confirm before checking
    read_confirm_threshold: float = 0.70
    # Prose answers are never auto-released (SAT/GRE working is maths, so this rarely matters)
    written_answer_auto_release: bool = False
