from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from .calibration import CalibrationEvidence, CriterionEvidence


@dataclass(frozen=True)
class CalibrationRegistry:
    """Read-only registry of calibration evidence shipped by the host product."""

    records: tuple[CalibrationEvidence, ...] = ()

    @classmethod
    def from_json(cls, path: str | Path) -> "CalibrationRegistry":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        if not isinstance(raw, list):
            raise ValueError("calibration registry must be a JSON array")
        records: list[CalibrationEvidence] = []
        for i, item in enumerate(raw):
            if not isinstance(item, dict):
                raise ValueError(f"calibration registry entry {i} is not an object")
            required = ("task", "model_version", "calibration_version", "n", "mae", "exact_error")
            missing = [k for k in required if k not in item]
            if missing:
                raise ValueError(f"calibration registry entry {i} missing {missing}")
            raw_criteria = item.get("criteria")
            criteria = None
            if raw_criteria is not None:
                if not isinstance(raw_criteria, dict) or not raw_criteria:
                    raise ValueError(f"calibration registry entry {i}: criteria must be a non-empty object")
                criteria = {}
                for name, c in raw_criteria.items():
                    if not isinstance(c, dict):
                        raise ValueError(f"calibration registry entry {i}: criterion {name!r} is not an object")
                    criteria[str(name)] = CriterionEvidence(
                        n=int(c["n"]), mae=float(c["mae"]), exact_error=float(c["exact_error"]),
                        confidence=float(c.get("confidence", item.get("confidence", 0.95))),
                        target_error=float(c.get("target_error", item.get("target_error", 0.00005))),
                    )
            records.append(CalibrationEvidence(
                task=str(item["task"]), model_version=str(item["model_version"]),
                calibration_version=str(item["calibration_version"]), n=int(item["n"]),
                mae=float(item["mae"]), exact_error=float(item["exact_error"]),
                confidence=float(item.get("confidence", 0.95)),
                target_error=float(item.get("target_error", 0.00005)), criteria=criteria,
            ))
        return cls(tuple(records))

    def get(self, task: str, model_version: str | None, *, criteria: tuple[str, ...] = ()) -> CalibrationEvidence | None:
        if not model_version:
            return None
        candidates = [r for r in self.records if r.task == task and r.model_version == model_version]
        eligible = [r for r in candidates if r.eligible and (not criteria or
                    r.criteria is not None and set(criteria) <= set(r.criteria))]
        return max(eligible, key=lambda r: r.n, default=None)
