"""CMS control plane (Round 4 Session 4.6; docs/48 section 11): the two-person change queue, per-student limit
overrides and the control-room overview. Pure service code; routes are in cms_control_routes.py.

Two-person rule for retire and restore (owner decision D6, automation included):
  * `request`  any identity holding `changes.request` (Owner, Content lead, and the two automation identities) names
    a cartridge, up to MAX_ITEMS items and a reason. Nothing changes yet. Every item is checked now (exists, in
    scope, right state) so a bad request is refused up front.
  * `decide`   a DIFFERENT human holding `changes.decide` approves or rejects. Automation never decides, nobody
    decides their own request, a stale request (older than EXPIRY_DAYS) is refused. On approval every item is checked
    AGAIN and applied through Allocation.pull / Allocation.restore (the serving overlay every student route reads),
    so the existing evidence rule for restore (a published revision or a pass verdict after the pull) still holds.
    Items that no longer qualify are reported and skipped; they are never forced.
  * Retire here is the serving overlay (item_status 'pulled', students stop receiving the item at once), not a file
    edit. The file overlay `cartridges/<exam>/retired/level.json` is written only by the level audit (bank_gen.py).
  * A single immediate pull (`POST /v1/cms/serving/pull`) stays as an emergency, one-person action: it only removes
    an item from circulation, and restoring it needs evidence and is reviewable here. This is a documented exception.
Other kinds (for example legal text or pricing publication) register with `register_kind`; none is built yet.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Callable

from prepzy_check.cms_roles import Staff, may_decide_change

MAX_ITEMS = 200
EXPIRY_DAYS = 7
REASON_MAX = 500
STATUSES = ("pending", "applied", "partial", "rejected", "withdrawn", "expired")
OVERRIDE_MAX_DAYS = 90


class ControlError(Exception):
    def __init__(self, message: str, status: int = 422) -> None:
        super().__init__(message)
        self.message, self.status = message, status


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def student_ref(student: str) -> str:
    """What the audit log says instead of a student id."""
    return "student:" + hashlib.sha256(student.encode()).hexdigest()[:10]


def _reason(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ControlError("a reason is required")
    if len(value.strip()) > REASON_MAX:
        raise ControlError(f"the reason is longer than {REASON_MAX} characters")
    return value.strip()


# kind -> (item action name on Allocation, permission the requester needs for the cartridge, label)
KINDS: dict[str, dict[str, Any]] = {
    "retire": {"label": "Retire items from circulation", "method": "pull", "permission": "serving.pull"},
    "restore": {"label": "Restore items to circulation", "method": "restore", "permission": "serving.restore"},
}


def register_kind(kind: str, label: str, permission: str, apply: Callable[..., dict]) -> None:
    """Hook for another module's two-person change (for example publishing legal text). `apply(staff, request_row)`
    runs only after a different human approved, and returns {"ok": bool, ...}."""
    if kind in KINDS:
        raise ControlError(f"change kind {kind} is already registered", 500)
    KINDS[kind] = {"label": label, "permission": permission, "apply": apply}


class ControlPlane:
    def __init__(self, store, auth, allocation, extras: dict[str, Any]) -> None:
        self.db, self.auth, self.alloc, self.extras = store, auth, allocation, extras

    # ================================================================== change requests
    def _row(self, r) -> dict[str, Any]:
        payload = json.loads(r["payload"] or "{}")
        names = self.alloc.staff_names()
        return {"id": r["id"], "kind": r["kind"], "label": KINDS.get(r["kind"], {}).get("label", r["kind"]),
                "cartridge": r["cartridge"], "items": payload.get("items", []), "reason": r["reason"],
                "status": r["status"], "requested_by": r["requested_by"],
                "requested_by_name": names.get(r["requested_by"], ""), "requested_at": r["requested_at"],
                "decided_by": r["decided_by"], "decided_by_name": names.get(r["decided_by"] or "", ""),
                "decided_at": r["decided_at"], "decision_note": r["decision_note"],
                "result": json.loads(r["result"]) if r["result"] else None}

    def _check_items(self, kind: str, cartridge: str, items: list[str]) -> None:
        """Every item must exist and be in the right serving state for `kind` (re-run at approval)."""
        for item in items:
            self.alloc.check_item(cartridge, item)
            state = self.alloc.state(cartridge, item)
            if kind == "retire" and state == "pulled":
                raise ControlError(f"{item} is already out of circulation", 409)
            if kind == "restore" and state != "pulled":
                raise ControlError(f"{item} is not out of circulation", 409)

    def request(self, staff: Staff, kind: Any, cartridge: Any, items: Any, reason: Any) -> dict:
        if not isinstance(kind, str) or kind not in KINDS or "apply" in KINDS[kind]:
            raise ControlError("kind must be retire or restore")
        spec = KINDS[kind]
        if not staff.can("changes.request"):
            raise ControlError(f"your role ({staff.role}) cannot request changes", 403)
        try:
            cartridge = self.alloc.check_cartridge(staff, spec["permission"], cartridge) \
                if staff.can(spec["permission"]) else self._scope_only(staff, cartridge)
        except Exception as exc:                            # AllocError -> 404 without leaking scope
            raise ControlError(getattr(exc, "message", "unknown cartridge"), getattr(exc, "status", 404)) from None
        if (not isinstance(items, list) or not items or len(items) > MAX_ITEMS
                or not all(isinstance(i, str) and i.strip() for i in items)):
            raise ControlError(f"items must be a list of 1 to {MAX_ITEMS} item ids")
        items = list(dict.fromkeys(i.strip() for i in items))
        reason = _reason(reason)
        try:
            self._check_items(kind, cartridge, items)
        except ControlError:
            raise
        except Exception as exc:
            raise ControlError(getattr(exc, "message", "unknown item"), getattr(exc, "status", 404)) from None
        with self.db.tx() as c:
            cur = c.execute("INSERT INTO cms_change_requests(kind, cartridge, payload, reason, requested_by) "
                            "VALUES (?,?,?,?,?)", (kind, cartridge, json.dumps({"items": items}), reason, staff.id))
            rid = cur.lastrowid
        self.auth.audit(staff.id, f"change.{kind}.request", cartridge, "", f"request {rid}: {len(items)} item(s): {reason}")
        return self.get(staff, rid)

    def _scope_only(self, staff: Staff, cartridge: Any) -> str:
        """Automation identities hold no serving permission; they may still request for cartridges in their scope."""
        if not isinstance(cartridge, str) or cartridge not in self.alloc.carts or not staff.can("changes.request", cartridge):
            raise ControlError("unknown cartridge", 404)
        return cartridge

    def _visible(self, staff: Staff, r) -> bool:
        return staff.all_exams or not r["cartridge"] or r["cartridge"] in staff.exams   # no cartridge: a platform-wide change

    def get(self, staff: Staff, rid: int) -> dict:
        r = self.db.one("SELECT * FROM cms_change_requests WHERE id=?", (rid,))
        if r is None or not self._visible(staff, r):
            raise ControlError("unknown change request", 404)
        return self._row(r)

    def listing(self, staff: Staff, status: str | None, page: int, per_page: int) -> dict:
        if status and status not in STATUSES:
            raise ControlError(f"status must be one of {', '.join(STATUSES)}")
        self._expire()
        rows = [r for r in self.db.all("SELECT * FROM cms_change_requests ORDER BY id DESC")
                if self._visible(staff, r) and (not status or r["status"] == status)]
        total = len(rows)
        rows = rows[(page - 1) * per_page: page * per_page]
        return {"requests": [self._row(r) for r in rows], "total": total, "page": page, "per_page": per_page,
                "max_items": MAX_ITEMS, "expires_after_days": EXPIRY_DAYS}

    def _expire(self) -> None:
        cut = (datetime.now(timezone.utc) - timedelta(days=EXPIRY_DAYS)).strftime("%Y-%m-%d %H:%M:%S")
        with self.db.tx() as c:
            c.execute("UPDATE cms_change_requests SET status='expired' WHERE status='pending' AND requested_at < ?",
                      (cut,))

    def withdraw(self, staff: Staff, rid: int) -> dict:
        with self.db.tx() as c:
            r = c.execute("SELECT * FROM cms_change_requests WHERE id=?", (rid,)).fetchone()
            if r is None or not self._visible(staff, r):
                raise ControlError("unknown change request", 404)
            if r["requested_by"] != staff.id:
                raise ControlError("only the requester can withdraw a request", 403)
            if r["status"] != "pending":
                raise ControlError(f"this request is {r['status']}", 409)
            c.execute("UPDATE cms_change_requests SET status='withdrawn', decided_by=?, decided_at=? WHERE id=?",
                      (staff.id, _now(), rid))
        self.auth.audit(staff.id, "change.withdraw", r["cartridge"], "", f"request {rid}")
        return self.get(staff, rid)

    def decide(self, staff: Staff, rid: int, decision: Any, note: Any = "") -> dict:
        if decision not in ("approve", "reject"):
            raise ControlError("decision must be approve or reject")
        note = str(note or "").strip()[:REASON_MAX]
        if decision == "reject" and not note:
            raise ControlError("say why you are rejecting")
        self._expire()
        r = self.db.one("SELECT * FROM cms_change_requests WHERE id=?", (rid,))
        if r is None or not self._visible(staff, r):
            raise ControlError("unknown change request", 404)
        why = may_decide_change(staff, r["requested_by"])
        if why:
            raise ControlError(why, 403)
        spec = KINDS.get(r["kind"])
        if spec is None:
            raise ControlError("unknown kind of change", 409)
        if not staff.can(spec["permission"], r["cartridge"] or None):
            what = "marketing copy changes" if spec["permission"] == "marketing.edit" else spec["permission"]
            raise ControlError(f"your role ({staff.role}) cannot approve this kind of change: only roles that may "
                               f"{what}{' for ' + r['cartridge'] if r['cartridge'] else ''} can (for site copy, the Owner)", 403)
        # claim it first: two deciders racing cannot both apply it
        with self.db.tx() as c:
            claimed = c.execute("UPDATE cms_change_requests SET status=?, decided_by=?, decided_at=?, decision_note=? "
                                "WHERE id=? AND status='pending'",
                                ("rejected" if decision == "reject" else "applied", staff.id, _now(), note, rid)).rowcount
        if not claimed:
            raise ControlError("this request is no longer pending", 409)
        if decision == "reject":
            self.auth.audit(staff.id, f"change.{r['kind']}.reject", r["cartridge"], "", f"request {rid}: {note}")
            return self.get(staff, rid)
        items = json.loads(r["payload"] or "{}").get("items", [])
        results: list[dict[str, Any]] = []
        if "apply" in spec:
            res = spec["apply"](staff, dict(r))
            results = [res]
            ok = bool(res.get("ok"))
        else:
            method = getattr(self.alloc, spec["method"])
            why_by = f"change request {rid} (requested by {r['requested_by']}): {r['reason']}"
            ok = True
            for item in items:
                try:
                    self._check_items(r["kind"], r["cartridge"], [item])
                    out = method(staff, r["cartridge"], item, why_by)
                    results.append({"item_id": item, "ok": True, "state": out.get("state")})
                except Exception as exc:                    # noqa: BLE001 - one bad item never stops the rest
                    ok = False
                    results.append({"item_id": item, "ok": False,
                                    "error": getattr(exc, "message", str(exc))[:300]})
        applied = sum(1 for x in results if x.get("ok"))
        status = "applied" if ok else ("partial" if applied else "rejected")
        with self.db.tx() as c:
            c.execute("UPDATE cms_change_requests SET status=?, result=? WHERE id=?",
                      (status, json.dumps(results), rid))
        self.auth.audit(staff.id, f"change.{r['kind']}.{status}", r["cartridge"], "",
                        f"request {rid}: {applied}/{len(results)} applied; requested by {r['requested_by']}")
        return self.get(staff, rid)

    # ================================================================== per-student limit overrides (brief 4.6d)
    def override_list(self, student: str | None = None) -> dict:
        now = _now()
        if student:
            rows = self.db.all("SELECT * FROM student_limit_overrides WHERE student=? ORDER BY kind", (student,))
        else:
            rows = self.db.all("SELECT * FROM student_limit_overrides ORDER BY expires DESC LIMIT 200")
        names = self.alloc.staff_names()
        return {"overrides": [{"student": r["student"], "kind": r["kind"], "daily_limit": r["daily_limit"],
                               "reason": r["reason"], "expires": r["expires"], "active": r["expires"] > now,
                               "created_by": r["created_by"], "created_by_name": names.get(r["created_by"], ""),
                               "created": r["created"]} for r in rows]}

    def override_set(self, staff: Staff, student: Any, kind: Any, daily_limit: Any, reason: Any, days: Any) -> dict:
        from prepzy_check.limits import KINDS as LIMIT_KINDS, MAX_VALUE
        if not isinstance(student, str) or not student.strip() or len(student) > 80:
            raise ControlError("student is required")
        student = student.strip()
        if self.db.one("SELECT 1 FROM accounts WHERE id=?", (student,)) is None:
            raise ControlError("unknown student", 404)
        if kind not in LIMIT_KINDS:
            raise ControlError(f"kind must be one of {', '.join(LIMIT_KINDS)}")
        if isinstance(daily_limit, bool) or not isinstance(daily_limit, int) or not 0 <= daily_limit <= MAX_VALUE:
            raise ControlError(f"daily_limit must be a whole number from 0 to {MAX_VALUE}")
        if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= OVERRIDE_MAX_DAYS:
            raise ControlError(f"days must be 1 to {OVERRIDE_MAX_DAYS}: every override expires")
        reason = _reason(reason)
        expires = (datetime.now(timezone.utc) + timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")
        with self.db.tx() as c:
            c.execute("INSERT INTO student_limit_overrides(student, kind, daily_limit, reason, expires, created_by) "
                      "VALUES (?,?,?,?,?,?) ON CONFLICT(student, kind) DO UPDATE SET daily_limit=excluded.daily_limit, "
                      "reason=excluded.reason, expires=excluded.expires, created_by=excluded.created_by, "
                      "created=datetime('now')", (student, kind, daily_limit, reason, expires, staff.id))
        self.auth.audit(staff.id, "limits.override.set", "", student_ref(student),
                        f"{kind}={daily_limit} until {expires}: {reason}")
        return self.override_list(student)

    def override_clear(self, staff: Staff, student: Any, kind: Any) -> dict:
        if not isinstance(student, str) or not isinstance(kind, str):
            raise ControlError("student and kind are required")
        with self.db.tx() as c:
            n = c.execute("DELETE FROM student_limit_overrides WHERE student=? AND kind=?", (student, kind)).rowcount
        if not n:
            raise ControlError("no such override", 404)
        self.auth.audit(staff.id, "limits.override.clear", "", student_ref(student), kind)
        return self.override_list(student)

    # ================================================================== the control room
    def overview(self, staff: Staff) -> dict[str, Any]:
        """One read-only page. Each section reports on its own; a section that cannot be read says so (never a
        silent zero). Counts only: no student ids, no free text from students."""
        out: dict[str, Any] = {"generated_at": _now(), "sections": {}, "not_built": [
            "error rates and health probes (observability.py has no CMS feed yet)",
            "Mathpix spend (no ledger row separates it from other AI spend)",
            "activation and learning-loop KPIs with intervals (see the learning-metrics report)",
            "the lifecycle engine and its message matrix (Session 4.6e)",
            "marketing blocks and the claims registry (Session 4.6c)"]}

        def section(name: str, fn: Callable[[], Any]) -> None:
            try:
                out["sections"][name] = fn()
            except Exception as exc:                        # noqa: BLE001
                out["sections"][name] = {"unavailable": True, "reason": f"{type(exc).__name__}"}

        section("ai_spend", self._ai_spend)
        section("flags", self._flags)
        section("limits", self._limits_near_cap)
        section("content", lambda: self._content(staff))
        section("people", self._people)
        section("latency", self._latency)
        section("chat", self._chat)
        section("audit", lambda: self.alloc.audit_rows(staff, None, None, 1, 8)["rows"] if staff.can("audit.view") else [])
        return out

    def _ai_spend(self) -> dict:
        led = self.extras.get("ai_cost")
        if led is None:
            return {"unavailable": True, "reason": "the AI ledger is not attached to this CMS"}
        rep = led.report()
        today = rep["periods"]["today"]
        return {"caps": rep["caps"], "model": rep["model"], "today": today,
                "note": "Costs are computed by code from the price table. The caps are set in the environment "
                        "(PREPZY_AI_DAILY_CAP_USD, PREPZY_AI_MONTHLY_CAP_USD); the CMS shows them, it does not change them."}

    def _flags(self) -> dict:
        from prepzy_check.flags import Flags
        f = self.extras.get("feature_flags") or Flags(self.db)
        v = f.view()
        return {"flags": {n: {"label": x["label"], "on": x["on"], "percent": x["percent"], "paused": x["paused"],
                              "staged": n in v["stages"]} for n, x in v["flags"].items()}}

    def _limits_near_cap(self) -> dict:
        """Students at or above 80% (or 100%) of today's allowance, by kind. Counts only."""
        from prepzy_check.limits import KINDS as LK, UsageLimits
        lim = self.extras.get("usage_limits") or UsageLimits(self.db)
        paid = {r["student"] for r in self.db.all(
            "SELECT student FROM subscriptions WHERE status='active' AND current_period_end > ?", (_now().replace(" ", "T"),))}
        day = _now()[:10]
        counts = {k: {"near": 0, "at_cap": 0} for k in LK}
        plans = {"free": lim.plan("free"), "paid": lim.plan("paid")}
        for r in self.db.all("SELECT student, kind, n FROM usage WHERE day=?", (day,)):
            cap = plans["paid" if r["student"] in paid else "free"].get(r["kind"])
            if not cap or r["kind"] not in counts:
                continue
            if r["n"] >= cap:
                counts[r["kind"]]["at_cap"] += 1
            elif r["n"] >= 0.8 * cap:
                counts[r["kind"]]["near"] += 1
        return {"day": day, "by_kind": counts, "active_overrides": self.db.one(
            "SELECT COUNT(*) n FROM student_limit_overrides WHERE expires > ?", (_now(),))["n"]}

    def _content(self, staff: Staff) -> dict:
        rows = self.db.all("SELECT cartridge, state, COUNT(*) n FROM content_revisions GROUP BY cartridge, state")
        by: dict[str, int] = {}
        for r in rows:
            if staff.all_exams or r["cartridge"] in staff.exams:
                by[r["state"]] = by.get(r["state"], 0) + r["n"]
        pending = [r for r in self.db.all("SELECT cartridge FROM cms_change_requests WHERE status='pending'")
                   if staff.all_exams or r["cartridge"] in staff.exams]
        pulled = [r for r in self.db.all("SELECT cartridge FROM item_status WHERE state='pulled'")
                  if staff.all_exams or r["cartridge"] in staff.exams]
        open_reports = [r for r in self.db.all("SELECT cartridge FROM item_reports WHERE status='open'")
                        if staff.all_exams or r["cartridge"] in staff.exams]
        return {"revisions_by_state": by, "pending_changes": len(pending), "pulled_items": len(pulled),
                "open_reports": len(open_reports)}

    def _people(self) -> dict:
        n7 = self.db.one("SELECT COUNT(*) n FROM accounts WHERE created >= datetime('now','-7 days')")["n"]
        n30 = self.db.one("SELECT COUNT(*) n FROM accounts WHERE created >= datetime('now','-30 days')")["n"]
        return {"signups_7d": n7, "signups_30d": n30}

    def _latency(self) -> dict:
        rows = self.db.all("SELECT duration_ms, status FROM request_latency WHERE created >= datetime('now','-1 day')")
        if not rows:
            return {"requests_24h": 0, "p50_ms": None, "p95_ms": None, "server_errors": 0}
        d = sorted(float(r["duration_ms"]) for r in rows)
        pick = lambda q: d[min(len(d) - 1, int(q * len(d)))]            # noqa: E731
        return {"requests_24h": len(d), "p50_ms": round(pick(0.50)), "p95_ms": round(pick(0.95)),
                "server_errors": sum(1 for r in rows if int(r["status"]) >= 500),
                "note": "Only the feature routes that record latency; not every request."}

    def _chat(self) -> dict:
        from prepzy_check.cms_settings import CmsSettings
        s = self.extras.get("cms_settings") or CmsSettings(self.db)
        from prepzy_check.flags import Flags
        f = self.extras.get("feature_flags") or Flags(self.db)
        return {"marketing_chat_on": s.get("marketing_chat.enabled"),
                "marketing_daily_message_limit": s.get("marketing_chat.daily_message_limit"),
                "marketing_daily_spend_cap_usd": s.get("marketing_chat.daily_spend_cap_usd"),
                "assistant_flag_on": f.get("assistant")["on"] and not f.get("assistant")["paused"],
                "note": "Chat usage and latency are reported by the chat module once it records them."}
