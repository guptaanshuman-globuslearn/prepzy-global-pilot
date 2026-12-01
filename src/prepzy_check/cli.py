"""Check working from the command line, offline.

    python -m prepzy_check.cli --cartridge sat_math --question sat-psd-001 \\
        --working "20% of 40 = 8" "40 + 8 = 48" "Answer: B"

    python -m prepzy_check.cli --cartridge sat_math \\
        --question-text "A jacket costs $40 after a 20% discount..." --working-file mine.txt

    python -m prepzy_check.cli --list sat_math         # the questions in a cartridge
    add --json to print the full result
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from prepzy_check.cartridge import load_all
from prepzy_check.checker import Checker, CheckRequest

ROOT = Path(__file__).resolve().parents[2]
MARK = {"ok": "✓", "wrong": "✗", "off_track": "!", "look_again": "?", "unchecked": "·",
        "answer": "→", "after_error": " "}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check SAT/GRE working against a cartridge.")
    parser.add_argument("--cartridges", default=str(ROOT / "cartridges"))
    parser.add_argument("--cartridge", default="sat_math")
    parser.add_argument("--question", help="question id in the cartridge")
    parser.add_argument("--question-text", help="the question as text (searched for)")
    parser.add_argument("--working", nargs="*", help="one argument per line of working")
    parser.add_argument("--working-file", help="a text file, one line of working per line")
    parser.add_argument("--list", metavar="CARTRIDGE", help="list a cartridge's questions")
    parser.add_argument("--json", action="store_true", help="print the full JSON result")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    cartridges = load_all(args.cartridges)
    if args.list:
        for q in cartridges[args.list].questions.values():
            print(f"{q.id:<14} {q.content_area:<36} {q.question[:70]}")
        return 0
    if args.working_file:
        working = Path(args.working_file).read_text(encoding="utf-8")
    elif args.working:
        working = "\n".join(args.working)
    else:
        parser.error("give --working or --working-file")

    result = Checker(cartridges).check(CheckRequest(
        cartridge=args.cartridge, question_id=args.question,
        question_text=args.question_text, working_text=working))
    if args.json:
        print(result.model_dump_json(indent=2))
        return 0

    print(f"\n{result.headline}\n")
    for line in result.lines:
        print(f"  {MARK.get(line.status, ' ')} {line.index + 1}. {line.text}")
    step = result.first_wrong_step
    if step:
        print(f"\n  Line {step.line_number} [{step.basis}"
              f"{', ' + step.error_type if step.error_type else ''}]: {step.reason}")
        if step.evidence:
            print(f"  Proof: {step.evidence}")
    e = result.explanation
    if e and result.verdict == "incorrect":
        if e.corrected_step:
            print(f"\n  Corrected step: {e.corrected_step}")
        print(f"  Correct answer: {e.correct_answer}")
        print("  Solution:\n" + "\n".join(f"    {s}" for s in e.full_solution))
        if e.faster_method:
            print(f"  Faster: {e.faster_method}")
    if result.doubt_solver:
        print("\n  → Step-by-step doubt solver handoff ready "
              f"({json.dumps(result.doubt_solver['payload']['contract'])}); --json to see it")
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
