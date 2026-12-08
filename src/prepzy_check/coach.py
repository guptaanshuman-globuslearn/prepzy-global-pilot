"""The coach: one read model over everything Prepzy knows about a student for one exam, so the four parts of the app
feed each other instead of standing apart.

    Find my mistake --+                     +--> Mistake library (every pattern, where it came from, how it was worked on)
    Practice ---------+--> learning ledger -+
    Mock tests -------+   (learning.py)     +--> Study plan (what to work on, and WHY, from the same evidence)

Nothing here grades or decides correctness: the checker, the mock scorer and learning.py already did that and wrote
the result to `learning_events`, `mistakes`, `attempts` and `offbank_evidence`. This module only reads those tables
and explains them. Every "why" sentence is built from a number the student can see on the page.
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone
from typing import Any

from prepzy_check import misconceptions as mc

# plain words for learning.py's sources and the misconception library's error types
SOURCES = {"check": "Find my mistake", "practice": "Practice", "mock": "Mock test", "offbank": "Find my mistake"}
ERROR_TYPES = {
    "concept": {"label": "Concept", "means": "The rule or idea itself was off.",
                "do": "Relearn the idea first: read the key idea, then use the guided solver on one question "
                      "before practising.", "link": "practice"},
    "slip": {"label": "Slip", "means": "You knew the method but a step went wrong (sign, arithmetic, copying).",
             "do": "Write one step per line and check each line in Find my mistake. Slips fall fastest when you "
                   "see the exact line.", "link": "ask"},
    "misread": {"label": "Misread", "means": "The maths was fine but you answered a different question.",
                "do": "Before solving, underline what is asked and the units. On the answer line, re-read the "
                      "question.", "link": "practice"},
    "strategy": {"label": "Strategy", "means": "A long or wrong route: correct steps that do not lead to the answer.",
                 "do": "Practise timed sets and compare your route with the faster method in each solution.",
                 "link": "mocks"},
    "unclassified": {"label": "Not named yet", "means": "Wrong answers with no single pattern found yet.",
                     "do": "Practise this skill: a second miss of the same kind names the pattern.", "link": "practice"},
}
OPEN = ("detected", "diagnosed", "practising", "reopened", "review_due", "provisionally_mastered")


def _source(kind: str) -> str | None:
    """'attempt:mock' -> 'mock'; remediation and other kinds are work on a mistake, not where it came from."""
    if not kind.startswith("attempt:"):
        return None
    src = kind.split(":")[1]
    return src if src in SOURCES else None


def _day(ts: str | None) -> str | None:
    return ts[:10] if ts else None


class Coach:
    def __init__(self, store, cartridges, learning, planner, concepts) -> None:
        self.db, self.carts, self.learning, self.planner, self.concepts = store, cartridges, learning, planner, concepts

    # ------------------------------------------------------------------ helpers
    def _has(self, table: str) -> bool:
        return self.db.one("SELECT name FROM sqlite_master WHERE type='table' AND name=?", (table,)) is not None

    def _question_text(self, cid: str, item_id: str | None) -> str | None:
        cart = self.carts.get(cid)
        if cart is None or not item_id:
            return None
        q = cart.questions.get(item_id)
        if q is None:
            try:
                from prepzy_check.twins import resolve
                q = resolve(cart, item_id)
            except Exception:              # noqa: BLE001 - a twin that no longer resolves has no text, nothing more
                q = None
        return q.question if q is not None else None

    # ------------------------------------------------------------------ the mistake library
    def library(self, student: str, cid: str) -> dict[str, Any]:
        """Every mistake pattern on this exam, where each came from, how it was worked on, and the analytics."""
        cart = self.carts[cid]
        mistakes = self.learning.mistakes(student, cid)
        events = self.db.all(
            "SELECT mistake_id, context_mistake, kind, correct, independent, hint_level, item_id, at "
            "FROM learning_events WHERE student=? AND cartridge=? AND (mistake_id IS NOT NULL OR "
            "context_mistake IS NOT NULL) ORDER BY at, id", (student, cid))
        by_m: dict[str, list] = defaultdict(list)
        for e in events:
            for k in {e["mistake_id"], e["context_mistake"]} - {None}:
                by_m[k].append(e)
        out = []
        for m in mistakes:
            lib = mc.get(m.get("misconception")) if m.get("misconception") else None
            evs = by_m.get(m["id"], [])
            found = Counter(s for s in (_source(e["kind"]) for e in evs if e["correct"] == 0 and e["mistake_id"] == m["id"]
                                        and not e["kind"].startswith("attempt:remediation")) if s)
            work = [e for e in evs if e["kind"].startswith("attempt:remediation")]
            hints = sum(1 for e in evs if e["kind"] == "hint" or (e["hint_level"] or 0) > 0)
            origin_src = next((_source(e["kind"]) for e in evs if _source(e["kind"])), None)
            et = lib.error_type if lib else "unclassified"
            out.append({
                **{k: m.get(k) for k in ("id", "skill", "skill_name", "state", "evidence", "occurrences",
                                         "reopened", "first_seen", "last_seen", "mastered_at", "review_due",
                                         "next_step", "stage", "under_review", "objective")},
                "name": m["name"] if lib else f"Missed questions in {m.get('skill_name') or 'this skill'}",
                "named": bool(lib),
                "error_type": et, "error_label": ERROR_TYPES[et]["label"],
                "why": _safe(lib.why) if lib else None,
                "fix_tip": _safe(lib.drill[0]) if lib and lib.drill else None,
                "origin": SOURCES.get(origin_src) if origin_src else None,
                "origin_question": self._question_text(cid, m.get("origin_item")),
                "found_in": {SOURCES[k]: v for k, v in found.items()},
                "work": {"attempts": len(work), "right": sum(1 for e in work if e["correct"] == 1),
                         "wrong": sum(1 for e in work if e["correct"] == 0), "hints": hints,
                         "last": _day(work[-1]["at"]) if work else None},
                "open": m["state"] in OPEN,
            })
        return {"exam": cid, "mistakes": out, "analytics": self._analytics(student, cid, cart, out),
                "checks": self.recent_checks(student, cid)}

    def _analytics(self, student: str, cid: str, cart, lib: list[dict]) -> dict[str, Any]:
        open_ = [m for m in lib if m["open"]]
        by_skill: dict[str, dict] = {}
        for m in lib:
            row = by_skill.setdefault(m["skill"], {"skill": m["skill"], "name": m["skill_name"],
                                                   "area": cart.skills.get(m["skill"], {}).get("content_area"),
                                                   "open": 0, "mastered": 0, "times": 0})
            row["open" if m["open"] else "mastered"] += 1
            row["times"] += m["occurrences"] or 1
        types = Counter(m["error_type"] for m in open_ or lib)
        stages = Counter(m["stage"] for m in lib if m.get("stage"))
        # where wrong answers were found, across every attempt (not only the ones that named a pattern)
        src = Counter()
        for r in self.db.all("SELECT kind, COUNT(*) n FROM learning_events WHERE student=? AND cartridge=? AND "
                             "correct=0 AND kind LIKE 'attempt:%' AND kind NOT LIKE 'attempt:remediation%' "
                             "GROUP BY kind", (student, cid)):
            s = _source(r["kind"])
            if s:
                src[SOURCES[s]] += r["n"]
        if self._has("offbank_evidence"):
            r = self.db.one("SELECT COUNT(*) n FROM offbank_evidence WHERE student=? AND cartridge=? AND "
                            "verdict='incorrect'", (student, cid))
            if r and r["n"]:
                src[SOURCES["offbank"]] += r["n"]
        fix = self.db.one("SELECT COUNT(*) n, SUM(CASE WHEN correct=1 THEN 1 ELSE 0 END) k FROM learning_events "
                          "WHERE student=? AND cartridge=? AND kind LIKE 'attempt:remediation%'", (student, cid))
        weeks = []
        today = date.today()
        start = today - timedelta(days=today.weekday() + 7 * 7)
        for w in range(8):
            a, b = start + timedelta(weeks=w), start + timedelta(weeks=w + 1)
            weeks.append({"week": a.isoformat(),
                          "new": sum(1 for m in lib if m["first_seen"] and a.isoformat() <= m["first_seen"][:10] < b.isoformat()),
                          "fixed": sum(1 for m in lib if m["mastered_at"] and a.isoformat() <= m["mastered_at"][:10] < b.isoformat())})
        named = [(t, n) for t, n in types.most_common() if t != "unclassified"]
        dominant = named[0][0] if named else ("unclassified" if types else None)
        return {
            "totals": {"patterns": len(lib), "open": len(open_), "mastered": len(lib) - len(open_),
                       "reopened": sum(1 for m in lib if m["reopened"]),
                       "times": sum(m["occurrences"] or 1 for m in lib),
                       "ready": sum(1 for m in open_ if (m["next_step"] or {}).get("action") not in ("wait", "none"))},
            "by_skill": sorted(by_skill.values(), key=lambda r: (-r["open"], -r["times"])),
            "by_type": [{"type": t, **{k: ERROR_TYPES[t][k] for k in ("label", "means", "do")}, "count": n}
                        for t, n in types.most_common()],
            "by_stage": [{"stage": s, "count": n} for s, n in stages.most_common()],
            "by_source": [{"source": s, "count": n} for s, n in src.most_common()],
            "fix_rate": {"attempts": int(fix["n"] or 0), "right": int(fix["k"] or 0)} if fix else None,
            "weekly": weeks,
            "dominant": ({"type": dominant, **ERROR_TYPES[dominant], "count": types[dominant]} if dominant else None),
        }

    def recent_checks(self, student: str, cid: str, limit: int = 12) -> list[dict]:
        """Find my mistake history on this exam: bank questions through the ledger, others through offbank_evidence."""
        rows = []
        for e in self.db.all("SELECT item_id, correct, mistake_id, skill, at FROM learning_events WHERE student=? AND "
                             "cartridge=? AND kind='attempt:check' ORDER BY at DESC LIMIT ?", (student, cid, limit)):
            rows.append({"at": e["at"], "right": bool(e["correct"]), "question": self._question_text(cid, e["item_id"]),
                         "skill": (self.carts[cid].skills.get(e["skill"]) or {}).get("name"),
                         "mistake_id": e["mistake_id"], "bank": True})
        if self._has("offbank_evidence"):
            for e in self.db.all("SELECT verdict, question_text, error_line_text, proven_error, mistake_id, skill, "
                                 "created FROM offbank_evidence WHERE student=? AND cartridge=? ORDER BY created DESC "
                                 "LIMIT ?", (student, cid, limit)):
                pe = json.loads(e["proven_error"]) if e["proven_error"] else None
                rows.append({"at": e["created"], "right": e["verdict"] == "correct", "question": e["question_text"],
                             "wrong_line": (pe or {}).get("line"), "wrong_text": e["error_line_text"],
                             "skill": (self.carts[cid].skills.get(e["skill"]) or {}).get("name") if e["skill"] else None,
                             "mistake_id": e["mistake_id"], "bank": False})
        rows.sort(key=lambda r: r["at"] or "", reverse=True)
        return rows[:limit]

    # ------------------------------------------------------------------ mocks, per skill
    def mock_summary(self, student: str, cid: str) -> dict[str, Any]:
        if not self._has("mocks"):
            return {"taken": 0, "recent": [], "misses": {}}
        mocks = self.db.all("SELECT id, kind, finished FROM mocks WHERE student=? AND cartridge=? AND finished IS NOT "
                            "NULL ORDER BY finished DESC LIMIT 5", (student, cid))
        recent, misses = [], Counter()
        for i, m in enumerate(mocks):
            rows = self.db.all("SELECT skill, correct FROM attempts WHERE student=? AND session=?", (student, m["id"]))
            k = sum(r["correct"] for r in rows)
            recent.append({"id": m["id"], "date": _day(m["finished"]), "kind": m["kind"], "right": k, "of": len(rows)})
            if i < 2:                                   # the last two mocks say where points leak now
                for r in rows:
                    if not r["correct"]:
                        misses[r["skill"]] += 1
        return {"taken": len(mocks), "recent": recent, "misses": dict(misses)}

    # ------------------------------------------------------------------ the plan, explained
    def plan(self, student: str, cid: str, today: date | None = None) -> dict[str, Any]:
        from prepzy_check.intelligence import goal_exam
        today = today or date.today()
        base = self.planner.plan(student, today=today, exam=goal_exam(cid))
        cart = self.carts[cid]
        lib = self.library(student, cid)
        mocks = self.mock_summary(student, cid)
        practice = {m["skill"]: m for m in self.concepts.mastery(student, cid)}
        open_by_skill: dict[str, list] = defaultdict(list)
        for m in lib["mistakes"]:
            if m["open"]:
                open_by_skill[m["skill"]].append(m)
        prio = [p for p in (base.get("priorities") or []) if p["cartridge"] == cid]
        if not prio:                                    # no goal yet: still rank by the same evidence
            prio = [p for p in self.planner.priorities(student, goal_exam(cid)) if p["cartridge"] == cid] \
                if goal_exam(cid) else []
        # a skill with an open mistake is always a candidate, even if the value ranking left it out
        have = {p["skill"] for p in prio}
        for sk in open_by_skill:
            if sk not in have and sk in cart.skills:
                pr = practice.get(sk, {})
                prio.append({"cartridge": cid, "skill": sk, "name": cart.skills[sk]["name"],
                             "area": cart.skills[sk].get("content_area"), "gain": 0.0,
                             "mastery": pr.get("expected_success", 0.5), "uncertain": True, "foundation_first": []})
        top_gain = max((p["gain"] for p in prio), default=0) or 1
        scored = []
        for p in prio:
            sk = p["skill"]
            opens = open_by_skill.get(sk, [])
            miss = mocks["misses"].get(sk, 0)
            score = p["gain"] / top_gain + 1.1 * min(3, len(opens)) + 0.4 * min(4, miss)   # a named, open mistake outranks raw point value
            scored.append((score, p, opens, miss))
        scored.sort(key=lambda x: -x[0])
        focus = [self._focus(cid, cart, p, opens, miss, practice.get(p["skill"], {}), base)
                 for _, p, opens, miss in scored[:4]]
        lib_a = lib["analytics"]
        hours = (base.get("goal") or {}).get("hours_per_week")
        daily = round(hours * 60 / 7) if hours else None
        out = {**base, "exam_cartridge": cid, "focus": focus, "mistakes": lib_a["totals"],
               "error_coaching": lib_a["dominant"], "mocks": mocks,
               "checks": lib["checks"][:5], "daily_minutes": daily,
               "mistakes_due": [{"id": m["id"], "name": m["name"], "skill_name": m["skill_name"],
                                 "step": (m["next_step"] or {}).get("label")}
                                for m in lib["mistakes"] if m["open"] and (m["next_step"] or {}).get("action")
                                not in ("wait", "none")][:5]}
        if base.get("weeks"):
            out["weeks"] = [{**w, "why": _phase_why(w["phase"]), "focus_skills": [f["name"] for f in focus[:2]]
                             if w["phase"] in ("build", "simulate") else []} for w in base["weeks"]]
            out["milestones"] = _milestones(base, focus, mocks)
        return out

    def _focus(self, cid, cart, p, opens, miss, practice, base) -> dict[str, Any]:
        sk = p["skill"]
        why = []
        share = p["gain"]
        mastery = round(p["mastery"] * 100)
        answers = practice.get("answers") or 0
        if answers < 5:
            why.append(f"Not enough answers yet ({answers}) to know your level, so a short set finds it.")
        else:
            why.append(f"Your mastery is about {mastery}% from {answers} answers.")
        if opens:
            names = ", ".join(f"“{m['name']}”" for m in opens[:2] if m.get("named"))
            why.append(f"{len(opens)} open mistake pattern{'s' if len(opens) > 1 else ''} here"
                       + (f": {names}." if names else "."))
        if miss:
            why.append(f"You missed {miss} question{'s' if miss > 1 else ''} on it in your last mock test{'s' if miss > 2 else ''}.")
        if share > 0:
            why.append("One of the skills worth the most points for you right now: a big share of the test and "
                       "room to improve.")
        if p.get("foundation_first"):
            why.append("It builds on an idea your answers show is not secure yet, so start there.")
        key_idea = None
        try:
            from prepzy_check.concepts import KEY_IDEAS
            key_idea = KEY_IDEAS.get(sk)
        except Exception:                   # noqa: BLE001
            pass
        path = []
        if key_idea:
            path.append({"step": "understand", "label": "Read the key idea", "detail": key_idea})
        ready = [m for m in opens if (m["next_step"] or {}).get("action") not in ("wait", "none")]
        for m in ready[:2]:
            path.append({"step": "fix", "label": f"Fix “{m['name']}”" if m.get("named") else
                         "Fix the questions you missed here", "detail": (m["next_step"] or {}).get("label"),
                         "mistake_id": m["id"]})
        path.append({"step": "practise", "label": "Practise 6 questions", "detail": "Adaptive: starts at your level.",
                     "skill": sk})
        path.append({"step": "check", "label": "Check your own working on one",
                     "detail": "Solve one on paper and put it through Find my mistake to see every line hold up."})
        return {"skill": sk, "name": p["name"], "area": p.get("area"), "mastery": mastery, "answers": answers,
                "open_mistakes": len(opens), "mock_misses": miss, "why": why, "path": path,
                "uncertain": bool(p.get("uncertain"))}


def _safe(text: str | None) -> str | None:
    """Library text may carry {placeholders} filled from a question; without one, drop the braces, keep the words."""
    if not text:
        return None
    import re
    return re.sub(r"\{[^}]*\}", "it", text)


PHASE_WHY = {
    "diagnose": "Most skills have too few answers to rank yet. Short adaptive sets find your level fast.",
    "build": "The main work: your highest-value skills and the mistakes you have open.",
    "simulate": "Close to the test: full timed mocks show pacing and where points still leak.",
    "taper": "The last week: light review keeps it fresh without tiring you before the test.",
}


def _phase_why(phase: str) -> str:
    return PHASE_WHY.get(phase, "")


def _milestones(base, focus, mocks) -> list[dict]:
    weeks = base.get("weeks") or []
    out = []
    build = [w for w in weeks if w["phase"] == "build"]
    sim = [w for w in weeks if w["phase"] == "simulate"]
    if focus and build:
        mid = build[min(len(build) - 1, max(0, len(build) // 2))]
        out.append({"by": mid["starts"], "what": f"{focus[0]['name']} at 70% or better, and its open mistakes fixed"})
    if sim:
        out.append({"by": sim[0]["starts"], "what": "First full timed mock under test conditions"
                    if not mocks["taken"] else "A timed mock to compare with your last one"})
    if weeks:
        out.append({"by": weeks[-1]["starts"], "what": "Every open mistake pattern either fixed or in review"})
    return out
