"""Rounding rules for practice estimates, in one place so every score screen follows them.

GMAT (Focus Edition): the total runs 205-805 in steps of 10 and every total ends in 5
(content/exam_specs.json, gmat.total; source and date there). Rounding a total to the nearest
multiple of 10 (the v0.15 behaviour) produced scores the real test never reports, such as 500 or
390, and pushed every value up to five points the wrong way.
"""
from __future__ import annotations

import math


def half_up(x: float) -> int:
    """Round to the nearest whole number with halves going up (Python's round() sends halves to
    the even neighbour, so round(26.5) is 26). ACT's published rule for the Composite is
    'fractions of one-half or more round up'."""
    return math.floor(x + 0.5)


def snap_gmat_total(x: float) -> int:
    """The nearest score the GMAT reports (205, 215, ..., 805) to a raw value x on the 205-805 scale."""
    return int(min(805, max(205, half_up((x - 5) / 10) * 10 + 5)))
