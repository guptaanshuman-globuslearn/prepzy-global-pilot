"""Content-gap feedback (freeze brief Q2): where the question bank needs new questions.

Two signals, per exam (cartridge) and skill, read-only:

* Repeated failure. From the practice `attempts` and the mistakes ledger (`mistakes`), over the last WINDOW_DAYS:
  adult accounts only (the same conservative birth-year rule as analytics.py and the AI gate), aggregated per skill.
  A skill is listed when at least `analytics.min_cell()` adult students attempted it, at least that many failed it
  repeatedly (REPEAT or more wrong answers, or a ledger mistake seen REPEAT or more times), and the wrong-answer
  rate is at least FAIL_RATE. Smaller groups are never shown: no count, no rate, not even that the skill had data.
* Thin coverage. From the served bank: fewer than THIN_PER_BAND served questions in a skill and difficulty band.

Nothing here generates, calls a model or publishes. The CMS "Generate" button only opens a write batch (draft
generation request) in the existing work queue; every draft then goes through review and two-person approval.
No student identifier leaves this module.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

from prepzy_check import analytics, consent
from prepzy_check.intelligence import wilson

WINDOW_DAYS = 30
REPEAT = 2                  # wrong answers on the skill (or ledger occurrences) that count as "repeatedly"
FAIL_RATE = 0.5             # wrong-answer rate at or above which a skill is listed
THIN_PER_BAND = 5           # served questions per skill and difficulty band below which coverage is thin
NO_BAND = "unrated"


def _adult_sql(year: int) -> tuple[str, tuple]:
    """Accounts that are adults by the conservative rule (consent.py): year - birth_year - 1 > ADULT_AGE."""
    return ("SELECT id FROM accounts WHERE birth_year IS NOT NULL AND (? - birth_year - 1) > ?",
            (year, consent.ADULT_AGE))


def failing_skills(store, cartridge: str, *, now: datetime | None = None, days: int = WINDOW_DAYS) -> list[dict]:
    now = now or datetime.now(timezone.utc)
    since = (now - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
    adults, args = _adult_sql(now.year)
    try:
        rows = store.all(f"SELECT skill, student, COUNT(*) AS n, SUM(CASE WHEN correct=1 THEN 0 ELSE 1 END) AS wrong "
                         f"FROM attempts WHERE cartridge=? AND at>=? AND skill IS NOT NULL AND skill<>'' "
                         f"AND student IN ({adults}) GROUP BY skill, student", (cartridge, since, *args))
    except Exception:                                      # noqa: BLE001 - no table: no signal, never a guess
        rows = []
    try:
        ledger = store.all(f"SELECT skill, student FROM mistakes WHERE cartridge=? AND last_seen>=? AND occurrences>=? "
                           f"AND mastered_at IS NULL AND student IN ({adults})", (cartridge, since, REPEAT, *args))
    except Exception:                                      # noqa: BLE001
        ledger = []
    per: dict[str, dict[str, Any]] = {}
    for r in rows:
        s = per.setdefault(r["skill"], {"students": set(), "repeat": set(), "n": 0, "wrong": 0})
        s["students"].add(r["student"])
        s["n"] += int(r["n"])
        s["wrong"] += int(r["wrong"] or 0)
        if int(r["wrong"] or 0) >= REPEAT:
            s["repeat"].add(r["student"])
    for r in ledger:
        if r["skill"] in per:
            per[r["skill"]]["repeat"].add(r["student"])
    floor = analytics.min_cell()
    out = []
    for skill, s in per.items():
        students, repeat = len(s["students"]), len(s["repeat"] & s["students"])
        if students < floor or repeat < floor or not s["n"]:
            continue                                       # small groups are hidden entirely
        rate = s["wrong"] / s["n"]
        if rate < FAIL_RATE:
            continue
        lo, hi = wilson(s["wrong"], s["n"])
        out.append({"skill": skill, "students": students, "repeat_failers": repeat, "answers": s["n"],
                    "wrong_rate": round(rate, 3), "wrong_rate_interval": [round(lo, 3), round(hi, 3)]})
    out.sort(key=lambda x: (-x["wrong_rate"], x["skill"]))
    return out


def thin_bands(cart) -> list[dict]:
    """Skill x difficulty bands of the SERVED bank with fewer than THIN_PER_BAND questions."""
    count: dict[tuple[str, str], int] = {}
    bands = sorted({q.difficulty for q in cart.questions.values() if q.difficulty}) or [NO_BAND]
    for q in cart.questions.values():
        key = (q.skill, q.difficulty or NO_BAND)
        count[key] = count.get(key, 0) + 1
    out = []
    for skill in cart.skills:
        for band in bands:
            n = count.get((skill, band), 0)
            if n < THIN_PER_BAND:
                out.append({"skill": skill, "difficulty": band, "served": n, "needed": THIN_PER_BAND - n})
    return out


def open_drafts(store, cartridge: str) -> dict[str, int]:
    """New-item drafts in the review flow, per skill (so a gap already being filled is visible)."""
    out: dict[str, int] = {}
    for row in store.all("SELECT item_json FROM content_revisions WHERE cartridge=? AND is_new=1 AND "
                         "state NOT IN ('published','rejected','discarded','withdrawn')", (cartridge,)):
        try:
            sk = str(json.loads(row["item_json"]).get("skill") or "")
        except (ValueError, AttributeError):
            continue
        out[sk] = out.get(sk, 0) + 1
    return out


def report(store, cart, *, now: datetime | None = None) -> dict:
    """The needed-generation list for one exam: failing skills first, then thin bands; one row per skill."""
    fail = {x["skill"]: x for x in failing_skills(store, cart.id, now=now)}
    thin: dict[str, list[dict]] = {}
    for x in thin_bands(cart):
        thin.setdefault(x["skill"], []).append({k: x[k] for k in ("difficulty", "served", "needed")})
    drafts = open_drafts(store, cart.id)
    rows = []
    for skill in sorted(set(fail) | set(thin)):
        sdef = cart.skills.get(skill) or {}
        reasons = (["students fail it repeatedly"] if skill in fail else []) + (["few served questions"] if skill in thin else [])
        rows.append({"skill": skill, "name": sdef.get("name") or skill, "content_area": sdef.get("content_area") or "",
                     "reasons": reasons, "failing": fail.get(skill), "thin_bands": thin.get(skill, []),
                     "suggested_count": max(sum(b["needed"] for b in thin.get(skill, [])), 5 if skill in fail else 0),
                     "open_drafts": drafts.get(skill, 0)})
    rows.sort(key=lambda r: (r["failing"] is None, -(r["failing"] or {}).get("wrong_rate", 0),
                             -sum(b["needed"] for b in r["thin_bands"]), r["skill"]))
    return {"cartridge": cart.id, "name": cart.name, "window_days": WINDOW_DAYS, "min_group": analytics.min_cell(),
            "thin_per_band": THIN_PER_BAND, "needed": rows,
            "population": "Failure signals count adult accounts only; groups smaller than "
                          f"{analytics.min_cell()} students are not shown.",
            "how": "Generate opens a draft request (a write batch) in the work queue. No model is called and nothing is "
                   "published: each draft goes through review and a second person's approval."}
