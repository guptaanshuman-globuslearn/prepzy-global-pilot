"""PROTOTYPE, NOT USED BY THE PRODUCT (dev(6) review).

These dataclasses predate the learning engine. The live attempt model is the append-only ledger in
prepzy_check.learning (learning_events, keyed by one attempt key per logical check; see migration 0018 and
docs/learning-engine/01_CURRENT_ARCHITECTURE.md). Nothing in src/prepzy_check imports this module; it is kept only
because prepzy_global's public names re-export it. Do not build on it: write attempts through Learning instead."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timezone

@dataclass(frozen=True)
class AttemptResult:
    correct: bool | None
    status: str
    skill_id: str
    confidence: float = 1.0
    error_type: str | None = None
    explanation: str | None = None

@dataclass(frozen=True)
class Attempt:
    student_id: str
    exam: str
    domain: str
    item_id: str
    result: AttemptResult
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
