"""Pool several synthetic sets (seeds) per condition and judge the approval criteria of docs/65 section 11.

    PYTHONPATH=src python scripts/transcription_pilot/pool.py OUT.json clean:DIR1,DIR2,DIR3 stress:DIR4,DIR5,DIR6 \
        --designs mini_faithful2+mathpix,nano_faithful2+mathpix,mini_repo+mathpix,mathpix,mini_faithful2,nano_faithful2

Reads DIR/results/<design>.json written by run_pilot.py (replayed from its cache, no new calls). A design with a
'+' is the shipped ConsensusReader (primary + Mathpix). For the two-reader designs the gate is scored twice: as
shipped, and with the page-quality heuristic ignored (every 640 px stress page is flagged small and would be asked
about line by line, which hides what the agreement rule does).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from prepzy_check.transcribe import pilot
from prepzy_check.transcribe.pilot import wilson


def pooled(dirs: list[Path], design: str, ignore: frozenset) -> dict:
    t = pilot.Tally()
    for d in dirs:
        man = json.loads((d / "manifest.json").read_text())["images"]
        res = json.loads((d / "results" / f"{design}.json").read_text())
        for m in man:
            r = res[m["image"]]
            pilot.score_page(t, m, r["lines"], status=r["status"], ignore=ignore)
    out = pilot.summarise(t)
    out["_tally"] = {"error_lines": t.err_lines, "lines": t.lines_truth, "accepted": t.accepted, "images": t.images}
    return out


def verdict(cond: str, view: str, s: dict) -> dict:
    """The S criteria for one two-reader design in one condition."""
    ne = s["_tally"]["error_lines"]
    acc_silent = s["gate_silent_correction_accepted"]
    s1_hi = wilson(acc_silent, ne)[1]
    v = {"S1_silent_accepted_k": acc_silent, "S1_n_error_lines": ne, "S1_upper95": round(s1_hi, 4),
         "S1_pass": acc_silent == 0 and ne >= 381 and s1_hi <= 0.01,
         "S3_corrected_only_option_asked": s["no_default"]["error_lines_asked_with_only_the_corrected_reading"],
         "S3_corrected_among_two_offered": s["no_default"]["error_lines_corrected_reading_offered_not_default"],
         "S4_blotted_accepted_without_student": s["illegible_lines_accepted_without_student"],
         "S5_accepted_wrong_text": s["gate_accepted_lines_wrong_text"],
         "S6_asked": s["gate_needs_confirmation"]}
    v["S4_pass"] = (v["S4_blotted_accepted_without_student"]["rate"] or 0) <= 0.10
    v["S5_pass"] = (v["S5_accepted_wrong_text"]["rate"] or 0) <= 0.02 and (v["S5_accepted_wrong_text"]["ci95"] or [0, 0])[1] <= 0.04 \
        if v["S5_accepted_wrong_text"]["n"] else True
    v["S6_pass"] = (v["S6_asked"]["rate"] or 0) <= 0.40
    return v


def main(argv: list[str]) -> None:
    out = Path(argv[0])
    designs = argv[argv.index("--designs") + 1].split(",")
    conds = {a.split(":", 1)[0]: [Path(p) for p in a.split(":", 1)[1].split(",")] for a in argv[1:] if ":" in a and not a.startswith("--")}
    report: dict = {"conditions": {}}
    for cond, dirs in conds.items():
        rows = {}
        for d in designs:
            views = (("as_shipped", frozenset()), ("page_quality_ignored", frozenset({"page_quality"}))) if "+" in d else (("single", frozenset()),)
            for name, ign in views:
                rows[f"{d}@{name}"] = pooled(dirs, d, ign)
        report["conditions"][cond] = {"sets": [str(p.name) for p in dirs], "designs": rows,
                                      "verdicts": {k: verdict(cond, k.split("@")[1], v) for k, v in rows.items() if "+" in k}}
    out.write_text(json.dumps(report, indent=1))
    print(f"wrote {out}")


if __name__ == "__main__":
    main(sys.argv[1:])
