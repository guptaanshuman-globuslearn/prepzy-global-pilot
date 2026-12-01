"""CMS allocation (docs/48_CMS.md sections 5 and 6): serving, student reports, work, dashboards.

Two senses of "allocation":

* Serving (to students). The same `item_status` / `item_audit` tables and `reports.pulled_set` predicate the
  app already honours. Staff pull and restore here; the actor written to `item_audit` is the staff id.
  Restore rule: after the most recent pull, the item needs either a published revision
  (`content_published.published_at` at or after the pull) or a `pass` verdict in `item_reviews` on its
  CURRENT content hash at or after the pull. Otherwise 409. Timestamps are whole seconds, so "after" is
  inclusive of the pull's second.
* Work (to staff). `review_batches` and `review_assignments`. One open task per (item, kind). Tasks open
  automatically: a pull (by student reports, a confirmed error, or staff) opens a `fix` task; a `needs_fix`
  or `fail` verdict opens a `fix` task. They close automatically: a published revision closes open fix and
  write tasks for the item; a verdict closes the reviewer's open review task for the item.

Report-driven pulls happen inside reports.py (student route, admin-token route), which this module does not
hook. Instead `sync_report_pulls()` reads `item_audit` rows after a cursor kept in `cms_meta` and opens the
fix tasks; every allocation route runs it first, and the dashboards read after it. That catches pulls made by
any process and any route without changing reports.py.

No student identifiers anywhere in this module's output: report notes are passed through as plain text,
reporter counts only.
"""

from __future__ import annotations

import json
import logging
import math
import random
import re
import threading
from datetime import datetime, timedelta, timezone
from typing import Any

from prepzy_check.cms_common import author_kind, content_hash
from prepzy_check.cms_roles import ROLES, Staff, legacy_role
from prepzy_check.intelligence import wilson
from prepzy_check.reports import DECISIONS, ItemReports, ReportError

log = logging.getLogger(__name__)

KINDS = ("review", "fix", "write")
KIND_PERMISSION = {"review": "content.verify", "fix": "content.draft", "write": "content.draft"}
TASK_STATUSES = ("open", "in_progress", "done", "skipped")
ACTIVE = ("open", "in_progress")
STRATEGIES = ("round_robin", "unassigned")
AUTHOR_KINDS = ("human", "helper", "template")
VERDICTS = ("pass", "needs_fix", "fail")
SERVING_STATES = ("pulled", "fixed", "rejected", "live", "any")
OPEN_REVISION_STATES = ("draft", "in_review", "changes_requested", "reviewed")
PULL_ACTIONS = ("pulled", "auto_pulled", "confirmed_error")      # item_audit actions that take an item out
SYNC_ACTIONS = {"auto_pulled": "report", "confirmed_error": "report"}
CURSOR_KEY = "allocation.item_audit_cursor"
MAX_BATCH = 5000
REASON_MAX = 500
FILTER_KEYS = {"skill", "content_area", "author_kind", "only_unreviewed", "sample_pct", "seed", "max_items",
               "item_ids", "count"}

# docs/46 section 4: helper-written items a person should read first (real ids in the bank).
NAMED_SAMPLE: tuple[tuple[str, str], ...] = (
    ("ielts_english", "ielts-rdg-gt-t01-q06"),
    ("ielts_english", "ielts-rdg-gt-t01-q28"),
    ("ielts_english", "ielts-rdg-gt-t01-q36"),
    ("ielts_english", "ielts-rdg-gt-t01-q37"),
    ("lsat", "lsat-lr-17-p03"),
    ("lsat", "lsat-lr-17-p12"),
    *(("lsat", f"lsat-lr-17-e0{i}") for i in range(1, 8)),
)
DEFAULT_SAMPLE_SEED = 46


class AllocError(Exception):
    def __init__(self, message: str, status: int = 422) -> None:
        super().__init__(message)
        self.message, self.status = message, status


def now_ts(delta: timedelta | None = None) -> str:
    t = datetime.now(timezone.utc) + (delta or timedelta())
    return t.strftime("%Y-%m-%d %H:%M:%S")


def norm_due(value: Any) -> str | None:
    """'YYYY-MM-DD' (end of that day, UTC) or 'YYYY-MM-DD[T ]HH:MM[:SS][Z]' -> 'YYYY-MM-DD HH:MM:SS'."""
    if value is None or value == "":
        return None
    s = str(value).strip()
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})(?:[T ](\d{2}:\d{2})(?::(\d{2}))?)?Z?", s)
    if not m:
        raise AllocError("due must be a date (YYYY-MM-DD) or date and time (YYYY-MM-DDTHH:MM), UTC")
    out = f"{m.group(1)} {m.group(2) or '23:59'}:{m.group(3) or ('59' if not m.group(2) else '00')}"
    try:
        datetime.strptime(out, "%Y-%m-%d %H:%M:%S")
    except ValueError as exc:
        raise AllocError("due is not a real date") from exc
    return out


def _as_list(value: Any, name: str) -> list[str]:
    if value is None or value == "":
        return []
    vals = [value] if isinstance(value, str) else value
    if not isinstance(vals, list) or not all(isinstance(v, str) and v.strip() for v in vals):
        raise AllocError(f"{name} must be a string or a list of strings")
    return [v.strip() for v in vals]


def _int(value: Any, name: str, lo: int, hi: int, default: int | None = None) -> int | None:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        raise AllocError(f"{name} must be a whole number")
    try:
        n = int(value)
    except (TypeError, ValueError) as exc:
        raise AllocError(f"{name} must be a whole number") from exc
    if isinstance(value, float) and value != n:
        raise AllocError(f"{name} must be a whole number")
    if not lo <= n <= hi:
        raise AllocError(f"{name} must be between {lo} and {hi}")
    return n


def _bool(value: Any, name: str, default: bool = False) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    s = str(value).strip().lower()
    if s in ("1", "true", "yes", "on"):
        return True
    if s in ("0", "false", "no", "off"):
        return False
    raise AllocError(f"{name} must be true or false")


def _text(value: Any, name: str, *, required: bool, max_len: int = REASON_MAX) -> str:
    if value is None:
        value = ""
    if not isinstance(value, str):
        raise AllocError(f"{name} must be text")
    value = value.strip()
    if required and not value:
        raise AllocError(f"{name} is required")
    if len(value) > max_len:
        raise AllocError(f"{name} can be at most {max_len} characters")
    return value


def _in(col: str, values: list[str]) -> tuple[str, tuple]:
    if not values:
        return "1=0", ()
    return f"{col} IN ({','.join('?' * len(values))})", tuple(values)


class _HashCache:
    """Per-process (content_hash, author_kind) per item. An entry is reused only while the cartridge still
    holds the very same Question object (frozen dataclass; a CMS overlay or reload installs a new object), so
    no version bookkeeping is needed and a changed item is always re-hashed."""

    def __init__(self) -> None:
        self._d: dict[str, dict[str, tuple[Any, str, str]]] = {}
        self._lock = threading.Lock()

    def info(self, cartridge_id: str, cart: Any) -> dict[str, tuple[Any, str, str]]:
        prev = self._d.get(cartridge_id) or {}
        out: dict[str, tuple[Any, str, str]] = {}
        changed = len(prev) != len(cart.questions)
        for iid, q in list(cart.questions.items()):
            p = prev.get(iid)
            if p is not None and p[0] is q:
                out[iid] = p
            else:
                out[iid] = (q, content_hash(q), author_kind(q))
                changed = True
        if changed:
            with self._lock:
                self._d[cartridge_id] = out
        return out


class Allocation:
    def __init__(self, store, cartridges: dict, auth, extras: dict | None = None) -> None:
        self.db, self.carts, self.auth = store, cartridges, auth
        self.extras = extras if extras is not None else {}
        self.reports = ItemReports(store, cartridges)
        self.hashes = _HashCache()

    # ================================================================== shared helpers
    def all_cartridges(self) -> list[str]:
        return sorted(self.carts)

    def scope(self, staff: Staff, permission: str | None = None) -> list[str]:
        carts = staff.scope(self.all_cartridges())
        return [c for c in carts if permission is None or staff.can(permission, c)]

    def check_cartridge(self, staff: Staff, permission: str, cartridge: Any) -> str:
        """The cartridge id if it exists and is in scope for `permission`; else 404 (scope does not leak)."""
        if not isinstance(cartridge, str) or cartridge not in self.carts or not staff.can(permission, cartridge):
            raise AllocError("unknown cartridge", 404)
        return cartridge

    def question(self, cartridge: str, item_id: str):
        cart = self.carts.get(cartridge)
        if cart is None or not isinstance(item_id, str):
            return None
        q = cart.questions.get(item_id)
        if q is not None:
            return q
        from prepzy_check.twins import resolve as resolve_twin
        try:
            return resolve_twin(cart, item_id)
        except Exception:
            return None

    def check_item(self, cartridge: str, item_id: Any) -> str:
        if not isinstance(item_id, str) or not item_id or len(item_id) > 120 or self.question(cartridge, item_id) is None:
            raise AllocError("unknown item", 404)
        return item_id

    def current_hash(self, cartridge: str, item_id: str) -> str | None:
        cart = self.carts.get(cartridge)
        if cart is not None and item_id in cart.questions:
            return self.hashes.info(cartridge, cart)[item_id][1]
        q = self.question(cartridge, item_id)
        return content_hash(q) if q is not None else None

    def staff_names(self) -> dict[str, str]:
        return {r["id"]: (r["name"] or r["email"]) for r in self.db.all("SELECT id, name, email FROM staff_users")}

    def staff_row(self, staff_id: str):
        row = self.db.one("SELECT * FROM staff_users WHERE id=?", (staff_id,))
        if not row:
            return None
        return row, Staff(id=row["id"], email=row["email"], name=row["name"] or "", role=row["role"],
                          exams=tuple(json.loads(row["exams"] or "[]")))

    def state(self, cartridge: str, item_id: str) -> str:
        return self.reports.state(cartridge, item_id)

    # ================================================================== tasks (low level, inside a tx)
    def _open_task(self, c, cartridge: str, item_id: str, kind: str, source: str, detail: str = "",
                   assignee: str | None = None, due: str | None = None, batch_id: int | None = None) -> tuple[int, bool]:
        """(task id, created). De-duplicated: an open task of this kind on the item is returned instead."""
        row = c.execute("SELECT id FROM review_assignments WHERE cartridge=? AND item_id=? AND kind=? "
                        "AND status IN ('open','in_progress') ORDER BY id LIMIT 1",
                        (cartridge, item_id, kind)).fetchone()
        if row:
            return int(row["id"]), False
        cur = c.execute("INSERT INTO review_assignments(batch_id, cartridge, item_id, kind, assignee, status, due, "
                        "source, detail, created) VALUES (?,?,?,?,?,'open',?,?,?,?)",
                        (batch_id, cartridge, item_id, kind, assignee, due, source, detail[:REASON_MAX], now_ts()))
        return int(cur.lastrowid), True

    def _close_tasks(self, c, cartridge: str, item_id: str, kinds: tuple[str, ...], status: str,
                     result_ref: str, sources: tuple[str, ...] | None = None) -> int:
        marks = ",".join("?" * len(kinds))
        sql = (f"UPDATE review_assignments SET status=?, result_ref=?, completed_at=? WHERE cartridge=? AND "
               f"item_id=? AND kind IN ({marks}) AND status IN ('open','in_progress')")
        args: tuple = (status, result_ref, now_ts(), cartridge, item_id, *kinds)
        if sources:
            sql += f" AND source IN ({','.join('?' * len(sources))})"
            args += tuple(sources)
        return c.execute(sql, args).rowcount

    def open_fix_task(self, cartridge: str, item_id: str, source: str, detail: str = "") -> tuple[int, bool]:
        with self.db.tx() as c:
            return self._open_task(c, cartridge, item_id, "fix", source, detail)

    # ================================================================== report-driven pulls
    def sync_report_pulls(self) -> int:
        """Open a fix task (source 'report') for every auto-pull or confirmed error written to item_audit since
        the last sync, when the item is still pulled and no fix task was opened for it since that pull.
        Returns the number of tasks opened. Never raises (a CMS page must not fail on this)."""
        try:
            marks = ",".join("?" * len(SYNC_ACTIONS))
            cur = self.db.one("SELECT value FROM cms_meta WHERE key=?", (CURSOR_KEY,))
            cursor = int(cur["value"]) if cur else 0
            if not self.db.one(f"SELECT id FROM item_audit WHERE id>? AND action IN ({marks}) LIMIT 1",
                               (cursor, *SYNC_ACTIONS)):
                top = self.db.one("SELECT MAX(id) m FROM item_audit")
                if top and top["m"] and int(top["m"]) > cursor + 500:      # keep the scan short
                    with self.db.tx() as c:
                        self._set_cursor(c, int(top["m"]))
                return 0
            opened = 0
            with self.db.tx() as c:
                row = c.execute("SELECT value FROM cms_meta WHERE key=?", (CURSOR_KEY,)).fetchone()
                cursor = int(row["value"]) if row else 0
                rows = c.execute(f"SELECT id, cartridge, item_id, action, at FROM item_audit WHERE id>? "
                                 f"AND action IN ({marks}) ORDER BY id", (cursor, *SYNC_ACTIONS)).fetchall()
                top = c.execute("SELECT MAX(id) m FROM item_audit").fetchone()["m"] or cursor
                for r in rows:
                    st = c.execute("SELECT state FROM item_status WHERE cartridge=? AND item_id=?",
                                   (r["cartridge"], r["item_id"])).fetchone()
                    if not st or st["state"] != "pulled":
                        continue
                    if c.execute("SELECT 1 FROM review_assignments WHERE cartridge=? AND item_id=? AND kind='fix' "
                                 "AND created>=?", (r["cartridge"], r["item_id"], r["at"])).fetchone():
                        continue
                    detail = ("pulled automatically after student reports" if r["action"] == "auto_pulled"
                              else "report confirmed as an error")
                    _, made = self._open_task(c, r["cartridge"], r["item_id"], "fix", SYNC_ACTIONS[r["action"]],
                                              detail)
                    opened += int(made)
                self._set_cursor(c, int(top))
            return opened
        except Exception:                                   # pragma: no cover - defensive
            log.exception("allocation: report-pull sync failed")
            return 0

    def _set_cursor(self, c, value: int) -> None:
        c.execute("INSERT INTO cms_meta(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                  (CURSOR_KEY, str(value)))

    # ================================================================== serving
    def pull_time(self, cartridge: str, item_id: str) -> str | None:
        marks = ",".join("?" * len(PULL_ACTIONS))
        row = self.db.one(f"SELECT at FROM item_audit WHERE cartridge=? AND item_id=? AND action IN ({marks}) "
                          f"ORDER BY id DESC LIMIT 1", (cartridge, item_id, *PULL_ACTIONS))
        if row:
            return row["at"]
        st = self.db.one("SELECT updated FROM item_status WHERE cartridge=? AND item_id=? AND state='pulled'",
                         (cartridge, item_id))
        return st["updated"] if st else None

    def restore_basis(self, cartridge: str, item_id: str, since: str | None) -> dict | None:
        """What allows a restore: a revision published, or a pass verdict on the current hash, since the pull."""
        since = since or ""
        pub = self.db.one("SELECT revision_id, published_at FROM content_published WHERE cartridge=? AND item_id=? "
                          "AND published_at>=?", (cartridge, item_id, since))
        if pub:
            return {"kind": "published", "revision_id": pub["revision_id"], "at": pub["published_at"]}
        h = self.current_hash(cartridge, item_id)
        rv = self.db.one("SELECT id, reviewer, at FROM item_reviews WHERE cartridge=? AND item_id=? AND content_hash=? "
                         "AND verdict='pass' AND at>=? ORDER BY id DESC LIMIT 1", (cartridge, item_id, h, since))
        if rv:
            return {"kind": "verdict", "review_id": rv["id"], "reviewer": rv["reviewer"], "at": rv["at"]}
        return None

    def serving(self, staff: Staff, cartridge: str | None, state: str | None, page: int, per_page: int) -> dict:
        state = state or "pulled"
        if state not in SERVING_STATES:
            raise AllocError(f"state must be one of {', '.join(SERVING_STATES)}")
        carts = [self.check_cartridge(staff, "content.view", cartridge)] if cartridge else self.scope(staff)
        names = self.staff_names()
        if state == "live":
            if not cartridge:
                raise AllocError("state=live needs a cartridge")
            off = {r["item_id"]: r for r in self.db.all("SELECT * FROM item_status WHERE cartridge=?", (cartridge,))}
            ids = [i for i in sorted(self.carts[cartridge].questions) if i not in off or off[i]["state"] == "live"]
            total = len(ids)
            chunk = ids[(page - 1) * per_page: page * per_page]
            rows = [{"cartridge": cartridge, "item_id": i, "state": "live",
                     "reason": off[i]["reason"] if i in off else "", "updated": off[i]["updated"] if i in off else None}
                    for i in chunk]
        else:
            where, args = _in("cartridge", carts)
            if state != "any":
                where += " AND state=?"
                args += (state,)
            total = self.db.one(f"SELECT COUNT(*) n FROM item_status WHERE {where}", args)["n"]
            rows = [dict(r) for r in self.db.all(
                f"SELECT cartridge, item_id, state, reason, updated FROM item_status WHERE {where} "
                f"ORDER BY updated DESC, cartridge, item_id LIMIT ? OFFSET ?", args + (per_page, (page - 1) * per_page))]
        out = []
        for r in rows:
            c, i = r["cartridge"], r["item_id"]
            last = self.db.one("SELECT action, actor, detail, at FROM item_audit WHERE cartridge=? AND item_id=? "
                               "ORDER BY id DESC LIMIT 1", (c, i))
            fix = self.db.one("SELECT id, status, assignee FROM review_assignments WHERE cartridge=? AND item_id=? "
                              "AND kind='fix' AND status IN ('open','in_progress') ORDER BY id LIMIT 1", (c, i))
            n_open = self.db.one("SELECT COUNT(*) n FROM item_reports WHERE cartridge=? AND item_id=? AND status='open'",
                                 (c, i))["n"]
            row = {**r, "open_reports": n_open,
                   "last_action": ({"action": last["action"], "actor": last["actor"],
                                    "actor_name": names.get(last["actor"], last["actor"]),
                                    "detail": last["detail"], "at": last["at"]} if last else None),
                   "fix_task": ({"id": fix["id"], "status": fix["status"], "assignee": fix["assignee"]}
                                if fix else None)}
            if r["state"] == "pulled":
                since = self.pull_time(c, i)
                basis = self.restore_basis(c, i, since)
                row.update(pulled_at=since, restorable=basis is not None, restore_basis=basis)
            out.append(row)
        return {"items": out, "state": state, "page": page, "per_page": per_page, "total": total}

    def pull(self, staff: Staff, cartridge: Any, item_id: Any, reason: Any) -> dict:
        cartridge = self.check_cartridge(staff, "serving.pull", cartridge)
        item_id = self.check_item(cartridge, item_id)
        reason = _text(reason, "reason", required=True)
        with self.db.tx() as c:
            st = c.execute("SELECT state FROM item_status WHERE cartridge=? AND item_id=?", (cartridge, item_id)).fetchone()
            if st and st["state"] == "pulled":
                raise AllocError("the item is already pulled", 409)
            self.reports._set_state(c, cartridge, item_id, "pulled", "staff_pull")
            self.reports._audit(c, cartridge, item_id, "pulled", staff.id, reason)
            task_id, _ = self._open_task(c, cartridge, item_id, "fix", "pull", reason)
        self.auth.audit(staff.id, "serving.pull", cartridge, item_id, reason)
        return {"ok": True, "cartridge": cartridge, "item_id": item_id, "state": "pulled", "fix_task_id": task_id}

    def restore(self, staff: Staff, cartridge: Any, item_id: Any, reason: Any) -> dict:
        cartridge = self.check_cartridge(staff, "serving.restore", cartridge)
        item_id = self.check_item(cartridge, item_id)
        reason = _text(reason, "reason", required=True)
        if self.state(cartridge, item_id) != "pulled":
            raise AllocError("the item is not pulled", 409)
        since = self.pull_time(cartridge, item_id)
        basis = self.restore_basis(cartridge, item_id, since)
        if basis is None:
            raise AllocError(f"restore needs, after the pull ({since}), a published revision of the item or a "
                             "pass verdict on its current version", 409)
        resolution = "fixed" if basis["kind"] == "published" else "rejected"
        ref = (f"revision:{basis['revision_id']}" if basis["kind"] == "published" else f"review:{basis['review_id']}")
        now = now_ts()
        with self.db.tx() as c:
            self.reports._set_state(c, cartridge, item_id, "live", "restored")
            self.reports._audit(c, cartridge, item_id, "restored", staff.id, f"{reason} [{ref}]")
            closed = c.execute("UPDATE item_reports SET status='closed', resolved_at=?, resolution=? WHERE cartridge=? "
                               "AND item_id=? AND status='open'", (now, resolution, cartridge, item_id)).rowcount
            self._close_tasks(c, cartridge, item_id, ("fix",), "skipped", "restored")
        self.auth.audit(staff.id, "serving.restore", cartridge, item_id, f"{reason} [{ref}]")
        return {"ok": True, "cartridge": cartridge, "item_id": item_id, "state": "live", "basis": basis,
                "reports_closed": closed}

    # ================================================================== student reports
    def report_queue(self, staff: Staff, cartridge: str | None, status: str | None) -> dict:
        carts = [self.check_cartridge(staff, "reports.view", cartridge)] if cartridge else self.scope(staff, "reports.view")
        try:
            rows = self.reports.queue(status or "open")
        except ReportError as exc:
            raise AllocError(exc.message, exc.status) from exc
        keep = set(carts)
        out = []
        for it in rows:
            if it["cartridge"] not in keep:
                continue
            fix = self.db.one("SELECT id, status, assignee FROM review_assignments WHERE cartridge=? AND item_id=? "
                              "AND kind='fix' AND status IN ('open','in_progress') ORDER BY id LIMIT 1",
                              (it["cartridge"], it["item_id"]))
            out.append({"cartridge": it["cartridge"], "item_id": it["item_id"], "state": it["state"],
                        "reports": it["reports"], "distinct_reporters": it["distinct_reporters"],
                        "reasons": dict(it["reasons"]), "first_reported": it["first_reported"],
                        "last_reported": it["last_reported"],
                        "notes": [{"reason": n["reason"], "note": str(n["note"]), "at": n["at"]} for n in it["notes"]],
                        "fix_task": ({"id": fix["id"], "status": fix["status"], "assignee": fix["assignee"]}
                                     if fix else None)})
        return {"items": out, "status": status or "open"}

    def resolve_report(self, staff: Staff, cartridge: Any, item_id: Any, decision: Any, detail: Any) -> dict:
        cartridge = self.check_cartridge(staff, "reports.resolve", cartridge)
        item_id = self.check_item(cartridge, item_id)
        if decision not in DECISIONS:
            raise AllocError("decision must be confirmed_error, fixed or rejected")
        detail = _text(detail, "detail", required=False)
        if decision != "confirmed_error" and self.state(cartridge, item_id) == "pulled":
            if self.restore_basis(cartridge, item_id, self.pull_time(cartridge, item_id)) is None:
                raise AllocError("the item is pulled: resolving as fixed or rejected serves it again, which needs, "
                                 "after the pull, a published revision or a pass verdict on its current version", 409)
        try:
            out = self.reports.resolve(cartridge, item_id, decision, staff.id, detail)
        except ReportError as exc:
            raise AllocError(exc.message, exc.status) from exc
        task_id = None
        with self.db.tx() as c:
            if decision == "confirmed_error":
                task_id, _ = self._open_task(c, cartridge, item_id, "fix", "report", detail or "report confirmed as an error")
            else:
                self._close_tasks(c, cartridge, item_id, ("fix",), "skipped", f"report:{decision}", ("report", "pull"))
        self.auth.audit(staff.id, f"reports.{decision}", cartridge, item_id, detail)
        return {**out, "fix_task_id": task_id}

    # ================================================================== batches
    def _select(self, cartridge: str, kind: str, f: dict) -> tuple[list[str], dict]:
        """Item ids for a batch in one cartridge, and the filter as resolved (seed recorded)."""
        unknown = set(f) - FILTER_KEYS
        if unknown:
            raise AllocError(f"unknown filter field(s): {', '.join(sorted(unknown))}")
        cart = self.carts[cartridge]
        resolved: dict[str, Any] = {}
        explicit = _as_list(f.get("item_ids"), "item_ids")
        if len(explicit) > MAX_BATCH:
            raise AllocError(f"at most {MAX_BATCH} item_ids")
        if kind == "write":
            count = _int(f.get("count"), "count", 1, 500)
            if not explicit and not count:
                raise AllocError("a write batch needs filter.count (new items to write) or filter.item_ids")
            if explicit and count:
                raise AllocError("give filter.count or filter.item_ids, not both")
            for k in ("skill", "content_area"):
                if f.get(k):
                    resolved[k] = _as_list(f[k], k)
            if explicit:
                resolved["item_ids"] = list(dict.fromkeys(explicit))
                return resolved["item_ids"], resolved
            resolved["count"] = count
            return [""] * count, resolved               # placeholders; ids are given at insert
        if f.get("count") not in (None, ""):
            raise AllocError("filter.count is only for write batches")
        if explicit:
            missing = [i for i in explicit if i not in cart.questions]
            if missing:
                raise AllocError(f"unknown item_ids: {', '.join(missing[:5])}" + (" ..." if len(missing) > 5 else ""))
            pool = list(dict.fromkeys(explicit))
            resolved["item_ids"] = pool
        else:
            pool = sorted(cart.questions)
        info = self.hashes.info(cartridge, cart)
        for key in ("skill", "content_area"):
            vals = _as_list(f.get(key), key)
            if vals:
                resolved[key] = vals
                pool = [i for i in pool if getattr(info[i][0], key) in vals]
        kinds = _as_list(f.get("author_kind"), "author_kind")
        if kinds:
            bad = [k for k in kinds if k not in AUTHOR_KINDS]
            if bad:
                raise AllocError(f"author_kind must be one of {', '.join(AUTHOR_KINDS)}")
            resolved["author_kind"] = kinds
            pool = [i for i in pool if info[i][2] in kinds]
        if _bool(f.get("only_unreviewed"), "only_unreviewed"):
            resolved["only_unreviewed"] = True
            seen = {(r["item_id"], r["content_hash"]) for r in self.db.all(
                "SELECT DISTINCT item_id, content_hash FROM item_reviews WHERE cartridge=?", (cartridge,))}
            pool = [i for i in pool if (i, info[i][1]) not in seen]
        pct = f.get("sample_pct")
        if pct not in (None, ""):
            if isinstance(pct, bool) or not isinstance(pct, (int, float, str)):
                raise AllocError("sample_pct must be a number above 0 and at most 100")
            try:
                pct = float(pct)
            except ValueError as exc:
                raise AllocError("sample_pct must be a number above 0 and at most 100") from exc
            if not 0 < pct <= 100:
                raise AllocError("sample_pct must be a number above 0 and at most 100")
            seed = _int(f.get("seed"), "seed", 0, 2**53)
            if seed is None:
                seed = random.SystemRandom().randrange(1, 2**31)
            resolved.update(sample_pct=pct, seed=seed)
            pool = sample(pool, pct, seed)
        elif f.get("seed") not in (None, ""):
            raise AllocError("seed is only used with sample_pct")
        cap = _int(f.get("max_items"), "max_items", 1, MAX_BATCH)
        if cap:
            resolved["max_items"] = cap
            pool = pool[:cap]
        return pool, resolved

    def _check_assignees(self, kind: str, cartridges: list[str], assignees: list[str]) -> None:
        perm = KIND_PERMISSION[kind]
        for sid in assignees:
            got = self.staff_row(sid)
            if got is None or not got[0]["active"]:
                raise AllocError(f"unknown or inactive staff member {sid}")
            for c in cartridges:
                if not got[1].can(perm, c):
                    raise AllocError(f"{sid} ({got[1].role}) cannot take {kind} tasks for {c}: needs {perm} in scope")

    def _make_batch(self, staff: Staff, name: str, kind: str, items: list[tuple[str, str]], resolved: dict,
                    due: str | None, assignees: list[str], strategy: str) -> dict:
        cartridges = sorted({c for c, _ in items})
        self._check_assignees(kind, cartridges, assignees)
        with self.db.tx() as c:
            cur = c.execute("INSERT INTO review_batches(name, kind, cartridges, filter_json, strategy, assignees, "
                            "created_by, due, status, created) VALUES (?,?,?,?,?,?,?,?,'open',?)",
                            (name, kind, json.dumps(cartridges), json.dumps(resolved, sort_keys=True), strategy,
                             json.dumps(assignees), staff.id, due, now_ts()))
            bid = int(cur.lastrowid)
            made, existing, n = 0, [], 0
            for cart, iid in items:
                if not iid:
                    iid = f"new-{bid}-{n + 1}"
                who = assignees[n % len(assignees)] if strategy == "round_robin" else None
                _, created = self._open_task(c, cart, iid, kind, "batch", f"batch {bid}", who, due, bid)
                if created:
                    made += 1
                    n += 1
                else:
                    existing.append(f"{cart}/{iid}")
            if made == 0:
                raise AllocError("no items to assign: every matching item already has an open "
                                 f"{kind} task" if existing else "no items match the filter")
        self.auth.audit(staff.id, "work.batch_create", cartridges[0] if len(cartridges) == 1 else "",
                        detail=f"batch {bid} {kind} {made} tasks: {name}")
        out = self.batch(staff, bid)
        out["created_tasks"] = made
        out["skipped_existing"] = existing
        return out

    def _batch_common(self, staff: Staff, body: dict) -> tuple[str, str, str | None, list[str], str]:
        name = _text(body.get("name"), "name", required=True, max_len=120)
        kind = body.get("kind")
        if kind not in KINDS:
            raise AllocError(f"kind must be one of {', '.join(KINDS)}")
        due = norm_due(body.get("due"))
        assignees = list(dict.fromkeys(_as_list(body.get("assignees"), "assignees")))
        strategy = body.get("strategy") or ("round_robin" if assignees else "unassigned")
        if strategy not in STRATEGIES:
            raise AllocError(f"strategy must be one of {', '.join(STRATEGIES)}")
        if strategy == "round_robin" and not assignees:
            raise AllocError("round_robin needs at least one assignee")
        if strategy == "unassigned" and assignees:
            raise AllocError("strategy unassigned takes no assignees")
        return name, kind, due, assignees, strategy

    def create_batch(self, staff: Staff, body: dict) -> dict:
        cartridge = self.check_cartridge(staff, "work.manage", body.get("cartridge"))
        name, kind, due, assignees, strategy = self._batch_common(staff, body)
        f = body.get("filter") or {}
        if not isinstance(f, dict):
            raise AllocError("filter must be an object")
        ids, resolved = self._select(cartridge, kind, f)
        resolved["cartridge"] = cartridge
        return self._make_batch(staff, name, kind, [(cartridge, i) for i in ids], resolved, due, assignees, strategy)

    def human_review_sample(self, staff: Staff, body: dict) -> dict:
        """docs/46 section 4: a review batch of pct% of helper-written items (seeded), named items first."""
        cartridge = body.get("cartridge")
        carts = ([self.check_cartridge(staff, "work.manage", cartridge)] if cartridge not in (None, "")
                 else self.scope(staff, "work.manage"))
        pct = body.get("pct", 20)
        if isinstance(pct, bool) or not isinstance(pct, (int, float)) or not 0 < pct <= 100:
            raise AllocError("pct must be a number above 0 and at most 100")
        seed = _int(body.get("seed"), "seed", 0, 2**53, DEFAULT_SAMPLE_SEED)
        body = {**body, "kind": "review",
                "name": body.get("name") or f"Human-review sample {pct:g}% of helper-written items (seed {seed})"}
        name, kind, due, assignees, strategy = self._batch_common(staff, body)
        named = [(c, i) for c, i in NAMED_SAMPLE if c in carts and i in self.carts[c].questions]
        named_set = set(named)
        helper: list[tuple[str, str]] = []
        for c in carts:
            for iid, (_, _, k) in self.hashes.info(c, self.carts[c]).items():
                if k == "helper":
                    helper.append((c, iid))
        helper.sort()
        k = math.ceil(len(helper) * pct / 100) - sum(1 for x in helper if x in named_set)
        rest = [x for x in helper if x not in named_set]
        picked = sorted(random.Random(seed).sample(rest, max(0, min(k, len(rest)))))
        items = named + picked
        resolved = {"preset": "human_review_sample", "author_kind": ["helper"], "sample_pct": pct, "seed": seed,
                    "cartridge": cartridge or None, "named_first": [f"{c}/{i}" for c, i in named],
                    "helper_items": len(helper)}
        if not items:
            raise AllocError("no helper-written items in scope")
        return self._make_batch(staff, name, kind, items, resolved, due, assignees, strategy)

    def _batch_row(self, r, scope: set[str]) -> dict | None:
        carts = json.loads(r["cartridges"] or "[]")
        if not scope.intersection(carts):
            return None
        where, args = _in("cartridge", sorted(scope.intersection(carts)))
        prog = self._progress(f"batch_id=? AND {where}", (r["id"], *args))
        return {"id": r["id"], "name": r["name"], "kind": r["kind"], "cartridges": carts,
                "filter": json.loads(r["filter_json"] or "{}"), "strategy": r["strategy"],
                "assignees": json.loads(r["assignees"] or "[]"), "due": r["due"], "created_by": r["created_by"],
                "created": r["created"],
                "status": "done" if prog["total"] and not (prog["open"] + prog["in_progress"]) else "open",
                "progress": prog}

    def _progress(self, where: str, args: tuple) -> dict:
        now = now_ts()
        rows = self.db.all(f"SELECT assignee, status, due FROM review_assignments WHERE {where}", args)
        names = self.staff_names()
        tot = {"total": 0, "open": 0, "in_progress": 0, "done": 0, "skipped": 0, "overdue": 0}
        per: dict[str | None, dict] = {}
        for r in rows:
            p = per.setdefault(r["assignee"], {"assignee": r["assignee"],
                                               "name": names.get(r["assignee"] or "", None),
                                               **{k: 0 for k in tot}})
            over = r["status"] in ACTIVE and r["due"] is not None and r["due"] < now
            for d in (tot, p):
                d["total"] += 1
                d[r["status"]] += 1
                d["overdue"] += int(over)
        tot["by_assignee"] = sorted(per.values(), key=lambda p: (p["assignee"] is None, p["assignee"] or ""))
        return tot

    def batches(self, staff: Staff, page: int, per_page: int) -> dict:
        scope = set(self.scope(staff, "work.manage"))
        out = [b for b in (self._batch_row(r, scope) for r in self.db.all("SELECT * FROM review_batches ORDER BY id DESC"))
               if b]
        return {"batches": out[(page - 1) * per_page: page * per_page], "page": page, "per_page": per_page,
                "total": len(out)}

    def batch(self, staff: Staff, batch_id: Any) -> dict:
        try:
            bid = int(batch_id)
        except (TypeError, ValueError) as exc:
            raise AllocError("unknown batch", 404) from exc
        r = self.db.one("SELECT * FROM review_batches WHERE id=?", (bid,))
        scope = set(self.scope(staff, "work.manage"))
        b = self._batch_row(r, scope) if r else None
        if not b:
            raise AllocError("unknown batch", 404)
        where, args = _in("cartridge", sorted(scope))
        b["tasks"] = self._tasks(f"batch_id=? AND {where}", (bid, *args), "id", 10_000, 0)
        return b

    # ================================================================== tasks
    def _tasks(self, where: str, args: tuple, order: str, limit: int, offset: int) -> list[dict]:
        names = self.staff_names()
        now = now_ts()
        rows = self.db.all(f"SELECT a.*, b.name AS batch_name FROM review_assignments a LEFT JOIN review_batches b "
                           f"ON b.id = a.batch_id WHERE {where} ORDER BY {order} LIMIT ? OFFSET ?",
                           args + (limit, offset))
        return [task_dict(r, names, now) for r in rows]

    def work(self, staff: Staff, mine: bool, status: str | None, cartridge: str | None, page: int,
             per_page: int) -> dict:
        status = status or "active"
        if status not in (*TASK_STATUSES, "active", "all"):
            raise AllocError("status must be open, in_progress, done, skipped, active or all")
        carts = [self.check_cartridge(staff, "work.view_own", cartridge)] if cartridge else self.scope(staff)
        where, args = _in("a.cartridge", carts)
        if status == "active":
            where += " AND a.status IN ('open','in_progress')"
        elif status != "all":
            where += " AND a.status=?"
            args += (status,)
        if mine:
            where += " AND a.assignee=?"
            args += (staff.id,)
        elif not any(staff.can("work.manage", c) for c in carts):
            kinds = [k for k in KINDS if any(staff.can(KIND_PERMISSION[k], c) for c in carts)]
            kw, ka = _in("a.kind", kinds)
            where += f" AND (a.assignee=? OR (a.assignee IS NULL AND {kw}))"
            args += (staff.id, *ka)
        total = self.db.one(f"SELECT COUNT(*) n FROM review_assignments a WHERE {where}", args)["n"]
        tasks = self._tasks(where, args, "(a.due IS NULL), a.due, a.id", per_page, (page - 1) * per_page)
        return {"tasks": tasks, "page": page, "per_page": per_page, "total": total}

    def _task(self, staff: Staff, task_id: Any):
        try:
            tid = int(task_id)
        except (TypeError, ValueError) as exc:
            raise AllocError("unknown task", 404) from exc
        r = self.db.one("SELECT * FROM review_assignments WHERE id=?", (tid,))
        if not r or not staff.can("work.view_own", r["cartridge"]):
            raise AllocError("unknown task", 404)
        return r

    def _task_out(self, tid: int) -> dict:
        return self._tasks("a.id=?", (tid,), "a.id", 1, 0)[0]

    def task_action(self, staff: Staff, task_id: Any, action: str) -> dict:
        r = self._task(staff, task_id)
        manager = staff.can("work.manage", r["cartridge"])
        if r["status"] not in ACTIVE:
            raise AllocError(f"the task is {r['status']}", 409)
        if action == "claim":
            if not staff.can(KIND_PERMISSION[r["kind"]], r["cartridge"]):
                raise AllocError(f"your role cannot take {r['kind']} tasks", 403)
            if r["assignee"] not in (None, staff.id):
                raise AllocError("the task is assigned to someone else", 409)
            if r["assignee"] == staff.id and r["status"] == "in_progress":
                raise AllocError("you already have this task in progress", 409)
            sql, args = "UPDATE review_assignments SET assignee=?, status='in_progress' WHERE id=? AND status IN " \
                        "('open','in_progress') AND (assignee IS NULL OR assignee=?)", (staff.id, r["id"], staff.id)
        elif action == "release":
            if r["assignee"] is None:
                raise AllocError("the task is not assigned", 409)
            if r["assignee"] != staff.id and not manager:
                raise AllocError("only the assignee or an exam lead can release this task", 403)
            sql, args = "UPDATE review_assignments SET assignee=NULL, status='open' WHERE id=?", (r["id"],)
        elif action == "skip":
            if r["assignee"] != staff.id and not manager:
                raise AllocError("only the assignee or an exam lead can skip this task", 403)
            sql, args = ("UPDATE review_assignments SET status='skipped', completed_at=?, result_ref=? WHERE id=?",
                         (now_ts(), f"skipped_by:{staff.id}", r["id"]))
        else:                                                          # pragma: no cover
            raise AllocError("unknown action", 404)
        with self.db.tx() as c:
            if c.execute(sql, args).rowcount != 1:
                raise AllocError("the task changed; reload", 409)
        self.auth.audit(staff.id, f"work.{action}", r["cartridge"], r["item_id"], f"task {r['id']}")
        return {"ok": True, "task": self._task_out(r["id"])}

    def reassign(self, staff: Staff, task_id: Any, assignee: Any) -> dict:
        r = self._task(staff, task_id)
        if not staff.can("work.manage", r["cartridge"]):
            raise AllocError("reassigning needs work.manage for this exam", 403)
        if r["status"] not in ACTIVE:
            raise AllocError(f"the task is {r['status']}", 409)
        if assignee in (None, ""):
            new = None
        else:
            if not isinstance(assignee, str):
                raise AllocError("assignee must be a staff id or null")
            self._check_assignees(r["kind"], [r["cartridge"]], [assignee])
            new = assignee
        with self.db.tx() as c:
            c.execute("UPDATE review_assignments SET assignee=?, status='open' WHERE id=?", (new, r["id"]))
        self.auth.audit(staff.id, "work.reassign", r["cartridge"], r["item_id"], f"task {r['id']} -> {new or 'unassigned'}")
        return {"ok": True, "task": self._task_out(r["id"])}

    # ================================================================== content callbacks
    def on_published(self, cartridge: str, item_id: str, revision_id: Any, staff: Any = None) -> None:
        """A revision went live: close open fix and write tasks for the item (result_ref = revision id). A NEW
        item also closes its author's oldest open placeholder write task in that cartridge."""
        try:
            ref = str(revision_id)
            with self.db.tx() as c:
                n = self._close_tasks(c, cartridge, item_id, ("fix", "write"), "done", ref)
                if n == 0:
                    rev = c.execute("SELECT author, is_new FROM content_revisions WHERE id=?", (revision_id,)).fetchone()
                    if rev and rev["is_new"]:
                        t = c.execute("SELECT id FROM review_assignments WHERE cartridge=? AND kind='write' AND "
                                      "assignee=? AND status IN ('open','in_progress') AND item_id LIKE 'new-%' "
                                      "ORDER BY (due IS NULL), due, id LIMIT 1", (cartridge, rev["author"])).fetchone()
                        if t:
                            c.execute("UPDATE review_assignments SET item_id=?, status='done', result_ref=?, "
                                      "completed_at=? WHERE id=?", (item_id, ref, now_ts(), t["id"]))
        except Exception:
            log.exception("allocation: on_published failed for %s/%s", cartridge, item_id)

    def on_verdict(self, cartridge: str, item_id: str, verdict: str, staff: Any) -> None:
        """A human-review verdict: close that reviewer's open review task on the item (or an unassigned one), and
        open a fix task (source 'review') on needs_fix or fail."""
        try:
            sid = getattr(staff, "id", staff)
            with self.db.tx() as c:
                t = c.execute("SELECT id FROM review_assignments WHERE cartridge=? AND item_id=? AND kind='review' AND "
                              "status IN ('open','in_progress') AND (assignee=? OR assignee IS NULL) "
                              "ORDER BY (assignee IS NULL), id LIMIT 1", (cartridge, item_id, sid)).fetchone()
                if t:
                    c.execute("UPDATE review_assignments SET assignee=?, status='done', result_ref=?, completed_at=? "
                              "WHERE id=?", (sid, str(verdict), now_ts(), t["id"]))
                if verdict in ("needs_fix", "fail"):
                    self._open_task(c, cartridge, item_id, "fix", "review", f"verdict {verdict} by {sid}")
        except Exception:
            log.exception("allocation: on_verdict failed for %s/%s", cartridge, item_id)

    # ================================================================== dashboards
    def _validation_failures(self, cartridge: str) -> int | None:
        fn = self.extras.get("validation_failures")
        if not callable(fn):
            return None
        try:
            v = fn(cartridge)
            return None if v is None else int(v)
        except Exception:
            return None

    def coverage(self, carts: list[str]) -> list[dict]:
        if not carts:
            return []
        w, a = _in("cartridge", carts)
        published = {(r["cartridge"], r["item_id"]) for r in self.db.all(
            f"SELECT cartridge, item_id FROM content_published WHERE {w}", a)}
        latest: dict[tuple, str] = {}
        for r in self.db.all(f"SELECT cartridge, item_id, content_hash, verdict FROM item_reviews WHERE {w} ORDER BY id", a):
            latest[(r["cartridge"], r["item_id"], r["content_hash"])] = r["verdict"]
        pulled = {r["cartridge"]: r["n"] for r in self.db.all(
            f"SELECT cartridge, COUNT(*) n FROM item_status WHERE {w} AND state='pulled' GROUP BY cartridge", a)}
        reps = {r["cartridge"]: (r["items"], r["n"]) for r in self.db.all(
            f"SELECT cartridge, COUNT(DISTINCT item_id) items, COUNT(*) n FROM item_reports WHERE {w} AND status='open' "
            f"GROUP BY cartridge", a)}
        sw, sa = _in("state", list(OPEN_REVISION_STATES))
        revs = {r["cartridge"]: r["n"] for r in self.db.all(
            f"SELECT cartridge, COUNT(*) n FROM content_revisions WHERE {w} AND {sw} GROUP BY cartridge", a + sa)}
        out = []
        for c in carts:
            cart = self.carts[c]
            by_kind = {k: 0 for k in AUTHOR_KINDS}
            by_source = {"file": 0, "cms": 0}
            verified_kind = {k: 0 for k in AUTHOR_KINDS}
            reviewed = passes = 0
            for iid, (_, h, k) in self.hashes.info(c, cart).items():
                by_kind[k] = by_kind.get(k, 0) + 1
                by_source["cms" if (c, iid) in published else "file"] += 1
                v = latest.get((c, iid, h))
                if v is not None:
                    reviewed += 1
                    if v == "pass":
                        passes += 1
                        verified_kind[k] = verified_kind.get(k, 0) + 1
            total = len(cart.questions)
            lo, hi = wilson(passes, reviewed) if reviewed else (None, None)
            out.append({
                "cartridge": c, "name": getattr(cart, "name", c), "total": total,
                "by_source": by_source, "by_author_kind": by_kind,
                "verified": {"count": passes, "share": round(passes / total, 4) if total else 0.0,
                             "by_author_kind": verified_kind,
                             "reviewed_on_current": reviewed,
                             "pass_rate": round(passes / reviewed, 4) if reviewed else None,
                             "pass_rate_interval": [round(lo, 4), round(hi, 4)] if reviewed else None},
                "failing_validation": self._validation_failures(c),
                "pulled": pulled.get(c, 0),
                "open_reports": {"items": reps.get(c, (0, 0))[0], "reports": reps.get(c, (0, 0))[1]},
                "open_revisions": revs.get(c, 0)})
        return out

    def _revisions(self, where: str, args: tuple, order: str = "id DESC", limit: int = 50) -> list[dict]:
        names = self.staff_names()
        return [{"id": r["id"], "cartridge": r["cartridge"], "item_id": r["item_id"], "is_new": bool(r["is_new"]),
                 "state": r["state"], "author": r["author"], "author_name": names.get(r["author"], r["author"]),
                 "note": r["note"], "updated": r["updated"], "submitted_at": r["submitted_at"],
                 "reviewer": r["reviewer"], "published_at": r["published_at"]}
                for r in self.db.all(f"SELECT * FROM content_revisions WHERE {where} ORDER BY {order} LIMIT ?",
                                     args + (limit,))]

    def _open_reports_by_item(self, carts: list[str], limit: int = 50) -> list[dict]:
        w, a = _in("cartridge", carts)
        return [{"cartridge": r["cartridge"], "item_id": r["item_id"], "reports": r["n"],
                 "distinct_reporters": r["d"], "first_reported": r["first"],
                 "state": self.state(r["cartridge"], r["item_id"])}
                for r in self.db.all(f"SELECT cartridge, item_id, COUNT(*) n, COUNT(DISTINCT student) d, MIN(created) first "
                                     f"FROM item_reports WHERE {w} AND status='open' GROUP BY cartridge, item_id "
                                     f"ORDER BY d DESC, first LIMIT ?", a + (limit,))]

    def _throughput(self, carts: list[str]) -> dict:
        w, a = _in("cartridge", carts)
        out = {}
        for label, days in (("last_7", 7), ("last_30", 30)):
            since = now_ts(timedelta(days=-days))
            out[label] = {
                "revisions_submitted": self.db.one(f"SELECT COUNT(*) n FROM content_revisions WHERE {w} AND submitted_at>=?",
                                                   a + (since,))["n"],
                "revisions_published": self.db.one(f"SELECT COUNT(*) n FROM content_revisions WHERE {w} AND published_at>=?",
                                                   a + (since,))["n"],
                "verdicts": self.db.one(f"SELECT COUNT(*) n FROM item_reviews WHERE {w} AND at>=?", a + (since,))["n"],
                "tasks_done": self.db.one(f"SELECT COUNT(*) n FROM review_assignments WHERE {w} AND status='done' "
                                          f"AND completed_at>=?", a + (since,))["n"]}
        return out

    def dashboard(self, staff: Staff) -> dict:
        carts = self.scope(staff)
        w, a = _in("cartridge", carts)
        aw, aa = _in("a.cartridge", carts)
        role = legacy_role(staff.role)            # owner and content_lead see what admin and approver always saw
        out: dict[str, Any] = {"role": staff.role, "staff": {"id": staff.id, "name": staff.name, "role": role},
                               "exams": carts, "generated_at": now_ts()}
        my_tasks = lambda: self._tasks(f"{aw} AND a.assignee=? AND a.status IN ('open','in_progress')",  # noqa: E731
                                       aa + (staff.id,), "(a.due IS NULL), a.due, a.id", 100, 0)
        if role in ("writer", "admin"):
            out["my_drafts"] = self._revisions(f"{w} AND author=? AND state='draft'", a + (staff.id,), "updated DESC")
            out["changes_requested"] = self._revisions(f"{w} AND author=? AND state='changes_requested'",
                                                       a + (staff.id,), "updated DESC")
            out["my_tasks"] = my_tasks()
            out["recently_published"] = self._revisions(f"{w} AND author=? AND state='published'", a + (staff.id,),
                                                        "published_at DESC", 20)
        if role in ("reviewer", "admin"):
            out["in_review"] = self._revisions(f"{w} AND state='in_review' AND author<>?", a + (staff.id,),
                                               "submitted_at, id")
            out["my_tasks"] = my_tasks()
            since = now_ts(timedelta(days=-7))
            vrows = self.db.all(f"SELECT verdict, COUNT(*) n FROM item_reviews WHERE {w} AND reviewer=? AND at>=? "
                                f"GROUP BY verdict", a + (staff.id, since))
            by = {v: 0 for v in VERDICTS}
            by.update({r["verdict"]: r["n"] for r in vrows})
            out["verdicts_this_week"] = {"count": sum(by.values()), "by_verdict": by}
            items = self._open_reports_by_item(carts, 10_000)
            out["open_reports"] = {"items": len(items), "reports": sum(i["reports"] for i in items), "top": items[:20]}
        if role in ("approver", "admin"):
            out["awaiting_approval"] = self._revisions(f"{w} AND state='reviewed' AND author<>?", a + (staff.id,),
                                                       "reviewed_at, id")
            out["pulled"] = self.serving(staff, None, "pulled", 1, 200)["items"]
            out["open_reports_by_item"] = self._open_reports_by_item(carts)
            out["coverage"] = self.coverage(carts)
            out["overdue_tasks"] = self._tasks(f"{aw} AND a.status IN ('open','in_progress') AND a.due IS NOT NULL "
                                               f"AND a.due<?", aa + (now_ts(),), "a.due, a.id", 200, 0)
            out["team_throughput"] = self._throughput(carts)
        if role == "admin":
            counts = {r: 0 for r in ROLES}
            counts.update({r["role"]: r["n"] for r in self.db.all(
                "SELECT role, COUNT(*) n FROM staff_users WHERE active=1 GROUP BY role")})
            out["staff_counts"] = counts
            out["recent_audit"] = self.audit_rows(staff, None, None, 1, 20)["rows"]
        return out

    # ================================================================== team and audit
    def team(self, staff: Staff, page: int, per_page: int) -> dict:
        carts = self.scope(staff, "dashboard.team")
        mine = set(carts)
        rows = []
        for r in self.db.all("SELECT * FROM staff_users ORDER BY name, email"):
            exams = json.loads(r["exams"] or "[]")
            if not staff.all_exams and not (r["role"] in ("admin", "owner") or "*" in exams or mine.intersection(exams)):
                continue
            rows.append((r, exams))
        total = len(rows)
        rows = rows[(page - 1) * per_page: page * per_page]
        w, a = _in("cartridge", carts)
        now = now_ts()
        out = []
        for r, exams in rows:
            sid = r["id"]
            entry = {"id": sid, "name": r["name"], "email": r["email"], "role": r["role"], "exams": exams,
                     "active": bool(r["active"]), "last_login": r["last_login"]}
            for label, days in (("last_7", 7), ("last_30", 30)):
                since = now_ts(timedelta(days=-days))
                q = lambda sql, extra=(): self.db.one(sql, extra)["n"]  # noqa: E731
                entry[label] = {
                    "authored": q(f"SELECT COUNT(*) n FROM content_revisions WHERE {w} AND author=? AND created>=?",
                                  a + (sid, since)),
                    "reviewed": q(f"SELECT COUNT(*) n FROM content_revisions WHERE {w} AND reviewer=? AND reviewed_at>=?",
                                  a + (sid, since)),
                    "approved": q(f"SELECT COUNT(*) n FROM content_revisions WHERE {w} AND approver=? AND approved_at>=?",
                                  a + (sid, since)),
                    "verdicts": q(f"SELECT COUNT(*) n FROM item_reviews WHERE {w} AND reviewer=? AND at>=?",
                                  a + (sid, since)),
                    "tasks_done": q(f"SELECT COUNT(*) n FROM review_assignments WHERE {w} AND assignee=? AND "
                                    f"status='done' AND completed_at>=?", a + (sid, since))}
            entry["open_tasks"] = self.db.one(f"SELECT COUNT(*) n FROM review_assignments WHERE {w} AND assignee=? AND "
                                              f"status IN ('open','in_progress')", a + (sid,))["n"]
            entry["overdue_tasks"] = self.db.one(f"SELECT COUNT(*) n FROM review_assignments WHERE {w} AND assignee=? "
                                                 f"AND status IN ('open','in_progress') AND due IS NOT NULL AND due<?",
                                                 a + (sid, now))["n"]
            out.append(entry)
        return {"staff": out, "exams": carts, "page": page, "per_page": per_page, "total": total}

    def audit_rows(self, staff: Staff, cartridge: str | None, staff_filter: str | None, page: int,
                   per_page: int) -> dict:
        args: tuple = ()
        if cartridge:
            self.check_cartridge(staff, "audit.view", cartridge)
            where, args = "cartridge=?", (cartridge,)
        elif legacy_role(staff.role) == "admin":
            where = "1=1"
        else:
            where, args = _in("cartridge", self.scope(staff, "audit.view"))
        if staff_filter:
            where += " AND staff_id=?"
            args += (staff_filter,)
        total = self.db.one(f"SELECT COUNT(*) n FROM cms_audit WHERE {where}", args)["n"]
        names = self.staff_names()
        rows = [{"id": r["id"], "staff_id": r["staff_id"], "staff_name": names.get(r["staff_id"], r["staff_id"]),
                 "action": r["action"], "cartridge": r["cartridge"], "item_id": r["item_id"], "detail": r["detail"],
                 "at": r["at"]}
                for r in self.db.all(f"SELECT * FROM cms_audit WHERE {where} ORDER BY id DESC LIMIT ? OFFSET ?",
                                     args + (per_page, (page - 1) * per_page))]
        return {"rows": rows, "page": page, "per_page": per_page, "total": total}


def sample(ids: list[str], pct: float, seed: int) -> list[str]:
    """Reproducible pct% sample: random.Random(seed) over the SORTED ids, at least one item, result sorted."""
    pool = sorted(ids)
    if not pool:
        return []
    k = min(len(pool), max(1, math.ceil(len(pool) * pct / 100)))
    return sorted(random.Random(seed).sample(pool, k))


def task_dict(r, names: dict[str, str], now: str) -> dict:
    keys = r.keys()
    return {"id": r["id"], "batch_id": r["batch_id"], "batch_name": r["batch_name"] if "batch_name" in keys else None,
            "cartridge": r["cartridge"], "item_id": r["item_id"], "kind": r["kind"], "assignee": r["assignee"],
            "assignee_name": names.get(r["assignee"] or "", None), "status": r["status"], "due": r["due"],
            "overdue": bool(r["status"] in ACTIVE and r["due"] and r["due"] < now), "source": r["source"],
            "detail": r["detail"], "result_ref": r["result_ref"], "created": r["created"],
            "completed_at": r["completed_at"]}
