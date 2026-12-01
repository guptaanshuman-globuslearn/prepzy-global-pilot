"""Report a problem on a question: student reports, automatic pull, human triage, audit trail.

Trust pillar. A student can flag any question; enough independent flags take it out of circulation until
a person has looked at it. No model is called anywhere in this module.

What auto-pulls an item
  * Only answer-accuracy reasons count (ACCURACY_REASONS): wrong_answer, more_than_one_answer,
    unclear_question, explanation_wrong. When the number of DISTINCT students with an open report of one of
    those reasons reaches PULL_AFTER_REPORTS (default 3, env PREPZY_REPORT_PULL_THRESHOLD) the item's state
    becomes `pulled` and an `auto_pulled` audit row is written (actor "system").
  * `typo_or_display` and `other` are triaged by a person but are NOT answer-accuracy signals, so they never
    count toward an auto-pull (a display glitch or a vague complaint must not remove a sound question).
  * One student cannot pull an item alone: one open report per (student, item); a repeat updates it.
  * Per-student limit of REPORTS_PER_DAY new reports in 24 hours.

Data protection
  * `item_reports` is student data (student id, free-text note): erasure.py deletes it, the export includes
    it, retention.py deletes closed reports RETENTION_DAYS after they were resolved.
  * `item_status` and `item_audit` have NO student column. Audit `actor` is "system" or an admin label,
    never a student id; `detail` is written by this module or the admin and never copies a student note.
    They survive account erasure and are listed in erasure.NOT_STUDENT_DATA.
  * The admin queue returns notes as text without reporter identity.

Serving: `pulled_set(store, cartridge_id)` is the shared predicate used by practice, mocks and the learning
loop when they choose candidate items. Only state `pulled` hides an item; `live`, `fixed`, `rejected` serve.
Where it is honoured:
  * every NEW choice of an item: adaptive/section/skill practice, mistake twins, targeted practice, custom
    and adaptive mocks, full-test pools, the learning loop, legacy /v1/next-question and /v1/plan, the
    concept card's worked example and the question browser;
  * twins (`twins.twin_for(..., pulled=...)`): no twin for a pulled source item, no twin drawn from a
    template with a pulled output (`pulled_templates`), never a pulled twin id;
  * fixed forms (IELTS full tests, TOEFL Form A): a NEW attempt leaves the pulled item out and records it
    as withdrawn; the raw score is out of the remaining items and labelled as a shortened form. No band
    is ever computed for these forms (there is no validated conversion), so none is shown;
  * a test already in progress keeps its items, but an item that is pulled by the time its section is
    submitted is voided: not scored, not counted in the section's accuracy or routing, not recorded as
    evidence. A section already submitted keeps its result.
Answering, explaining or reporting an item the student was already given, by id, is not serving and is
not blocked.
"""

from __future__ import annotations

import os
import re
from datetime import datetime, timedelta, timezone

from prepzy_check.db import Store

REASONS: dict[str, str] = {
    "wrong_answer": "The marked answer is wrong",
    "more_than_one_answer": "More than one answer looks right",
    "unclear_question": "The question is unclear",
    "explanation_wrong": "The explanation is wrong or misleading",
    "typo_or_display": "Typo or display problem",
    "other": "Something else",
}
ACCURACY_REASONS = ("wrong_answer", "more_than_one_answer", "unclear_question", "explanation_wrong")
STATES = ("live", "pulled", "fixed", "rejected")
DECISIONS = ("confirmed_error", "fixed", "rejected")
NOTE_MAX = 500
DETAIL_MAX = 500
REPORTS_PER_DAY = 20
RETENTION_DAYS = 180                       # closed reports are deleted this long after resolution
DEFAULT_PULL_AFTER_REPORTS = 3
PULL_AFTER_REPORTS = DEFAULT_PULL_AFTER_REPORTS
_ACTOR = re.compile(r"^[A-Za-z0-9_.\-]{1,32}$")


def pull_threshold() -> int:
    """The auto-pull threshold, read at call time so the env override works without a restart."""
    raw = os.environ.get("PREPZY_REPORT_PULL_THRESHOLD", "").strip()
    try:
        n = int(raw) if raw else PULL_AFTER_REPORTS
    except ValueError:
        n = PULL_AFTER_REPORTS
    return max(1, n)


class ReportError(Exception):
    def __init__(self, message: str, status: int = 422, code: str = "invalid") -> None:
        super().__init__(message)
        self.message, self.status, self.code = message, status, code


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def pulled_set(store: Store, cartridge_id: str) -> set[str]:
    """Item ids currently pulled from circulation. Never raises: no table means nothing is pulled."""
    try:
        return {r["item_id"] for r in store.all(
            "SELECT item_id FROM item_status WHERE cartridge=? AND state='pulled'", (cartridge_id,))}
    except Exception:
        return set()


_TWIN_ID = re.compile(r"^twin-([a-z0-9_]+)-\d{1,12}$")
_GEN_ID = re.compile(r"-gen-([a-z0-9_]+)-\d+-\d+$")   # round 3: g_x bank families have underscores


def template_of(item_id: str) -> str | None:
    """The generating template of a twin (`twin-<tpl>-<seed>`) or a stored generated item
    (`...-gen-<tpl>-<n>-<n>`), or None for a hand-written item."""
    m = _TWIN_ID.match(item_id or "") or _GEN_ID.search(item_id or "")
    return m.group(1) if m else None


def pulled_templates(pulled: set[str]) -> set[str]:
    """Templates with at least one pulled output. A wrong key on one generated item may be a
    template bug, so NEW twins are never drawn from such a template until a person resolves the
    report (stored siblings already in the bank keep their own per-item state)."""
    return {t for t in (template_of(i) for i in pulled) if t}


def withheld(pulled: set[str], item_id: str) -> bool:
    """True when `item_id` must not be served as a NEW item: it is pulled, or it is a twin whose
    template has a pulled output."""
    if item_id in pulled:
        return True
    return bool(_TWIN_ID.match(item_id or "")) and template_of(item_id) in pulled_templates(pulled)


WITHDRAWN_NOTE = ("Withdrawn for checking after students reported a problem with it: not shown in new "
                  "tests and not scored.")


SCHEMA = [
    "CREATE TABLE IF NOT EXISTS item_reports (id INTEGER PRIMARY KEY AUTOINCREMENT, student TEXT NOT NULL, "
    "cartridge TEXT NOT NULL, item_id TEXT NOT NULL, reason TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', "
    "status TEXT NOT NULL DEFAULT 'open', created TEXT NOT NULL DEFAULT (datetime('now')), "
    "resolved_at TEXT, resolution TEXT)",
    "CREATE UNIQUE INDEX IF NOT EXISTS item_reports_open_one ON item_reports(student, cartridge, item_id) "
    "WHERE status = 'open'",
    "CREATE INDEX IF NOT EXISTS item_reports_item ON item_reports(cartridge, item_id, status)",
    "CREATE INDEX IF NOT EXISTS item_reports_student ON item_reports(student, created)",
    "CREATE TABLE IF NOT EXISTS item_status (cartridge TEXT NOT NULL, item_id TEXT NOT NULL, "
    "state TEXT NOT NULL DEFAULT 'live', reason TEXT NOT NULL DEFAULT '', "
    "updated TEXT NOT NULL DEFAULT (datetime('now')), PRIMARY KEY (cartridge, item_id))",
    "CREATE TABLE IF NOT EXISTS item_audit (id INTEGER PRIMARY KEY AUTOINCREMENT, cartridge TEXT NOT NULL, "
    "item_id TEXT NOT NULL, action TEXT NOT NULL, actor TEXT NOT NULL, detail TEXT NOT NULL DEFAULT '', "
    "at TEXT NOT NULL DEFAULT (datetime('now')))",
    "CREATE INDEX IF NOT EXISTS item_audit_item ON item_audit(cartridge, item_id, id)",
]


class ItemReports:
    def __init__(self, store: Store, cartridges: dict) -> None:
        self.db, self.carts = store, cartridges
        with self.db.tx() as c:
            for stmt in SCHEMA:
                c.execute(stmt)

    # ------------------------------------------------------------------ helpers
    def _item_exists(self, cartridge: str, item_id: str) -> bool:
        cart = self.carts.get(cartridge)
        if cart is None:
            return False
        if item_id in cart.questions:
            return True
        from prepzy_check.twins import resolve as resolve_twin
        try:
            return resolve_twin(cart, item_id) is not None
        except Exception:
            return False

    def _audit(self, c, cartridge: str, item_id: str, action: str, actor: str, detail: str) -> None:
        c.execute("INSERT INTO item_audit(cartridge, item_id, action, actor, detail, at) VALUES (?,?,?,?,?,?)",
                  (cartridge, item_id, action, actor, detail[:DETAIL_MAX], _now()))

    def _set_state(self, c, cartridge: str, item_id: str, state: str, reason: str) -> None:
        c.execute("INSERT INTO item_status(cartridge, item_id, state, reason, updated) VALUES (?,?,?,?,?) "
                  "ON CONFLICT(cartridge, item_id) DO UPDATE SET state=excluded.state, "
                  "reason=excluded.reason, updated=excluded.updated",
                  (cartridge, item_id, state, reason, _now()))

    # ------------------------------------------------------------------ state
    def state(self, cartridge: str, item_id: str) -> str:
        row = self.db.one("SELECT state FROM item_status WHERE cartridge=? AND item_id=?", (cartridge, item_id))
        return row["state"] if row else "live"

    def is_pulled(self, cartridge: str, item_id: str) -> bool:
        return self.state(cartridge, item_id) == "pulled"

    def pulled_ids(self, cartridge: str) -> set[str]:
        return pulled_set(self.db, cartridge)

    # ------------------------------------------------------------------ student side
    def report(self, student: str, cartridge: str, item_id: str, reason: str, note: str | None = None) -> dict:
        if reason not in REASONS:
            raise ReportError("choose one of the listed reasons")
        note = (note or "").strip()
        if len(note) > NOTE_MAX:
            raise ReportError(f"the note can be at most {NOTE_MAX} characters")
        if not self._item_exists(cartridge, item_id):
            raise ReportError("unknown question", 404, "not_found")
        since = (datetime.now(timezone.utc) - timedelta(days=1)).strftime("%Y-%m-%d %H:%M:%S")
        pulled_now = False
        with self.db.tx() as c:
            existing = c.execute("SELECT id FROM item_reports WHERE student=? AND cartridge=? AND item_id=? "
                                 "AND status='open'", (student, cartridge, item_id)).fetchone()
            if existing is not None:
                c.execute("UPDATE item_reports SET reason=?, note=? WHERE id=?", (reason, note, existing["id"]))
            else:
                n = c.execute("SELECT COUNT(*) n FROM item_reports WHERE student=? AND created>=?",
                              (student, since)).fetchone()["n"]
                if n >= REPORTS_PER_DAY:
                    raise ReportError(f"you have reached the limit of {REPORTS_PER_DAY} reports a day; "
                                      "please try again tomorrow", 429, "rate_limited")
                c.execute("INSERT INTO item_reports(student, cartridge, item_id, reason, note, status, created) "
                          "VALUES (?,?,?,?,?,'open',?)", (student, cartridge, item_id, reason, note, _now()))
            marks = ",".join("?" * len(ACCURACY_REASONS))
            count = c.execute(f"SELECT COUNT(DISTINCT student) n FROM item_reports WHERE cartridge=? AND "
                              f"item_id=? AND status='open' AND reason IN ({marks})",
                              (cartridge, item_id, *ACCURACY_REASONS)).fetchone()["n"]
            st = c.execute("SELECT state FROM item_status WHERE cartridge=? AND item_id=?",
                           (cartridge, item_id)).fetchone()
            if count >= pull_threshold() and (st["state"] if st else "live") != "pulled":
                self._set_state(c, cartridge, item_id, "pulled", "auto_pulled")
                self._audit(c, cartridge, item_id, "auto_pulled", "system",
                            f"{count} distinct students reported it as an accuracy problem")
                pulled_now = True
        return {"ok": True, "status": "received", "pulled": pulled_now}

    # ------------------------------------------------------------------ triage
    def queue(self, status: str = "open") -> list[dict]:
        if status not in ("open", "closed", "all"):
            raise ReportError("status must be open, closed or all")
        where, args = ("", ()) if status == "all" else ("WHERE status=?", (status,))
        rows = self.db.all(f"SELECT cartridge, item_id, reason, note, created, status, resolution, resolved_at "
                           f"FROM item_reports {where} ORDER BY created, id", args)
        items: dict[tuple, dict] = {}
        for r in rows:
            key = (r["cartridge"], r["item_id"])
            it = items.setdefault(key, {"cartridge": r["cartridge"], "item_id": r["item_id"],
                                        "reasons": {}, "reports": 0, "first_reported": r["created"],
                                        "last_reported": r["created"], "notes": []})
            it["reports"] += 1
            it["reasons"][r["reason"]] = it["reasons"].get(r["reason"], 0) + 1
            it["last_reported"] = max(it["last_reported"], r["created"])
            if r["note"]:
                it["notes"].append({"reason": r["reason"], "note": r["note"], "at": r["created"]})
        # distinct reporters is a count only; ids never leave this method
        for (cart, iid), it in items.items():
            stat_where = "" if status == "all" else " AND status=?"
            sargs = (cart, iid) + (() if status == "all" else (status,))
            it["distinct_reporters"] = self.db.one(
                f"SELECT COUNT(DISTINCT student) n FROM item_reports WHERE cartridge=? AND item_id=?{stat_where}",
                sargs)["n"]
            it["state"] = self.state(cart, iid)
        return sorted(items.values(), key=lambda i: (-i["distinct_reporters"], i["first_reported"]))

    def resolve(self, cartridge: str, item_id: str, decision: str, actor: str, detail: str = "") -> dict:
        if decision not in DECISIONS:
            raise ReportError("decision must be confirmed_error, fixed or rejected")
        if not _ACTOR.match(actor or "") or re.match(r"^s_[0-9a-f]{8,}", actor):
            raise ReportError("actor must be a short admin label")
        detail = (detail or "").strip()
        if len(detail) > DETAIL_MAX:
            raise ReportError(f"detail can be at most {DETAIL_MAX} characters")
        if not self._item_exists(cartridge, item_id):
            raise ReportError("unknown question", 404, "not_found")
        now = _now()
        with self.db.tx() as c:
            if decision == "confirmed_error":
                self._set_state(c, cartridge, item_id, "pulled", "confirmed_error")
                closed = 0
            else:
                new_state = decision                      # "fixed" and "rejected" both serve again
                self._set_state(c, cartridge, item_id, new_state, decision)
                closed = c.execute("UPDATE item_reports SET status='closed', resolved_at=?, resolution=? "
                                   "WHERE cartridge=? AND item_id=? AND status='open'",
                                   (now, decision, cartridge, item_id)).rowcount
            self._audit(c, cartridge, item_id, decision, actor, detail)
        return {"ok": True, "item_id": item_id, "cartridge": cartridge, "decision": decision,
                "state": self.state(cartridge, item_id), "reports_closed": closed}

    def audit(self, cartridge: str, item_id: str) -> list[dict]:
        return [{"id": r["id"], "action": r["action"], "actor": r["actor"], "detail": r["detail"], "at": r["at"]}
                for r in self.db.all("SELECT * FROM item_audit WHERE cartridge=? AND item_id=? ORDER BY id",
                                     (cartridge, item_id))]
