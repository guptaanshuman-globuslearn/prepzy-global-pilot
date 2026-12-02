"""Weekly content health report for staff (backlog section 9). Aggregates only; adults only; small groups hidden.

Flags an item (question id) of an open exam when, inside the window:
  odd_correct_rate   the share of adult students' attempts answered right is below LOW_RATE or above HIGH_RATE
                     (a possible wrong key, a broken question, or an item that is far too easy)
  long_time          the median seconds per attempt is above LONG_TIME_FACTOR x the exam's pace
  many_reports       distinct adult students who said "this verdict looks wrong" (check_verdict_reports) or
                     reported an answer-accuracy problem (item_reports, reports.ACCURACY_REASONS)

Privacy (the same rules as analytics.py):
  * Adults only: a student counts only with a known birth year and `year - birth_year - 1 > consent.ADULT_AGE`.
    Unknown age and every possible minor are left out entirely.
  * Small groups hidden: an item's figures are shown only when at least analytics.MIN_CELL distinct adult students
    are behind them (attempts for the rate and time, reporters for the report count). Below that, only the NUMBER of
    such items is given, never which items.
  * Out: item ids, counts, rates with a Wilson 95% interval, medians. Never a student id, email, note, answer or
    working. Staff read individual reports in the CMS (item reports queue, Pilot monitor), where every view is audited.
"""

from __future__ import annotations

import statistics
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from prepzy_check import consent
from prepzy_check.analytics import MIN_CELL
from prepzy_check.catalog import LIVE
from prepzy_check.intelligence import wilson
from prepzy_check.reports import ACCURACY_REASONS

LOW_RATE = 0.20
HIGH_RATE = 0.98
LONG_TIME_FACTOR = 2.5
PACE_SECONDS = {"sat_math": 95, "gre_quant": 105, "gmat_quant": 128}   # official time per question, rounded
DEFAULT_PACE = 120


def _adult(birth_year, year: int) -> bool:
    try:
        return birth_year is not None and year - int(birth_year) - 1 > consent.ADULT_AGE
    except (TypeError, ValueError):
        return False


def build(db, *, days: int = 7, now: datetime | None = None, min_cell: int = MIN_CELL,
          exams: tuple[str, ...] = LIVE) -> dict:
    now = now or datetime.now(timezone.utc)
    since = (now - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    adults = {r["id"] for r in db.all("SELECT id, birth_year FROM accounts") if _adult(r["birth_year"], now.year)}
    marks = ",".join("?" * len(exams))

    att: dict[tuple, dict] = defaultdict(lambda: {"students": set(), "n": 0, "right": 0, "seconds": []})
    for r in db.all(f"SELECT student, cartridge, item_id, correct, seconds FROM attempts "
                    f"WHERE at >= ? AND cartridge IN ({marks})", (since, *exams)):
        if r["student"] not in adults:
            continue
        a = att[(r["cartridge"], r["item_id"])]
        a["students"].add(r["student"])
        a["n"] += 1
        a["right"] += int(bool(r["correct"]))
        if r["seconds"] is not None and float(r["seconds"]) > 0:
            a["seconds"].append(float(r["seconds"]))

    reporters: dict[tuple, set] = defaultdict(set)
    for r in db.all(f"SELECT student, cartridge, question_id FROM check_verdict_reports "
                    f"WHERE created >= ? AND cartridge IN ({marks}) AND question_id IS NOT NULL", (since, *exams)):
        if r["student"] in adults:
            reporters[(r["cartridge"], r["question_id"])].add(r["student"])
    rmarks = ",".join("?" * len(ACCURACY_REASONS))
    for r in db.all(f"SELECT student, cartridge, item_id FROM item_reports WHERE created >= ? AND "
                    f"cartridge IN ({marks}) AND reason IN ({rmarks})", (since, *exams, *ACCURACY_REASONS)):
        if r["student"] in adults:
            reporters[(r["cartridge"], r["item_id"])].add(r["student"])

    flagged: list[dict] = []
    hidden_items = 0
    shown_items = 0
    for key in sorted(set(att) | set(reporters)):
        cart, item = key
        row: dict = {"cartridge": cart, "item_id": item, "flags": []}
        a = att.get(key)
        enough_attempts = a is not None and len(a["students"]) >= min_cell
        enough_reports = len(reporters.get(key, ())) >= min_cell
        if not (enough_attempts or enough_reports):
            hidden_items += 1
            continue
        shown_items += 1
        if enough_attempts:
            rate = a["right"] / a["n"]
            lo, hi = wilson(a["right"], a["n"])
            row.update(students=len(a["students"]), attempts=a["n"], correct_rate=round(rate, 3),
                       correct_rate_95=[round(lo, 3), round(hi, 3)])
            if rate < LOW_RATE or rate > HIGH_RATE:
                row["flags"].append("odd_correct_rate")
            if len(a["seconds"]) >= min_cell:
                med = statistics.median(a["seconds"])
                row["median_seconds"] = round(med, 1)
                if med > LONG_TIME_FACTOR * PACE_SECONDS.get(cart, DEFAULT_PACE):
                    row["flags"].append("long_time")
        if enough_reports:
            row["reporters"] = len(reporters[key])
            row["flags"].append("many_reports")
        if row["flags"]:
            flagged.append(row)
    flagged.sort(key=lambda r: (-len(r["flags"]), -r.get("reporters", 0), r["cartridge"], r["item_id"]))
    return {"window_days": days, "since": since, "generated_at": now.strftime("%Y-%m-%d %H:%M:%S"),
            "min_group": min_cell, "adults_only": True, "items_shown": shown_items,
            "items_hidden_small_group": hidden_items, "flagged": flagged,
            "thresholds": {"low_rate": LOW_RATE, "high_rate": HIGH_RATE, "long_time_factor": LONG_TIME_FACTOR,
                           "pace_seconds": PACE_SECONDS}}


def text(report: dict) -> str:
    out = [f"# Content health, last {report['window_days']} days (generated {report['generated_at']} UTC)", "",
           f"Adults only. Groups under {report['min_group']} students hidden: {report['items_hidden_small_group']} "
           f"item(s) not shown; {report['items_shown']} item(s) with enough data.", ""]
    if not report["flagged"]:
        out.append("No item flagged.")
        return "\n".join(out)
    out += ["| Exam | Item | Flags | Students | Correct rate (95%) | Median s | Reporters |", "|---|---|---|---|---|---|---|"]
    for r in report["flagged"]:
        ci = r.get("correct_rate_95")
        rate = f"{100 * r['correct_rate']:.0f}% ({100 * ci[0]:.0f}-{100 * ci[1]:.0f})" if ci else "-"
        out.append(f"| {r['cartridge']} | {r['item_id']} | {', '.join(r['flags'])} | {r.get('students', '-')} | "
                   f"{rate} | {r.get('median_seconds', '-')} | {r.get('reporters', '-')} |")
    out += ["", "Next step: open each item in the CMS (content review, item reports queue). A wrong key is pulled "
                "there; a confirmed false verdict goes into the checker golden set (scripts/golden_check.py add)."]
    return "\n".join(out)
