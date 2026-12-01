"""Configurable usage limits (v0.20): the daily allowances of each plan and the question-generation caps.

Three layers, the first that has a value wins:

1. **CMS override.** An admin sets a value on the CMS page "Usage limits" (`PUT /v1/cms/limits`). It is stored
   as JSON in `cms_meta` under `usage_limits`, read at most every 5 seconds by every process, and audited.
2. **Profile.** `PREPZY_LIMITS_PROFILE`:
   - `standard`: the published limits (billing.FREE_LIMITS / PAID_LIMITS and the generation ceilings).
   - `local`: generous limits for a developer machine or a demo.
   - `auto` (the default): `local` for a request that comes from this machine (a loopback address) while
     `PREPZY_ENV` is not `production`; `standard` for everything else. So `uvicorn` on localhost is not
     capped at 15 questions a day, and a deployed server never is uncapped by accident.
3. **Default.** The constants in billing.py and ai_routing.py, which the terms and the pricing page quote.

Limits only decide HOW MANY times a feature may be used. They do not touch the AI spend caps (ai_cost.py),
the consent gate or the two-person rule for content.
"""

from __future__ import annotations

import contextvars
import json
import os
import threading
import time
from typing import Any

META_KEY = "usage_limits"
REFRESH_SECONDS = 5.0
PLANS = ("free", "paid")
KINDS = ("practice", "check", "section", "tutor", "remediation", "assistant")
KIND_LABELS = {"practice": "Practice questions", "check": "Working checks (typed or photo)",
               "remediation": "Fix my mistakes answers (separate from practice)",
               "section": "Timed sections and mock exams", "tutor": "AI tutor messages",
               "assistant": "Ask Prepzy messages"}
GENERATION_KEYS = ("max_items_per_run", "daily_item_cap")
GENERATION_LABELS = {"max_items_per_run": "Questions per generation run",
                     "daily_item_cap": "Generated questions per route per day"}
UNLIMITED = 1_000_000                 # what "no limit" is stored as; the screens show it as "Unlimited"
MAX_VALUE = UNLIMITED
PROFILES = ("auto", "standard", "local")

LOCAL_PLAN = {"practice": UNLIMITED, "check": UNLIMITED, "section": UNLIMITED, "tutor": UNLIMITED,
              "remediation": UNLIMITED, "assistant": UNLIMITED}
LOCAL_GENERATION = {"max_items_per_run": 50, "daily_item_cap": 5000}
STANDARD_GENERATION_CEILING = {"max_items_per_run": 50, "daily_item_cap": 1000}

# True while the current request came from this machine; set by the middleware in api.py
_loopback: contextvars.ContextVar[bool] = contextvars.ContextVar("prepzy_loopback", default=False)
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})


def mark_request(client_host: str | None) -> contextvars.Token:
    """Called once per request with the socket's peer address (never a forwarded header)."""
    return _loopback.set((client_host or "") in LOOPBACK_HOSTS)


def reset_request(token: contextvars.Token) -> None:
    _loopback.reset(token)


class LimitsError(ValueError):
    pass


def _standard_plans() -> dict[str, dict[str, int]]:
    from prepzy_check.billing import FREE_LIMITS, PAID_LIMITS       # late: billing imports this module
    return {"free": dict(FREE_LIMITS), "paid": dict(PAID_LIMITS)}


class UsageLimits:
    """Effective limits for this process. Cheap to call on every request (one cached read of cms_meta)."""

    def __init__(self, store, env: dict[str, str] | None = None) -> None:
        self.db = store
        self.env = os.environ if env is None else env
        self._lock = threading.Lock()
        self._cached: dict[str, Any] = {}
        self._read_at = 0.0

    # ------------------------------------------------------------------ profile
    def configured_profile(self) -> str:
        p = (self.env.get("PREPZY_LIMITS_PROFILE") or "auto").strip().lower()
        return p if p in PROFILES else "auto"

    def profile(self) -> str:
        """`standard` or `local` for the current request."""
        p = self.configured_profile()
        if p != "auto":
            return p
        if (self.env.get("PREPZY_ENV") or "") == "production":
            return "standard"
        return "local" if _loopback.get() else "standard"

    # ------------------------------------------------------------------ overrides
    def overrides(self, *, force: bool = False) -> dict[str, Any]:
        now = time.monotonic()
        with self._lock:
            if not force and self._read_at and now - self._read_at < REFRESH_SECONDS:
                return self._cached
        try:
            row = self.db.one("SELECT value FROM cms_meta WHERE key=?", (META_KEY,))
            data = json.loads(row["value"]) if row and row["value"] else {}
        except Exception:                                   # noqa: BLE001 - no CMS tables or bad JSON: no override
            data = {}
        if not isinstance(data, dict):
            data = {}
        with self._lock:
            self._cached, self._read_at = data, now
        return data

    # ------------------------------------------------------------------ effective values
    def plan(self, plan: str) -> dict[str, int]:
        """Daily allowances for `free` or `paid`."""
        plan = "paid" if plan == "paid" else "free"
        base = dict(LOCAL_PLAN) if self.profile() == "local" else _standard_plans()[plan]
        over = self.overrides().get(plan)
        if isinstance(over, dict):
            for k in KINDS:
                v = over.get(k)
                if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= MAX_VALUE:
                    base[k] = v
        return base

    def generation(self, max_items_per_run: int, daily_item_cap: int) -> tuple[int, int]:
        """The caps one generation run obeys, given the values on its route. An override or the local
        profile can only RAISE a route's caps; lowering one is done on the route itself."""
        got = {"max_items_per_run": int(max_items_per_run), "daily_item_cap": int(daily_item_cap)}
        lift = dict(LOCAL_GENERATION) if self.profile() == "local" else {}
        over = self.overrides().get("generation")
        if isinstance(over, dict):
            for k in GENERATION_KEYS:
                v = over.get(k)
                if isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= MAX_VALUE:
                    lift[k] = v
        for k, v in lift.items():
            got[k] = max(got[k], v)
        return got["max_items_per_run"], got["daily_item_cap"]

    # ------------------------------------------------------------------ CMS view and update
    def view(self) -> dict[str, Any]:
        over = self.overrides(force=True)
        std = _standard_plans()
        prof = self.profile()
        plans = {}
        for p in PLANS:
            eff = self.plan(p)
            po = over.get(p) if isinstance(over.get(p), dict) else {}
            plans[p] = [{"kind": k, "label": KIND_LABELS[k], "standard": std[p][k], "effective": eff[k],
                         "override": po.get(k) if isinstance(po.get(k), int) else None,
                         "unlimited": eff[k] >= UNLIMITED} for k in KINDS]
        go = over.get("generation") if isinstance(over.get("generation"), dict) else {}
        from prepzy_check.ai_routing import DEFAULT_DAILY_ITEM_CAP, DEFAULT_MAX_ITEMS_PER_RUN
        route_default = {"max_items_per_run": DEFAULT_MAX_ITEMS_PER_RUN, "daily_item_cap": DEFAULT_DAILY_ITEM_CAP}
        eff_gen = dict(zip(GENERATION_KEYS, self.generation(DEFAULT_MAX_ITEMS_PER_RUN, DEFAULT_DAILY_ITEM_CAP)))
        gen = [{"key": k, "label": GENERATION_LABELS[k], "standard": route_default[k], "effective": eff_gen[k],
                "override": go.get(k) if isinstance(go.get(k), int) else None} for k in GENERATION_KEYS]
        return {"profile": prof, "configured_profile": self.configured_profile(),
                "production": (self.env.get("PREPZY_ENV") or "") == "production",
                "unlimited_value": UNLIMITED, "plans": plans, "generation": gen,
                "updated": over.get("updated"), "updated_by": over.get("updated_by"),
                "note": "An override applies to every student on this server within 5 seconds. Leave a field "
                        "empty to follow the profile. The AI spend caps are separate (PREPZY_AI_DAILY_CAP_USD)."}

    def update(self, body: Any, staff_id: str) -> dict[str, Any]:
        """Replace the overrides. `body` is {"free": {kind: n|null}, "paid": {...}, "generation": {...}};
        null or a missing key removes that override; the string "unlimited" stores UNLIMITED."""
        if not isinstance(body, dict):
            raise LimitsError("the body must be a JSON object")
        unknown = set(body) - {"free", "paid", "generation"}
        if unknown:
            raise LimitsError(f"unknown section: {', '.join(sorted(unknown))}")
        clean: dict[str, Any] = {}
        for section, keys, lo in (("free", KINDS, 0), ("paid", KINDS, 0), ("generation", GENERATION_KEYS, 1)):
            raw = body.get(section)
            if raw is None:
                continue
            if not isinstance(raw, dict):
                raise LimitsError(f"{section} must be an object")
            bad = set(raw) - set(keys)
            if bad:
                raise LimitsError(f"{section}: unknown limit {', '.join(sorted(bad))}")
            out = {}
            for k, v in raw.items():
                if v is None or v == "":
                    continue
                if isinstance(v, str) and v.strip().lower() == "unlimited":
                    v = UNLIMITED
                if isinstance(v, bool) or not isinstance(v, int) or not lo <= v <= MAX_VALUE:
                    raise LimitsError(f"{section}.{k} must be a whole number from {lo} to {MAX_VALUE}, "
                                      "\"unlimited\" or null")
                out[k] = v
            if out:
                clean[section] = out
        clean["updated"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        clean["updated_by"] = staff_id
        with self.db.tx() as c:
            c.execute("INSERT INTO cms_meta(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET "
                      "value=excluded.value", (META_KEY, json.dumps(clean, sort_keys=True)))
        self.overrides(force=True)
        return self.view()
