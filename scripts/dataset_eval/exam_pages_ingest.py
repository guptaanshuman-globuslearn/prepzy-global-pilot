"""Run the app's page ingest and quality flags over the anonymised exam-paper subset (Dataset 1).

    PYTHONPATH=src python scripts/dataset_eval/exam_pages_ingest.py <01_exam_papers_clean folder>

Real phone/scanner pages with bleed-through, mixed pens and ruled margins: every flag here is a false alarm
(the subset has no teacher marks, no blank pages). Data: Mendeley sf3kvjwknt (CC BY 4.0), anonymised by Prepzy;
not stored in this repository."""
import collections
import json
import statistics
import sys
from pathlib import Path

from prepzy_check.transcribe import ingest


def main(folder):
    folder = Path(folder)
    man = json.loads((folder / "manifest.json").read_text())
    flags, ratios, reds, n = collections.Counter(), [], [], 0
    for s in man["students"]:
        for p in s["pages"]:
            _, pages = ingest.ingest([(folder / p["file"]).read_bytes()])
            q = pages[0].quality
            n += 1
            flags.update(q["flags"])
            ratios.append(q["sharpness_ratio"])
            reds.append(q["red_fraction"])
    out = {"pages": n, "flags": dict(flags), "false_alarm_flags": sum(flags.values()),
           "sharpness_ratio": {"min": min(ratios), "median": statistics.median(ratios)},
           "red_fraction_max": max(reds), "red_marks_threshold": ingest.RED_MARKS_FRACTION}
    print(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    main(sys.argv[1])
