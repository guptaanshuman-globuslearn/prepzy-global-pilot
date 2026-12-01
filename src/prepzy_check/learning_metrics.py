"""Is the mistake-fixing loop working? Aggregates for staff (v0.22.1, Round 2).

GET /v1/admin/learning-loop reads the learning ledger and the remediation episodes and answers, for episodes
opened in the window under the current engine rules (learning.RULES_VERSION):

  funnel     opened -> practised -> reached delayed review -> reached transfer -> mastered; each stage is a rate
             over the stage before it, so every number carries its own denominator
  repair     of episodes where a wrong line was proven, how many the student rewrote correctly (guided, never
             counted as mastery)
  evidence   how mastery was shown: worked steps checked by code, or final answers only
  returns    mastered episodes whose pattern came back (a new episode with reason "recurred")
  hints      share of remediation answers given after a hint (not independent, so not evidence)
  input      the input mode of the checks that started episodes

Rules every cell follows (the same as analytics.py):
  * the unit is the remediation episode, but a cell is shown only when at least analytics.MIN_CELL distinct
    students stand behind it; otherwise it is suppressed and says so
  * every rate carries a Wilson 95% interval and its n
  * adult accounts only, by the conservative birth-year rule analytics uses; possible minors and unknown ages
    are never counted, even in aggregate
  * no response text, item text or student id leaves this module
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from prepzy_check import consent
from prepzy_check.analytics import min_cell
from prepzy_check.intelligence import wilson
from prepzy_check.learning import RULES_VERSION

WINDOW_WEEKS = 12


def adults(db, now: datetime) -> set[str]:
    """Students counted in aggregates: adults by the conservative birth-year rule (analytics.py)."""
    return {r["id"] for r in db.all("SELECT id, birth_year FROM accounts WHERE birth_year IS NOT NULL")
            if now.year - int(r["birth_year"]) - 1 > consent.ADULT_AGE}


def cell(k: int, n: int, students: int) -> dict[str, Any]:
    """A rate with its Wilson interval and n, suppressed when fewer than min_cell() students stand behind it."""
    if students < min_cell() or n == 0:
        return {"suppressed": True, "students": f"<{min_cell()}"}
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "students": students, "rate": round(k / n, 4), "interval": [round(lo, 4), round(hi, 4)]}


def _stage(rows: list[dict], test) -> tuple[list[dict], dict[str, Any]]:
    hit = [r for r in rows if test(r)]
    return hit, cell(len(hit), len(rows), len({r["student"] for r in rows}))


def learning_loop(db, *, cartridges: dict | None = None, weeks: int = WINDOW_WEEKS, cartridge: str | None = None,
                  now: datetime | None = None) -> dict[str, Any]:
    now = now or datetime.now(timezone.utc)
    since = (now - timedelta(weeks=weeks)).strftime("%Y-%m-%d %H:%M:%S")
    counted = adults(db, now)
    args: list[Any] = [since, RULES_VERSION]
    where = "opened_at >= ? AND rules_version = ?"
    if cartridge:
        where += " AND cartridge = ?"
        args.append(cartridge)
    eps = [dict(r) for r in db.all(f"SELECT id, student, cartridge, number, reason, state, close_reason, opened_event "
                                   f"FROM remediation_episodes WHERE {where}", tuple(args))
           if r["student"] in counted]
    by_ep: dict[str, list[dict]] = {e["id"]: [] for e in eps}
    if eps:
        marks = ",".join("?" for _ in eps)
        for r in db.all(f"SELECT id, episode_id, kind, correct, independent, hint_level, detail FROM learning_events "
                        f"WHERE episode_id IN ({marks})", tuple(by_ep)):
            by_ep[r["episode_id"]].append(dict(r))
    for e in eps:
        ev = by_ep[e["id"]]
        kinds = {x["kind"] for x in ev}
        e["practised"] = any(k.startswith("attempt:remediation") for k in kinds)
        e["reviewed"] = "attempt:remediation:review" in kinds
        e["transfer"] = "attempt:remediation:transfer" in kinds
        e["mastered"] = e["close_reason"] == "mastered"
        details = [json.loads(x["detail"]) if x["detail"] else {} for x in ev]
        e["proven"] = any(x["kind"] == "attempt:check" and d.get("first_error") for x, d in zip(ev, details))
        e["repair_tried"] = "repair" in kinds
        e["repaired"] = any(x["kind"] == "repair" and x["correct"] == 1 for x in ev)
        won = [d for x, d in zip(ev, details) if x["kind"] == "attempt:remediation:transfer" and x["correct"] == 1
               and x["independent"] == 1]
        e["worked"] = bool(won) and won[-1].get("evidence") == "worked"
        opener = next(((x, d) for x, d in zip(ev, details) if x["id"] == e["opened_event"]), None)
        if opener is None:
            e["input_mode"] = "unknown"
        elif opener[0]["kind"] == "attempt:check":
            e["input_mode"] = opener[1].get("input_mode") or "typed"
        else:
            e["input_mode"] = opener[0]["kind"].split(":", 1)[-1]          # practice, mock, ...
        e["answers"] = [x for x in ev if x["kind"].startswith("attempt:remediation")]
    practised, c_pr = _stage(eps, lambda e: e["practised"])
    reviewed, c_rv = _stage(practised, lambda e: e["reviewed"])
    transfer, c_tr = _stage(reviewed, lambda e: e["transfer"])
    mastered, c_ma = _stage(transfer, lambda e: e["mastered"])
    proven = [e for e in eps if e["proven"]]
    _, c_try = _stage(proven, lambda e: e["repair_tried"])
    _, c_rep = _stage([e for e in proven if e["repair_tried"]], lambda e: e["repaired"])
    _, c_worked = _stage(mastered, lambda e: e["worked"])
    # a mastered episode "returned" when the same mistake later opened a recurred episode (any time up to now)
    returned = 0
    for e in mastered:
        mid = db.one("SELECT mistake_id FROM remediation_episodes WHERE id=?", (e["id"],))["mistake_id"]
        returned += bool(db.one("SELECT 1 FROM remediation_episodes WHERE mistake_id=? AND number>? "
                                "AND reason='recurred'", (mid, e["number"])))
    answers = [a for e in eps for a in e["answers"]]
    hinted = sum(1 for a in answers if a["hint_level"])
    students = len({e["student"] for e in eps})
    modes: dict[str, list[dict]] = {}
    for e in eps:
        modes.setdefault(e["input_mode"], []).append(e)
    return {
        "window": {"weeks": weeks, "since": since, "cartridge": cartridge, "rules_version": RULES_VERSION},
        "population": "Adult accounts only (the analytics birth-year rule). Unit: remediation episode. Cells with "
                      f"fewer than {min_cell()} students are suppressed; rates carry Wilson 95% intervals.",
        "episodes": len(eps) if students >= min_cell() else None, "students": students if students >= min_cell() else None,
        "funnel": {"practised": c_pr, "reached_review": c_rv, "reached_transfer": c_tr, "mastered": c_ma},
        "repair": {"tried_when_proven": c_try, "rewritten_correctly": c_rep},
        "mastery_evidence": {"worked_steps": c_worked},
        "returned_after_mastery": cell(returned, len(mastered), len({e["student"] for e in mastered})),
        "hinted_answers": cell(hinted, len(answers), students),
        "started_from": {m: cell(len(v), len(eps), students) | {"from_students": len({e["student"] for e in v})}
                         if len({e["student"] for e in v}) >= min_cell() else {"suppressed": True,
                                                                             "students": f"<{min_cell()}"}
                         for m, v in sorted(modes.items())},
        "definitions": DEFINITIONS,
        "transfer_coverage": transfer_coverage(cartridges) if cartridges else None,
    }


DEFINITIONS = {
    "practised": "episodes with at least one answer on a fresh remediation question / episodes opened",
    "reached_review": "of those, episodes with a delayed-review answer",
    "reached_transfer": "of those, episodes with a transfer-check answer",
    "mastered": "of those, episodes closed as mastered",
    "tried_when_proven": "episodes whose check proved a first wrong line, where the student tried to rewrite it",
    "rewritten_correctly": "of those, episodes with a correct rewrite (guided repair, never counted as mastery)",
    "worked_steps": "mastered episodes whose winning transfer answer had its working checked step by step",
    "returned_after_mastery": "mastered episodes whose pattern later opened a new episode",
    "hinted_answers": "remediation answers given after a hint (not independent evidence) / all remediation answers",
    "started_from": "share of episodes by what started them: the input mode of a working check, or practice / mock",
}


def transfer_coverage(cartridges: dict, cartridge_ids=None) -> dict[str, Any]:
    """Content KPI (dev(7) review P0.1): for every skill + misconception the bank can diagnose, is there a SECOND
    family that sets the same trap? Without one, a pattern can be fixed on fresh questions but never confirmed on a
    different kind of question, so it is never marked mastered. No student data."""
    from prepzy_check.learning import _template
    from prepzy_check.templates import TEMPLATES
    from prepzy_check import catalog
    ids = list(cartridge_ids or [c for c in catalog.LIVE if c in cartridges])
    out: dict[str, Any] = {}
    for cid in ids:
        cart = cartridges[cid]
        fams: dict[tuple[str, str], set[str]] = {}
        gens: dict[tuple[str, str], set[str]] = {}
        for q in cart.questions.values():
            for t in q.traps:
                if t.misconception:
                    fams.setdefault((q.skill, t.misconception), set()).add(_template(q))
        for t in TEMPLATES:
            if t.cartridge == cid:
                for m in t.misconceptions:
                    fams.setdefault((t.skill, m), set()).add(t.name)
                    gens.setdefault((t.skill, m), set()).add(t.name)
        # twins come from one generator family; the transfer question must come from a family that is neither the
        # twins' nor the original question's. That always exists with two generator families, or three families.
        # ... and at least one generator family must exist at all, or no twin can be made (helper B finding)
        gaps = sorted(f"{s}:{m}" for (s, m), f in fams.items()
                      if not gens.get((s, m)) or not (len(gens[(s, m)]) >= 2 or len(f) >= 3))
        out[cid] = {"patterns": len(fams), "with_targeted_transfer": len(fams) - len(gaps),
                    "share": round((len(fams) - len(gaps)) / len(fams), 3) if fams else None, "gaps": gaps}
    return out
