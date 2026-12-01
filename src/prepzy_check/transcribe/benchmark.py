"""Benchmark a reader through the transcription pipeline (docs/54 section 6).

    PYTHONPATH=src python -m prepzy_check.transcribe.benchmark manifest.json [--reader mathpix|vision]

Manifest: a JSON list of {"image": "path relative to the manifest", "truth": ["line as written", ...]}, one
entry per page, with ground truth typed by a person from the page (what was WRITTEN, mistakes included).

Pass the reader the app uses. Since v0.22.1 a single reader never auto-accepts a line, so its silent
alteration rate is 0 by construction; the meaningful measurement is the two-reader ConsensusReader.

The metric that matters most is `silent_alteration_rate`: lines the pipeline would accept WITHOUT asking the
student whose text differs from what was written. A reader that reads well but is confidently wrong on 1%
of lines is worse here than one that asks more often. Lines are aligned by position; a page whose line count
differs from the truth is reported as `line_count_mismatch` and its lines are not scored, so a misaligned
page can never be counted as a pass. No numbers in this repository come from a real corpus yet.
"""

from __future__ import annotations

import json
import re
import statistics
import sys
from pathlib import Path

from prepzy_check.transcribe import ingest, pipeline

_WS = re.compile(r"\s+")


def _norm(text: str) -> str:
    return _WS.sub("", text or "").replace("\\cdot", "*").replace("\\times", "*")


def run(reader, manifest_path: str | Path, *, accept: float | None = None) -> dict:
    manifest_path = Path(manifest_path)
    cases = json.loads(manifest_path.read_text())
    scored = exact = accepted = silent = flagged = false_flags = mismatched = unreadable = 0
    latencies = []
    for case in cases:
        data = (manifest_path.parent / case["image"]).read_bytes()
        _, pages = ingest.ingest([data])
        reading = pipeline.read_pages(reader, pages, None, accept=accept, env={})[0]
        latencies.append(reading.latency_ms)
        if reading.status == "unreadable":
            unreadable += 1
            continue
        truth = case["truth"]
        if len(truth) != len(reading.lines):
            mismatched += 1
            continue
        for line, want in zip(reading.lines, truth):
            scored += 1
            same = _norm(line["latex"]) == _norm(want)
            exact += same
            if line["state"] == "accepted":
                accepted += 1
                silent += not same
            else:
                flagged += 1
                false_flags += same
    rate = (lambda n, d: round(n / d, 4) if d else None)
    return {
        "pages": len(cases), "unreadable_pages": unreadable, "line_count_mismatch": mismatched,
        "lines_scored": scored, "line_exact_match": rate(exact, scored),
        "auto_accepted": rate(accepted, scored), "needs_confirmation": rate(flagged, scored),
        "silent_alteration_rate": rate(silent, scored),
        "silent_alterations_among_accepted": rate(silent, accepted),
        "unnecessary_confirmations": rate(false_flags, flagged),
        "latency_ms_p50": statistics.median(latencies) if latencies else None,
        "latency_ms_max": max(latencies) if latencies else None,
        "accept_threshold": pipeline.accept_threshold() if accept is None else accept,
        "reader": pipeline.reader_identity(reader)[0],
    }


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print(__doc__)
        return 2
    from prepzy_check.plugins import MathpixReader, VisionLLMReader
    choice = argv[argv.index("--reader") + 1] if "--reader" in argv else "mathpix"
    if choice == "mathpix":
        reader = MathpixReader.from_env()
    else:                                  # the same pinned, metered model the app would use
        from prepzy_check import ai_cost
        llm = ai_cost.provider_from_env()
        reader = VisionLLMReader(llm) if llm is not None else None
    if reader is None:
        print("no reader configured (set the Mathpix or model environment variables)")
        return 2
    print(json.dumps(run(reader, argv[0]), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
