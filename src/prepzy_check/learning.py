"""Prepzy Learning Intelligence Engine (LIE), core loop:

  mistake -> evidence-graded diagnosis -> hints -> fresh misconception twin (independent)
  -> spaced review -> transfer question -> mastery, reopened if the mistake recurs.

Evidence rules (never name a misconception without evidence)
  unclassified  wrong answer that matches no known trap: recorded against the skill only
  suspected     one wrong answer that matches a trap. A guess lands on a given trap of a
                4-choice item 1 time in 4, so one match is not a diagnosis.
  confirmed     the same misconception on two DIFFERENT items, or a checker verdict whose
                wrong step is proven (basis proof / known_trap) with that misconception.

Independence: an answer is independent only if the server logged no hint for that
(mistake, item). The client is never asked whether it used hints. A hinted wrong answer is recorded
(occurrence, timeline) but never corroborates a pattern: confirmation needs two DIFFERENT items answered
independently, or a proven checker step (v0.22.1 phase 1a, finding E6).

Mastery (per misconception record), every step on a fresh item the student has not seen:
  practising -> 2 consecutive independent correct twins -> review_due (+REVIEW_DELAY days)
  -> independent correct on a twin answered on/after the due date -> provisionally_mastered
  -> independent correct on a TRANSFER item (same skill, different template) -> mastered.
  Four independent successes: pure guessing passes with probability (1/4)^4 ~ 0.4% on
  4-choice items. Any recurrence of the misconception reopens the record. ANY wrong answer on the
  delayed review or the transfer check sends the record back to practising (two fresh twins, then a
  new review), so the student cannot keep drawing review/transfer items until a guess lands (E1).
  Every served item counts once: a second answer to it replays the first result (E1b, E4).

All state lives in two tables in the shared Store (SQLite now, PostgreSQL-ready SQL):
  learning_events   append-only ledger (never UPDATEd), every attempt / hint / diagnosis / serve.
                    mistake_id = the record the evidence belongs to, fixed at insert;
                    context_mistake = the remediation record the item was served under;
                    idem = server-derived idempotency key, unique per student (migration 0015)
  mistakes          one row per (student, cartridge, misconception or skill), current state,
                    a projection that `rebuild` can recompute from the ledger
"""

from __future__ import annotations

import hashlib
import json
import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable

from prepzy_check import misconceptions as mc
from prepzy_check.cartridge import Cartridge, Question
from prepzy_check.db import Store

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS learning_events (
      id TEXT PRIMARY KEY, student TEXT NOT NULL, cartridge TEXT NOT NULL, skill TEXT,
      item_id TEXT, kind TEXT NOT NULL, correct INTEGER, response TEXT, misconception TEXT,
      evidence TEXT, independent INTEGER, hint_level INTEGER, mistake_id TEXT,
      parent_event TEXT, detail TEXT, at TEXT NOT NULL, context_mistake TEXT, idem TEXT,
      item_version TEXT, template_family TEXT, rule_version TEXT, episode_id TEXT)""",
    "CREATE INDEX IF NOT EXISTS le_student ON learning_events(student, at)",
    "CREATE INDEX IF NOT EXISTS le_mistake ON learning_events(mistake_id, at)",
    "CREATE UNIQUE INDEX IF NOT EXISTS le_idem ON learning_events(student, idem)",
    "CREATE INDEX IF NOT EXISTS le_context ON learning_events(context_mistake, at)",
    """CREATE TABLE IF NOT EXISTS mistakes (
      id TEXT PRIMARY KEY, student TEXT NOT NULL, cartridge TEXT NOT NULL, skill TEXT NOT NULL,
      misconception TEXT, evidence TEXT NOT NULL, state TEXT NOT NULL,
      occurrences INTEGER NOT NULL DEFAULT 1, distinct_items TEXT NOT NULL DEFAULT '[]',
      streak INTEGER NOT NULL DEFAULT 0, review_due TEXT, reopened INTEGER NOT NULL DEFAULT 0,
      origin_item TEXT, origin_event TEXT, first_seen TEXT NOT NULL, last_seen TEXT NOT NULL,
      mastered_at TEXT)""",
    "CREATE UNIQUE INDEX IF NOT EXISTS mistakes_key ON mistakes(student, cartridge, skill, misconception)",
    """CREATE TABLE IF NOT EXISTS remediation_episodes (
      id TEXT PRIMARY KEY, student TEXT NOT NULL, mistake_id TEXT NOT NULL, cartridge TEXT NOT NULL,
      skill TEXT NOT NULL, misconception TEXT, number INTEGER NOT NULL, reason TEXT NOT NULL, state TEXT NOT NULL,
      opened_at TEXT NOT NULL, opened_event TEXT, closed_at TEXT, close_reason TEXT, rules_version TEXT NOT NULL)""",
]

STATES = ("detected", "diagnosed", "practising", "review_due", "provisionally_mastered",
          "mastered", "reopened")
RULES_VERSION = "le-2026-11-16.5"   # .5: retention checks after mastery (brief B2)   # evidence/corroboration/mastery rules; recorded on every attempt event
# .4 (dev(6) review): a step-checkable transfer answer counts only with working the code checker accepts
TWINS_TO_REVIEW = 2
# brief B2: after mastery, one fresh question at about 7, 21 and 60 days; a wrong answer reopens the pattern
RETENTION_DAYS = (7, 21, 60)
REVIEW_DELAY = timedelta(days=3)
# backlog section 5, only with the mistake_spacing flag (off by default): retention checks after mastery at 1, 3, 7 and
# 21 days, each counted from the last check passed; a miss reopens the pattern and its next ladder starts one step back
FLAG_SPACING = "mistake_spacing"
SPACING_DAYS = (1, 3, 7, 21)
OPEN = ("detected", "diagnosed", "practising", "reopened")


_ID_LOCK = threading.Lock()
_ID_LAST = 0


def _ordered_id(prefix: str) -> str:
    """An opaque id that sorts in creation order (hex nanosecond clock, strictly increasing within a
    process, random suffix). Events created in the same instant keep their order on SQLite and
    Postgres alike, which `ORDER BY at, id` relies on (Postgres has no rowid)."""
    global _ID_LAST
    with _ID_LOCK:
        _ID_LAST = max(time.time_ns(), _ID_LAST + 1)
        stamp = _ID_LAST
    return f"{prefix}{stamp:016x}{secrets.token_hex(3)}"


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).isoformat()


@dataclass
class Clock:
    """Injectable time source, so spaced-review rules are testable."""
    fn: Callable[[], datetime] = lambda: datetime.now(timezone.utc)

    def now(self) -> datetime:
        return self.fn()


class Learning:
    def __init__(self, store: Store, cartridges: dict[str, Cartridge],
                 clock: Clock | None = None) -> None:
        self.db, self.carts, self.clock = store, cartridges, clock or Clock()
        # (cartridge, item_id, working) -> checker verdict, set by api.py (code only). When set, the transfer
        # check asks for worked steps on questions the checker can verify (dev(6) review: constructed evidence)
        self.work_checker: Callable[[str, str, str], str | None] | None = None
        # (flag, student) -> bool, set by app_routes from flags.py. Backlog section 5 rules (personal.py) run only when
        # it says yes; the default serves nobody, so the ledger behaves exactly as before section 5
        self.flag_on: Callable[[str, str], bool] = lambda name, student: False
        with self.db.tx() as c:
            for stmt in SCHEMA:
                c.execute(stmt)

    # ------------------------------------------------------------------ events
    def _event(self, conn, student: str, cartridge: str, kind: str, **f) -> str:
        """Append one event. The ledger is never updated: every link is known at insert time."""
        eid = f.get("eid") or _ordered_id("ev_")
        conn.execute(
            "INSERT INTO learning_events(id, student, cartridge, skill, item_id, kind, correct, "
            "response, misconception, evidence, independent, hint_level, mistake_id, "
            "parent_event, detail, at, context_mistake, idem, item_version, template_family, rule_version, "
            "episode_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (eid, student, cartridge, f.get("skill"), f.get("item_id"), kind,
             None if f.get("correct") is None else int(f["correct"]), f.get("response"),
             f.get("misconception"), f.get("evidence"),
             None if f.get("independent") is None else int(f["independent"]),
             f.get("hint_level"), f.get("mistake_id"), f.get("parent_event"),
             json.dumps(f["detail"]) if f.get("detail") else None, _iso(self.clock.now()),
             f.get("context_mistake"), f.get("idem"), f.get("item_version"), f.get("template_family"),
             f.get("rule_version"),
             f.get("episode_id") or (self._current_episode(conn, f["mistake_id"]) if f.get("mistake_id") else None)))
        return eid

    # ------------------------------------------------------------------ remediation episodes
    @staticmethod
    def _current_episode(conn, mid: str) -> str | None:
        row = conn.execute("SELECT id FROM remediation_episodes WHERE mistake_id=? AND state='open' "
                           "ORDER BY number DESC LIMIT 1", (mid,)).fetchone()
        return row["id"] if row else None

    def _open_episode(self, conn, student: str, mid: str, row: dict, reason: str, event: str | None) -> str:
        """Start a new attempt to fix this pattern; an open one is superseded first (append-only history)."""
        now = _iso(self.clock.now())
        conn.execute("UPDATE remediation_episodes SET state='superseded', closed_at=?, close_reason=? "
                     "WHERE mistake_id=? AND state='open'", (now, reason, mid))
        n = conn.execute("SELECT COUNT(*) n FROM remediation_episodes WHERE mistake_id=?", (mid,)).fetchone()["n"]
        eid = "ep_" + secrets.token_hex(8)
        conn.execute("INSERT INTO remediation_episodes(id, student, mistake_id, cartridge, skill, misconception, "
                     "number, reason, state, opened_at, opened_event, rules_version) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                     (eid, student, mid, row["cartridge"], row["skill"], row["misconception"], n + 1, reason,
                      "open", now, event, RULES_VERSION))
        return eid

    def _close_episode(self, conn, mid: str, reason: str) -> None:
        conn.execute("UPDATE remediation_episodes SET state='completed', closed_at=?, close_reason=? "
                     "WHERE mistake_id=? AND state='open'", (_iso(self.clock.now()), reason, mid))

    def episodes(self, student: str, mid: str) -> list[dict]:
        """Every attempt to fix this pattern, oldest first, with what was given and what came of it."""
        self.mistake(student, mid)
        out = []
        for ep in self.db.all("SELECT * FROM remediation_episodes WHERE mistake_id=? AND student=? ORDER BY number",
                              (mid, student)):
            ev = self.db.all("SELECT kind, correct, independent FROM learning_events WHERE episode_id=?", (ep["id"],))
            att = [e for e in ev if e["kind"].startswith("attempt:remediation")]
            out.append({**dict(ep),
                        "served": sum(e["kind"].startswith("served:") for e in ev),
                        "hints": sum(e["kind"] == "hint" for e in ev),
                        "repairs": sum(e["kind"] == "repair" for e in ev),
                        "repaired": any(e["kind"] == "repair" and e["correct"] == 1 for e in ev),
                        "independent_successes": sum(1 for e in att if e["correct"] == 1 and e["independent"] == 1),
                        "assisted_successes": sum(1 for e in att if e["correct"] == 1 and e["independent"] == 0),
                        "misses": sum(1 for e in att if e["correct"] == 0)})
        return out

    @staticmethod
    def _versions(q: Question) -> dict:
        """What exactly was answered, and under which rules (E10)."""
        from prepzy_check.cms_common import content_hash
        return {"item_version": content_hash(q), "template_family": _template(q), "rule_version": RULES_VERSION}

    def _prior(self, student: str, idem: str | None):
        if not idem:
            return None
        return self.db.one("SELECT id, mistake_id, correct, response, independent FROM learning_events "
                           "WHERE student=? AND idem=?", (student, idem))

    # ------------------------------------------------------------------ diagnosis
    def observe(self, student: str, cartridge: str, q: Question, *, correct: bool,
                response: str | None, misconception: str | None, source: str = "practice",
                proven: bool = False, mistake_id: str | None = None,
                independent: bool = True, idem: str | None = None, detail: dict | None = None) -> dict:
        """Record one graded attempt from practice, a mock, or the checker.
        `misconception` must come from code (a trap match or a checker trap), never a model.
        `proven`: the checker proved the wrong step (basis proof/known_trap).
        `mistake_id`: the remediation record the item was served under (context only).
        `idem`: the logical attempt's idempotency key; a repeat returns the first result unchanged."""
        prior = self._prior(student, idem)
        if prior is not None:
            return self._replayed(student, prior)
        try:
            eid, mid = self._observe(student, cartridge, q, correct=correct, response=response,
                                     misconception=misconception, source=source, proven=proven,
                                     context=mistake_id, independent=independent, idem=idem, detail=detail)
        except Exception:
            prior = self._prior(student, idem)          # a concurrent request with the same key won
            if prior is None:
                raise
            return self._replayed(student, prior)
        return {"event_id": eid, "mistake": self.mistake(student, mid) if mid else None}

    def _replayed(self, student: str, prior) -> dict:
        return {"event_id": prior["id"], "duplicate": True,
                "mistake": self.mistake(student, prior["mistake_id"]) if prior["mistake_id"] else None}

    def _observe(self, student, cartridge, q, *, correct, response, misconception, source, proven,
                 context, independent, idem, detail=None) -> tuple[str, str | None]:
        now = _iso(self.clock.now())
        eid = _ordered_id("ev_")
        attempt = dict(eid=eid, skill=q.skill, item_id=q.id, correct=correct, response=response,
                       misconception=misconception, independent=independent, context_mistake=context,
                       idem=idem, detail=detail, **self._versions(q))
        with self.db.tx() as c:
            if correct:
                self._event(c, student, cartridge, f"attempt:{source}", **attempt)
                return eid, None
            key_m = misconception if misconception in mc.LIBRARY else None
            row = c.execute("SELECT * FROM mistakes WHERE student=? AND cartridge=? AND skill=? "
                            "AND misconception IS ?", (student, cartridge, q.skill, key_m)
                            ).fetchone()
            if row is None:
                evidence = ("confirmed" if key_m and proven else
                            "suspected" if key_m else "unclassified")
                mid = "mk_" + secrets.token_hex(8)
                c.execute("INSERT INTO mistakes(id, student, cartridge, skill, misconception, "
                          "evidence, state, distinct_items, origin_item, origin_event, "
                          "first_seen, last_seen) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                          (mid, student, cartridge, q.skill, key_m, evidence,
                           "diagnosed" if evidence == "confirmed" else "detected",
                           json.dumps([q.id] if independent else []), q.id, eid, now, now))
                self._open_episode(c, student, mid, {"cartridge": cartridge, "skill": q.skill,
                                                     "misconception": key_m}, "first", eid)
            else:
                mid = row["id"]
                items = json.loads(row["distinct_items"])
                if independent and q.id not in items:
                    items.append(q.id)              # only independent answers corroborate (E6)
                evidence = row["evidence"]
                # corroboration needs two different template FAMILIES: two questions from the same generator
                # are not independent evidence of a pattern (Final brief s6)
                if key_m and (proven or len(self._families(cartridge, items)) >= 2):
                    evidence = "confirmed"            # a second, different kind of question, or a proven step
                state = row["state"]
                reopened = row["reopened"]
                if state in ("review_due", "provisionally_mastered", "mastered"):
                    if state == "mastered":
                        self._spacing_failed(c, student, row)          # flag-gated: one step back on the ladder
                    state, reopened = "reopened", reopened + 1      # recurrence
                elif state == "detected" and evidence == "confirmed":
                    state = "diagnosed"
                c.execute("UPDATE mistakes SET occurrences=occurrences+1, distinct_items=?, "
                          "evidence=?, state=?, streak=0, review_due=NULL, reopened=?, "
                          "last_seen=?, mastered_at=CASE WHEN ?='reopened' THEN NULL ELSE "
                          "mastered_at END WHERE id=?",
                          (json.dumps(items), evidence, state, reopened, now, state, mid))
                if state == "reopened" and row["state"] != "reopened":
                    self._open_episode(c, student, mid, row, "recurred", eid)   # a new attempt to fix it
                elif self._current_episode(c, mid) is None:
                    self._open_episode(c, student, mid, row, "first", eid)       # a record from before episodes
            # the attempt is written once, already linked to the record it is evidence for (E2)
            self._event(c, student, cartridge, f"attempt:{source}", mistake_id=mid, **attempt)
            self._event(c, student, cartridge, "diagnosis", skill=q.skill, item_id=q.id,
                        misconception=key_m, evidence=evidence, mistake_id=mid,
                        parent_event=eid, context_mistake=context)
        return eid, mid

    # ------------------------------------------------------------------ off-bank evidence (Task 6, docs/59 section 4e)
    def observe_offbank(self, student: str, cartridge: str, *, question: str, lines: list[str], input_mode: str,
                        verdict: str, checker_version: str, prompt_version: str | None = None,
                        proven_error: dict | None = None, error_line_text: str | None = None,
                        diagnosis: dict | None = None, assisted: bool = False,
                        assisted_by: str | None = None) -> dict:
        """One check on a question that is not in the bank is learning evidence too. The record is idempotent (the
        attempt id is a hash of the question and the working as read, so a retry, a repeat, or the same working typed
        and then photographed is ONE attempt), says which input it came from and which checker and rule versions
        judged it, and keeps the PROVEN error apart from the DIAGNOSIS. A misconception record is created only when
        `diagnosis` is given, which the caller does only when code reproduced the student's wrong answer; it starts
        and stays "suspected" here. Weak skill mapping (the misconception library's skill) names the pattern for
        remediation and never touches mastery; guided or hinted work (`assisted`) is never independent evidence."""
        from prepzy_check.checker_v2 import norm
        canon = lambda t: "".join(norm(t).lower().split())                              # noqa: E731
        qhash = hashlib.sha256(canon(question).encode()).hexdigest()
        whash = hashlib.sha256("\n".join(canon(x) for x in lines if x.strip()).encode()).hexdigest()
        attempt_id = "ob:" + hashlib.sha256(f"{qhash}|{whash}".encode()).hexdigest()[:32]
        prior = self.db.one("SELECT id, mistake_id FROM offbank_evidence WHERE student=? AND attempt_id=?",
                            (student, attempt_id))
        if prior is not None:
            return self._offbank_replay(student, prior)
        cart = self.carts.get(cartridge)
        m = mc.get(diagnosis.get("id")) if diagnosis else None
        skill = m.skill if (m is not None and verdict == "incorrect" and cart is not None and m.skill in cart.skills) \
            else None
        independent = not assisted
        now = _iso(self.clock.now())
        eid, mid, event = "oe_" + secrets.token_hex(10), None, None
        try:
            with self.db.tx() as c:
                c.execute(
                    "INSERT INTO offbank_evidence(id, student, attempt_id, input_mode, cartridge, question_hash, "
                    "question_text, working_hash, verdict, checker_version, prompt_version, rule_version, "
                    "error_line_text, proven_error, diagnosis, skill, skill_source, mapping, independent, "
                    "assisted_by) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (eid, student, attempt_id, input_mode, cartridge, qhash, question[:1000], whash, verdict,
                     checker_version, prompt_version, RULES_VERSION, (error_line_text or None) and error_line_text[:300],
                     json.dumps(proven_error) if proven_error else None,
                     json.dumps(diagnosis) if diagnosis else None, skill,
                     "misconception_library" if skill else None, "weak" if skill else None, int(independent),
                     assisted_by))
                if skill is not None:
                    key_m = m.id
                    row = c.execute("SELECT * FROM mistakes WHERE student=? AND cartridge=? AND skill=? AND "
                                    "misconception IS ?", (student, cartridge, skill, key_m)).fetchone()
                    first = proven_error and {"line": proven_error.get("line"), "text": (error_line_text or "")[:300],
                                              "basis": proven_error.get("basis"), "before": []}
                    detail = {"input_mode": input_mode, "offbank": True, "attempt_id": attempt_id,
                              "evidence_source": "checker_v2", **({"first_error": first} if first else {})}
                    event = _ordered_id("ev_")
                    if row is None:
                        mid = "mk_" + secrets.token_hex(8)
                        c.execute("INSERT INTO mistakes(id, student, cartridge, skill, misconception, evidence, state, "
                                  "distinct_items, origin_item, origin_event, first_seen, last_seen) "
                                  "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                                  (mid, student, cartridge, skill, key_m, "suspected", "detected", "[]", None, event,
                                   now, now))
                        self._open_episode(c, student, mid, {"cartridge": cartridge, "skill": skill,
                                                             "misconception": key_m}, "first", event)
                    else:
                        # weak evidence never changes a mastery state: a pattern that was fixed is not reopened by
                        # a suspicion, and the record is not promoted to confirmed. It counts one more occurrence.
                        mid = row["id"]
                        c.execute("UPDATE mistakes SET occurrences=occurrences+1, last_seen=? WHERE id=?", (now, mid))
                        if row["state"] in OPEN and self._current_episode(c, mid) is None:
                            self._open_episode(c, student, mid, row, "first", event)
                    self._event(c, student, cartridge, "attempt:check", eid=event, skill=skill, correct=False,
                                misconception=key_m, independent=independent, mistake_id=mid, idem=f"offbank:{attempt_id}",
                                detail=detail, rule_version=RULES_VERSION)
                    self._event(c, student, cartridge, "diagnosis", skill=skill, misconception=key_m,
                                evidence="suspected", mistake_id=mid, parent_event=event, rule_version=RULES_VERSION)
                    c.execute("UPDATE offbank_evidence SET mistake_id=?, event_id=? WHERE id=?", (mid, event, eid))
        except sqlite3.IntegrityError:
            prior = self.db.one("SELECT id, mistake_id FROM offbank_evidence WHERE student=? AND attempt_id=?",
                                (student, attempt_id))
            if prior is None:
                raise
            return self._offbank_replay(student, prior)
        return {"evidence_id": eid, "attempt_id": attempt_id, "duplicate": False, "independent": independent,
                "mistake": self.mistake(student, mid) if mid else None,
                "confirmation_available": confirmation_available(cartridge, skill, m.id) if skill else None}

    def _offbank_replay(self, student: str, prior) -> dict:
        return {"evidence_id": prior["id"], "duplicate": True,
                "mistake": self.mistake(student, prior["mistake_id"]) if prior["mistake_id"] else None}

    def _families(self, cartridge: str, items: list[str]) -> set[str]:
        cart = self.carts.get(cartridge)
        out = set()
        for i in items:
            q = _resolve(cart, i) if cart else None
            out.add(_template(q) if q is not None else f"hand:{i}")
        return out

    def _pattern(self, row, items: list[str]) -> dict:
        """What may honestly be said about this pattern (Final brief s6): one occurrence is an incident, two a
        possible pattern, three or more across at least two different kinds of question a recurring pattern."""
        n, fams = row["occurrences"], len(self._families(row["cartridge"], items))
        if row["misconception"] is None:
            level, label = "skill_gap", "Mistakes on this skill, no single pattern identified yet"
        elif row["reopened"] and row["state"] == "reopened":
            level, label = "returned", "This came back after you had fixed it; worth another look"
        elif n >= 3 and fams >= 2:
            level, label = "recurring", f"A recurring pattern: seen {n} times on {fams} different kinds of question"
        elif n >= 2:
            level, label = "possible", "Seen twice; it may be a pattern, one more question will tell"
        else:
            level, label = "incident", "Seen once so far"
        return {"level": level, "label": label, "occurrences": n, "contexts": fams}

    def repair_context(self, student: str, mid: str) -> dict | None:
        """The line to repair: the first PROVEN wrong line of the latest checked working in the current episode,
        while it has not been repaired. None when the evidence came from a final answer only (no line exists)."""
        row = self.db.one("SELECT * FROM mistakes WHERE id=? AND student=?", (mid, student))
        if row is None:
            raise KeyError("unknown mistake")
        ep = self.db.one("SELECT id FROM remediation_episodes WHERE mistake_id=? AND state='open' "
                         "ORDER BY number DESC LIMIT 1", (mid,))
        if ep is None:
            return None
        att = self.db.one("SELECT id, item_id, detail, at FROM learning_events WHERE episode_id=? AND "
                          "kind='attempt:check' AND correct=0 ORDER BY at DESC, id DESC LIMIT 1", (ep["id"],))
        if att is None or not att["detail"]:
            return None
        fe = json.loads(att["detail"]).get("first_error")
        if not fe:
            return None
        done = self.db.one("SELECT 1 FROM learning_events WHERE episode_id=? AND kind='repair' AND correct=1 "
                           "AND at >= ?", (ep["id"], att["at"]))
        if done:
            return None
        return {"attempt_event": att["id"], "item_id": att["item_id"], "cartridge": row["cartridge"],
                "line": fe["line"], "text": fe["text"], "before": fe.get("before", []),
                "prompt": f"Line {fe['line']} is where it first goes wrong. Rewrite your working from that line."}

    def record_repair(self, student: str, mid: str, working: str, verdict: str, detail: dict | None = None) -> dict:
        """Log a repair attempt. A repair is guided correction: it is evidence of repair, never of independent
        mastery, so it does not move the mastery ladder."""
        ctx = self.repair_context(student, mid)
        if ctx is None:
            raise ValueError("there is no line to repair for this mistake right now")
        row = self.db.one("SELECT * FROM mistakes WHERE id=?", (mid,))
        with self.db.tx() as c:
            self._event(c, student, row["cartridge"], "repair", skill=row["skill"], item_id=ctx["item_id"],
                        correct=None if verdict not in ("correct", "incorrect") else verdict == "correct",
                        response=working[:4000], independent=False, mistake_id=mid, context_mistake=mid,
                        parent_event=ctx["attempt_event"], rule_version=RULES_VERSION,
                        detail={"verdict": verdict, **(detail or {})})
        return {"repaired": verdict == "correct", "verdict": verdict, "mistake": self.mistake(student, mid)}

    # ------------------------------------------------------------------ remediation
    def mistake(self, student: str, mid: str) -> dict:
        row = self.db.one("SELECT * FROM mistakes WHERE id=? AND student=?", (mid, student))
        if row is None:
            raise KeyError("unknown mistake")
        m = mc.get(row["misconception"])
        out = dict(row)
        out["distinct_items"] = json.loads(row["distinct_items"])
        out["name"] = m.name if m else "Mistakes on this skill (no pattern identified)"
        # E12: a record resting on a question that has since been pulled (key or wording under review) is
        # qualified, not erased: it stops counting against the student until the question is restored
        from prepzy_check.reports import pulled_set, withheld
        pulled = pulled_set(self.db, row["cartridge"])
        basis = [i for i in [row["origin_item"], *out["distinct_items"]] if i and withheld(pulled, i)]
        out["under_review"] = bool(basis) and row["origin_item"] in basis
        if out["under_review"]:
            out["evidence_note"] = ("A question behind this pattern is being reviewed by our content team, so it "
                                    "does not count against you for now.")
        out["stage"] = m.stage if m else None
        # learning design written on the origin item (CMS, Round 2): what this repair is for, what it builds on
        cart = self.carts.get(row["cartridge"])
        origin = _resolve(cart, row["origin_item"]) if cart is not None and row["origin_item"] else None
        design = (origin.learning or {}) if origin is not None else {}
        out["objective"] = design.get("remediation_objective")
        out["builds_on"] = [{"skill": s, "name": cart.skills[s]["name"]} for s in design.get("prerequisites", [])
                            if cart is not None and s in cart.skills]
        sk = cart.skills.get(row["skill"]) if cart is not None and row["skill"] else None
        out["skill_name"] = (sk or {}).get("name") or row["skill"]      # every card names its skill (brief 2.5)
        out["next_step"] = self.next_step(row)
        out["pattern"] = self._pattern(row, out["distinct_items"])
        if row["state"] == "mastered":
            ev = self.db.one("SELECT detail FROM learning_events WHERE mistake_id=? AND kind='attempt:remediation:transfer' "
                             "AND correct=1 AND independent=1 ORDER BY at DESC, id DESC LIMIT 1", (mid,))
            d = json.loads(ev["detail"]) if ev and ev["detail"] else {}
            out["mastery_evidence"] = d.get("evidence", "answer")    # "worked": steps verified; "answer": final answer
        ep = self.db.one("SELECT id, number, reason, opened_at FROM remediation_episodes WHERE mistake_id=? "
                         "ORDER BY number DESC LIMIT 1", (mid,))
        out["episode"] = dict(ep) if ep else None
        try:
            out["repair"] = self.repair_context(student, mid) if row["state"] != "mastered" else None
        except KeyError:
            out["repair"] = None
        # the most recent stored practice/mock attempt of this pattern, for the tutor handoff
        att = self.db.one("SELECT id FROM attempts WHERE student=? AND cartridge=? AND skill=? "
                          "AND correct=0 AND misconception IS ? ORDER BY id DESC LIMIT 1",
                          (student, row["cartridge"], row["skill"], row["misconception"]))
        out["attempt_id"] = att["id"] if att else None
        return out

    def next_step(self, row) -> dict:
        state, now = row["state"], self.clock.now()
        if state in ("detected", "diagnosed", "practising", "reopened"):
            need = TWINS_TO_REVIEW - row["streak"]
            return {"action": "twin", "label": f"Solve {need} fresh question{'s' if need > 1 else ''}"
                    " on your own", "remaining": need}
        if state == "review_due":
            due = datetime.fromisoformat(row["review_due"])
            if now < due:
                return {"action": "wait", "label": "Review unlocks later, so we can check it stuck",
                        "available_at": row["review_due"]}
            return {"action": "review", "label": "Delayed review: one fresh question"}
        if state == "provisionally_mastered":
            return {"action": "transfer", "label": "Transfer check: a different kind of question"}
        if state == "mastered" and row["mastered_at"] and self.flag_on(FLAG_SPACING, row["student"]):
            return self._spaced_step(row, now)
        if state == "mastered" and row["mastered_at"]:
            stage = self._retention_stage(row)
            if stage >= len(RETENTION_DAYS):
                return {"action": "none", "label": f"Mastered, still right after {RETENTION_DAYS[-1]} days",
                        "retention": {"done": stage, "of": len(RETENTION_DAYS)}}
            due = datetime.fromisoformat(row["mastered_at"]) + timedelta(days=RETENTION_DAYS[stage])
            if now >= due:
                return {"action": "retention", "label": f"Retention check ({stage + 1} of {len(RETENTION_DAYS)}): "
                                                        "one fresh question to show it stuck",
                        "retention": {"done": stage, "of": len(RETENTION_DAYS)}}
            return {"action": "none", "label": "Mastered", "next_check": _iso(due),
                    "retention": {"done": stage, "of": len(RETENTION_DAYS)}}
        return {"action": "none", "label": "Mastered"}

    def _spaced_step(self, row, now: datetime) -> dict:
        """The 1-3-7-21 ladder (mistake_spacing flag): where it starts (one step back per failed check, stored in
        `mistake_spacing`), the independent checks passed since this mastery, and when the next one opens."""
        start = self._spacing_start(self.db, row["id"])
        passed = [r["at"] for r in self.db.all(
            "SELECT at FROM learning_events WHERE mistake_id=? AND kind='attempt:remediation:retention' AND correct=1 "
            "AND independent=1 AND at >= ? ORDER BY at, id", (row["id"], row["mastered_at"]))]
        idx, n = start + len(passed), len(SPACING_DAYS)
        ladder = {"days": list(SPACING_DAYS), "step": min(idx, n), "started_at_step": start}
        if idx >= n:
            return {"action": "none", "label": f"Mastered, still right after {SPACING_DAYS[-1]} days",
                    "retention": {"done": n, "of": n}, "spacing": ladder}
        due = datetime.fromisoformat(passed[-1] if passed else row["mastered_at"]) + timedelta(days=SPACING_DAYS[idx])
        if now >= due:
            return {"action": "retention", "label": f"Retention check ({idx + 1} of {n}, after {SPACING_DAYS[idx]} "
                                                    f"day{'s' if SPACING_DAYS[idx] != 1 else ''}): one fresh question "
                                                    "to show it stuck",
                    "retention": {"done": idx, "of": n}, "spacing": ladder}
        return {"action": "none", "label": "Mastered", "next_check": _iso(due), "retention": {"done": idx, "of": n},
                "spacing": ladder}

    @staticmethod
    def _spacing_start(conn, mid: str) -> int:
        try:
            row = conn.execute("SELECT start_step FROM mistake_spacing WHERE mistake_id=?", (mid,)).fetchone() \
                if hasattr(conn, "execute") else conn.one("SELECT start_step FROM mistake_spacing WHERE mistake_id=?",
                                                          (mid,))
        except Exception:                                   # noqa: BLE001 - before migration 0035
            return 0
        return int(row["start_step"]) if row else 0

    def _spacing_failed(self, c, student: str, row) -> None:
        """A fixed pattern failed (a retention check, or the mistake came back): with the mistake_spacing flag on, its
        next ladder starts one step back from where it failed. Flag off: nothing is read or written."""
        if not row["mastered_at"] or not self.flag_on(FLAG_SPACING, student):
            return
        passed = c.execute("SELECT COUNT(*) n FROM learning_events WHERE mistake_id=? AND "
                           "kind='attempt:remediation:retention' AND correct=1 AND independent=1 AND at >= ?",
                           (row["id"], row["mastered_at"])).fetchone()["n"]
        idx = min(self._spacing_start(c, row["id"]) + passed, len(SPACING_DAYS) - 1)
        c.execute("INSERT INTO mistake_spacing(mistake_id, student, start_step, updated) VALUES (?,?,?,?) "
                  "ON CONFLICT(mistake_id) DO UPDATE SET start_step=excluded.start_step, updated=excluded.updated",
                  (row["id"], student, max(0, idx - 1), _iso(self.clock.now())))

    def _retention_stage(self, row) -> int:
        """Independent correct retention checks since this mastery (a hinted answer never counts)."""
        return self.db.one("SELECT COUNT(*) n FROM learning_events WHERE mistake_id=? AND "
                           "kind='attempt:remediation:retention' AND correct=1 AND independent=1 AND at >= ?",
                           (row["id"], row["mastered_at"]))["n"]

    def _seen(self, student: str) -> set[str]:
        return {r["item_id"] for r in self.db.all(
            "SELECT item_id FROM learning_events WHERE student=? AND item_id IS NOT NULL",
            (student,))} | {r["item_id"] for r in self.db.all(
            "SELECT item_id FROM attempts WHERE student=?", (student,))}

    def next_item(self, student: str, mid: str) -> Question | None:
        """Serve the item for this step and log it. An unanswered served item is returned
        again, so asking repeatedly cannot be used to shop for an easier question. Two requests at once
        (dev(7) P1.1) serve ONE question: the serve carries a key, the second insert collides and that request
        returns the question the first one served."""
        try:
            return self._next_item_once(student, mid)
        except sqlite3.IntegrityError as exc:
            if "UNIQUE" not in str(exc):
                raise
            return self._next_item_once(student, mid)

    def _next_item_once(self, student: str, mid: str) -> Question | None:
        row = self.db.one("SELECT * FROM mistakes WHERE id=? AND student=?", (mid, student))
        if row is None:
            raise KeyError("unknown mistake")
        step = self.next_step(row)["action"]
        pending = self.db.one(
            "SELECT item_id FROM learning_events s WHERE s.mistake_id=? AND s.kind=? AND NOT "
            "EXISTS (SELECT 1 FROM learning_events a WHERE (a.mistake_id=s.mistake_id OR "
            "a.context_mistake=s.mistake_id) AND a.item_id=s.item_id AND a.kind LIKE 'attempt:%') "
            "ORDER BY s.at DESC LIMIT 1",
            (mid, f"served:{step}"))
        cart = self.carts[row["cartridge"]]
        if pending is not None:
            from prepzy_check.reports import pulled_set, withheld
            # an unanswered served item pulled since it was served is replaced, not re-served
            if not withheld(pulled_set(self.db, cart.id), pending["item_id"]):
                return _resolve(cart, pending["item_id"])
        # the serve key is taken from the state the decision was made on: a request that raced another one
        # collides on it instead of serving a second question
        n = self.db.one("SELECT COUNT(*) n FROM learning_events WHERE mistake_id=? AND kind LIKE 'served:%'",
                        (mid,))["n"]
        q = self._choose(student, mid)
        if q is not None:
            with self.db.tx() as c:
                self._event(c, student, row["cartridge"], f"served:{step}", skill=q.skill,
                            item_id=q.id, mistake_id=mid, idem=f"serve:{mid}:{n}", **self._versions(q))
        return q

    def _choose(self, student: str, mid: str) -> Question | None:
        """A fresh item for this step: a misconception-specific twin, or a transfer item."""
        from prepzy_check.practice import grade
        row = self.db.one("SELECT * FROM mistakes WHERE id=? AND student=?", (mid, student))
        if row is None:
            raise KeyError("unknown mistake")
        cart = self.carts[row["cartridge"]]
        step = self.next_step(row)["action"]
        if step in ("none", "wait"):
            return None
        from prepzy_check.reports import pulled_set, pulled_templates
        pulled = pulled_set(self.db, cart.id)
        seen = self._seen(student) | pulled                           # a pulled item is never served
        bad = pulled_templates(pulled)               # no new item from a template with a pulled output
        if row["origin_item"] in pulled:
            return None                              # the mistake rests on a key under review
        origin = cart.questions.get(row["origin_item"])
        if step == "transfer":
            # different template from the original item AND from every twin used, so the
            # transfer question is a genuinely different kind of question
            # (the families already used for twins and review; an earlier transfer question's family may be used
            # again with a fresh question, so one failed transfer does not exhaust the kinds available)
            used = {_template(_resolve(cart, r["item_id"])) for r in self.db.all(
                "SELECT DISTINCT item_id FROM learning_events WHERE mistake_id=? AND item_id IS "
                "NOT NULL AND kind NOT LIKE '%transfer'", (mid,)) if _resolve(cart, r["item_id"]) is not None}
            if origin is not None:
                used.add(_template(origin))
            # P0.1 (dev(7) review): a transfer question must be a different family AND able to elicit the SAME
            # misconception; a same-skill question that tests a different error proves nothing about this one
            pool = [q for q in cart.questions.values() if q.skill == row["skill"]
                    and q.id not in seen and _template(q) not in used
                    and (q.learning or {}).get("transfer_eligible", True)
                    and sets_trap(q, row["misconception"])]
            pool.sort(key=lambda q: (not self.needs_working(q),    # worked steps are stronger evidence
                                     {"hard": 0, "medium": 1, "easy": 2}.get(q.difficulty or "medium", 1), q.id))
            if pool and (self.needs_working(pool[0]) or self.work_checker is None):
                return pool[0]
            # generate from a different template of the same skill (same fail-closed key check as twins): when
            # nothing is stored, or when a generated question would let the student SHOW their working
            from prepzy_check.templates import TEMPLATES
            from prepzy_check.twins import make_item
            base = int(mid[3:11], 16)
            fallback = None
            for tpl in sorted((t for t in TEMPLATES if t.cartridge == cart.id
                               and t.skill == row["skill"] and t.name not in used and t.name not in bad
                               and (not row["misconception"] or row["misconception"] in t.misconceptions)),
                              key=lambda t: t.name):
                for k in range(20):
                    item = make_item(tpl, base + 104729 * (k + 1))
                    if item["id"] in seen:
                        continue
                    t = cart.item_to_question(item)
                    if grade(t, _key(t)).correct and sets_trap(t, row["misconception"]):
                        if self.needs_working(t) or self.work_checker is None:
                            return t
                        fallback = fallback or t
                        break
            return pool[0] if pool else fallback
        # Twins come from ONE template per mistake (the origin's own when it has the trap), so
        # that a different template is always left for the transfer check.
        tpl = self._twin_template(cart, row, origin, bad)
        if tpl is None:
            return None
        from prepzy_check.twins import make_item
        base = int(mid[3:11], 16)
        for attempt in range(60):
            item = make_item(tpl, base + attempt * 7919)
            if item["id"] in seen:
                continue
            t = cart.item_to_question(item)
            # runtime self-check, fail closed: the key must grade correct and, for a named
            # misconception, the twin must really set that trap
            if not grade(t, _key(t)).correct:
                continue
            if row["misconception"] and not any(
                    tr.misconception == row["misconception"]
                    and grade(t, str(tr.answer)).misconception == row["misconception"]
                    for tr in t.traps):
                continue
            return t
        return None

    @staticmethod
    def _twin_template(cart: Cartridge, row, origin: Question | None, bad: set[str] = frozenset()):
        from prepzy_check.templates import TEMPLATES
        cands = [t for t in TEMPLATES if t.cartridge == cart.id and t.skill == row["skill"]
                 and t.name not in bad
                 and (not row["misconception"] or row["misconception"] in t.misconceptions)]
        # round 3: an origin from an exam-level bank family (g_x*) gets twins from its own family, leaving the
        # other families for the transfer check
        own_bank = _template(origin) if origin is not None else None
        if own_bank and own_bank.startswith("g_x"):
            mine = next((t for t in cands if t.name == own_bank), None)
            if mine is not None:
                return mine
        # model-drafted g_* families are kept for the transfer check (contract A); twins use them only as a fallback
        cands = [t for t in cands if not t.name.startswith("g_")] or cands
        if not cands:
            return None
        own = _template(origin) if origin is not None else None
        exact = next((t for t in cands if t.name == own), None)
        if exact is not None or origin is None:
            return exact or sorted(cands, key=lambda t: t.name)[0]
        # hand-written origin: twins should stay in its context (a discount question gets
        # discount twins), leaving the other context for the transfer check
        from prepzy_check.twins import make_item
        import re
        words = lambda text: set(re.findall(r"[a-z]{4,}", text.lower()))  # noqa: E731
        target = words(origin.question)
        def overlap(t) -> float:
            sample = words(make_item(t, 0)["question"])
            return len(target & sample) / max(1, len(target | sample))
        return max(sorted(cands, key=lambda t: t.name), key=overlap)

    def hint(self, student: str, mid: str, item_id: str) -> dict:
        """Progressive hints; every request is logged, which makes the answer non-independent."""
        m_row = self.mistake(student, mid)
        cart = self.carts[m_row["cartridge"]]
        q = _resolve(cart, item_id)
        used = self.db.one("SELECT COUNT(*) n FROM learning_events WHERE mistake_id=? AND "
                           "item_id=? AND kind='hint'", (mid, item_id))["n"]
        m = mc.get(m_row["misconception"])
        authored = list((q.learning or {}).get("hints") or [])     # the item's own ladder (CMS), when written
        ladder = ([f"Watch for this: {m.name.lower()}."] if m else []) + \
                 (authored or (list(m.drill) if m else []) + [f"First step: {q.solution[0]}"])
        level = min(used + 1, len(ladder))
        with self.db.tx() as c:
            self._event(c, student, m_row["cartridge"], "hint", skill=q.skill, item_id=item_id,
                        hint_level=level, mistake_id=mid)
        return {"hint": ladder[level - 1], "level": level, "of": len(ladder)}

    # ------------------------------------------------------------------ chat events (Session 4.4)
    CHAT_EVENT_KINDS = ("chat:hint", "chat:solution", "chat:solution_ask", "chat:concept")
    HELP_KINDS = ("chat:hint", "chat:solution")        # these taint the next answer to the item ("hinted")

    def chat_event(self, student: str, cartridge: str, kind: str, q: Question | None, *,
                   hint_level: int | None = None, detail: dict | None = None) -> str:
        """Record that the student used the assistant on an item: hint level used, solution requested (granted or
        asked once), concept explained. These are ledger rows but never attempts: `independent` is 0, no mistake
        record is created or corroborated, and `observe` never reads them as evidence of mastery or of a pattern."""
        if kind not in self.CHAT_EVENT_KINDS:
            raise ValueError(f"unknown chat event {kind}")
        with self.db.tx() as c:
            return self._event(c, student, cartridge, kind, skill=q.skill if q else None,
                               item_id=q.id if q else None, independent=False, hint_level=hint_level,
                               detail=detail, **(self._versions(q) if q else {}))

    def hinted(self, student: str, item_id: str) -> bool:
        """True when the student took a hint or the solution from the assistant for this item since their last
        graded attempt at it. The server derives this from its own ledger; the client is never asked."""
        row = self.db.one(
            "SELECT 1 FROM learning_events WHERE student=? AND item_id=? AND kind IN ('chat:hint','chat:solution') "
            "AND at > COALESCE((SELECT MAX(at) FROM learning_events WHERE student=? AND item_id=? AND "
            "kind LIKE 'attempt:%'), '') LIMIT 1", (student, item_id, student, item_id))
        return row is not None

    def chat_help(self, student: str, item_id: str) -> dict:
        """What help the student has taken on this item since their last graded attempt (levels, asks)."""
        since = ("at > COALESCE((SELECT MAX(at) FROM learning_events WHERE student=? AND item_id=? AND "
                 "kind LIKE 'attempt:%'), '')")
        rows = self.db.all(f"SELECT kind, hint_level FROM learning_events WHERE student=? AND item_id=? AND "
                           f"kind LIKE 'chat:%' AND {since}", (student, item_id, student, item_id))
        return {"hint_level": max([r["hint_level"] or 0 for r in rows if r["kind"] == "chat:hint"] or [0]),
                "solution_asks": sum(r["kind"] == "chat:solution_ask" for r in rows),
                "solution_shown": any(r["kind"] == "chat:solution" for r in rows)}

    def needs_working(self, q: Question | None) -> bool:
        """The transfer check asks for worked steps when the checker can verify them on this question: it has
        givens and key values (step-checkable) and a code checker is configured. Otherwise the final answer is
        the evidence, and the record says so ("answer-checked")."""
        if q is not None and (q.learning or {}).get("step_checkability") == "answer_only":
            return False                       # the author says these steps are not meaningfully checkable
        return bool(q is not None and self.work_checker is not None and q.givens and q.key_values)

    def attempt(self, student: str, mid: str, item_id: str, response: str | list[str],
                observer=None, working: str | None = None) -> dict:
        """Answer the twin / review / transfer item served for this mistake. The same answer sent twice at once
        (dev(7) P1.1) is recorded once: the second insert collides on its key and gets the first result."""
        try:
            return self._attempt_once(student, mid, item_id, response, observer, working)
        except sqlite3.IntegrityError as exc:
            if "UNIQUE" not in str(exc):
                raise
            return self._attempt_once(student, mid, item_id, response, observer, working)

    def _attempt_once(self, student: str, mid: str, item_id: str, response: str | list[str],
                      observer=None, working: str | None = None) -> dict:
        from prepzy_check.practice import grade
        row = self.db.one("SELECT * FROM mistakes WHERE id=? AND student=?", (mid, student))
        if row is None:
            raise KeyError("unknown mistake")
        cart = self.carts[row["cartridge"]]
        q = _resolve(cart, item_id)
        if q is None or q.skill != row["skill"]:
            raise ValueError("that question does not belong to this mistake")
        idem = f"rem:{mid}:{item_id}"
        prior = self.db.one(
            "SELECT correct, response, independent FROM learning_events WHERE student=? AND item_id=? AND "
            "kind LIKE 'attempt:%' AND (idem=? OR mistake_id=? OR context_mistake=?) ORDER BY at, id LIMIT 1",
            (student, item_id, idem, mid, mid))
        if prior is not None:
            # each served item counts once: a repeat (network retry, or a second try after seeing the
            # result) replays the first answer and changes nothing (E1b, E4)
            g = grade(q, prior["response"] if prior["response"] is not None else "")
            first = bool(prior["correct"])
            return {"correct": first, "grade": _public_grade(g), "independent": bool(prior["independent"]),
                    "counted": first and bool(prior["independent"]), "duplicate": True,
                    "mistake": self.mistake(student, mid)}
        step = self.next_step(row)["action"]
        if step in ("none", "wait"):
            raise ValueError("nothing to practise for this mistake right now")
        if not self.db.one("SELECT 1 FROM learning_events WHERE mistake_id=? AND item_id=? AND "
                           "kind=?", (mid, item_id, f"served:{step}")):
            raise ValueError("answer the question served for this step")
        worked = step == "transfer" and self.needs_working(q)
        if worked and not (working or "").strip():
            raise ValueError("show your working for this question: each step on its own line")
        g = grade(q, response)
        hints = self.db.one("SELECT COUNT(*) n FROM learning_events WHERE mistake_id=? AND "
                            "item_id=? AND kind='hint'", (mid, item_id))["n"]
        independent = hints == 0
        verdict = None
        if worked and g.correct:
            text = working.strip()
            if "answer" not in text.lower():
                text += f"\nAnswer: {g.response}"
            try:
                verdict = self.work_checker(self.carts[row["cartridge"]].id, q.id, text)
            except Exception:                               # noqa: BLE001 - no verdict is not evidence
                verdict = None
            if verdict != "correct":
                # the right answer, but the working is not verified (wrong step, or nothing the checker could
                # prove): logged, not counted, and the record stays where it is; another transfer question follows
                with self.db.tx() as c:
                    self._event(c, student, row["cartridge"], "attempt:remediation:transfer", skill=q.skill,
                                item_id=q.id, correct=True, response=g.response, independent=False,
                                mistake_id=mid, context_mistake=mid, idem=idem,
                                detail={"working_verdict": verdict, "working": text[:4000], "evidence": "unverified"},
                                **self._versions(q))
                msg = ("Your answer is right, but a step in the working does not hold. Look again at the step marked "
                       "in a check, then try another question." if verdict == "incorrect" else
                       "Your answer is right, but we could not verify the working. Write each step as an equation.")
                return {"correct": True, "grade": _public_grade(g), "independent": False, "counted": False,
                        "working_verdict": verdict, "message": msg, "mistake": self.mistake(student, mid)}
        if observer is not None:
            observer(q, g)
        if not g.correct:
            # a wrong answer: the same pattern again is a recurrence (stronger evidence);
            # a different wrong answer is recorded but does not change this record's evidence
            res = self.observe(student, row["cartridge"], q, correct=False, response=g.response,
                               misconception=g.misconception, source=f"remediation:{step}",
                               mistake_id=mid, independent=independent, idem=idem)
            if step == "retention":
                # B2: a failed retention check reopens the pattern (observe already did when it was this
                # misconception); any other wrong answer reopens it here, with its own episode
                after = self.db.one("SELECT * FROM mistakes WHERE id=?", (mid,))
                if after["state"] == "mastered":
                    with self.db.tx() as c:
                        self._spacing_failed(c, student, after)        # flag-gated: one step back on the ladder
                        c.execute("UPDATE mistakes SET state='reopened', reopened=reopened+1, streak=0, "
                                  "review_due=NULL, mastered_at=NULL WHERE id=?", (mid,))
                        self._open_episode(c, student, mid, dict(after), "retention_failed", None)
            elif g.misconception != row["misconception"]:
                # not this pattern (another trap, or unclassified): it still is a failed step. A failed
                # delayed review or transfer check sends the record back to practising (E1).
                with self.db.tx() as c:
                    c.execute("UPDATE mistakes SET streak=0, review_due=NULL, state=CASE WHEN state IN "
                              "('detected','diagnosed','review_due','provisionally_mastered') "
                              "THEN 'practising' ELSE state END WHERE id=?", (mid,))
            return {"correct": False, "grade": _public_grade(g), "independent": independent,
                    "mistake": self.mistake(student, mid), "other_mistake":
                    res["mistake"]["id"] if res["mistake"] and res["mistake"]["id"] != mid
                    else None}
        now = self.clock.now()
        with self.db.tx() as c:
            self._event(c, student, row["cartridge"], f"attempt:remediation:{step}",
                        skill=q.skill, item_id=q.id, correct=True, response=g.response,
                        independent=independent, mistake_id=mid, context_mistake=mid,
                        hint_level=hints or None, idem=idem,
                        detail=({"working_verdict": verdict, "working": working.strip()[:4000], "evidence": "worked"}
                                if verdict == "correct" else
                                {"evidence": "answer"} if step == "transfer" else None),
                        **self._versions(q))
            state, streak, due, mastered_at = row["state"], row["streak"], row["review_due"], None
            if independent:
                if step == "twin":
                    streak += 1
                    state = "practising"
                    if streak >= TWINS_TO_REVIEW:
                        state, due = "review_due", _iso(now + REVIEW_DELAY)
                elif step == "review":
                    state = "provisionally_mastered"
                elif step == "transfer":
                    state, mastered_at = "mastered", _iso(now)
            elif state in ("detected", "diagnosed"):
                state = "practising"          # hinted success: progress, but not evidence
            if state == "mastered":
                self._close_episode(c, mid, "mastered")
            c.execute("UPDATE mistakes SET state=?, streak=?, review_due=?, "
                      "mastered_at=COALESCE(?, mastered_at) WHERE id=?",
                      (state, streak, due, mastered_at, mid))
        return {"correct": True, "grade": _public_grade(g), "independent": independent,
                "counted": independent, "working_verdict": verdict, "mistake": self.mistake(student, mid)}

    # ------------------------------------------------------------------ reconciliation
    def reconcile(self, student: str | None = None, limit: int = 500) -> dict:
        """Repair evidence lost between storing an attempt and observing it (E3/E11): every practice or
        finished-mock attempt stored after migration 0015 must have its learning event (idempotency key
        `attempt:<attempts.id>`). Missing ones are replayed through `observe` with that key, so running this
        twice, or concurrently with the live path, never double-counts. Pulled items are skipped."""
        from prepzy_check.reports import pulled_set, withheld
        mark = self.db.one("SELECT value FROM learning_ledger_meta WHERE name='reconcile_after_attempt'")
        after = int(mark["value"]) if mark else 0
        where, args = "a.id > ? AND a.session IS NOT NULL", [after]
        if student:
            where += " AND a.student=?"
            args.append(student)
        rows = self.db.all(
            f"SELECT a.id, a.student, a.session, a.cartridge, a.item_id, a.correct, a.response, a.misconception "
            f"FROM attempts a WHERE {where} AND NOT EXISTS (SELECT 1 FROM learning_events e WHERE "
            f"e.student=a.student AND e.idem='attempt:' || a.id) "
            # an answer from before the student reset what Prepzy remembers is never replayed (personal.py)
            f"AND NOT EXISTS (SELECT 1 FROM memory_resets r WHERE r.student=a.student AND r.at>=a.at) "
            f"AND (EXISTS (SELECT 1 FROM sessions s WHERE s.id=a.session) OR EXISTS (SELECT 1 FROM mocks m "
            f"WHERE m.id=a.session AND m.finished IS NOT NULL)) ORDER BY a.id LIMIT ?", (*args, limit))
        out = {"checked": len(rows), "replayed": 0, "skipped": 0}
        pulled: dict[str, set[str]] = {}
        for r in rows:
            cart = self.carts.get(r["cartridge"])
            q = _resolve(cart, r["item_id"]) if cart else None
            if q is None or withheld(pulled.setdefault(cart.id, pulled_set(self.db, cart.id)), q.id):
                out["skipped"] += 1
                continue
            is_mock = self.db.one("SELECT 1 FROM mocks WHERE id=?", (r["session"],)) is not None
            self.observe(r["student"], r["cartridge"], q, correct=bool(r["correct"]), response=r["response"],
                         misconception=r["misconception"], source="mock" if is_mock else "practice",
                         idem=f"attempt:{r['id']}")
            out["replayed"] += 1
        return out

    # ------------------------------------------------------------------ views
    def mistakes(self, student: str, cartridge: str) -> list[dict]:
        rows = self.db.all("SELECT id FROM mistakes WHERE student=? AND cartridge=? ORDER BY "
                           "CASE state WHEN 'reopened' THEN 0 WHEN 'review_due' THEN 1 WHEN "
                           "'diagnosed' THEN 2 WHEN 'practising' THEN 3 WHEN 'detected' THEN 4 "
                           "WHEN 'provisionally_mastered' THEN 5 ELSE 6 END, last_seen DESC",
                           (student, cartridge))
        return [self.mistake(student, r["id"]) for r in rows]

    def timeline(self, student: str, mid: str) -> list[dict]:
        self.mistake(student, mid)
        return [dict(r) for r in self.db.all(
            "SELECT kind, item_id, correct, misconception, evidence, independent, hint_level, at "
            "FROM learning_events WHERE (mistake_id=? OR context_mistake=?) AND student=? ORDER BY at, id",
            (mid, mid, student))]

    def next_action(self, student: str, cartridge: str) -> dict:
        """Intervention engine (rule-based, documented): what should this student do now?"""
        for m in self.mistakes(student, cartridge):
            step = m["next_step"]
            if m.get("under_review"):
                continue
            if step["action"] in ("review", "transfer", "twin", "retention") and m["evidence"] != "unclassified":
                why = {"retention": "a check weeks later shows the fix has lasted",
                       "review": "a delayed check shows whether the fix lasted",
                       "transfer": "a different kind of question shows real understanding",
                       "twin": "fixing a pattern while it is fresh works best"}[step["action"]]
                return {"type": "remediate", "mistake_id": m["id"], "name": m["name"],
                        "step": step, "why": why}
        return {"type": "practice", "why": "no open mistake patterns: adaptive practice finds "
                                           "the next gap"}


def confirmation_available(cartridge: str, skill: str | None, misconception: str | None) -> bool:
    """Is there a question family, other than the student's own, that sets this trap? When there is none, the student
    is told that independent confirmation is not available instead of being implied a confirmation (Task 5/6)."""
    from prepzy_check.templates import TEMPLATES
    return bool(skill and misconception and any(t.cartridge == cartridge and t.skill == skill
                                                and misconception in t.misconceptions for t in TEMPLATES))


def _template(q: Question) -> str:
    """The family behind an item. In order: the family the author declared (CMS `learning.template_family`); the
    generator ('twin-lin1-123' and 'sat-math-gen-lin1-7-0001' are both 'lin1'); otherwise a structural fingerprint
    of a hand-written item (skill + wording with every number replaced), so two near-identical hand-written
    questions are ONE family, not two (dev(7) review P0.1)."""
    import re
    declared = (q.learning or {}).get("template_family")
    if declared:
        return str(declared)
    m = re.match(r"^twin-([a-z0-9_]+)-\d+$", q.id) or re.search(r"-gen-([a-z0-9_]+)-\d+-\d+$", q.id)
    if m:
        return m.group(1)
    return f"hand:{q.skill}:{_shape(q.question)}"


def _shape(text: str) -> str:
    """Wording with numbers, variable letters and spacing normalised: near-identical questions share a shape."""
    import hashlib
    import re
    t = re.sub(r"<[^>]+>", " ", text or "").lower()
    t = re.sub(r"\d+(?:[.,]\d+)*", "#", t)
    t = re.sub(r"\b[a-z]\b", "v", t)                       # single-letter variables: x, y, n ...
    t = re.sub(r"[^a-z#v]+", " ", t).strip()
    return hashlib.sha1(t.encode()).hexdigest()[:10]


def sets_trap(q: Question, misconception: str | None) -> bool:
    """Can this question elicit this misconception? It must declare a trap for it AND grading that trap's answer
    must name it (the same runtime check twins pass). A skill-level record (no misconception) needs no trap."""
    if not misconception:
        return True
    from prepzy_check.practice import grade
    return any(t.misconception == misconception and grade(q, str(t.answer)).misconception == misconception
               for t in q.traps)


def _resolve(cart: Cartridge, item_id: str) -> Question | None:
    from prepzy_check.twins import resolve
    return cart.questions.get(item_id) or resolve(cart, item_id)


def _key(q: Question):
    if q.answer_format == "multiple_choice_multi":
        return sorted(q.correct_choices)
    return sorted(q.correct_choices)[0] if q.correct_choices else q.correct_value


def _public_grade(g) -> dict:
    return {"correct": g.correct, "correct_answer": g.correct_answer, "why": g.why,
            "corrected_step": g.corrected_step, "solution": g.solution,
            "misconception": g.misconception}
