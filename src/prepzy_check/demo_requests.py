"""'Request a demo' on the marketing home page (1 Dec 2026, owner request). No account, no model.

  POST /v1/demo-requests                         public: name, email, exam, role, optional message, consent, honeypot
  GET  /v1/cms/demo-requests                     staff with support.lookup (Owner, Support); every view is audited
  POST /v1/cms/demo-requests/{rid}/contacted     mark one request as contacted (audited)
  POST /v1/cms/demo-requests/erase               delete every request for one email address (audited, masked)

The form works without JavaScript: a plain form post (application/x-www-form-urlencoded) gets a short HTML page back; the
page script posts JSON and shows the reply in place. A request is stored in `demo_requests` (migration 0038) and the owner
is emailed through the app's mailer at PREPZY_DEMO_REQUEST_EMAIL (falling back to PREPZY_ALERT_EMAIL; with neither set
the request is stored and only logged). Rate limits count stored rows by a keyed hash of the network address and by the
email, so nothing else is kept. A filled honeypot gets the same thank-you and nothing is stored or sent.
Retention: retention.DEMO_REQUEST_DAYS. Erasure: `erase_email` here, and erasure.erase_student for an account's email.
"""
from __future__ import annotations

import hashlib
import html
import json
import logging
import os
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any, Callable
from urllib.parse import parse_qs

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, JSONResponse

from prepzy_check.errors import ApiError

log = logging.getLogger("prepzy.demo_requests")

EXAMS = {"sat_math": "SAT Math", "gre_quant": "GRE Quant", "gmat_quant": "GMAT Quant"}
ROLES = {"student": "Student", "parent": "Parent", "tutor": "Tutor", "school": "School"}
NAME_MAX = 100
EMAIL_MAX = 254
MESSAGE_MAX = 500
CONSENT_VERSION = "demo-2026-12-01"
PER_IP_PER_HOUR = 3
PER_IP_PER_DAY = 10
PER_EMAIL_PER_DAY = 2
THANKS = "Thank you. We will email you to arrange a demo. We use your details only for that."
_EMAIL = re.compile(r"[^@\s<>\",;]{1,64}@[^@\s<>\",;]{1,190}\.[^@\s<>\",;]{2,24}")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


class DemoRequestError(ValueError):
    def __init__(self, message: str, status: int = 422, code: str = "invalid_input", field: str | None = None) -> None:
        super().__init__(message)
        self.status, self.code, self.field = status, code, field     # field: the form field to mark (UX audit E9)


def _fmt(t: datetime) -> str:
    return t.strftime("%Y-%m-%d %H:%M:%S")


def _clean(s: Any, limit: int, what: str, *, required: bool = True, multiline: bool = False) -> str | None:
    field = what.lower()
    if s is None or (isinstance(s, str) and not s.strip()):
        if required:
            raise DemoRequestError(f"{what} is required", field=field)
        return None
    if not isinstance(s, str):
        raise DemoRequestError(f"{what} must be text", field=field)
    s = _CTRL.sub("", s.replace("\r\n", "\n"))
    s = re.sub(r"<[^>]*>", "", s).strip()
    s = s if multiline else " ".join(s.split())
    if len(s) > limit:
        raise DemoRequestError(f"{what}: at most {limit} characters", field=field)
    if not s and required:
        raise DemoRequestError(f"{what} is required", field=field)
    return s or None


class DemoRequests:
    def __init__(self, store, mailer=None, env: dict | None = None, salt: str | None = None,
                 clock: Callable[[], datetime] | None = None) -> None:
        self.db = store
        self.mailer = mailer
        self.env = env if env is not None else os.environ
        self.salt = salt or self.env.get("PREPZY_AUTH_SECRET") or "prepzy-demo-requests"
        self.clock = clock or (lambda: datetime.now(timezone.utc))

    def ip_key(self, ip: str | None) -> str:
        return hashlib.sha256(f"demo|{self.salt}|{ip or 'unknown'}".encode()).hexdigest()[:20]

    def recipient(self) -> str:
        return (self.env.get("PREPZY_DEMO_REQUEST_EMAIL") or self.env.get("PREPZY_ALERT_EMAIL") or "").strip()

    def submit(self, body: dict, ip: str | None) -> dict:
        """Validate, rate-limit, store and email. Raises DemoRequestError (422 or 429)."""
        hp = body.get("website")
        if hp and str(hp).strip():
            return {"ok": True, "message": THANKS}                 # a bot filled the hidden field: pretend it worked
        name = _clean(body.get("name"), NAME_MAX, "Name")
        email = (_clean(body.get("email"), EMAIL_MAX, "Email") or "").lower()
        if not _EMAIL.fullmatch(email):
            raise DemoRequestError("enter a valid email address", field="email")
        exam, role = body.get("exam"), body.get("role")
        if exam not in EXAMS:
            raise DemoRequestError("choose SAT Math, GRE Quant or GMAT Quant", field="exam")
        if role not in ROLES:
            raise DemoRequestError("choose student, parent, tutor or school", field="role")
        message = _clean(body.get("message"), MESSAGE_MAX, "Message", required=False, multiline=True)
        consent = body.get("consent")
        if consent not in (True, "true", "on", "1", "yes"):
            raise DemoRequestError("tick the box to agree that we may email you about the demo", field="consent")
        now = self.clock()
        ip_key = self.ip_key(ip)
        rid = "dr_" + secrets.token_hex(8)
        hour, day = _fmt(now - timedelta(hours=1)), _fmt(now - timedelta(days=1))
        with self.db.tx() as c:
            def n(sql: str, args: tuple) -> int:
                return int(c.execute(sql, args).fetchone()[0] or 0)
            if (n("SELECT COUNT(*) FROM demo_requests WHERE ip_key=? AND created>=?", (ip_key, hour)) >= PER_IP_PER_HOUR
                    or n("SELECT COUNT(*) FROM demo_requests WHERE ip_key=? AND created>=?", (ip_key, day)) >= PER_IP_PER_DAY):
                raise DemoRequestError("too many requests from this connection: please try again later", 429, "rate_limited")
            if n("SELECT COUNT(*) FROM demo_requests WHERE email=? AND created>=?", (email, day)) >= PER_EMAIL_PER_DAY:
                raise DemoRequestError("we already have a request from this email today; we will be in touch", 429,
                                       "rate_limited")
            c.execute("INSERT INTO demo_requests(id, name, email, exam, role, message, consent_version, ip_key, created) "
                      "VALUES (?,?,?,?,?,?,?,?,?)", (rid, name, email, exam, role, message, CONSENT_VERSION, ip_key, _fmt(now)))
        self._notify(rid, name, email, exam, role, message)
        return {"ok": True, "id": rid, "message": THANKS}

    def _notify(self, rid: str, name: str, email: str, exam: str, role: str, message: str | None) -> bool:
        to = self.recipient()
        if not to or self.mailer is None:
            log.warning("demo request %s stored; not emailed (PREPZY_DEMO_REQUEST_EMAIL and PREPZY_ALERT_EMAIL unset)", rid)
            return False
        base = self.mailer.public_url() if hasattr(self.mailer, "public_url") else ""
        body = (f"A new demo request ({rid}).\n\nName: {name}\nEmail: {email}\nExam: {EXAMS[exam]}\nRole: {ROLES[role]}\n"
                f"Message: {message or '(none)'}\n\nReply to the visitor directly, then mark it contacted in the CMS:\n"
                f"{base}/cms#/demos\n\nThe visitor agreed to be emailed about the demo only (consent {CONSENT_VERSION}).")
        try:
            return bool(self.mailer.send(to, f"Prepzy demo request: {ROLES[role]}, {EXAMS[exam]}", body, kind="demo_request"))
        except Exception:                                   # noqa: BLE001  the request is stored; mail is best effort
            log.exception("demo request %s: owner email failed", rid)
            return False

    def list(self, status: str = "", limit: int = 300) -> list[dict]:
        if status in ("new", "contacted"):
            rows = self.db.all("SELECT id, name, email, exam, role, message, status, contacted_at, contacted_by, created "
                               "FROM demo_requests WHERE status=? ORDER BY created DESC, id LIMIT ?", (status, limit))
        else:
            rows = self.db.all("SELECT id, name, email, exam, role, message, status, contacted_at, contacted_by, created "
                               "FROM demo_requests ORDER BY created DESC, id LIMIT ?", (limit,))
        return [dict(r) for r in rows]

    def mark_contacted(self, rid: str, staff_id: str) -> bool:
        with self.db.tx() as c:
            return c.execute("UPDATE demo_requests SET status='contacted', contacted_at=?, contacted_by=? WHERE id=? "
                             "AND status<>'contacted'", (_fmt(self.clock()), staff_id, rid)).rowcount == 1

    def mark_new(self, rid: str) -> bool:
        """Undo "contacted" (UX audit E11): a slip of the hand is put right; the audit log keeps both actions."""
        with self.db.tx() as c:
            return c.execute("UPDATE demo_requests SET status='new', contacted_at=NULL, contacted_by=NULL WHERE id=? "
                             "AND status='contacted'", (rid,)).rowcount == 1

    def exists(self, rid: str) -> bool:
        return self.db.one("SELECT 1 AS x FROM demo_requests WHERE id=?", (rid,)) is not None

    def erase_email(self, email: str) -> int:
        """Delete everything held for an email address (a deletion request)."""
        with self.db.tx() as c:
            return c.execute("DELETE FROM demo_requests WHERE email=?", ((email or "").strip().lower(),)).rowcount


def _page(title: str, text: str, status: int) -> HTMLResponse:
    """The reply to a form posted without JavaScript: plain HTML, no script, no inline style."""
    body = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, '
            f'initial-scale=1"><meta name="robots" content="noindex"><title>{html.escape(title)} | Prepzy</title>'
            f'<link rel="stylesheet" href="/assets/site.css"></head><body><main id="main" class="wrap"><h1>{html.escape(title)}</h1>'
            f'<p>{html.escape(text)}</p><p><a href="/#demo">Back to Prepzy</a></p></main></body></html>')
    return HTMLResponse(body, status_code=status, headers={"Cache-Control": "no-store", "Content-Security-Policy":
                        "default-src 'self'; style-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"})


def build_router(demo: DemoRequests) -> APIRouter:
    r = APIRouter()

    @r.post("/v1/demo-requests")
    async def demo_request(request: Request):
        ctype = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
        raw = await request.body()
        if len(raw) > 8192:
            raise ApiError(422, "invalid_input", "the form is too long")
        as_form = ctype == "application/x-www-form-urlencoded"
        try:
            if as_form:
                body = {k: v[0] for k, v in parse_qs(raw.decode("utf-8", "replace"), keep_blank_values=True).items()}
            else:
                body = json.loads(raw or b"{}")
                if not isinstance(body, dict):
                    raise ValueError
        except ValueError:
            raise ApiError(422, "invalid_input", "send the form fields as JSON or a form post") from None
        ip = request.client.host if request.client else "unknown"
        try:
            out = demo.submit(body, ip)
        except DemoRequestError as exc:
            if as_form:
                return _page("Your request was not sent", f"{str(exc).capitalize()}.", exc.status)
            headers = {"Retry-After": "3600"} if exc.status == 429 else None
            extra = {"field": exc.field} if exc.field else {}
            raise ApiError(exc.status, exc.code, str(exc), headers=headers, **extra) from None
        if as_form:
            return _page("Request sent", out["message"], 200)
        return JSONResponse({"ok": True, "message": out["message"]})

    return r


def build_cms_demo_router(ctx) -> APIRouter:
    """Owner and Support (support.lookup). The list names people, so every view is written to the audit log."""
    from prepzy_check.guardian import mask_email

    r = APIRouter(prefix="/v1/cms")
    demo = DemoRequests(ctx.store)

    @r.get("/demo-requests")
    def list_requests(request: Request, status: str = "") -> dict:
        staff = ctx.auth.require(request, "support.lookup")
        rows = demo.list(status)
        ctx.auth.audit(staff.id, "demo_requests_viewed", detail=f"{len(rows)} requests{', ' + status if status else ''}")
        return {"requests": rows, "exams": EXAMS, "roles": ROLES}

    @r.post("/demo-requests/{rid}/contacted")
    def contacted(rid: str, request: Request) -> dict:
        staff = ctx.auth.require(request, "support.lookup")
        if not demo.exists(rid):
            raise ApiError(404, "not_found", "no such demo request")
        changed = demo.mark_contacted(rid, staff.id)
        ctx.auth.audit(staff.id, "demo_request_contacted", item_id=rid, detail="marked contacted" if changed else "already")
        return {"id": rid, "status": "contacted", "changed": changed}

    @r.post("/demo-requests/{rid}/not-contacted")
    def not_contacted(rid: str, request: Request) -> dict:
        staff = ctx.auth.require(request, "support.lookup")
        if not demo.exists(rid):
            raise ApiError(404, "not_found", "no such demo request")
        changed = demo.mark_new(rid)
        ctx.auth.audit(staff.id, "demo_request_contacted", item_id=rid, detail="undone: not contacted" if changed else "already new")
        return {"id": rid, "status": "new", "changed": changed}

    @r.post("/demo-requests/erase")
    async def erase(request: Request) -> dict:
        staff = ctx.auth.require(request, "support.lookup")
        try:
            body = await request.json()
        except ValueError:
            body = None
        email = (body or {}).get("email") if isinstance(body, dict) else None
        if not isinstance(email, str) or not _EMAIL.fullmatch(email.strip().lower()):
            raise ApiError(422, "invalid_input", "enter the email address to erase")
        n = demo.erase_email(email)
        ctx.auth.audit(staff.id, "demo_requests_erased", detail=f"{n} rows for {mask_email(email.strip().lower())}")
        return {"deleted": n}

    return r
