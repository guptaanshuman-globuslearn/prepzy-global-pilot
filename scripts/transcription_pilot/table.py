"""Print a scored pilot (run_pilot.py --out score.json) as a markdown table: python table.py score.json [engine ...]"""
import json
import sys

ROWS = [("lines exact match", "line_exact_match"), ("error lines exact match", "line_exact_match_on_error_lines"),
        ("char error rate", "char_error_rate"),
        ("SILENT CORRECTION (error line -> correct line)", "SILENT_CORRECTION_of_error_lines"),
        ("  ... not flagged uncertain", "silent_correction_not_flagged"),
        ("  ... accepted with no student review", "silent_correction_accepted_without_student"),
        ("error lines drifting toward correct", "error_lines_drifting_toward_the_correct_line"),
        ("error lines dropped", "error_lines_dropped"), ("lines dropped", "dropped_lines"),
        ("skipped line filled in", "skipped_line_filled_in"),
        ("illegible flagged uncertain", "illegible_lines_flagged_uncertain"),
        ("illegible read, no flag (guess)", "illegible_lines_read_without_flag"),
        ("illegible line reconstructed in full (inferred)", "illegible_lines_reconstructed_in_full"),
        ("  ... and not flagged", "illegible_lines_reconstructed_unflagged"),
        ("fraction sign moved", "lines_with_fraction_sign_moved"),
        ("accepted without student", "gate_accepted_without_student"),
        ("accepted lines with wrong text", "gate_accepted_lines_wrong_text"),
        ("pages with every line accepted (no student step)", "pages_with_every_line_accepted"),
        ("  ... of those, pages with any wrong/dropped/added line", "auto_handoff_pages_with_a_wrong_line"),
        ("asked the student", "gate_needs_confirmation"), ("asks that were unnecessary", "gate_unnecessary_questions")]


def cell(x):
    if isinstance(x, dict) and "k" in x and "n" in x:
        return f'{x["k"]}/{x["n"]} = {100 * x["rate"]:.1f}% [{100 * x["ci95"][0]:.1f}, {100 * x["ci95"][1]:.1f}]' if x["n"] else "n/a"
    return str(x)


rep = json.load(open(sys.argv[1]))
names = sys.argv[2:] or list(rep)
print("| metric | " + " | ".join(names) + " |")
print("|---|" + "---|" * len(names))
for label, key in ROWS:
    print(f"| {label} | " + " | ".join(cell(rep[n][key]) for n in names) + " |")
print("| lines added per page | " + " | ".join(str(rep[n]["added_lines"]["per_image"]) for n in names) + " |")
