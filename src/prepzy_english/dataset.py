from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator


@dataclass(frozen=True)
class GoldCase:
    case_id: str
    task: str
    response: str
    overall: float
    criteria: dict[str, float]
    source: str
    licence: str


def load_gold_jsonl(path: str | Path) -> Iterator[GoldCase]:
    """Load only explicit gold labels; missing licence/provenance is rejected."""
    for line_no, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"{path}:{line_no}: invalid JSON") from exc
        required = ("case_id", "task", "response", "overall", "criteria", "source", "licence")
        missing = [k for k in required if k not in d]
        if missing:
            raise ValueError(f"{path}:{line_no}: missing {missing}")
        yield GoldCase(d["case_id"], d["task"], d["response"], float(d["overall"]),
                       {k: float(v) for k, v in d["criteria"].items()}, d["source"], d["licence"])
