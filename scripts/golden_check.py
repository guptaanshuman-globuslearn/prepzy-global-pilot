"""Checker golden set runner (backlog section 9; src/prepzy_check/golden.py). Run on every deploy.

    PYTHONPATH=src python scripts/golden_check.py                 # run; exit 1 unless 0 wrong / 0 false alarms / 0 other
    PYTHONPATH=src python scripts/golden_check.py --json          # the same, machine-readable
    PYTHONPATH=src python scripts/golden_check.py build           # regenerate generated cases (keeps reported ones)
    PYTHONPATH=src python scripts/golden_check.py add --cartridge sat_math --question sat-alg-001 \
        --expect correct --working-file working.txt --note "verdict report 2026-12-03, confirmed by checker lead"

`add` records a confirmed "this verdict looks wrong" report so it can never recur: copy ONLY the maths lines of the
working into the file (no names, emails, student ids or the student's note), set --expect to the verdict a person
confirmed is right (and --first-wrong-line for wrong working), commit the fixture with the fix. Until the checker is
fixed the runner fails on that case, which is the point. No model is called; the checker runs code-only.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from prepzy_check import golden  # noqa: E402
from prepzy_check.cartridge import load_all  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", nargs="?", default="run", choices=("run", "build", "add"))
    ap.add_argument("--file", type=Path, default=golden.GOLDEN_PATH)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--cartridge")
    ap.add_argument("--question")
    ap.add_argument("--expect", choices=("correct", "incorrect"))
    ap.add_argument("--first-wrong-line", type=int)
    ap.add_argument("--working-file", type=Path)
    ap.add_argument("--note", default="")
    a = ap.parse_args(argv)
    cartridges = load_all(ROOT / "cartridges")            # the verified (served) bank only
    if a.command == "build":
        cases = golden.build(cartridges, a.file)
        print(f"wrote {len(cases)} cases to {a.file}")
        a.command = "run"
    if a.command == "add":
        if not (a.cartridge and a.question and a.expect and a.working_file):
            ap.error("add needs --cartridge, --question, --expect and --working-file")
        case = golden.add_reported(cartridges, cartridge=a.cartridge, question_id=a.question,
                                   lines=a.working_file.read_text(encoding="utf-8").splitlines(), expect=a.expect,
                                   first_wrong_line=a.first_wrong_line, note=a.note, path=a.file)
        print(f"added {case.id}")
    summary = golden.run(cartridges, golden.load(a.file))
    if a.json:
        print(json.dumps({"set_version": golden.SET_VERSION, "cases": len(summary.outcomes), "ok": summary.ok,
                          "wrong_verdicts": summary.wrong_verdicts, "false_alarms": summary.false_alarms,
                          "abstained": summary.count("abstained"), "stale": summary.count("stale"),
                          "failures": [{"id": o.case.id, "status": o.status, "detail": o.detail}
                                       for o in summary.outcomes if o.status != "ok"]}, indent=1))
    else:
        print(summary.text())
    return 0 if summary.ok else 1


if __name__ == "__main__":
    sys.exit(main())
