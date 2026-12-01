"""Abstention report (Round 5, Part 3): of the typed lines the checker looked at, what share did it prove wrong, prove
right, or decline to judge (abstain)? Split by exam and by bank question versus question not in the bank.

REPORT ONLY. This module reads stored check results; it imports nothing from the checker and changes no verdict,
setting or threshold. It writes nothing.

Whose data is read (all rules are checked in code, and tests pin them)
  * Only students who said yes to research use of their de-identified records, and who were certainly adults when
    they said it (`consent.research_consenters`: latest choice is yes, conservative birth-year rule). A student who
    withdrew, a possible minor, and a student whose age is unknown are never read, and a guardian's approval does not
    stand in for this choice. An erased account has no row in `accounts`, so it cannot be read either.
  * Only typed working (`input_mode = 'typed'`); photo and pad checks have a different abstention story.
  * Output is aggregate counts and shares only: no student id, no question id, no line text. Any cell covering fewer
    than `min_cell` students is suppressed (the counts are replaced by None) so a small group cannot be picked out.

What is counted, per line of typed working
  proved_right   the engine proved the line true            (line status "ok")
  proved_wrong   the engine proved the line false           (line status "wrong")
  abstained      the checker would not judge the line       ("unchecked", "look_again", "off_track", anything else)
  not_judged     the final-answer line and lines after the first proven error; kept out of every share, shown as a count
Shares are of the judged lines (proved_right + proved_wrong + abstained).

Data caveat: line results live in `check_attempts.result_json`, which retention deletes after one day (the history
that lasts is `attempts` / `learning_events`, which hold no per-line verdicts). Run this report at least daily, or
over the day's window of a test session, and keep only the aggregate output. No new table is created.
"""

from __future__ import annotations

import json
from collections import defaultdict
from typing import Any

from prepzy_check import consent

MIN_CELL_DEFAULT = 5
PROVED_RIGHT, PROVED_WRONG, ABSTAINED, NOT_JUDGED = "proved_right", "proved_wrong", "abstained", "not_judged"
_STATUS = {"ok": PROVED_RIGHT, "wrong": PROVED_WRONG, "answer": NOT_JUDGED, "after_error": NOT_JUDGED}
SOURCES = ("bank", "off_bank")


def classify_line(status: str | None) -> str:
    """Map one line status of a stored check result to a bucket. Unknown statuses count as abstained (never as proof)."""
    return _STATUS.get(status or "", ABSTAINED)


def classify_result(result: dict[str, Any]) -> tuple[str, str, dict[str, int]]:
    """(exam, source, bucket counts) for one stored check result (a CheckResult as a dict)."""
    q = result.get("question") or {}
    exam = str(q.get("exam") or "unknown")
    source = "bank" if q.get("question_id") else "off_bank"
    counts = {PROVED_RIGHT: 0, PROVED_WRONG: 0, ABSTAINED: 0, NOT_JUDGED: 0}
    for line in result.get("lines") or []:
        counts[classify_line(line.get("status"))] += 1
    return exam, source, counts


def consented_students(store) -> set[str]:
    """Adults with a standing yes to research use who still have an account (erased accounts have no row)."""
    existing = {r["id"] for r in store.all("SELECT id FROM accounts")}
    return {s for s in consent.research_consenters(store) if s in existing}


def _share(n: int, total: int) -> float | None:
    return round(n / total, 4) if total else None


def build_report(store, *, min_cell: int = MIN_CELL_DEFAULT) -> dict[str, Any]:
    """Aggregate abstention shares for consented typed checks. Pure read."""
    allowed = consented_students(store)
    cells: dict[tuple[str, str], dict[str, Any]] = defaultdict(
        lambda: {"students": set(), "checks": 0, PROVED_RIGHT: 0, PROVED_WRONG: 0, ABSTAINED: 0, NOT_JUDGED: 0})
    rows = store.all("SELECT student, result_json FROM check_attempts WHERE input_mode='typed' "
                     "AND state IN ('checked', 'completed') AND result_json IS NOT NULL")
    for r in rows:
        if r["student"] not in allowed:
            continue
        try:
            exam, source, counts = classify_result(json.loads(r["result_json"]))
        except (ValueError, TypeError, AttributeError):
            continue                                   # an unreadable row is skipped, never guessed at
        c = cells[(exam, source)]
        c["students"].add(r["student"])
        c["checks"] += 1
        for k, v in counts.items():
            c[k] += v

    out_cells = []
    for (exam, source), c in sorted(cells.items()):
        n_students = len(c["students"])
        judged = c[PROVED_RIGHT] + c[PROVED_WRONG] + c[ABSTAINED]
        cell: dict[str, Any] = {"exam": exam, "source": source, "students": n_students}
        if n_students < min_cell:
            cell.update(suppressed=True, checks=None, judged_lines=None, not_judged_lines=None,
                        proved_right=None, proved_wrong=None, abstained=None,
                        share_proved_right=None, share_proved_wrong=None, share_abstained=None)
        else:
            cell.update(suppressed=False, checks=c["checks"], judged_lines=judged, not_judged_lines=c[NOT_JUDGED],
                        proved_right=c[PROVED_RIGHT], proved_wrong=c[PROVED_WRONG], abstained=c[ABSTAINED],
                        share_proved_right=_share(c[PROVED_RIGHT], judged),
                        share_proved_wrong=_share(c[PROVED_WRONG], judged),
                        share_abstained=_share(c[ABSTAINED], judged))
        out_cells.append(cell)
    return {"report": "abstention", "report_only": True, "input": "typed", "min_cell": min_cell,
            "consented_students": len(allowed), "cells": out_cells,
            "note": "Shares are of judged lines. Cells under min_cell students are suppressed. Line results are kept "
                    "one day, so this covers recent checks only. Report only: the checker is not changed."}


def format_table(report: dict[str, Any]) -> str:
    """A small plain-text table for the owner."""
    head = f"{'exam':<12}{'questions':<10}{'students':>9}{'judged':>8}{'right':>8}{'wrong':>8}{'abstain':>9}"
    lines = [head, "-" * len(head)]
    pct = lambda v: "-" if v is None else f"{v * 100:.1f}%"  # noqa: E731
    for c in report["cells"]:
        src = "in bank" if c["source"] == "bank" else "off bank"
        if c["suppressed"]:
            lines.append(f"{c['exam']:<12}{src:<10}{c['students']:>9}   (too few students to show)")
        else:
            lines.append(f"{c['exam']:<12}{src:<10}{c['students']:>9}{c['judged_lines']:>8}"
                         f"{pct(c['share_proved_right']):>8}{pct(c['share_proved_wrong']):>8}"
                         f"{pct(c['share_abstained']):>9}")
    lines.append(report["note"])
    return "\n".join(lines)


def load_fixture(store, data: dict[str, Any]) -> None:
    """Load a fixture ({accounts: [...], research: [...], checks: [...]}) into a store, for tests and dry runs."""
    with store.tx() as c:
        for a in data.get("accounts", []):
            c.execute("INSERT INTO accounts(id, email, pw_hash, birth_year, guardian_consent_at) VALUES (?,?,?,?,?)",
                      (a["id"], f"{a['id']}@example.test", "x", a.get("birth_year"), a.get("guardian_consent_at")))
        for r in data.get("research", []):
            c.execute("INSERT INTO legal_acceptance(student, document, version, accepted, method, at) "
                      "VALUES (?,?,?,?,?,?)",
                      (r["student"], "research", consent.RESEARCH_TEXT_VERSION, int(r["accepted"]), "settings", r["at"]))
        for i, k in enumerate(data.get("checks", [])):
            c.execute("INSERT INTO check_attempts(student, attempt_key, input_mode, state, result_json) "
                      "VALUES (?,?,?,?,?)",
                      (k["student"], f"fx{i}", k.get("input_mode", "typed"), k.get("state", "completed"),
                       json.dumps(k["result"])))
