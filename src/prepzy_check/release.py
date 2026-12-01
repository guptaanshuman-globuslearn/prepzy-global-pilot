"""Release identity and fail-closed release checks for Prepzy Global.

A result must be traceable to the exact code/rules/content configuration that produced it.
This module creates a deterministic fingerprint from execution-relevant files and exposes a
small release record contract.  It deliberately does not claim that a fingerprint proves
accuracy; it proves reproducibility and prevents stale calibration/benchmark artefacts from
being silently mixed with a new build.
"""
from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from engine.version import versions

RELEASE_VERSION = "0.22.1-dev"
RELEASE_SCHEMA = "prepzy-release-2"


@dataclass(frozen=True)
class ReleaseRecord:
    release: str
    schema: str
    engine: str
    taxonomy: str
    content_fingerprint: str
    source_fingerprint: str
    # Deliberately None today (dev(6) review): no score-calibration table ships yet. Predicted scores are ranges
    # labelled as estimates, and the fingerprint is filled only once a versioned calibration file exists, so a
    # release record never claims a calibration it does not have.
    calibration_fingerprint: str | None = None
    benchmark_fingerprint: str | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "release": self.release,
            "schema": self.schema,
            "engine": self.engine,
            "taxonomy": self.taxonomy,
            "content_fingerprint": self.content_fingerprint,
            "source_fingerprint": self.source_fingerprint,
            "calibration_fingerprint": self.calibration_fingerprint,
            "benchmark_fingerprint": self.benchmark_fingerprint,
        }


def _hash_files(root: Path, patterns: tuple[str, ...]) -> str:
    h = hashlib.sha256()
    files: list[Path] = []
    for pattern in patterns:
        files.extend(root.glob(pattern))
    for path in sorted({p.resolve() for p in files if p.is_file()}):
        rel = path.relative_to(root.resolve()).as_posix()
        h.update(rel.encode())
        h.update(b"\0")
        h.update(path.read_bytes())
        h.update(b"\0")
    return h.hexdigest()


def fingerprint(root: str | Path) -> dict[str, str]:
    root = Path(root)
    return {
        "source": _hash_files(root, ("src/**/*.py", "src/**/*.md", "pyproject.toml", "requirements.txt")),
        "content": _hash_files(root, ("cartridges/**/*.json", "cartridges/**/*.jsonl", "cartridges/**/*.ndjson",
                                     "src/prepzy_check/families/**/*.json")),   # overlay, families, bank families, library
        "tests": _hash_files(root, ("tests/**/*.py",)),
    }


def build_record(root: str | Path, *, calibration_fingerprint: str | None = None,
                 benchmark_fingerprint: str | None = None) -> ReleaseRecord:
    fp = fingerprint(root)
    v = versions()
    return ReleaseRecord(RELEASE_VERSION, RELEASE_SCHEMA, v["engine"], v["taxonomy"],
                         fp["content"], fp["source"], calibration_fingerprint,
                         benchmark_fingerprint)


def load_release_record(path: str | Path | None = None) -> ReleaseRecord | None:
    path = Path(path or os.environ.get("PREPZY_RELEASE_RECORD", "release_record.json"))
    if not path.exists():
        return None
    raw = json.loads(path.read_text(encoding="utf-8"))
    required = {"release", "schema", "engine", "taxonomy", "content_fingerprint", "source_fingerprint"}
    if not required <= raw.keys():
        raise ValueError("release record is missing required fields")
    return ReleaseRecord(**{k: raw.get(k) for k in ReleaseRecord.__dataclass_fields__})


def verify_record(root: str | Path, record: ReleaseRecord) -> tuple[bool, list[str]]:
    current = build_record(root)
    reasons: list[str] = []
    for field in ("release", "schema", "engine", "taxonomy", "content_fingerprint", "source_fingerprint"):
        if getattr(record, field) != getattr(current, field):
            reasons.append(f"{field} mismatch")
    return not reasons, reasons


def write_record(root: str | Path, path: str | Path = "release_record.json", *,
                 benchmark_report: str | Path | None = None) -> Path:
    """Write the release record. `benchmark_report` (the JSON written by `tools benchmark --out`) is
    hashed into `benchmark_fingerprint`, so the record names the exact gate report of this release."""
    root = Path(root)
    out = root / path
    bench = None
    if benchmark_report is not None:
        bench = hashlib.sha256((root / benchmark_report).read_bytes()).hexdigest()
    out.write_text(json.dumps(build_record(root, benchmark_fingerprint=bench).as_dict(), indent=2,
                              sort_keys=True) + "\n", encoding="utf-8")
    return out
