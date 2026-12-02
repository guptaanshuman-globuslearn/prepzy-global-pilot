"""Round 5, Workstream A: the student journey as read models over what the product already records.

Nothing here grades an answer, moves a mastery state or writes to the learner-evidence ledger. Every statement the app shows
on Today, in the first-session win and in My Learning is derived by code from `sessions`, `attempts`, `mistakes` and
`learning_events`, through `Learning.mistake()` / `Learning.timeline()` / `Learning.next_action()` (the ledger's own read
paths). The rules that matter:

  * "beaten" means exactly one thing: the ledger state is `mastered` (fresh questions on your own, a delayed review and a
    different kind of question, as `learning.py` defines it). A guided answer, a hinted answer or a repair is never
    mastery and is never described as mastery.
  * a pattern that comes back is reported as reopened, with its count, never hidden.
  * every estimate is labelled for what it is (suspected, confirmed, provisional), and "up to 5" means up to 5.
  * wording stays inside what the code supports (docs/62_ROUND5_JOURNEY_MAP.md; tests/test_v25_journey.py).

A1 (this section first): the one "find your top 5 mistakes" diagnostic, a practice mode `diagnostic` (practice.py) plus the
report below.
"""

from __future__ import annotations

import json

from prepzy_check import misconceptions as mc
from prepzy_check.cartridge import Cartridge
from prepzy_check.db import Store
from prepzy_check.learning import _resolve as resolve_item        # read-only: bank item or generated twin by id
from prepzy_check.practice import DIAGNOSTIC_LENGTH, DIAGNOSTIC_MIN_STOP

TOP_N = 5
MOSTLY_WRONG_SHARE = 0.4         # at most 2 of 5 right counts as a hard start
INSIGHT_MIN_ANSWERS = 5          # a provisional first look is offered after this many answers, never before
LEGACY_BASELINE_ANSWERS = 12     # Today used to ask for a 12-question baseline; that many answers on an exam also counts as done
EVIDENCE_LABEL = {
    "confirmed": "Confirmed: your working or two different kinds of question show it",
    "suspected": "Likely, not certain: one wrong answer matches this known trap",
    "unclassified": "No single pattern identified yet",
}
_EVIDENCE_RANK = {"confirmed": 0, "suspected": 1, "unclassified": 2}


class Journey:
    def __init__(self, store: Store, cartridges: dict[str, Cartridge], learning, drill_available=None) -> None:
        self.db = store
        self.carts = cartridges
        self.learning = learning
        self.drill_available = drill_available or (lambda student, mid: True)   # a fresh question exists right now

    # ------------------------------------------------------------------ A1: the diagnostic
    def answered(self, student: str, cartridge: str) -> int:
        return self.db.one("SELECT COUNT(*) n FROM attempts WHERE student=? AND cartridge=?",
                           (student, cartridge))["n"]

    def diagnostic_state(self, student: str, cartridge: str) -> dict:
        """The single source of truth for "has this student done the baseline": the server, not a browser flag.
        `needs_diagnostic` is true only when there is no diagnostic for this exam section and fewer than the old
        baseline's 12 answers exist, so Today never asks twice."""
        rows = self.db.all("SELECT id, length, finished FROM sessions WHERE student=? AND cartridge=? AND "
                           "mode='diagnostic' ORDER BY started DESC", (student, cartridge))
        n_total = self.answered(student, cartridge)
        out = {"cartridge": cartridge, "length": DIAGNOSTIC_LENGTH, "min_stop": DIAGNOSTIC_MIN_STOP,
               "status": "none", "session_id": None, "answered": 0, "answers_on_exam": n_total}
        for row in rows:
            n = self.db.one("SELECT COUNT(*) n FROM attempts WHERE session=?", (row["id"],))["n"]
            finished = bool(row["finished"]) or n >= row["length"]
            out.update(status="done" if finished else "in_progress", session_id=row["id"], answered=n)
            if finished:
                break
        out["needs_diagnostic"] = out["status"] == "none" and n_total < LEGACY_BASELINE_ANSWERS
        out["baseline_done"] = out["status"] == "done" or (out["status"] == "none"
                                                           and n_total >= LEGACY_BASELINE_ANSWERS)
        return out

    def _wrong_in_session(self, sid: str) -> list[dict]:
        return [dict(r) for r in self.db.all(
            "SELECT id, item_id, skill, response, misconception FROM attempts WHERE session=? AND correct=0 "
            "ORDER BY id", (sid,))]

    def diagnostic_report(self, student: str, sid: str) -> dict:
        """What the diagnostic has found so far, from the ledger. Up to TOP_N named patterns, ranked by how often each
        appeared in this set, then by the strength of the evidence; wrong answers that no trap or verified rule names
        are grouped by skill and said to be unnamed. Never more than the answers support."""
        row = self.db.one("SELECT * FROM sessions WHERE id=? AND student=? AND mode='diagnostic'", (sid, student))
        if row is None:
            raise KeyError("unknown diagnostic")
        cart = self.carts[row["cartridge"]]
        n = self.db.one("SELECT COUNT(*) n, COALESCE(SUM(correct),0) k FROM attempts WHERE session=?", (sid,))
        answered, right = int(n["n"]), int(n["k"])
        finished = bool(row["finished"]) or answered >= row["length"]
        named: dict[tuple, dict] = {}
        unnamed: dict[str, dict] = {}
        for a in self._wrong_in_session(sid):
            q = cart.questions.get(a["item_id"])
            skill_name = cart.skills.get(a["skill"], {}).get("name", a["skill"])
            key_m = a["misconception"] if a["misconception"] in mc.LIBRARY else None
            example = None
            if q is not None:
                trap = next((t for t in q.traps if t.misconception == key_m), None) if key_m else None
                example = {"item_id": q.id, "question": q.question, "your_answer": a["response"],
                           "correct_answer": q.display_answer(),
                           "why": trap.why if trap else None,
                           "corrected_step": trap.corrected_step if trap else None}
            if key_m is None:
                g = unnamed.setdefault(a["skill"], {"skill": a["skill"], "skill_name": skill_name, "count": 0,
                                                    "example": example})
                g["count"] += 1
                continue
            g = named.setdefault((a["skill"], key_m), {"skill": a["skill"], "skill_name": skill_name,
                                                      "misconception": key_m, "count": 0, "example": example})
            g["count"] += 1
        top = []
        for (skill, key_m), g in named.items():
            m = self.db.one("SELECT id FROM mistakes WHERE student=? AND cartridge=? AND skill=? AND misconception=?",
                            (student, row["cartridge"], skill, key_m))
            if m is None:                      # the ledger has not caught up (reconcile will); show nothing invented
                continue
            ledger = self.learning.mistake(student, m["id"])
            if ledger.get("under_review"):     # a question behind it is being reviewed: it does not count against you
                continue
            top.append({"mistake_id": ledger["id"], "name": ledger["name"], "skill": skill,
                        "skill_name": g["skill_name"], "times_in_diagnostic": g["count"],
                        "evidence": ledger["evidence"], "evidence_label": EVIDENCE_LABEL[ledger["evidence"]],
                        "likely": ledger["evidence"] != "confirmed",
                        "state": ledger["state"], "pattern": ledger.get("pattern"), "example": g["example"]})
        top.sort(key=lambda t: (-t["times_in_diagnostic"], _EVIDENCE_RANK.get(t["evidence"], 3), t["skill_name"],
                                t["name"]))
        top = top[:TOP_N]
        # Honest extremes (docs/67 Part 0 item 3). All right: no weakness is manufactured. Mostly wrong: a calm, plain
        # result, and no mistake pattern is named from a single answer (a pattern needs to show up twice in the set).
        mostly_wrong = answered >= INSIGHT_MIN_ANSWERS and right <= int(answered * MOSTLY_WRONG_SHARE)
        all_right = answered >= INSIGHT_MIN_ANSWERS and right == answered
        demoted = 0
        if mostly_wrong:
            demoted = sum(1 for t in top if t["times_in_diagnostic"] < 2)
            for t in [t for t in top if t["times_in_diagnostic"] < 2]:
                g = unnamed.setdefault(t["skill"], {"skill": t["skill"], "skill_name": t["skill_name"], "count": 0,
                                                    "example": t["example"]})
                g["count"] += t["times_in_diagnostic"]
            top = [t for t in top if t["times_in_diagnostic"] >= 2]
        gaps = sorted(unnamed.values(), key=lambda g: (-g["count"], g["skill_name"]))
        found = len(top)
        if not answered:
            headline = "Nothing answered yet."
        elif all_right and not finished:
            headline = ("A provisional first look: no clear weakness has been identified yet. Further questions will "
                        "give a broader picture.")
        elif mostly_wrong and not found and not finished:
            headline = ("A provisional first look: this start was hard, which is common and says little about you yet. "
                        "No mistake pattern is named from so few answers; further questions will give a broader picture.")
        elif found == 0 and not gaps:
            headline = ("No clear weakness has been identified yet. That is a good sign, not proof: a short baseline "
                        "only samples your skills, and further questions give a broader picture.")
        elif found == 0:
            headline = ("Some answers were wrong, but none matches a known mistake pattern yet. They are listed by "
                        "skill below.")
        else:
            headline = (f"{'A provisional first look: ' if not finished else ''}{found} likely mistake pattern"
                        f"{'s' if found != 1 else ''} so far in your {answered} answers"
                        + (" (up to 5 are shown)." if found >= TOP_N else "."))
        return {"session_id": sid, "cartridge": row["cartridge"], "answered": answered, "correct": right,
                "length": row["length"], "finished": finished,
                "can_stop": answered >= DIAGNOSTIC_MIN_STOP and not finished,
                "insight_ready": answered >= INSIGHT_MIN_ANSWERS and (found > 0 or bool(gaps) or all_right),
                "can_fix_first": bool(top) or demoted > 0,
                "first_five": "all_correct" if all_right else "mostly_wrong" if mostly_wrong else "mixed",
                "provisional": not finished,
                "headline": headline, "top_mistakes": top, "unnamed_by_skill": gaps[:TOP_N],
                "note": ("This is a first look from a short baseline, not a full picture of your strengths and weaknesses; more "
                         "questions sharpen it. A pattern is only 'confirmed' when your working "
                         "proves the step or two different kinds of question show it; most start as 'suspected'. "
                         "Nothing here is an official score.")}

    # ------------------------------------------------------------------ first-use setup stage (server-authoritative)
    STAGES = ("", "diag", "done")

    def onboarding(self, student: str) -> dict:
        """Where the student is in first-use setup, from the server: '' (not started), 'diag' (baseline begun, the free
        or pass step ahead) or 'done'. A device never decides this; on any conflict this answer wins."""
        row = self.db.one("SELECT stage FROM onboarding_state WHERE student=?", (student,))
        has_goal = self.db.one("SELECT 1 x FROM goals WHERE student=?", (student,)) is not None
        return {"stage": row["stage"] if row else "", "has_goal": has_goal}

    def set_onboarding(self, student: str, stage: str, legacy: bool = False) -> dict:
        """Move the stage forward ('' -> diag -> done), never back. `legacy` is a value an old browser still holds: it
        is used only when the server has no row yet, so the server's answer is never overwritten by a device."""
        if stage not in ("diag", "done"):
            raise ValueError("stage must be 'diag' or 'done'")
        with self.db.tx() as c:
            row = c.execute("SELECT stage FROM onboarding_state WHERE student=?", (student,)).fetchone()
            if row is None:
                c.execute("INSERT INTO onboarding_state(student, stage) VALUES (?,?)", (student, stage))
            elif not legacy and self.STAGES.index(stage) > self.STAGES.index(row["stage"]):
                c.execute("UPDATE onboarding_state SET stage=?, updated=datetime('now') WHERE student=?", (stage, student))
        return self.onboarding(student)

    # ------------------------------------------------------------------ A2: the first-session win
    NOT_MASTERY = ("One fix is not mastery. Prepzy calls a mistake beaten only after fresh questions on your own, a delayed "
                   "review and a different kind of question. A hinted or guided answer never counts.")

    def _win_candidate(self, student: str, cartridge: str) -> str | None:
        """The mistake to fix first: the diagnostic's top pattern that has a fresh question to serve, else its top
        pattern, else the first open named pattern in the ledger's own order. Never an unnamed or under-review one."""
        ds = self.diagnostic_state(student, cartridge)
        ids: list[str] = []
        if ds["session_id"]:
            try:
                ids = [t["mistake_id"] for t in self.diagnostic_report(student, ds["session_id"])["top_mistakes"]
                       if t["state"] != "mastered"]
            except KeyError:
                ids = []
        if not ids:
            ids = [m["id"] for m in self.learning.mistakes(student, cartridge)
                   if m["misconception"] and m["evidence"] != "unclassified" and not m.get("under_review")
                   and m["state"] != "mastered"]
        for mid in ids:
            if self.drill_available(student, mid):
                return mid
        return ids[0] if ids else None

    def _events(self, student: str, mid: str) -> list[dict]:
        return [dict(r) for r in self.db.all(
            "SELECT id, kind, item_id, correct, response, independent, hint_level, detail, at FROM learning_events "
            "WHERE student=? AND (mistake_id=? OR context_mistake=?) ORDER BY at, id", (student, mid, mid))]

    def _question_of(self, cartridge: str, item_id: str | None):
        cart = self.carts.get(cartridge)
        return resolve_item(cart, item_id) if cart is not None and item_id else None

    def _before(self, m: dict, events: list[dict]) -> dict | None:
        """The student's own first wrong work on this pattern: the lines of checked working when the checker proved a
        wrong line, otherwise the answer they gave."""
        first = next((e for e in events if e["kind"].startswith("attempt:") and not e["kind"].startswith("attempt:remediation")
                      and e["correct"] == 0 and e["item_id"] == m["origin_item"]), None) or \
            next((e for e in events if e["kind"].startswith("attempt:") and e["correct"] == 0), None)
        if first is None:
            return None
        q = self._question_of(m["cartridge"], first["item_id"])
        trap = next((t for t in (q.traps if q else ()) if t.misconception == m["misconception"]), None)
        out = {"kind": "answer", "question": q.question if q else None, "your_answer": first["response"],
               "correct_answer": q.display_answer() if q else None,
               "why": trap.why if trap else None, "corrected_step": trap.corrected_step if trap else None,
               "at": first["at"]}
        fe = None
        if first["kind"] == "attempt:check" and first["detail"]:
            try:
                fe = json.loads(first["detail"]).get("first_error")
            except ValueError:
                fe = None
        if fe:
            out.update(kind="working", lines=[*fe.get("before", []), fe["text"]], wrong_line=fe["line"],
                       wrong_text=fe["text"])
        return out

    def _after(self, events: list[dict]) -> dict | None:
        """The first thing in the ledger that shows the fix: a repair the code checked, or an independent correct answer
        on a fresh question. A hinted or guided answer is reported as practice, never as the fix."""
        hinted = None
        for e in events:
            if e["kind"] == "repair" and e["correct"] == 1:
                return {"basis": "verified_rewrite", "label": "You rewrote the step and the checker accepts it",
                        "your_working": e["response"], "at": e["at"], "hinted_only": False}
            if e["kind"].startswith("attempt:remediation:") and e["correct"] == 1:
                if e["independent"] == 1:
                    d = {}
                    try:
                        d = json.loads(e["detail"]) if e["detail"] else {}
                    except ValueError:
                        pass
                    return {"basis": "fresh_question", "label": "You got a fresh question right on your own",
                            "item_id": e["item_id"], "your_answer": e["response"],
                            "your_working": d.get("working"), "at": e["at"], "hinted_only": False}
                hinted = hinted or e
        if hinted is not None:
            return {"basis": "hinted", "label": "Right with a hint: good practice, but it does not count as the fix",
                    "item_id": hinted["item_id"], "your_answer": hinted["response"], "at": hinted["at"],
                    "hinted_only": True}
        return None

    def first_win(self, student: str, cartridge: str, plan: dict | None = None) -> dict:
        """One real mistake, found and then fixed, from the ledger. `stage`: none | found | fixed_once | beaten.
        `fixed_once` needs a code-checked repair or an independent correct answer; it is never called mastery."""
        mid = self._win_candidate(student, cartridge)
        if mid is None:
            return {"stage": "none", "cartridge": cartridge, "claim": self.NOT_MASTERY,
                    "message": "No named mistake to fix yet. A few more answers, or a check of your working, will find one."}
        m = self.learning.mistake(student, mid)
        events = self._events(student, mid)
        before, after = self._before(m, events), self._after(events)
        counted_fix = after is not None and not after["hinted_only"]
        stage = "beaten" if m["state"] == "mastered" else "fixed_once" if counted_fix else "found"
        ns = m["next_step"]
        out = {"stage": stage, "cartridge": cartridge, "mistake_id": mid, "name": m["name"],
               "skill_name": m["skill_name"], "state": m["state"], "evidence": m["evidence"],
               "evidence_label": EVIDENCE_LABEL[m["evidence"]], "likely": m["evidence"] != "confirmed", "before": before, "after": after,
               "can_fix_now": bool(self.drill_available(student, mid)), "claim": self.NOT_MASTERY,
               "next_step": {"action": ns["action"], "label": ns["label"], "available_at": ns.get("available_at")},
               "mastered": m["state"] == "mastered"}
        if stage in ("fixed_once", "beaten"):
            out["next"] = {"fresh_question": ns["label"] if ns["action"] in ("twin", "review", "transfer") else None,
                           "plan": None if not plan else {
                               "today": [{"title": a["title"], "minutes": a["minutes"]} for a in (plan.get("today") or [])[:3]],
                               "days_to_test": plan.get("days_to_test")}}
        return out

    # ------------------------------------------------------------------ A3: Today's next-action card
    # typical minutes per step: design constants for the "about N min" line, not measured completion times
    MINUTES = {"twin": 3, "review": 3, "transfer": 4, "retention": 3, "diagnostic": 12, "practice": 10}
    WINDOW_DAYS = 30
    MIN_ANSWERS_FOR_A_SKILL_LINE = 2

    def pending_evidence(self, student: str, cartridge: str, limit: int = 5) -> list[dict]:
        """What the ledger is still waiting for, per pattern: more fresh questions, a delayed review that unlocks later,
        a transfer check or a retention check. Read from `Learning.mistake()`'s own next_step."""
        out = []
        for m in self.learning.mistakes(student, cartridge):
            if m.get("under_review") or m["evidence"] == "unclassified":
                continue
            ns = m["next_step"]
            a = ns["action"]
            if a == "none" and not ns.get("next_check"):
                continue
            what = {"twin": f"{ns.get('remaining', 1)} fresh question(s) on your own",
                    "wait": "A delayed review, so we can check it stuck",
                    "review": "A delayed review (one fresh question), ready now",
                    "transfer": "A transfer check: a different kind of question",
                    "retention": "A retention check: one fresh question to show it stuck",
                    "none": "Mastered; the next retention check comes later"}[a]
            out.append({"mistake_id": m["id"], "name": m["name"], "skill_name": m["skill_name"], "action": a,
                        "what": what, "ready": a in ("twin", "review", "transfer", "retention"),
                        "available_at": ns.get("available_at") or ns.get("next_check")})
        out.sort(key=lambda e: (not e["ready"], e["name"]))
        return out[:limit]

    def priority_skills(self, student: str, cartridge: str, limit: int = 3) -> list[dict]:
        """Up to three skills to work on, each with one plain line and the evidence behind it. Ranked by open mistake
        patterns first, then by recent misses. A skill needs a pattern or at least 2 recent answers to appear."""
        cart = self.carts.get(cartridge)
        if cart is None:
            return []
        rows = self.db.all(
            "SELECT skill, COUNT(*) n, COALESCE(SUM(correct),0) k, MAX(at) last FROM attempts WHERE student=? AND "
            "cartridge=? AND at>=datetime('now', ?) GROUP BY skill", (student, cartridge, f"-{self.WINDOW_DAYS} days"))
        by_skill = {r["skill"]: dict(r) for r in rows}
        patterns: dict[str, list[dict]] = {}
        for m in self.learning.mistakes(student, cartridge):
            if m["state"] == "mastered" or m.get("under_review") or not m["misconception"]:
                continue
            patterns.setdefault(m["skill"], []).append(m)
        cands = []
        for skill in set(by_skill) | set(patterns):
            a = by_skill.get(skill, {"n": 0, "k": 0, "last": None})
            pats = patterns.get(skill, [])
            if not pats and a["n"] < self.MIN_ANSWERS_FOR_A_SKILL_LINE:
                continue
            misses = a["n"] - a["k"]
            if not pats and misses == 0:
                continue
            cands.append((len(pats), misses, skill, a, pats))
        cands.sort(key=lambda c: (-c[0], -c[1], c[2]))
        out = []
        for _n_pat, misses, skill, a, pats in cands[:limit]:
            name = cart.skills.get(skill, {}).get("name", skill)
            if pats:
                top = max(pats, key=lambda m: m["occurrences"])
                line = f"{top['name']}: seen {top['occurrences']} time{'s' if top['occurrences'] != 1 else ''} on this skill."
            else:
                line = f"{misses} of your last {a['n']} answers here were wrong."
            ev = [{"kind": "answers", "answered": a["n"], "correct": a["k"], "window_days": self.WINDOW_DAYS,
                   "last_answer": a["last"]}]
            ev += [{"kind": "pattern", "mistake_id": m["id"], "name": m["name"], "state": m["state"],
                    "occurrences": m["occurrences"], "evidence": m["evidence"],
                    "evidence_label": EVIDENCE_LABEL[m["evidence"]]} for m in pats]
            out.append({"skill": skill, "name": name, "line": line, "evidence": ev,
                        "early": a["n"] < 5, "start": {"mode": "skill", "skill": skill, "length": 8}})
        return out

    RECENT_DAYS = 7

    def recent_progress(self, student: str, cartridge: str) -> dict:
        """Last 7 days in four plain lists: skills that improved, mistakes fixed on your own, mistakes that came back,
        and checks that are due. Read from `attempts` and the ledger; nothing is counted from clicks."""
        cart = self.carts.get(cartridge)
        d = self.RECENT_DAYS

        def acc(lo, hi):
            return {r["skill"]: (int(r["n"]), int(r["k"])) for r in self.db.all(
                "SELECT skill, COUNT(*) n, COALESCE(SUM(correct),0) k FROM attempts WHERE student=? AND cartridge=? AND "
                "at>=datetime('now', ?) AND at<datetime('now', ?) GROUP BY skill", (student, cartridge, lo, hi))}
        now, before = acc(f"-{d} days", "+1 day"), acc(f"-{2 * d} days", f"-{d} days")
        improved = []
        for skill, (n, k) in now.items():
            n0, k0 = before.get(skill, (0, 0))
            if n >= 3 and n0 >= 3 and k / n - k0 / n0 >= 0.2:
                improved.append({"skill_name": (cart.skills.get(skill, {}) if cart else {}).get("name", skill),
                                 "text": f"{k0} of {n0} right the week before, {k} of {n} right this week"})
        fixed = []
        for r in self.db.all(
                "SELECT DISTINCT mistake_id FROM learning_events WHERE student=? AND cartridge=? AND correct=1 AND "
                "independent=1 AND kind LIKE 'attempt:remediation:%' AND at>=datetime('now', ?)",
                (student, cartridge, f"-{d} days")):
            try:
                fixed.append(self.learning.mistake(student, r["mistake_id"])["name"])
            except KeyError:
                pass
        returned, due = [], []
        for m in self.learning.mistakes(student, cartridge):
            if m.get("under_review") or not m["misconception"]:
                continue
            if m["state"] == "reopened":
                returned.append(m["name"])
            a = m["next_step"]["action"]
            if a in ("review", "retention", "transfer"):
                due.append(m["name"])
        out = {"improved": improved[:3], "fixed_independently": sorted(set(fixed))[:5],
               "returned": returned[:5], "due_for_review": due[:5]}
        out["any"] = any(out[k] for k in ("improved", "fixed_independently", "returned", "due_for_review"))
        return out

    def today(self, student: str, cartridge: str) -> dict:
        """The one thing to do now (what, why, how long), the evidence still pending, and three priority skills.
        Precedence: a pattern with a step due now, then the diagnostic, then a quick adaptive set.
        With the today_rules flag on (off by default), `_today_rules` builds the plan instead (backlog section 5)."""
        from prepzy_check.personal import FLAG_TODAY
        flag_on = getattr(self.learning, "flag_on", None)
        if flag_on is not None and flag_on(FLAG_TODAY, student):
            return self._today_rules(student, cartridge)
        ds = self.diagnostic_state(student, cartridge)
        na = self.learning.next_action(student, cartridge)
        pending = self.pending_evidence(student, cartridge)
        if na["type"] == "remediate":
            step = na["step"]
            action = step["action"]
            minutes = self.MINUTES[action] * (step.get("remaining") or 1)
            primary = {"kind": "remediate", "what": step["label"], "for": na["name"], "why": na["why"],
                       "minutes": minutes, "mistake_id": na["mistake_id"], "action": action,
                       "pending_for_it": [p["what"] for p in pending if p["mistake_id"] == na["mistake_id"]][:1]}
        elif ds["status"] == "in_progress":          # the baseline starts in onboarding; Today only resumes it
            left = ds["length"] - ds["answered"]
            primary = {"kind": "diagnostic", "what": f"Finish your baseline ({ds['length'] - ds['answered']} left)",
                       "why": "It is the same assessment you started; it picks up where you left off.",
                       "minutes": (max(1, round(self.MINUTES["diagnostic"] * left / ds["length"]))
                                   if ds["status"] == "in_progress" else self.MINUTES["diagnostic"]),
                       "answered": ds["answered"], "length": ds["length"]}
        else:
            primary = {"kind": "practice", "what": "A quick adaptive set",
                       "why": na.get("why") or "It picks questions on your weakest skills, so the next gap shows up.",
                       "minutes": self.MINUTES["practice"], "length": 10}
        return {"cartridge": cartridge, "primary": primary, "pending_evidence": pending,
                "priority_skills": self.priority_skills(student, cartridge), "diagnostic": ds,
                "recent": self.recent_progress(student, cartridge),
                "note": ("Minutes are typical, not measured for you. Skill lines come from your answers in the last "
                         f"{self.WINDOW_DAYS} days and your mistake patterns; with few answers they are early guesses.")}

    # ------------------------------------------------------------------ backlog 5: Today rules (today_rules flag)
    SHORT_MINUTES = 10
    AWAY_SHRINK = ((7, 1), (3, 2))         # (days away, at most this many cards); otherwise PLAN_CARDS
    PLAN_CARDS = 3

    def _last_active(self, student: str):
        from prepzy_check.personal import _t
        a = self.db.one("SELECT MAX(at) at FROM attempts WHERE student=?", (student,))
        e = self.db.one("SELECT MAX(at) at FROM learning_events WHERE student=? AND kind LIKE 'attempt:%'", (student,))
        times = [t for t in (_t(a["at"] if a else None), _t(e["at"] if e else None)) if t is not None]
        return max(times) if times else None

    def _today_rules(self, student: str, cartridge: str) -> dict:
        """Today as a short plan, by rule: (1) fix recurring mistakes before new content, the ones that keep coming back
        first; (2) skills the student already answers quickly and correctly are not drilled; (3) after time away the
        plan shrinks (no blame, just a smaller start); (4) an "under 10 minutes" version is always offered. Every card
        says why it was chosen. Nothing here promises a score or a gain."""
        from prepzy_check.personal import TYPE_ADVICE, TYPE_LABEL, Personal
        ds = self.diagnostic_state(student, cartridge)
        personal = Personal(self.db, self.carts, getattr(self.learning, "flag_on", None))
        types = {p["mistake_id"]: p["type"] for p in personal.mistake_types(student)["patterns"]}
        fast = {s["skill"]: s["skill_name"] for s in personal.skills(student)
                if s["cartridge"] == cartridge and s["fast_correct"]}
        cards = []
        for m in self.learning.mistakes(student, cartridge):
            step = m["next_step"]
            a = step["action"]
            if m.get("under_review") or m["evidence"] == "unclassified" or a not in ("twin", "review", "transfer", "retention"):
                continue
            level = (m.get("pattern") or {}).get("level")
            recurring = level in ("recurring", "returned") or m["reopened"] >= 1
            why = ("It keeps coming back (" + (m.get("pattern") or {}).get("label", "seen more than once") + "), so it "
                   "comes before anything new." if recurring else
                   {"retention": "A check after a gap shows the fix has lasted.",
                    "review": "Its delayed review is due: it shows whether the fix lasted.",
                    "transfer": "A different kind of question shows real understanding.",
                    "twin": "Fixing a pattern while it is fresh works best."}[a])
            kind = types.get(m["id"])
            card = {"kind": "remediate", "what": step["label"], "for": m["name"], "why": why,
                    "minutes": self.MINUTES[a] * (step.get("remaining") or 1), "mistake_id": m["id"], "action": a,
                    "recurring": recurring, "seen": m["occurrences"],
                    "mistake_type": TYPE_LABEL.get(kind) if kind and kind != "unclear" else None,
                    "advice": TYPE_ADVICE.get(kind)}
            cards.append(card)
        cards.sort(key=lambda c: (not c["recurring"], -c["seen"], c["for"]))
        if ds["status"] == "in_progress":
            left = ds["length"] - ds["answered"]
            cards.append({"kind": "diagnostic", "what": f"Finish your baseline ({left} left)",
                          "why": "It is the same assessment you started; it picks up where you left off.",
                          "minutes": max(1, round(self.MINUTES["diagnostic"] * left / ds["length"])),
                          "answered": ds["answered"], "length": ds["length"]})
        else:
            why = "New content comes after your mistakes. It picks questions on your weakest skills."
            if fast:
                why += " Skills you already answer quickly and correctly are left out."
            cards.append({"kind": "practice", "what": "A quick adaptive set", "why": why,
                          "minutes": self.MINUTES["practice"], "length": 10, "skip_skills": sorted(fast)})
        last = self._last_active(student)
        now = self.learning.clock.now()
        away = (now - last).days if last is not None else None
        limit = next((n for d, n in self.AWAY_SHRINK if away is not None and away >= d), self.PLAN_CARDS)
        plan = cards[:limit]
        short, total = [], 0
        for c in plan:
            if total + c["minutes"] <= self.SHORT_MINUTES:
                short.append(c)
                total += c["minutes"]
        if not short:                              # the first card trimmed to fit: a shorter set of the same thing
            first = dict(plan[0])
            if first["kind"] == "practice":
                first.update(what="A short adaptive set", length=5, minutes=5)
            elif first["kind"] == "diagnostic":
                first.update(what="Five more baseline questions", minutes=5)
            short = [first]
        welcome = (f"Welcome back. It has been {away} days, so today's plan is smaller: one step to start again."
                   if away is not None and away >= self.AWAY_SHRINK[0][0] else
                   "Welcome back. A shorter plan today." if away is not None and away >= self.AWAY_SHRINK[1][0]
                   else None)
        primary = dict(plan[0])
        pending = self.pending_evidence(student, cartridge)
        if primary["kind"] == "remediate":
            primary["pending_for_it"] = [p["what"] for p in pending if p["mistake_id"] == primary["mistake_id"]][:1]
        prio = [p for p in self.priority_skills(student, cartridge, limit=3 + len(fast)) if p["skill"] not in fast][:3]
        return {"cartridge": cartridge, "primary": primary, "pending_evidence": pending,
                "priority_skills": prio, "diagnostic": ds, "recent": self.recent_progress(student, cartridge),
                "plan": {"rules": "today_rules", "cards": plan, "minutes": sum(c["minutes"] for c in plan),
                         "under_10": {"cards": short, "minutes": sum(c["minutes"] for c in short)},
                         "days_away": away, "welcome": welcome, "not_drilled": sorted(fast.values())},
                "note": ("Minutes are typical, not measured for you. Mistakes that keep coming back come first, then "
                         "new content. This plan does not promise a score.")}

    def explain(self, student: str, cartridge: str, primary: dict, profile) -> dict | None:
        """S5 (freeze brief): for Today's recommendation, the skill it works on, the current mastery (with how many
        answers it rests on) and how many questions per full test that skill is worth at the current level
        (impact.at_stake, a blueprint estimate). No promise of a gain: the line says what is at stake, not what
        will be won. None when there is no skill to name (the baseline) or no profile."""
        from prepzy_check.impact import _blueprint, at_stake
        cart = self.carts.get(cartridge)
        if cart is None or profile is None or primary.get("kind") == "diagnostic":
            return None
        impacts = at_stake(cart, profile)
        if not impacts:
            return None
        skill = None
        if primary.get("kind") == "remediate" and primary.get("mistake_id"):
            row = self.db.one("SELECT skill FROM mistakes WHERE id=? AND student=?", (primary["mistake_id"], student))
            skill = row["skill"] if row else None
        pick = next((i for i in impacts if i.skill == skill), None) if skill else impacts[0]
        if pick is None:
            return None
        total = _blueprint(cart)[0]
        reason = ("You have an open mistake pattern in this skill" if primary.get("kind") == "remediate"
                  else "This skill costs you the most questions right now" if pick.evidence
                  else "It is a good first skill to measure")
        return {"skill": pick.skill, "skill_name": pick.name, "mastery": round(pick.mastery * 100),
                "evidence": pick.evidence, "questions_at_stake": pick.questions_at_stake, "questions_per_test": total,
                "why_chosen": reason,
                "at_stake_line": ((f"About {round(pick.questions_at_stake, 1):g} of {total} questions on a full test depend "
                                   f"on this skill at your current level. An estimate from your answers, not a promised gain.")
                                  if pick.evidence else
                                  (f"This skill carries about {round(pick.questions_at_stake, 1):g} of {total} questions on a "
                                   f"full test for someone starting out. A starting guess until you answer some; not a "
                                   f"promised gain.")),
                "early": pick.evidence < 5}

    # ------------------------------------------------------------------ A4: My Learning
    _KIND_LABEL = {"attempt:practice": "practice question", "attempt:mock": "mock exam question",
                   "attempt:check": "check of your working", "attempt:remediation:twin": "fresh question",
                   "attempt:remediation:review": "delayed review", "attempt:remediation:transfer": "transfer question",
                   "attempt:remediation:retention": "retention check"}

    def _timeline(self, student: str, mid: str, limit: int = 12) -> list[dict]:
        out = []
        for e in self.learning.timeline(student, mid):
            k = e["kind"]
            if k == "repair":
                if e["correct"] == 1:
                    out.append({"at": e["at"], "text": "You rewrote the wrong step and the checker accepted it", "good": True})
                continue
            label = self._KIND_LABEL.get(k)
            if label is None:
                continue
            if e["correct"]:
                how = "" if e["independent"] else " (with help: it does not count)"
                out.append({"at": e["at"], "text": f"Right on a {label}{how}", "good": True})
            else:
                out.append({"at": e["at"], "text": f"Wrong on a {label}", "good": False})
        return out[-limit:]

    def _card(self, student: str, m: dict) -> dict:
        state = m["state"]
        steps = [("Two fresh questions on your own", state in ("review_due", "provisionally_mastered", "mastered")),
                 ("A delayed review", state in ("provisionally_mastered", "mastered")),
                 ("A different kind of question", state == "mastered")]
        eps = self.db.one("SELECT COUNT(*) n FROM remediation_episodes WHERE mistake_id=?", (m["id"],))["n"]
        return {"mistake_id": m["id"], "name": m["name"], "skill_name": m["skill_name"], "state": state,
                "beaten": state == "mastered",                      # the one definition: the ledger says mastered
                "returned": state == "reopened", "times_reopened": m["reopened"], "times_seen": m["occurrences"],
                "first_seen": m["first_seen"], "last_seen": m["last_seen"], "mastered_at": m["mastered_at"],
                "evidence": m["evidence"], "evidence_label": EVIDENCE_LABEL[m["evidence"]],
                "pattern_label": (m.get("pattern") or {}).get("label"),
                "different_questions": len(m["distinct_items"]), "episodes": eps,
                "checks": [{"name": n, "done": d} for n, d in steps],
                "next_step": m["next_step"]["label"], "timeline": self._timeline(student, m["id"]),
                "mastery_basis": ("Your working was checked step by step" if m.get("mastery_evidence") == "worked"
                                  else "Shown on final answers; the method itself was not checked")
                if state == "mastered" else None}

    def my_learning(self, student: str, cartridge: str) -> dict:
        """The four questions: what you are struggling with, what you have fixed, what keeps coming back, what next.
        Every card is a ledger pattern; 'beaten' means the ledger state is `mastered` and nothing else."""
        struggling, fixed, returning, gaps = [], [], [], []
        for m in self.learning.mistakes(student, cartridge):
            if m.get("under_review"):
                continue
            if not m["misconception"]:
                if m["state"] != "mastered":
                    gaps.append({"mistake_id": m["id"], "skill_name": m["skill_name"], "times_seen": m["occurrences"],
                                 "text": "Answers to look at again; no single pattern identified yet"})
                continue
            c = self._card(student, m)
            recurring = (m.get("pattern") or {}).get("level") in ("recurring", "returned")
            if m["state"] == "mastered":
                fixed.append(c)
            elif m["reopened"] >= 1 or recurring:
                returning.append(c)
            else:
                struggling.append(c)
        t = self.today(student, cartridge)
        return {"cartridge": cartridge,
                "struggling_with": struggling, "fixed": fixed, "keeps_returning": returning,
                "skill_gaps": gaps[:TOP_N],
                "what_next": {"primary": t["primary"], "pending": t["pending_evidence"][:3]},
                "counts": {"struggling": len(struggling), "fixed": len(fixed), "returning": len(returning)},
                "note": ("A mistake is beaten only after fresh questions on your own, a delayed review and a different kind "
                         "of question. If it comes back it is reopened here, with the count. Nothing here is an official "
                         "score.")}
