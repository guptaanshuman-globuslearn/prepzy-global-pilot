"""Learning memory (v0.17): what Prepzy remembers about each student's mistakes, across exams.

Everything here is computed by code from rows the product already stores (`mistakes`,
`learning_events`, `attempts`). No model is called and nothing is inferred beyond what the rows
show. Four read models:

  timeline      one entry per misconception, merged across every exam the student practises:
                first seen, each recurrence, twins solved, review dates, current state.
  weekly_report "What you no longer get wrong": the last 7 days, with the evidence for each line.
  patterns      pace, late-session fatigue, time of day, careless versus conceptual errors. Each
                pattern carries its numbers and a 95% interval, and says "not yet clear" unless the
                interval excludes no-difference. Small samples are reported as not enough data.
  north_star    recurrence rate after mastery: of the mistakes a student mastered AND met again
                (answered the same skill afterwards), the share that came back, with its Wilson
                interval. It is the number the differentiator is judged by.

"Mastered" is the state machine's definition (learning.py): two independent twins, a spaced
review and a transfer question, all without hints. A mastery is dated by its passed transfer
event, because `mistakes.mastered_at` is cleared when a mistake reopens.

One small table, `report_prefs` (student data: erasure.py, export, migration 0006): the opt-in
for the weekly email (default off) and the last week emailed.
"""
from __future__ import annotations

import hashlib
import hmac
from datetime import datetime, timedelta, timezone
from typing import Any

from prepzy_check import misconceptions as mc
from prepzy_check.db import Store
from prepzy_check.intelligence import diff_interval, wilson

SCHEMA = ("CREATE TABLE IF NOT EXISTS report_prefs (student TEXT PRIMARY KEY, "
          "weekly_email INTEGER NOT NULL DEFAULT 0, last_email_week TEXT, "
          "updated TEXT NOT NULL DEFAULT (datetime('now')))")

RANK = {"reopened": 0, "detected": 1, "diagnosed": 1, "practising": 2, "review_due": 3,
        "provisionally_mastered": 4, "mastered": 5}
STATE_LABEL = {"reopened": "Came back: fixing it again", "detected": "Seen once (not yet a pattern)",
               "diagnosed": "Confirmed pattern", "practising": "Practising",
               "review_due": "Waiting for its spaced review", "provisionally_mastered": "One check left",
               "mastered": "Mastered"}
EVENT_LABEL = {
    "first_seen": "First seen", "recurrence": "Happened again", "came_back": "Came back after progress",
    "confirmed": "Confirmed as a pattern (second different question)", "hint": "Hint used",
    "twin_passed": "Fresh question solved on your own", "twin_missed": "Fresh question missed",
    "review_passed": "Spaced review passed", "review_missed": "Spaced review missed",
    "transfer_passed": "Transfer question passed", "transfer_missed": "Transfer question missed",
    "solved_with_hint": "Solved with a hint (does not count toward mastery)", "mastered": "Mastered",
}
MAX_EVENTS = 40
CLEAN_STREAK = 3                 # consecutive correct answers on the skill to say "no longer"
MIN_HALF = 30                    # answers per half before a fatigue verdict
MIN_BUCKET = 15                  # answers per time-of-day bucket
MIN_PUBLISH = 20                 # re-met masteries before an aggregate rate may be published
BUCKETS = (("morning", 5, 12), ("afternoon", 12, 17), ("evening", 17, 22), ("night", 22, 29))


def _t(ts: str | None) -> datetime | None:
    if not ts:
        return None
    try:
        t = datetime.fromisoformat(str(ts).replace(" ", "T"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def _rate(k: int, n: int) -> dict[str, Any]:
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "rate": round(k / n, 3) if n else None,
            "interval": [round(lo, 3), round(hi, 3)] if n else None}


class Memory:
    def __init__(self, store: Store, cartridges: dict, secret: bytes = b"") -> None:
        self.db, self.carts, self._secret = store, cartridges, secret or b"prepzy-dev"
        with self.db.tx() as c:
            c.execute(SCHEMA)

    # ------------------------------------------------------------------ helpers
    def _has(self, table: str) -> bool:
        return self.db.one("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)) is not None

    def _exam(self, cid: str) -> str:
        cart = self.carts.get(cid)
        return getattr(cart, "name", None) or cid

    def _attempts(self, student: str) -> list[dict]:
        from prepzy_check.personal import reset_at
        since = reset_at(self.db, student)          # answers before a memory reset are not read (personal.py)
        if since:
            return [dict(r) for r in self.db.all(
                "SELECT id, session, cartridge, item_id, skill, correct, misconception, seconds, at "
                "FROM attempts WHERE student=? AND at>? ORDER BY id", (student, since))]
        return [dict(r) for r in self.db.all(
            "SELECT id, session, cartridge, item_id, skill, correct, misconception, seconds, at "
            "FROM attempts WHERE student=? ORDER BY id", (student,))]

    @staticmethod
    def _streaks(attempts: list[dict]) -> dict[tuple, dict]:
        """Per (cartridge, skill): trailing run of correct answers, and totals."""
        out: dict[tuple, dict] = {}
        for a in attempts:
            s = out.setdefault((a["cartridge"], a["skill"]), {"streak": 0, "n": 0, "k": 0, "last": None})
            s["n"] += 1
            s["k"] += int(a["correct"])
            s["streak"] = s["streak"] + 1 if a["correct"] else 0
            s["last"] = a["at"]
        return out

    # ------------------------------------------------------------------ 1. timeline
    def timeline(self, student: str) -> dict[str, Any]:
        if not self._has("mistakes"):
            return {"entries": [], "summary": {"total": 0, "open": 0, "mastered": 0, "in_review": 0}}
        rows = [dict(r) for r in self.db.all("SELECT * FROM mistakes WHERE student=? ORDER BY first_seen", (student,))]
        events: dict[str, list[dict]] = {}
        for e in self.db.all("SELECT kind, item_id, correct, evidence, independent, mistake_id, cartridge, at "
                             "FROM learning_events WHERE student=? AND mistake_id IS NOT NULL ORDER BY at, id",
                             (student,)):
            events.setdefault(e["mistake_id"], []).append(dict(e))
        streaks = self._streaks(self._attempts(student))
        entries: dict[str, dict] = {}
        for row in rows:
            m = mc.get(row["misconception"]) if row["misconception"] else None
            key = row["misconception"] or f"skill:{row['cartridge']}:{row['skill']}"
            ent = entries.setdefault(key, {
                "key": key, "misconception": row["misconception"],
                "name": m.name if m else "Mistakes on this skill (no pattern identified yet)",
                "why": m.why if m and "{" not in m.why else None,
                "fix": m.corrected_step if m and "{" not in m.corrected_step else None,
                "skill": row["skill"], "exams": [], "records": [], "events": [],
                "occurrences": 0, "first_seen": row["first_seen"], "last_seen": row["last_seen"]})
            ent["exams"].append({"cartridge": row["cartridge"], "name": self._exam(row["cartridge"])})
            ent["occurrences"] += row["occurrences"]
            ent["first_seen"] = min(ent["first_seen"], row["first_seen"])
            ent["last_seen"] = max(ent["last_seen"], row["last_seen"])
            st = streaks.get((row["cartridge"], row["skill"]), {"streak": 0, "n": 0, "k": 0})
            ent["records"].append({"mistake_id": row["id"], "cartridge": row["cartridge"], "state": row["state"],
                                   "evidence": row["evidence"], "review_due": row["review_due"],
                                   "mastered_at": row["mastered_at"], "streak_now": st["streak"]})
            ent["events"].extend(self._record_events(row, events.get(row["id"], [])))
        out = []
        for ent in entries.values():
            ent["events"].sort(key=lambda e: e["at"])
            ev = ent["events"]
            worst = min(ent["records"], key=lambda r: RANK.get(r["state"], 1))
            ent["state"], ent["state_label"] = worst["state"], STATE_LABEL.get(worst["state"], worst["state"])
            ent["mistake_id"] = worst["mistake_id"]
            ent["cross_exam"] = len({x["cartridge"] for x in ent["exams"]}) > 1
            ent["recurrences"] = sum(e["type"] in ("recurrence", "came_back") for e in ev)
            ent["came_back"] = sum(e["type"] == "came_back" for e in ev)
            ent["twins_solved"] = sum(e["type"] == "twin_passed" for e in ev)
            ent["reviews"] = {"passed": [e["at"] for e in ev if e["type"] == "review_passed"],
                              "next_due": min((r["review_due"] for r in ent["records"]
                                               if r["state"] == "review_due" and r["review_due"]), default=None)}
            ent["mastered_on"] = [e["at"] for e in ev if e["type"] == "mastered"]
            ent["clean_streak"] = min(r["streak_now"] for r in ent["records"])
            ent["events_total"] = len(ev)
            ent["events"] = ev[-MAX_EVENTS:]
            out.append(ent)
        out.sort(key=lambda e: (RANK.get(e["state"], 1), e["last_seen"]), reverse=False)
        summary = {"total": len(out),
                   "open": sum(RANK.get(e["state"], 1) <= 2 for e in out),
                   "in_review": sum(e["state"] in ("review_due", "provisionally_mastered") for e in out),
                   "mastered": sum(e["state"] == "mastered" for e in out),
                   "cross_exam": sum(e["cross_exam"] for e in out)}
        return {"entries": out, "summary": summary,
                "note": "Built from your own answers. A mistake is named only after it shows up on two "
                        "different questions or is proven in your working."}

    def _record_events(self, row: dict, evs: list[dict]) -> list[dict]:
        out, seen_wrong, progressed, confirmed = [], False, False, False
        exam = self._exam(row["cartridge"])

        def add(kind: str, e: dict) -> None:
            out.append({"at": e["at"], "type": kind, "label": EVENT_LABEL[kind], "exam": exam,
                        "cartridge": row["cartridge"], "item_id": e.get("item_id")})
        for e in evs:
            kind = e["kind"]
            if kind.startswith("attempt:"):
                step = kind.split(":")[2] if kind.startswith("attempt:remediation:") else None
                if not e["correct"]:
                    if step in ("twin", "review", "transfer"):
                        add(f"{step}_missed", e)
                    elif not seen_wrong:
                        add("first_seen", e)
                    else:
                        add("came_back" if progressed else "recurrence", e)
                    seen_wrong, progressed = True, False
                elif step in ("twin", "review", "transfer"):
                    if e["independent"]:
                        add(f"{step}_passed", e)
                        if step in ("review", "transfer"):
                            progressed = True
                        if step == "transfer":
                            add("mastered", e)
                    else:
                        add("solved_with_hint", e)
            elif kind == "diagnosis" and e["evidence"] == "confirmed" and not confirmed:
                confirmed = True
                if seen_wrong and sum(x["type"] in ("first_seen", "recurrence", "came_back") for x in out) > 1:
                    add("confirmed", e)
            elif kind == "hint":
                add("hint", e)
        return out

    # ------------------------------------------------------------------ 2. weekly report
    def weekly_report(self, student: str, now: datetime | None = None) -> dict[str, Any]:
        now = now or datetime.now(timezone.utc)
        start = now - timedelta(days=7)
        attempts = self._attempts(student)
        week = [a for a in attempts if (_t(a["at"]) or now) >= start and (_t(a["at"]) or now) <= now]
        tl = self.timeline(student)["entries"]

        def inside(ts: str | None) -> bool:
            t = _t(ts)
            return t is not None and start <= t <= now
        practised = {(a["cartridge"], a["skill"]) for a in week if a["correct"]}
        fixed, no_longer, came_back, new, working = [], [], [], [], []
        for e in tl:
            line = {"key": e["key"], "name": e["name"], "exams": [x["name"] for x in e["exams"]],
                    "state": e["state"], "state_label": e["state_label"], "mistake_id": e["mistake_id"],
                    "first_seen": e["first_seen"], "last_wrong": e["last_seen"],
                    "times_seen": e["occurrences"], "clean_streak": e["clean_streak"]}
            wrong_this_week = any(inside(x["at"]) and x["type"] in ("first_seen", "recurrence", "came_back")
                                  for x in e["events"])
            if any(inside(t) for t in e["mastered_on"]) and e["state"] == "mastered":
                line["evidence"] = (f"Two fresh questions, a spaced review and a transfer question, all on your "
                                    f"own. Seen {e['occurrences']} time{'s' if e['occurrences'] != 1 else ''} before that.")
                fixed.append(line)
            elif any(inside(x["at"]) and x["type"] == "came_back" for x in e["events"]):
                line["evidence"] = "It came back this week after you had passed a review. It is back in your plan."
                came_back.append(line)
            elif inside(e["first_seen"]):
                line["evidence"] = "New this week."
                new.append(line)
            elif (not wrong_this_week and e["misconception"] and e["clean_streak"] >= CLEAN_STREAK
                  and any((x["cartridge"], e["skill"]) in practised for x in e["exams"])):
                line["evidence"] = (f"Your last {e['clean_streak']} answers on this skill were right, and you "
                                    f"have not made this mistake since {e['last_seen'][:10]}.")
                no_longer.append(line)
            elif wrong_this_week:
                line["evidence"] = "Happened again this week."
                working.append(line)
        k, n = sum(a["correct"] for a in week), len(week)
        iso = now.isocalendar()
        headline = ("Nothing to report yet: answer a few questions this week and this fills in." if not n else
                    f"{len(fixed)} mastered, {len(no_longer)} you no longer get wrong, "
                    f"{len(came_back) + len(working)} still in progress.")
        return {"week": f"{iso[0]}-W{iso[1]:02d}", "from": start.date().isoformat(), "to": now.date().isoformat(),
                "answered": _rate(k, n), "headline": headline, "mastered": fixed, "no_longer_wrong": no_longer,
                "came_back": came_back, "still_working": working, "new": new,
                "has_news": bool(fixed or no_longer),
                "note": "\"No longer\" means your last 3 or more answers on that skill were right and the mistake "
                        "has not recurred. It is evidence, not a guarantee; if it comes back we reopen it."}

    # ---- weekly email preference and delivery
    def email_pref(self, student: str) -> dict[str, Any]:
        row = self.db.one("SELECT weekly_email, last_email_week FROM report_prefs WHERE student=?", (student,))
        return {"weekly_email": bool(row["weekly_email"]) if row else False,
                "last_email_week": row["last_email_week"] if row else None}

    def set_email_pref(self, student: str, on: bool) -> dict[str, Any]:
        with self.db.tx() as c:
            c.execute("INSERT INTO report_prefs(student, weekly_email) VALUES (?,?) ON CONFLICT(student) DO "
                      "UPDATE SET weekly_email=excluded.weekly_email, updated=datetime('now')", (student, int(on)))
        return self.email_pref(student)

    def unsubscribe_token(self, student: str) -> str:
        mac = hmac.new(self._secret, f"weekly|{student}".encode(), hashlib.sha256).hexdigest()[:32]
        return f"wu1.{student}.{mac}"

    def unsubscribe(self, token: str) -> bool:
        parts = (token or "").split(".")
        if len(parts) != 3 or parts[0] != "wu1":
            return False
        if not hmac.compare_digest(self.unsubscribe_token(parts[1]).encode(), token.encode()):
            return False
        if self.db.one("SELECT id FROM accounts WHERE id=?", (parts[1],)) is None:
            return True                               # same answer either way: no account oracle
        self.set_email_pref(parts[1], False)
        return True

    def notify_weekly(self, student: str, notes, now: datetime | None = None) -> str | None:
        """File the in-app weekly note once per ISO week, only when there is good news to report.
        Preferences, quiet hours, the daily cap and de-duplication are enforced by Notifications."""
        rep = self.weekly_report(student, now)
        if not rep["has_news"]:
            return None
        names = [x["name"] for x in rep["mastered"] + rep["no_longer_wrong"]][:2]
        more = len(rep["mastered"]) + len(rep["no_longer_wrong"]) - len(names)
        body = "; ".join(names) + (f" and {more} more" if more > 0 else "") + ". See the evidence for each."
        return notes.notify(student, "weekly_memory", "progress", "What you no longer get wrong", body,
                            action={"screen": "memory", "tab": "week"},
                            reason="Your weekly learning-memory report (turn off under progress updates).",
                            dedupe=f"weekly:{rep['week']}", now=now)

    def email_weekly(self, mailer, notes, public_url: str = "", now: datetime | None = None) -> dict[str, int]:
        """Send the weekly email to students who opted in. Run once a day from a scheduler; each
        student gets at most one per ISO week. Skipped: opted out, progress updates off, snoozed,
        unverified address, nothing to report. Returns counts only (no addresses are logged)."""
        now = now or datetime.now(timezone.utc)
        iso = now.isocalendar()
        week = f"{iso[0]}-W{iso[1]:02d}"
        sent = skipped = 0
        for row in self.db.all("SELECT p.student, a.email, a.name, a.email_verified_at FROM report_prefs p JOIN "
                               "accounts a ON a.id=p.student WHERE p.weekly_email=1 AND "
                               "(p.last_email_week IS NULL OR p.last_email_week<>?)", (week,)):
            s = row["student"]
            prefs = notes.prefs(s)
            snoozed = prefs["snooze_until"] and (_t(prefs["snooze_until"]) or now) > now
            rep = self.weekly_report(s, now)
            if not prefs["progress"] or snoozed or not row["email_verified_at"] or not rep["has_news"]:
                skipped += 1
                continue
            # Claim the week BEFORE sending, in one conditional UPDATE: of any number of runners (two
            # scheduler copies, a manual run), exactly one gets rowcount 1 and sends. A failed send
            # gives the claim back so a later run can try again.
            with self.db.tx() as c:
                prev = c.execute("SELECT last_email_week FROM report_prefs WHERE student=?", (s,)).fetchone()
                claimed = c.execute("UPDATE report_prefs SET last_email_week=? WHERE student=? AND weekly_email=1 "
                                    "AND (last_email_week IS NULL OR last_email_week<>?)", (week, s, week)).rowcount
            if not claimed:
                skipped += 1
                continue
            ok = False
            try:
                ok = mailer.send(row["email"], "What you no longer get wrong this week",
                                 self.email_body(rep, row["name"], public_url, self.unsubscribe_token(s)),
                                 kind="digest")
            finally:
                if not ok:
                    with self.db.tx() as c:
                        c.execute("UPDATE report_prefs SET last_email_week=? WHERE student=? AND last_email_week=?",
                                  (prev["last_email_week"] if prev else None, s, week))
            if ok:
                sent += 1
            else:
                skipped += 1
        return {"sent": sent, "skipped": skipped}

    @staticmethod
    def email_body(rep: dict, name: str | None, public_url: str, token: str) -> str:
        lines = [f"Hi {name.split()[0]}," if name else "Hi,", "",
                 f"Your Prepzy learning memory for {rep['from']} to {rep['to']}.", ""]
        for title, key in (("Mastered this week", "mastered"), ("You no longer get these wrong", "no_longer_wrong"),
                           ("Came back (now in your plan again)", "came_back")):
            if rep[key]:
                lines.append(title + ":")
                lines += [f"  - {x['name']} ({', '.join(x['exams'])}). {x['evidence']}" for x in rep[key]]
                lines.append("")
        a = rep["answered"]
        if a["n"]:
            lines.append(f"Answered this week: {a['k']} of {a['n']} right "
                         f"(likely range {round(a['interval'][0] * 100)}-{round(a['interval'][1] * 100)}%).")
        lines += ["", rep["note"], "", f"Open your mistakes memory: {public_url}/app#memory", "",
                  "These are practice results from Prepzy, not official scores.",
                  f"Stop these emails: {public_url}/app?weekly_unsub={token}"]
        return "\n".join(lines)

    # ------------------------------------------------------------------ 4. patterns
    def patterns(self, student: str, tz_minutes: int = 0) -> dict[str, Any]:
        from prepzy_check.practice import PACE
        attempts = self._attempts(student)
        out = [self._pace(attempts, PACE), self._fatigue(attempts), self._time_of_day(attempts, tz_minutes),
               self._careless(student, attempts, PACE)]
        return {"patterns": out, "answers": len(attempts),
                "note": "Each pattern is shown with its evidence. A difference is only called real when its 95% "
                        "interval excludes zero; otherwise it says \"not yet clear\"."}

    @staticmethod
    def _pace(attempts: list[dict], PACE: dict) -> dict:
        timed = [a for a in attempts if a["seconds"] and a["cartridge"] in PACE]
        base = {"id": "pace", "title": "Pace", "enough_data": len(timed) >= 20}
        if len(timed) < 20:
            return {**base, "verdict": "not enough data", "need": f"{20 - len(timed)} more timed answers",
                    "evidence": {"timed_answers": len(timed)}}
        fast = [a for a in timed if a["seconds"] < 0.5 * PACE[a["cartridge"]]]
        rest = [a for a in timed if a["seconds"] >= 0.5 * PACE[a["cartridge"]]]
        ev: dict[str, Any] = {"timed_answers": len(timed),
                              "rushed": _rate(sum(a["correct"] for a in fast), len(fast)),
                              "unrushed": _rate(sum(a["correct"] for a in rest), len(rest)),
                              "definition": "Rushed = answered in under half the exam's time per question."}
        verdict = "not yet clear"
        if len(fast) >= 10 and len(rest) >= 10:
            d, lo, hi = diff_interval(ev["rushed"]["k"], len(fast), ev["unrushed"]["k"], len(rest))
            ev["difference"] = {"change": round(d, 3), "interval": [round(lo, 3), round(hi, 3)]}
            verdict = "rushing costs you accuracy" if lo > 0 else "not yet clear"
        return {**base, "verdict": verdict, "evidence": ev}

    @staticmethod
    def _fatigue(attempts: list[dict]) -> dict:
        sessions: dict[str, list[dict]] = {}
        for a in attempts:
            if a["session"]:
                sessions.setdefault(a["session"], []).append(a)
        k1 = n1 = k2 = n2 = used = 0
        for rows in sessions.values():
            if len(rows) < 12:
                continue
            used += 1
            half = len(rows) // 2
            k1 += sum(a["correct"] for a in rows[:half])
            n1 += half
            k2 += sum(a["correct"] for a in rows[half:])
            n2 += len(rows) - half
        base = {"id": "fatigue", "title": "Late in a section", "enough_data": n1 >= MIN_HALF and n2 >= MIN_HALF}
        ev: dict[str, Any] = {"sessions": used, "first_half": _rate(k1, n1), "second_half": _rate(k2, n2),
                              "definition": "Sessions and mock sections of 12 or more questions, first half "
                                            "against second half."}
        if not base["enough_data"]:
            return {**base, "verdict": "not enough data", "evidence": ev,
                    "need": f"{max(0, MIN_HALF - n1) * 2} more answers in long sessions or mocks"}
        d, lo, hi = diff_interval(k1, n1, k2, n2)
        ev["difference"] = {"change": round(d, 3), "interval": [round(lo, 3), round(hi, 3)]}
        verdict = ("accuracy drops late in a section" if hi < 0 else
                   "you get stronger as a section goes on" if lo > 0 else "not yet clear")
        return {**base, "verdict": verdict, "evidence": ev}

    @staticmethod
    def _time_of_day(attempts: list[dict], tz_minutes: int) -> dict:
        stats = {name: [0, 0] for name, _, _ in BUCKETS}
        for a in attempts:
            t = _t(a["at"])
            if t is None:
                continue
            h = (t + timedelta(minutes=tz_minutes)).hour
            for name, lo, hi in BUCKETS:
                if lo <= h < hi or lo <= h + 24 < hi:
                    stats[name][0] += int(a["correct"])
                    stats[name][1] += 1
                    break
        usable = {k: v for k, v in stats.items() if v[1] >= MIN_BUCKET}
        ev: dict[str, Any] = {"buckets": {k: _rate(v[0], v[1]) for k, v in stats.items() if v[1]},
                              "definition": "Your local time when the answer was saved. Mock answers are "
                                            "saved when the section is submitted."}
        base = {"id": "time_of_day", "title": "Time of day", "enough_data": len(usable) >= 2}
        if len(usable) < 2:
            return {**base, "verdict": "not enough data", "evidence": ev,
                    "need": f"{MIN_BUCKET} or more answers in at least two parts of the day"}
        best = max(usable, key=lambda k: usable[k][0] / usable[k][1])
        worst = min(usable, key=lambda k: usable[k][0] / usable[k][1])
        d, lo, hi = diff_interval(usable[worst][0], usable[worst][1], usable[best][0], usable[best][1])
        ev["difference"] = {"best": best, "worst": worst, "change": round(d, 3),
                            "interval": [round(lo, 3), round(hi, 3)]}
        verdict = f"you are more accurate in the {best} than the {worst}" if lo > 0 else "not yet clear"
        return {**base, "verdict": verdict, "evidence": ev}

    def _careless(self, student: str, attempts: list[dict], PACE: dict) -> dict:
        """Each wrong answer is sorted by rule, not by a model:
          conceptual  its misconception is a CONFIRMED pattern for this student (learning.py), or the
                      student gets that skill right less than half the time (4+ other answers);
          careless    the student gets that skill right 70%+ of the time on 4+ other answers (they
                      know it) and the wrong answer was rushed or matched no confirmed pattern;
          unclear     anything else. The labels are 'likely', and are shown as such."""
        confirmed = set()
        if self._has("mistakes"):
            confirmed = {(r["cartridge"], r["misconception"]) for r in self.db.all(
                "SELECT cartridge, misconception FROM mistakes WHERE student=? AND evidence='confirmed' "
                "AND misconception IS NOT NULL", (student,))}
        per: dict[tuple, list[int]] = {}
        for a in attempts:
            s = per.setdefault((a["cartridge"], a["skill"]), [0, 0])
            s[0] += int(a["correct"])
            s[1] += 1
        counts = {"conceptual": 0, "careless": 0, "unclear": 0}
        examples: dict[str, list[dict]] = {"conceptual": [], "careless": []}
        wrong = [a for a in attempts if not a["correct"]]
        for a in wrong:
            k, n = per[(a["cartridge"], a["skill"])]
            others, right = n - 1, k
            rate = right / others if others >= 4 else None
            rushed = bool(a["seconds"] and a["cartridge"] in PACE and a["seconds"] < 0.5 * PACE[a["cartridge"]])
            is_confirmed = (a["cartridge"], a["misconception"]) in confirmed
            if is_confirmed or (rate is not None and rate < 0.5):
                label = "conceptual"
            elif rate is not None and rate >= 0.7:
                label = "careless"
            else:
                label = "unclear"
            counts[label] += 1
            if label in examples and len(examples[label]) < 3:
                m = mc.get(a["misconception"]) if a["misconception"] else None
                examples[label].append({"item_id": a["item_id"], "exam": self._exam(a["cartridge"]),
                                        "skill": a["skill"], "at": a["at"], "rushed": rushed,
                                        "skill_record": f"{right} of {others} right on your other answers",
                                        "pattern": m.name if m and is_confirmed else None})
        n = len(wrong)
        base = {"id": "error_type", "title": "Careless or conceptual", "enough_data": n >= 10}
        ev = {"wrong_answers": n, "likely_conceptual": _rate(counts["conceptual"], n),
              "likely_careless": _rate(counts["careless"], n), "unclear": counts["unclear"], "examples": examples,
              "definition": "Conceptual: a confirmed repeat pattern, or a skill you get right less than half the "
                            "time. Careless: a miss on a skill you get right 70% or more of the time."}
        if n < 10:
            return {**base, "verdict": "not enough data", "need": f"{10 - n} more wrong answers to sort", "evidence": ev}
        c, s = ev["likely_conceptual"], ev["likely_careless"]
        verdict = ("most of your misses are conceptual: fix the patterns" if c["interval"][0] > 0.5 else
                   "most of your misses are careless: slow down and check" if s["interval"][0] > 0.5 else
                   "a mix of careless and conceptual misses" if c["k"] and s["k"] and c["k"] + s["k"] >= n / 2 else
                   "not yet clear")
        return {**base, "verdict": verdict, "evidence": ev}

    # ------------------------------------------------------------------ 5. north star
    def north_star(self, student: str | None = None) -> dict[str, Any]:
        """Recurrence rate after mastery. `student=None` aggregates over everyone (counts only)."""
        if not self._has("learning_events"):
            return {"mastered": 0, "met_again": 0, "recurred": 0, "rate": None, "interval": None, "publishable": False}
        where, args = ("WHERE student=?", (student,)) if student else ("", ())
        first: dict[str, dict] = {}
        for e in self.db.all(f"SELECT student, mistake_id, at FROM learning_events {where} "
                             f"{'AND' if where else 'WHERE'} kind='attempt:remediation:transfer' AND correct=1 "
                             f"AND independent=1 AND mistake_id IS NOT NULL ORDER BY at, id", args):
            first.setdefault(e["mistake_id"], dict(e))
        mastered, met, recurred = len(first), 0, 0
        for mid, e in first.items():
            row = self.db.one("SELECT cartridge, skill, misconception FROM mistakes WHERE id=?", (mid,))
            if row is None:
                continue
            came = self.db.one("SELECT COUNT(*) n FROM learning_events WHERE mistake_id=? AND kind LIKE 'attempt:%' "
                               "AND correct=0 AND at>?", (mid, e["at"]))["n"]
            t0 = _t(e["at"])
            # v0.22.1 (E7): "met again" means a later question that could elicit THIS pattern: one with a trap for
            # the misconception (a pattern-less record: any later question on the skill). Answering an unrelated
            # question of the same skill is no opportunity, so it no longer counts as "stayed fixed".
            cart = self.carts.get(row["cartridge"])
            again = bool(came)
            if not again and cart is not None:
                from prepzy_check.twins import resolve
                for a in self.db.all("SELECT item_id, at FROM attempts WHERE student=? AND cartridge=? AND skill=? "
                                     "ORDER BY id DESC LIMIT 200", (e["student"], row["cartridge"], row["skill"])):
                    if (_t(a["at"]) or t0) <= t0:
                        continue
                    q = cart.questions.get(a["item_id"]) or resolve(cart, a["item_id"])
                    if q is not None and (row["misconception"] is None
                                          or any(t.misconception == row["misconception"] for t in q.traps)):
                        again = True
                        break
            met += again
            recurred += bool(came)
        out = {"mastered": mastered, "met_again": met, "recurred": recurred, **_rate(recurred, met)}
        out.pop("k"), out.pop("n")
        out["publishable"] = met >= MIN_PUBLISH
        out["mastered_not_retested"] = mastered - met
        out["definition"] = ("Of the mistakes mastered and then met again (a later question that could bring the same "
                             "mistake back: it has a wrong answer for that pattern), the share that came back. Lower is "
                             "better. Shown with its 95% interval. Mastered mistakes not yet met again are counted "
                             "separately, never as 'stayed fixed'.")
        if not met:
            out["message"] = ("No mastered mistake has been tested again yet, so there is no rate to show."
                              if mastered else "Master a mistake first; this tracks whether it stays fixed.")
        return out


def main() -> int:
    """`python -m prepzy_check.memory`: send this week's opted-in emails (run daily from a scheduler,
    for example cron or a compose job; each student gets at most one email per ISO week)."""
    import os

    from prepzy_check.cartridge import load_all
    from prepzy_check.notifications import Mailer, Notifications
    store = Store()
    secret = os.environ.get("PREPZY_AUTH_SECRET", "").encode()
    if len(secret) < 16:
        print("PREPZY_AUTH_SECRET (16+ chars) is required so stop links can be verified")
        return 2
    root = str(__import__("pathlib").Path(__file__).resolve().parents[2] / "cartridges")
    mailer = Mailer()
    out = Memory(store, load_all(root), secret).email_weekly(mailer, Notifications(store), mailer.public_url)
    mailer.flush()
    print(f"weekly learning-memory email: sent={out['sent']} skipped={out['skipped']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
