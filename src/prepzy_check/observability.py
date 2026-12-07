"""Structured logs, request ids, health probes and Prometheus metrics.

Logs (stdout, one JSON object per line in production; text in development, PREPZY_LOG_FORMAT overrides):
    {"ts": "...", "level": "INFO", "logger": "prepzy.access", "msg": "request", "request_id": "...",
     "method": "POST", "route": "/v1/check", "status": 200, "duration_ms": 41.2}
  * The access record carries the ROUTE TEMPLATE (/v1/guardian/{token}), never the raw path or query string,
    because links carry single-use tokens. uvicorn's own access log is switched off for the same reason.
  * No e-mail address, token, password or working text is logged. The code never passes them to a logger, and
    as a second line of defence every record is scrubbed (e-mail addresses, bearer/JWT/hex tokens, `token=` or
    `code=` query values) before it is written. tests/test_log_privacy.py runs a full student journey and fails
    if any such value reaches a log.
  * Exceptions log the type and the stack (file, line, function), not the exception message.

Probes (no authentication, no secrets in the answer):
    GET /healthz   liveness: the process is up and serving. Never touches the database.
    GET /readyz    readiness: database reachable, schema current, retention task alive. 503 with the failing
                   check named when not ready, so the load balancer stops sending traffic.
Metrics:
    GET /metrics   Prometheus text format, only with `Authorization: Bearer $PREPZY_METRICS_TOKEN`
                   (404 when no token is configured, 401 otherwise). Counters live in the process; run one
                   worker per container and scale by container count, so every scrape sees a whole series.
"""

from __future__ import annotations

import contextvars
import hmac
import json
import logging
import os
import re
import sys
import threading
import time
import traceback
import uuid
from datetime import datetime, timezone

from fastapi import Request
from fastapi.responses import JSONResponse, PlainTextResponse

request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="-")

# ------------------------------------------------------------------------------ scrubbing
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+")
_BEARER = re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=\-]{8,}")
_QUERY_SECRET = re.compile(r"(?i)\b(token|code|key|secret|password|signature|sig|state|preview_id)=([^&\s\"']+)")
_JWT = re.compile(r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}(?:\.[A-Za-z0-9_\-]*)?")
_LONG_TOKEN = re.compile(r"\b[A-Za-z0-9_\-]{32,}\b")
# the one-time links in emails: /reset#tok, /verify#tok, /guardian#tok, /signin#sso/code (and the old /#reset/tok)
_LINK_TOKEN = re.compile(r"(/(?:reset|verify|guardian|signin)#|/#(?:reset|verify|guardian|sso)/)[^\s\"'<>]+")
_STUDENT_TOKEN = re.compile(r"\bs_[0-9a-f]{16}\.\d+\.\d+\.[0-9a-f]+\.[0-9a-f]+\b")


def scrub(text: str) -> str:
    """Remove anything that could identify a student or authenticate a request from a log line."""
    text = _LINK_TOKEN.sub(lambda m: m.group(1) + "[token]", text)
    text = _STUDENT_TOKEN.sub("[token]", text)
    text = _BEARER.sub("Bearer [token]", text)
    text = _JWT.sub("[token]", text)
    text = _QUERY_SECRET.sub(lambda m: f"{m.group(1)}=[redacted]", text)
    text = _EMAIL.sub("[email]", text)
    return _LONG_TOKEN.sub("[token]", text)


# ------------------------------------------------------------------------------ logging
RESERVED = set(logging.LogRecord("", 0, "", 0, "", (), None).__dict__) | {"message", "asctime", "taskName"}


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        out = {"ts": datetime.fromtimestamp(record.created, timezone.utc).isoformat(timespec="milliseconds"),
               "level": record.levelname, "logger": record.name, "msg": scrub(record.getMessage()),
               "request_id": request_id_var.get()}
        for k, v in record.__dict__.items():
            if k not in RESERVED and not k.startswith("_"):
                out[k] = scrub(v) if isinstance(v, str) else v
        if record.exc_info and record.exc_info[0] is not None:
            frames = traceback.extract_tb(record.exc_info[2])[-12:]
            out["exc_type"] = record.exc_info[0].__name__
            out["stack"] = [f"{f.filename.rsplit('/', 1)[-1]}:{f.lineno} {f.name}" for f in frames]
        return json.dumps(out, ensure_ascii=False, default=str)


class TextFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        extras = " ".join(f"{k}={v}" for k, v in record.__dict__.items() if k not in RESERVED and not k.startswith("_"))
        base = (f"{self.formatTime(record, '%H:%M:%S')} {record.levelname:7} {record.name}: "
                f"{record.getMessage()}" + (f" {extras}" if extras else ""))
        if record.exc_info:
            base += "\n" + self.formatException(record.exc_info)
        return base


class ScrubFilter(logging.Filter):
    """Used with the text formatter in production-like runs and by tests: scrub in place."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg, record.args = scrub(record.getMessage()), ()
        return True


def configure_logging(env=None, stream=None) -> None:
    """Install the root handler once. Safe to call repeatedly (it replaces its own handler)."""
    env = env if env is not None else os.environ
    production = env.get("PREPZY_ENV") == "production"
    fmt = (env.get("PREPZY_LOG_FORMAT") or ("json" if production else "text")).lower()
    level = getattr(logging, (env.get("PREPZY_LOG_LEVEL") or "INFO").upper(), logging.INFO)
    root = logging.getLogger()
    for h in list(root.handlers):
        if getattr(h, "_prepzy", False):
            root.removeHandler(h)
    handler = logging.StreamHandler(stream or sys.stdout)
    handler._prepzy = True                                # type: ignore[attr-defined]
    handler.setFormatter(JsonFormatter() if fmt == "json" else TextFormatter())
    root.addHandler(handler)
    root.setLevel(level)
    logging.getLogger("uvicorn.access").disabled = True   # raw paths and queries can carry tokens


# ------------------------------------------------------------------------------ metrics
BUCKETS = (0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0)


def _esc(v: str) -> str:
    return v.replace("\\", "\\\\").replace("\n", "\\n").replace('"', '\\"')


class Metrics:
    """A small, dependency-free Prometheus registry for the handful of series this service needs."""

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.started = time.time()
        self.requests: dict[tuple[str, str, str], int] = {}
        self.hist: dict[str, list[int]] = {}
        self.hist_sum: dict[str, float] = {}
        self.verdicts: dict[str, int] = {}
        self.retention_last_run: float | None = None
        self.retention_failures = 0

    def observe_request(self, method: str, route: str, status: int, seconds: float) -> None:
        with self.lock:
            key = (method, route, str(status))
            self.requests[key] = self.requests.get(key, 0) + 1
            counts = self.hist.setdefault(route, [0] * (len(BUCKETS) + 1))
            for i, b in enumerate(BUCKETS):
                if seconds <= b:
                    counts[i] += 1
            counts[-1] += 1                                # +Inf bucket == count
            self.hist_sum[route] = self.hist_sum.get(route, 0.0) + seconds

    def observe_verdict(self, verdict: str) -> None:
        with self.lock:
            self.verdicts[verdict] = self.verdicts.get(verdict, 0) + 1

    def _decided(self) -> int:
        """Verdicts where the checker either committed or declined to: correct + incorrect + needs_review.
        (confirm_reading and no_answer are input problems, not judgements, so they are not in the rate.)"""
        return sum(self.verdicts.get(v, 0) for v in ("correct", "incorrect", ABSTAIN))

    def abstention_rate(self) -> float | None:
        with self.lock:
            total = self._decided()
            return (self.verdicts.get(ABSTAIN, 0) / total) if total else None

    def render(self, release: str, ready: dict[str, bool]) -> str:
        L: list[str] = []
        with self.lock:
            L += ["# HELP prepzy_build_info Release identity.", "# TYPE prepzy_build_info gauge",
                  f'prepzy_build_info{{release="{_esc(release)}"}} 1',
                  "# HELP prepzy_process_start_time_seconds Process start time.",
                  "# TYPE prepzy_process_start_time_seconds gauge",
                  f"prepzy_process_start_time_seconds {self.started:.0f}",
                  "# HELP prepzy_http_requests_total Requests by method, route template and status.",
                  "# TYPE prepzy_http_requests_total counter"]
            for (m, r, s), n in sorted(self.requests.items()):
                L.append(f'prepzy_http_requests_total{{method="{m}",route="{_esc(r)}",status="{s}"}} {n}')
            L += ["# HELP prepzy_http_request_duration_seconds Request latency by route template.",
                  "# TYPE prepzy_http_request_duration_seconds histogram"]
            for route, counts in sorted(self.hist.items()):
                for b, c in zip(BUCKETS, counts):
                    L.append(f'prepzy_http_request_duration_seconds_bucket{{route="{_esc(route)}",le="{b}"}} {c}')
                L.append(f'prepzy_http_request_duration_seconds_bucket{{route="{_esc(route)}",le="+Inf"}} {counts[-1]}')
                L.append(f'prepzy_http_request_duration_seconds_sum{{route="{_esc(route)}"}} {self.hist_sum[route]:.6f}')
                L.append(f'prepzy_http_request_duration_seconds_count{{route="{_esc(route)}"}} {counts[-1]}')
            L += ["# HELP prepzy_verdicts_total Working-check verdicts returned to students.",
                  "# TYPE prepzy_verdicts_total counter"]
            for v, n in sorted(self.verdicts.items()):
                L.append(f'prepzy_verdicts_total{{verdict="{_esc(v)}"}} {n}')
            total = self._decided()
            L += ["# HELP prepzy_abstention_ratio needs_review ('take another look') / (correct + incorrect + "
                  "needs_review) since start; absent until the first such verdict.",
                  "# TYPE prepzy_abstention_ratio gauge"]
            if total:
                L.append(f"prepzy_abstention_ratio {self.verdicts.get(ABSTAIN, 0) / total:.6f}")
            L += ["# HELP prepzy_ready 1 when a readiness check passes.", "# TYPE prepzy_ready gauge"]
            for name, ok in sorted(ready.items()):
                L.append(f'prepzy_ready{{check="{name}"}} {1 if ok else 0}')
            L += ["# HELP prepzy_retention_last_run_timestamp_seconds Last completed retention purge.",
                  "# TYPE prepzy_retention_last_run_timestamp_seconds gauge"]
            if self.retention_last_run:
                L.append(f"prepzy_retention_last_run_timestamp_seconds {self.retention_last_run:.0f}")
        return "\n".join(L) + "\n"


ABSTAIN = "needs_review"       # the checker declined to judge: the student sees "take another look"
KNOWN_VERDICTS = {"correct", "incorrect", "confirm_reading", "no_answer", ABSTAIN}   # result.py


def normalise_verdict(verdict: str) -> str:
    """A bounded metric label: a known verdict, else "other" (never a free-form string)."""
    v = (verdict or "").strip().lower()
    return v if v in KNOWN_VERDICTS else "other"


METRICS = Metrics()


# ------------------------------------------------------------------------------ middleware
_REQUEST_ID = re.compile(r"^[A-Za-z0-9_\-]{8,64}$")
log_access = logging.getLogger("prepzy.access")
PROBES = {"/healthz", "/readyz", "/metrics"}


class RequestContextMiddleware:
    """Request id (accepted from the proxy when well-formed, else generated), access log, request metrics."""

    def __init__(self, app, metrics: Metrics = METRICS) -> None:
        self.app, self.metrics = app, metrics

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        inbound = next((v.decode("latin-1") for k, v in scope["headers"] if k == b"x-request-id"), "")
        rid = inbound if _REQUEST_ID.match(inbound) else uuid.uuid4().hex
        token = request_id_var.set(rid)
        started = time.perf_counter()
        status = {"code": 500}

        async def wrapped(message):
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
                message = {**message, "headers": [*message.get("headers", []), (b"x-request-id", rid.encode())]}
            await send(message)

        try:
            await self.app(scope, receive, wrapped)
        finally:
            elapsed = time.perf_counter() - started
            route = getattr(scope.get("route"), "path", None) or "unmatched"
            method = scope["method"]
            self.metrics.observe_request(method, route, status["code"], elapsed)
            if scope["path"] not in PROBES:
                log_access.info("request", extra={"method": method, "route": route, "status": status["code"],
                                                  "duration_ms": round(elapsed * 1000, 1)})
            request_id_var.reset(token)


# ------------------------------------------------------------------------------ probes and /metrics
MIGRATION_CACHE_SECONDS = 30


def readiness(app) -> dict[str, bool | str]:
    """Run every readiness check. Values are True, or a short reason string when failing."""
    out: dict[str, bool | str] = {}
    db = getattr(app.state, "student_db", None)
    out["database"] = True if db is not None and db.ping() else "database not reachable"
    if out["database"] is True:
        now = time.monotonic()
        cached = getattr(app.state, "_migrations_ok", None)
        if cached is None or now - cached[0] > MIGRATION_CACHE_SECONDS:
            try:
                from prepzy_check import migrate
                pending = migrate.status(db)["pending"]
                cached = (now, True if not pending else f"pending migrations {pending}")
            except Exception:
                cached = (now, "cannot read schema_migrations")
            app.state._migrations_ok = cached
        out["schema"] = cached[1]
    task = getattr(app.state, "retention_task", None)
    interval = getattr(app.state, "retention_interval", 600)
    if task is None:
        out["retention"] = "retention task not started"
    elif task.done():
        out["retention"] = "retention task has stopped"
    else:
        last = METRICS.retention_last_run
        grace = 3 * interval + 120
        started = getattr(app.state, "retention_started", time.time())
        if (last is None and time.time() - started > grace) or (last is not None and time.time() - last > grace):
            out["retention"] = "retention purge has not completed recently"
        else:
            out["retention"] = True
    return out


def install_routes(app, release: str, env=None) -> None:
    env = env if env is not None else os.environ

    @app.get("/healthz", include_in_schema=False)
    def healthz():
        return JSONResponse({"status": "ok", "release": release}, headers={"Cache-Control": "no-store"})

    @app.get("/readyz", include_in_schema=False)
    def readyz():
        checks = readiness(app)
        ok = all(v is True for v in checks.values())
        body = {"status": "ready" if ok else "not_ready",
                "checks": {k: (True if v is True else {"ok": False, "reason": v}) for k, v in checks.items()}}
        return JSONResponse(body, status_code=200 if ok else 503, headers={"Cache-Control": "no-store"})

    @app.get("/metrics", include_in_schema=False)
    def metrics(request: Request):
        token = (env.get("PREPZY_METRICS_TOKEN") or "").strip()
        if not token:
            return JSONResponse({"detail": "not found", "code": "not_found"}, status_code=404)
        supplied = request.headers.get("authorization", "")
        if not (supplied.startswith("Bearer ") and
                hmac.compare_digest(supplied[7:].encode(), token.encode())):
            return JSONResponse({"detail": "metrics token required", "code": "unauthorized"}, status_code=401,
                                headers={"WWW-Authenticate": 'Bearer realm="metrics"'})
        ready = {k: v is True for k, v in readiness(app).items()}
        return PlainTextResponse(METRICS.render(release, ready), headers={
            "Content-Type": "text/plain; version=0.0.4; charset=utf-8", "Cache-Control": "no-store"})

    from prepzy_check import canary                       # GET /canary, same token as /metrics (backlog section 9)
    canary.install_route(app, env)
