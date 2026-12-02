"""Memory and personalisation (backlog 1 Dec 2026, section 5): read models over rows the product already stores, plus
the student's own "reset what Prepzy remembers".

Display only (no flag; nothing here changes what is served, graded or recommended):
  skills        per skill: share right with its 95% Wilson interval and the number of answers it rests on
                ("mastery with confidence"), and pace against the exam's time per question.
  mistake types every wrong answer sorted by rule into concept gap, procedural slip, careless/reading or time
                pressure, from signals already stored: the misconception library's error_type for the trap answer
                chosen, whether the pattern is confirmed, the answer time against the exam's pace, and the student's
                record on the same skill. A label is "likely", with the signals that decided it.
  input habit   typed / photo / pen checks of the student's own working and the share that needed another step
                (confirm a reading, no final answer found, held for review). Shown to the student only.

Behind flags that are OFF by default (flags.py; with every flag off the ledger and Today are byte-identical to the
build before section 5: tests/test_memory_flags_off.py):
  mistake_spacing  retention checks after a pattern is fixed at 1, 3, 7 and 21 days, each counted from the last check
                   passed; a failed check reopens the pattern and its next ladder starts one step back (learning.py).
  today_rules      Today's plan: recurring mistakes before new content, fast-and-correct skills not drilled, a
                   smaller plan after time away, an "under 10 minutes" version, type-specific advice (journey.py).
  memory_reset     the student may clear the mistake ledger, the skill profile and the read-outs above (`reset`).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from statistics import median
from typing import Any

from prepzy_check import misconceptions as mc
from prepzy_check.intelligence import wilson

FLAG_SPACING = "mistake_spacing"
FLAG_TODAY = "today_rules"
FLAG_RESET = "memory_reset"
SPACING_DAYS = (1, 3, 7, 21)

TYPES = ("concept_gap", "procedural_slip", "careless_reading", "time_pressure")
TYPE_LABEL = {"concept_gap": "Concept gap", "procedural_slip": "Procedural slip",
              "careless_reading": "Careless or reading slip", "time_pressure": "Time pressure",
              "unclear": "Not clear yet"}
TYPE_ADVICE = {  # shown only with today_rules on; none of it promises a score
    "concept_gap": "Go back to the idea: read the concept card, then try fresh questions on your own.",
    "procedural_slip": "You know the method; write each step on its own line and check the step that slipped.",
    "careless_reading": "Underline what the question asks (watch words like 'not' and units) before answering.",
    "time_pressure": "Practise at exam pace: a timed set, and skip and return instead of rushing.",
}
ERROR_TYPE_TO = {"concept": "concept_gap", "strategy": "concept_gap", "slip": "procedural_slip",
                 "misread": "careless_reading"}
RUSHED = 0.5            # under half the exam's time per question
FRICTION_VERDICTS = ("confirm_reading", "no_answer", "needs_review")
FAST_CORRECT_MIN = 5    # answers before a skill can count as fast and correct
FAST_CORRECT_RATE = 0.8
RESET_TABLES = ("learning_events", "mistakes", "remediation_episodes", "offbank_evidence", "mistake_spacing",
                "mistake_progress", "ability")


def _t(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        t = datetime.fromisoformat(str(ts).replace(" ", "T"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _sql_ts(t: datetime) -> str:
    """The `datetime('now')` text format the attempts table uses (UTC), so string comparison works."""
    return t.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _has(db, table: str) -> bool:
    try:
        db.one(f"SELECT 1 FROM {table} LIMIT 1")
        return True
    except Exception:                                   # noqa: BLE001 - table not there (older schema)
        return False


def reset_at(db, student: str) -> str | None:
    """When the student last cleared what Prepzy remembers (None: never). Read-outs ignore answers before it."""
    if not _has(db, "memory_resets"):
        return None
    row = db.one("SELECT MAX(at) at FROM memory_resets WHERE student=?", (student,))
    return row["at"] if row and row["at"] else None


def _interval(k: int, n: int) -> list[float] | None:
    if not n:
        return None
    lo, hi = wilson(k, n)
    return [round(lo, 3), round(hi, 3)]


def confidence_label(n: int, interval: list[float] | None) -> str:
    if n < 5:
        return "early guess"
    if n < 15 or (interval and interval[1] - interval[0] > 0.35):
        return "some evidence"
    return "steady"


class Personal:
    def __init__(self, store, cartridges: dict, flag_on=None) -> None:
        self.db, self.carts = store, cartridges
        self.flag_on = flag_on or (lambda name, student: False)

    # ------------------------------------------------------------------ helpers
    def _attempts(self, student: str) -> list[dict]:
        since = reset_at(self.db, student)
        sql = ("SELECT id, session, cartridge, item_id, skill, correct, misconception, seconds, at FROM attempts "
               "WHERE student=?")
        args: list[Any] = [student]
        if since:
            sql += " AND at>?"
            args.append(since)
        return [dict(r) for r in self.db.all(sql + " ORDER BY id", tuple(args))]

    def _skill_name(self, cid: str, skill: str | None) -> str:
        cart = self.carts.get(cid)
        return ((cart.skills.get(skill) or {}).get("name") if cart is not None and skill else None) or (skill or "")

    @staticmethod
    def _pace():
        from prepzy_check.practice import PACE
        return PACE

    # ------------------------------------------------------------------ 1 + 3: mastery with confidence, pace
    def skills(self, student: str, attempts: list[dict] | None = None) -> list[dict]:
        PACE = self._pace()
        per: dict[tuple, dict] = {}
        for a in attempts if attempts is not None else self._attempts(student):
            if not a["skill"]:
                continue
            s = per.setdefault((a["cartridge"], a["skill"]), {"n": 0, "k": 0, "secs": [], "last": None})
            s["n"] += 1
            s["k"] += int(a["correct"])
            if a["seconds"] and a["seconds"] > 0:
                s["secs"].append(float(a["seconds"]))
            s["last"] = a["at"]
        out = []
        for (cid, skill), s in per.items():
            iv = _interval(s["k"], s["n"])
            expected = PACE.get(cid)
            pace = {"timed_answers": len(s["secs"]), "expected_seconds": round(expected) if expected else None,
                    "median_seconds": round(median(s["secs"])) if s["secs"] else None, "ratio": None,
                    "label": "not enough timed answers"}
            if expected and len(s["secs"]) >= 3:
                ratio = median(s["secs"]) / expected
                pace["ratio"] = round(ratio, 2)
                pace["label"] = ("well under exam pace" if ratio < 0.6 else "about exam pace" if ratio <= 1.15
                                 else "slower than exam pace")
            fast_correct = (s["n"] >= FAST_CORRECT_MIN and s["k"] / s["n"] >= FAST_CORRECT_RATE
                            and pace["ratio"] is not None and pace["ratio"] <= 1.0)
            out.append({"cartridge": cid, "skill": skill, "skill_name": self._skill_name(cid, skill),
                        "answers": s["n"], "correct": s["k"], "mastery": round(s["k"] / s["n"], 3),
                        "interval": iv, "confidence": confidence_label(s["n"], iv), "last_answer": s["last"],
                        "pace": pace, "fast_correct": fast_correct})
        out.sort(key=lambda r: (r["cartridge"], r["mastery"], -r["answers"], r["skill"]))
        return out

    # ------------------------------------------------------------------ 2: mistake type
    def classify(self, a: dict, skill_record: tuple[int, int], confirmed: set) -> dict:
        """One wrong answer -> a likely type and the signals that decided it. `skill_record` is (right, answers) on
        the same skill, this answer excluded."""
        PACE = self._pace()
        signals = []
        expected = PACE.get(a["cartridge"])
        rushed = bool(a.get("seconds") and expected and a["seconds"] < RUSHED * expected)
        if rushed:
            signals.append(f"answered in {round(a['seconds'])}s, under half the exam's {round(expected)}s per question")
        m = mc.get(a["misconception"]) if a.get("misconception") else None
        is_confirmed = (a["cartridge"], a.get("misconception")) in confirmed
        if m is not None:
            signals.append(f"the answer matches a known trap ({m.error_type})")
        if is_confirmed:
            signals.append("a confirmed pattern of yours")
        right, others = skill_record
        rate = right / others if others >= 4 else None
        if rate is not None:
            signals.append(f"{right} of {others} right on your other answers to this skill")
        if a.get("basis") in ("proof", "known_trap"):
            signals.append("the wrong step was proven in your working")
        if rushed and not is_confirmed and (rate is None or rate >= 0.5):
            kind = "time_pressure"
        elif m is not None:
            kind = ERROR_TYPE_TO.get(m.error_type, "concept_gap")
        elif rate is not None and rate < 0.5:
            kind = "concept_gap"
        elif rate is not None and rate >= 0.7:
            kind = "careless_reading"
        else:
            kind = "unclear"
        return {"type": kind, "label": TYPE_LABEL[kind], "signals": signals}

    def mistake_types(self, student: str, attempts: list[dict] | None = None) -> dict:
        attempts = attempts if attempts is not None else self._attempts(student)
        confirmed = {(r["cartridge"], r["misconception"]) for r in self.db.all(
            "SELECT cartridge, misconception FROM mistakes WHERE student=? AND evidence='confirmed' "
            "AND misconception IS NOT NULL", (student,))}
        per: dict[tuple, list[int]] = {}
        for a in attempts:
            s = per.setdefault((a["cartridge"], a["skill"]), [0, 0])
            s[0] += int(a["correct"])
            s[1] += 1
        counts = {t: 0 for t in (*TYPES, "unclear")}
        by_pattern: dict[tuple, dict[str, int]] = {}
        recent = []
        for a in attempts:
            if a["correct"]:
                continue
            k, n = per[(a["cartridge"], a["skill"])]
            c = self.classify(a, (k, n - 1), confirmed)
            counts[c["type"]] += 1
            by_pattern.setdefault((a["cartridge"], a["skill"], a["misconception"]), {}).setdefault(c["type"], 0)
            by_pattern[(a["cartridge"], a["skill"], a["misconception"])][c["type"]] += 1
            recent.append({"at": a["at"], "skill_name": self._skill_name(a["cartridge"], a["skill"]), **c})
        patterns = []
        for row in self.db.all("SELECT id, cartridge, skill, misconception, state FROM mistakes WHERE student=?",
                               (student,)):
            tally = by_pattern.get((row["cartridge"], row["skill"], row["misconception"]), {})
            m = mc.get(row["misconception"]) if row["misconception"] else None
            if not tally and m is not None:
                tally = {ERROR_TYPE_TO.get(m.error_type, "concept_gap"): 0}   # from a check: the trap's own type
            kind = max(sorted(tally), key=lambda t: tally[t]) if tally else "unclear"
            patterns.append({"mistake_id": row["id"], "type": kind, "label": TYPE_LABEL[kind]})
        n = sum(counts.values())
        top = max(TYPES, key=lambda t: counts[t]) if n and max(counts[t] for t in TYPES) else None
        return {"wrong_answers": n, "counts": counts, "labels": TYPE_LABEL, "top": top,
                "patterns": patterns, "recent": recent[-5:][::-1],
                "definition": "Sorted by rule, not by a model: time pressure = a rushed answer on a skill you mostly "
                              "know; otherwise the trap's own type (concept, slip, misread); with no trap, a skill you "
                              "get right under half the time is a concept gap and 70% or more is careless."}

    # ------------------------------------------------------------------ 4: input habit and friction
    MODE_FAMILY = {"typed": "typed", "photo": "photo", "photo_confirmed": "photo", "transcription:photo": "photo",
                   "transcription:ink": "pen", "ink": "pen", "pen": "pen", "pad": "pen"}

    def input_habit(self, student: str) -> dict:
        if not _has(self.db, "check_outcomes"):
            return {"modes": [], "checks": 0, "habit": None}
        since = reset_at(self.db, student)
        sql, args = "SELECT input_mode, verdict, SUM(n) n FROM check_outcomes WHERE student=?", [student]
        if since:
            sql += " AND day>?"
            args.append(since[:10])
        modes: dict[str, dict] = {}
        for r in self.db.all(sql + " GROUP BY input_mode, verdict", tuple(args)):
            fam = self.MODE_FAMILY.get(r["input_mode"])
            if fam is None:
                continue                                   # guided / hinted steps are not an input habit
            m = modes.setdefault(fam, {"mode": fam, "checks": 0, "needed_another_step": 0})
            m["checks"] += int(r["n"])
            if r["verdict"] in FRICTION_VERDICTS:
                m["needed_another_step"] += int(r["n"])
        total = sum(m["checks"] for m in modes.values())
        out = []
        for fam in ("typed", "photo", "pen"):
            m = modes.get(fam)
            if not m:
                continue
            m["share"] = round(m["checks"] / total, 3)
            m["friction"] = round(m["needed_another_step"] / m["checks"], 3)
            m["friction_interval"] = _interval(m["needed_another_step"], m["checks"])
            out.append(m)
        habit = max(out, key=lambda m: m["checks"])["mode"] if out else None
        return {"modes": out, "checks": total, "habit": habit,
                "definition": "Checks of your own working by how you gave it. 'Needed another step' means a reading "
                              "to confirm, no final answer found, or a check held back. Only you see this."}

    # ------------------------------------------------------------------ the History payload
    def insights(self, student: str) -> dict:
        attempts = self._attempts(student)
        types = self.mistake_types(student, attempts)
        advice_on = self.flag_on(FLAG_TODAY, student)
        types["advice"] = {t: TYPE_ADVICE[t] for t in TYPES} if advice_on else None
        return {"skills": self.skills(student, attempts), "mistake_types": types,
                "input_habit": self.input_habit(student), "since": reset_at(self.db, student),
                "note": "Built from your own answers. A range shows how sure the estimate is: it narrows as you "
                        "answer more. None of this is an official score."}

    # ------------------------------------------------------------------ 6: what Prepzy remembers, and reset
    def remembered(self, student: str) -> dict:
        def count(sql: str, args=(student,)) -> int:
            try:
                return int(self.db.one(sql, args)["n"] or 0)
            except Exception:                           # noqa: BLE001 - a table not there yet
                return 0
        since = reset_at(self.db, student)
        answers_after = count("SELECT COUNT(*) n FROM attempts WHERE student=? AND at>?", (student, since)) \
            if since else count("SELECT COUNT(*) n FROM attempts WHERE student=?")
        items = [
            {"key": "patterns", "label": "Mistake patterns and where each one stands",
             "count": count("SELECT COUNT(*) n FROM mistakes WHERE student=?"), "cleared_by_reset": True},
            {"key": "ledger", "label": "The record behind them (answers, hints, reviews and checks of each pattern)",
             "count": count("SELECT COUNT(*) n FROM learning_events WHERE student=?"), "cleared_by_reset": True},
            {"key": "checks", "label": "Mistakes found in checks of questions not in the bank",
             "count": count("SELECT COUNT(*) n FROM offbank_evidence WHERE student=?"), "cleared_by_reset": True},
            {"key": "level", "label": "Your estimated level per skill, used to pick practice questions",
             "count": count("SELECT COUNT(*) n FROM ability WHERE student=?"), "cleared_by_reset": True},
            {"key": "readouts", "label": "Skill estimates, pace, mistake types and input habit (worked out from "
                                         "your answers each time you look)",
             "count": answers_after, "cleared_by_reset": True},
            {"key": "history", "label": "Your practice and mock history (scores and sessions)",
             "count": count("SELECT COUNT(*) n FROM attempts WHERE student=?"), "cleared_by_reset": False},
        ]
        return {"items": items, "last_reset": since, "can_reset": self.flag_on(FLAG_RESET, student),
                "what_reset_keeps": "Your account, your practice and mock history and their scores stay. They are "
                                    "no longer used for the read-outs above, which start again from your next answer.",
                "erasure": "To delete everything, including your account, use Delete my data in Settings."}

    def reset(self, student: str, profiles=None) -> dict:
        """Clear what Prepzy remembers, in one transaction. Kept: the account, practice and mock history (attempts,
        sessions, mocks) and anything payment law requires. The reset itself is recorded in `memory_resets` (when and
        how many rows, no content): it is the student's own data, so the export lists it and erasure deletes it."""
        counts: dict[str, int] = {}
        with self.db.tx() as c:
            for table in RESET_TABLES:
                try:
                    counts[table] = c.execute(f"DELETE FROM {table} WHERE student=?", (student,)).rowcount
                except Exception:                       # noqa: BLE001 - a table not there yet
                    counts[table] = 0
            at = _sql_ts(datetime.now(timezone.utc))
            c.execute("INSERT INTO memory_resets(student, at, counts) VALUES (?,?,?)",
                      (student, at, json.dumps(counts, sort_keys=True)))
        if profiles is not None:
            try:
                profiles.erase(student, profiles.issue_token(student))
                counts["skill_profile"] = 1
            except Exception:                           # noqa: BLE001 - no profile is nothing to clear
                counts["skill_profile"] = 0
        return {"reset": True, "at": at, "cleared": counts}
