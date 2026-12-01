"""One vocabulary of machine-readable error codes for every API error.

Why: routes raise `HTTPException(status, detail="free text")`, and a client that has to pattern-match
English sentences breaks the first time someone rewords one. Every error body now also carries a
stable `code`:

    {"detail": "daily practice limit reached on the free plan", "code": "quota_exceeded",
     "reset_at": "2026-11-10T00:00:00+00:00"}

`detail` is unchanged (old clients keep working); `code` is what the web app maps to a specific,
kind, actionable message (web/app.html, element `#error-table`).

Two ways a code is chosen:
  * explicit   `raise ApiError(status, "code", "detail")`, used by new routes;
  * classified `classify(status, detail)` for the older `HTTPException(...)` sites, by ordered
               regular expressions below.

`tests/test_error_codes.py` parses every `raise HTTPException/ApiError` in the backend source and fails
when a site produces a code that is not in CODES, and when a code has no entry in the web app's
error table. Add a raise site, add a code (and its UI text), or the suite fails.

Quota errors also carry `reset_at` (usage is counted per UTC day, billing.py) and 429 carries
`retry_after` seconds taken from the Retry-After header.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

# code -> the HTTP status it normally comes with (documentation and a sanity check in tests)
CODES: dict[str, int] = {
    # sign-in and session
    "auth_required": 401, "session_expired": 401, "bad_credentials": 401,
    "rate_limited": 429, "email_taken": 422, "bad_email": 422, "weak_password": 422,
    "guardian_email_required": 422, "wrong_password": 403, "confirm_text": 422, "bad_date": 422,
    # guardian consent and age
    "consent_required": 403, "age_unverified": 403, "under_13": 403,
    "consent_not_applicable": 409, "consent_link_invalid": 410, "consent_email_unavailable": 503,
    "age_already_set": 409, "guardian_email_same": 422,
    "terms_required": 422, "unknown_document": 422,      # Session 1: Terms and Privacy acceptance
    "legal_reaccept_required": 403,                      # Round 4: a document changed; accept again (consent.py)
    # WhatsApp phone verification (whatsapp_otp.py)
    "phone_required": 403, "phone_invalid": 422, "phone_consent_required": 422, "phone_rate_limited": 429,
    "phone_send_failed": 503, "phone_code_wrong": 422, "phone_code_expired": 410, "phone_code_locked": 429,
    "phone_taken": 409,
    # password reset and single sign-on
    "reset_link_invalid": 410, "verify_link_invalid": 410, "sso_unavailable": 404, "sso_failed": 400,
    # money
    "quota_exceeded": 402, "paid_feature": 402, "payment_failed": 400,
    # photos and models
    "photo_too_large": 413, "photo_unreadable": 422, "photo_review_expired": 404,
    "reader_not_configured": 501, "model_unavailable": 503, "tutor_not_configured": 503,
    "scorer_not_configured": 503, "feature_off": 501,
    # v0.22 transcription (transcribe/routes.py): the upload's own reason is safe to show; review states
    "upload_rejected": 422, "lines_need_you": 409, "version_changed": 409, "exam_not_supported": 422,
    # content and state
    "not_found": 404, "exam_finished": 409, "already_answered": 409, "conflict": 409,
    "exam_running": 409, "payments_unavailable": 503, "demo_unavailable": 503, "ai_paused": 503, "item_withdrawn": 409,
    "invalid_input": 422, "gone": 410, "forbidden": 403,
    # v0.22.1 Round 1: the repair step and exams/sections that are coming soon
    "nothing_to_repair": 409, "repair_unavailable": 409, "coming_soon": 403,
    "check_in_progress": 409,
    # nothing else we can say
    "server_error": 500, "service_unavailable": 503,
}

# (status or None for any, regex over the detail, code). First match wins.
_RULES: list[tuple[int | None, str, str]] = [
    (401, r"email or password is wrong", "bad_credentials"),
    (401, r"sign in first", "auth_required"),
    (402, r"paid[- ]plan", "paid_feature"),
    (402, r"", "quota_exceeded"),
    (403, r"WhatsApp number to be verified", "phone_required"),
    (403, r"guardian consent|adult age is verified", "consent_required"),
    (403, r"age is verified", "age_unverified"),
    (403, r"under 13", "under_13"),
    (403, r"password is wrong", "wrong_password"),
    (404, r"photo review|expired or unavailable", "photo_review_expired"),
    (409, r"this exam is finished", "exam_finished"),
    (409, r"already answered|already been used", "already_answered"),
    (410, r"", "gone"),
    (413, r"", "photo_too_large"),
    (422, r"account with this email exists", "email_taken"),
    (422, r"valid email", "bad_email"),
    (422, r"password of at least", "weak_password"),
    (422, r"parent or guardian email", "guardian_email_required"),
    (422, r"ERASE MY DATA", "confirm_text"),
    (422, r"YYYY-MM-DD", "bad_date"),
    (422, r"\bimage\b|upload", "photo_unreadable"),
    (429, r"", "rate_limited"),
    (501, r"handwriting reader|reader", "reader_not_configured"),
    (501, r"profiles are off", "feature_off"),
    (503, r"tutor is not configured", "tutor_not_configured"),
    (503, r"English scoring model", "scorer_not_configured"),
    (503, r"model unavailable|reader unavailable", "model_unavailable"),
    (400, r"", "payment_failed"),
]
_FALLBACK = {401: "session_expired", 403: "forbidden", 404: "not_found", 409: "conflict",
             422: "invalid_input", 501: "feature_off", 503: "service_unavailable",
             500: "server_error"}


class ApiError(HTTPException):
    """HTTPException with an explicit machine-readable code (see CODES)."""

    def __init__(self, status_code: int, code: str, detail: str, headers: dict | None = None,
                 **extra: Any) -> None:
        if code not in CODES:
            raise ValueError(f"unregistered error code: {code}")
        super().__init__(status_code=status_code, detail=detail, headers=headers)
        self.code, self.extra = code, extra


def classify(status: int, detail: Any = None) -> str:
    """The code for an HTTP status and (optional) detail string."""
    text = detail if isinstance(detail, str) else ""
    for st, pattern, code in _RULES:
        if (st is None or st == status) and re.search(pattern, text, re.I):
            return code
    if status in _FALLBACK:
        return _FALLBACK[status]
    return "server_error" if status >= 500 else "invalid_input"


def next_utc_midnight(now: datetime | None = None) -> str:
    now = now or datetime.now(timezone.utc)
    return (now.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)).isoformat()


def body_for(status: int, detail: Any, headers: dict | None = None, code: str | None = None,
             extra: dict | None = None) -> dict[str, Any]:
    code = code or classify(status, detail)
    out: dict[str, Any] = {"detail": detail, "code": code, **(extra or {})}
    if code == "quota_exceeded":
        out.setdefault("reset_at", next_utc_midnight())
    retry = (headers or {}).get("Retry-After")
    if retry is not None and str(retry).isdigit():
        out.setdefault("retry_after", int(retry))
    return out


def install(app: FastAPI) -> None:
    """Add `code` (and reset_at / retry_after) to every error body the app returns."""

    @app.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        # v0.22.1: a person who mistypes a page address in a browser gets the site's 404 page, not JSON.
        # API paths, and clients that do not ask for HTML, still get the JSON error body.
        if (exc.status_code == 404 and request.method == "GET"
                and "text/html" in request.headers.get("accept", "")
                and not request.url.path.startswith(("/v1/", "/api/", "/healthz", "/readyz", "/metrics"))):
            try:
                from prepzy_check.site_routes import not_found_page
                return not_found_page(request)
            except Exception:                                  # noqa: BLE001 - fall back to the JSON body
                pass
        code = getattr(exc, "code", None)
        extra = getattr(exc, "extra", None)
        headers = dict(exc.headers or {})
        return JSONResponse(body_for(exc.status_code, exc.detail, headers, code, extra),
                            status_code=exc.status_code, headers=headers or None)

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
        # `detail` is one sentence a student can read; the submitted input is never echoed
        # back (FastAPI's default returned a 3 MB working verbatim). Field-level problems go
        # in `errors` for clients that want them.
        errors = exc.errors()
        problems = []
        for err in errors[:5]:
            if err.get("type") == "json_invalid":
                problems.append("the body is not valid JSON")
                continue
            where = ".".join(str(p) for p in err.get("loc", ()) if p not in ("body", "query", "path"))
            problems.append(f"{where}: {err.get('msg', 'invalid')}" if where
                            else str(err.get("msg", "invalid")))
        detail = ("That request could not be read. " + "; ".join(problems)) if problems \
            else "That request could not be read."
        body = body_for(422, detail, code="invalid_input")
        body["message"] = problems[0] if problems else "invalid request"
        body["errors"] = [{"field": ".".join(str(p) for p in e.get("loc", ())),
                           "message": str(e.get("msg", "invalid"))} for e in errors[:20]]
        return JSONResponse(body, status_code=422)

    @app.exception_handler(Exception)
    async def crash(_: Request, exc: Exception) -> JSONResponse:
        # never leak internals: the stack trace goes to the server log, the client gets a code
        import logging
        logging.getLogger("prepzy.api").exception("unhandled error", exc_info=exc)
        return JSONResponse(body_for(500, "Something went wrong on our side. Please try again; if it keeps happening, tell support."), status_code=500)
