"""AI cost control (roadmap priority 2): pinned models, metered usage, per-student token budgets,
global spend caps with alerts, and the cost-per-feature report.

One place chooses the model and meters every call:

  provider_from_env(env)  the provider named by PREPZY_LLM with the model id in PREPZY_LLM_MODEL. In
                          production the id must be pinned (PINNED RULE below) or start-up refuses.
  MeteredProvider         wraps that provider; create_app() wraps whatever provider it is given, so the
                          study assistant, "ask about this question", the Talk-it-through tutor, the
                          checker (extraction, step judge, photo reading) and English scoring all go
                          through it. For every complete_json / complete_text call it:
                            1. re-checks the consent rule for the attributed student (consent.py; the
                               routes already gate on it, this is defence in depth),
                            2. refuses a model with no price in production (fail closed: never cost 0),
                            3. in ONE transaction checks the global daily and monthly USD caps and the
                               student's daily and monthly token budget for their plan, and claims a
                               reservation row in llm_usage (estimated prompt tokens + max_tokens),
                            4. calls the model and settles the row with the provider's token counts, or
                               with an estimate flagged `estimated=1` when the provider reported none,
                               and a cost in micro-USD computed here from the price table,
                            5. sends one alert per period at PREPZY_AI_ALERT_PCT of a cap and one at 100%.
                          A refused call raises AIRefused (a ProviderError). Every feature already turns a
                          provider failure into its deterministic, code-built answer, so a student over
                          budget, or everyone once a cap is reached, gets that answer instead of an error.

v0.19: which provider and model each feature calls is chosen per call by ai_routing.py (CMS configuration,
docs/48 section 9, with PREPZY_LLM / PREPZY_LLM_MODEL as the fallback); every provider it builds is wrapped here.

PINNED RULE. A model id is pinned when it ends in a release date, as both vendors name immutable
snapshots: `-YYYYMMDD` or `-YYYY-MM-DD` (also `@YYYYMMDD`), the date valid and not in the future, and the
id does not contain `latest`. Accepted: claude-sonnet-4-5-20250929, gpt-4o-2024-08-06. Refused:
claude-sonnet-4-5, gpt-4o, claude-3-5-sonnet-latest, chatgpt-4o-latest. Undated ids are refused even
when a vendor documents them as fixed, because nothing in the id proves it; older four-digit OpenAI
snapshots (gpt-4-0613) are refused for the same reason.

PRICES are USD per million tokens (input, output), which is the same number as micro-USD per token. Cost
of a call = ceil(input_tokens * input_price + output_tokens * output_price) micro-USD (rounded up once per
call). DEFAULT_PRICES holds vendor list prices recorded for this release [CONFIRM against the vendor's
price page before launch]; PREPZY_LLM_PRICES (JSON) adds or overrides entries.

Tables (migration 0007):
  llm_usage        per call, keyed on the student (erasure DELETE, export, retention LLM_USAGE_DAYS).
                   New columns: status (reserved | metered | estimated | legacy), estimated,
                   cost_micro_usd (NULL = no price known, development only), reserved_tokens,
                   reserved_micro_usd.
  ai_spend         per UTC day x feature x provider x model totals, NO student column. Caps and the
                   admin report read it, so an account erasure does not lower the month's spend.
  ai_cost_alerts   one row per (period, level) once its alert was sent: the de-duplication.

Periods are UTC calendar days and months.
"""
from __future__ import annotations

import contextvars
import json
import logging
import math
import os
import time
import re
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_CEILING
from typing import Any, Callable, Iterator

from engine.providers.base import ProviderError

log = logging.getLogger("prepzy.ai_cost")

# ------------------------------------------------------------------------------ settings and defaults
DEFAULT_PRICES: dict[str, tuple[str, str]] = {
    # model id: (input USD / 1M tokens, output USD / 1M tokens). [CONFIRM] list prices before launch.
    "claude-sonnet-4-5-20250929": ("3.00", "15.00"),
    "claude-haiku-4-5-20251001": ("1.00", "5.00"),
    "claude-opus-4-1-20250805": ("15.00", "75.00"),
    "claude-sonnet-4-20250514": ("3.00", "15.00"),
    "claude-3-5-haiku-20241022": ("0.80", "4.00"),
    "gpt-4o-2024-08-06": ("2.50", "10.00"),
    "gpt-4o-mini-2024-07-18": ("0.15", "0.60"),
    "gpt-4.1-2025-04-14": ("2.00", "8.00"),
    "gpt-4.1-mini-2025-04-14": ("0.40", "1.60"),
    # Session 2 (16 Nov 2026): list prices found that day [CONFIRM]; gpt-6-luna has no dated snapshot, so callers
    # record the snapshot each reply reports (family_gen.Client)
    "gpt-5.5-2026-04-23": ("5.00", "30.00"),
    "gpt-5.4-2026-03-05": ("2.50", "15.00"),
    "gpt-6-luna": ("0.10", "0.50"),
    "gpt-5.4-mini-2026-03-17": ("0.75", "4.50"),   # developers.openai.com model page, 16 Nov 2026 [CONFIRM]
}
DEFAULT_BUDGETS = {"free": (40_000, 300_000), "paid": (300_000, 3_000_000)}   # tokens: (daily, monthly)
DEFAULT_DAILY_CAP_USD = "25"
DEFAULT_MONTHLY_CAP_USD = "500"
DEFAULT_ALERT_PCT = "80"
CHARS_PER_TOKEN = 4              # estimate when a provider reports no usage (labelled estimated=1)
IMAGE_TOKENS = 1600              # reservation per image sent (images are resized before sending)
MIN_STUDENTS_FOR_PERCENTILES = 5
FEATURES = ("assistant", "ask_question", "talk_it_through", "check", "photo_check", "english_score",
            "question_generation", "site_chat", "tutor_trial", "other")
BUDGET_ENV = {("free", "daily"): "PREPZY_AI_TOKENS_DAILY_FREE", ("free", "monthly"): "PREPZY_AI_TOKENS_MONTHLY_FREE",
              ("paid", "daily"): "PREPZY_AI_TOKENS_DAILY_PAID", ("paid", "monthly"): "PREPZY_AI_TOKENS_MONTHLY_PAID"}

SCHEMA = [
    "CREATE TABLE IF NOT EXISTS ai_spend (day TEXT NOT NULL, feature TEXT NOT NULL, provider TEXT NOT NULL, "
    "model TEXT NOT NULL, calls INTEGER NOT NULL DEFAULT 0, input_tokens INTEGER NOT NULL DEFAULT 0, "
    "output_tokens INTEGER NOT NULL DEFAULT 0, cost_micro_usd INTEGER NOT NULL DEFAULT 0, "
    "estimated_calls INTEGER NOT NULL DEFAULT 0, unpriced_calls INTEGER NOT NULL DEFAULT 0, "
    "PRIMARY KEY (day, feature, provider, model))",
    "CREATE TABLE IF NOT EXISTS ai_cost_alerts (period TEXT NOT NULL, level TEXT NOT NULL, "
    "spent_micro_usd INTEGER NOT NULL DEFAULT 0, cap_micro_usd INTEGER NOT NULL DEFAULT 0, "
    "sent_at TEXT NOT NULL DEFAULT (datetime('now')), PRIMARY KEY (period, level))",
]

_DATED = re.compile(r"[-@](?:(\d{4})(\d{2})(\d{2})|(\d{4})-(\d{2})-(\d{2}))$")


class AIRefused(ProviderError):
    """The call was not made: consent, an unpriced model, a spend cap or the student's token budget."""

    def __init__(self, reason: str) -> None:
        super().__init__(f"AI call refused: {reason}")
        self.reason = reason


def pinned_problem(model: str | None, today: date | None = None, allow: str | None = None) -> str | None:
    """Why `model` is not a pinned, versioned id, or None when it is (see PINNED RULE)."""
    m = (model or "").strip()
    if not m:
        return "no model id set"
    # Owner opt-in: ids the operator has knowingly accepted although the vendor publishes no dated snapshot
    # (for example gpt-6-luna). Nothing is exempt unless it is named here; the cost is still metered and capped.
    allowed = {x.strip() for x in (os.environ.get("PREPZY_UNPINNED_MODEL_ALLOW", "") if allow is None else allow).split(",") if x.strip()}
    if m in allowed and "latest" not in m.lower():
        return None
    if "latest" in m.lower():
        return f"{m!r} is a floating alias (contains 'latest'); use a dated snapshot id"
    found = _DATED.search(m)
    if not found:
        return (f"{m!r} has no release-date suffix (-YYYYMMDD or -YYYY-MM-DD); undated ids can move to a "
                "new model without notice")
    y, mo, d = [int(x) for x in (found.groups()[:3] if found.group(1) else found.groups()[3:])]
    try:
        stamp = date(y, mo, d)
    except ValueError:
        return f"{m!r} ends in an impossible date"
    if stamp.year < 2020 or stamp > (today or datetime.now(timezone.utc).date()):
        return f"{m!r} ends in a date that is not a past release date"
    return None


def _decimal(text: Any, name: str) -> Decimal:
    try:
        value = Decimal(str(text).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{name}: not a number: {text!r}") from exc
    if not value.is_finite() or value < 0:
        raise ValueError(f"{name}: must be a number >= 0")
    return value


def parse_prices(raw: str | None) -> dict[str, tuple[Decimal, Decimal]]:
    """DEFAULT_PRICES plus PREPZY_LLM_PRICES: {"model": [in, out]} or {"model": {"input": x, "output": y}}."""
    prices = {k: (Decimal(a), Decimal(b)) for k, (a, b) in DEFAULT_PRICES.items()}
    if raw and raw.strip():
        try:
            data = json.loads(raw)
        except ValueError as exc:
            raise ValueError("PREPZY_LLM_PRICES: not valid JSON") from exc
        if not isinstance(data, dict):
            raise ValueError("PREPZY_LLM_PRICES: must be a JSON object keyed by model id")
        for model, v in data.items():
            if isinstance(v, dict):
                pair = (v.get("input"), v.get("output"))
            elif isinstance(v, (list, tuple)) and len(v) == 2:
                pair = tuple(v)
            else:
                raise ValueError(f"PREPZY_LLM_PRICES[{model}]: want [input, output] USD per million tokens")
            if pair[0] is None or pair[1] is None:
                raise ValueError(f"PREPZY_LLM_PRICES[{model}]: input and output are both required")
            prices[str(model)] = (_decimal(pair[0], f"PREPZY_LLM_PRICES[{model}].input"),
                                  _decimal(pair[1], f"PREPZY_LLM_PRICES[{model}].output"))
    return prices


def cost_micro_usd(price: tuple[Decimal, Decimal], input_tokens: int, output_tokens: int) -> int:
    """Micro-USD for one call, rounded up. USD per 1M tokens == micro-USD per token."""
    exact = Decimal(int(input_tokens)) * price[0] + Decimal(int(output_tokens)) * price[1]
    return int(exact.to_integral_value(rounding=ROUND_CEILING))


def estimate_tokens(text: str | None) -> int:
    return math.ceil(len(text or "") / CHARS_PER_TOKEN)


def _usd(micro: int | None) -> float | None:
    return None if micro is None else round(micro / 1_000_000, 6)


@dataclass(frozen=True)
class Settings:
    prices: dict[str, tuple[Decimal, Decimal]]
    budgets: dict[str, tuple[int, int]]
    daily_cap_micro: int
    monthly_cap_micro: int
    alert_pct: Decimal
    alert_email: str


def settings(env) -> Settings:
    """Parse every cost setting; ValueError names the first bad one."""
    get = lambda k, d="": (env.get(k) or d).strip()       # noqa: E731
    budgets: dict[str, tuple[int, int]] = {}
    for plan, (d_default, m_default) in DEFAULT_BUDGETS.items():
        vals = []
        for period, default in (("daily", d_default), ("monthly", m_default)):
            name = BUDGET_ENV[(plan, period)]
            raw = get(name, str(default))
            if not raw.isdigit():
                raise ValueError(f"{name}: must be a whole number of tokens >= 0")
            vals.append(int(raw))
        budgets[plan] = (vals[0], vals[1])
    pct = _decimal(get("PREPZY_AI_ALERT_PCT", DEFAULT_ALERT_PCT), "PREPZY_AI_ALERT_PCT")
    if not Decimal(0) < pct <= Decimal(100):
        raise ValueError("PREPZY_AI_ALERT_PCT: must be above 0 and at most 100")
    micro = lambda name, d: int(_decimal(get(name, d), name) * 1_000_000)   # noqa: E731
    return Settings(prices=parse_prices(env.get("PREPZY_LLM_PRICES")), budgets=budgets,
                    daily_cap_micro=micro("PREPZY_AI_DAILY_CAP_USD", DEFAULT_DAILY_CAP_USD),
                    monthly_cap_micro=micro("PREPZY_AI_MONTHLY_CAP_USD", DEFAULT_MONTHLY_CAP_USD),
                    alert_pct=pct, alert_email=get("PREPZY_ALERT_EMAIL"))


def config_problems(env) -> tuple[list[str], list[str]]:
    """(errors, warnings) for the production start-up check (config.check)."""
    get = lambda k: (env.get(k) or "").strip()             # noqa: E731
    errors: list[str] = []
    warnings: list[str] = []
    st = None
    try:
        st = settings(env)
    except ValueError as exc:
        errors.append(str(exc))
    if get("PREPZY_LLM"):
        model = get("PREPZY_LLM_MODEL")
        if model:
            problem = pinned_problem(model, allow=get("PREPZY_UNPINNED_MODEL_ALLOW"))
            if problem:
                errors.append(f"PREPZY_LLM_MODEL: {problem}")
            elif st is not None and model not in st.prices:
                errors.append(f"PREPZY_LLM_MODEL: no price for {model!r}; add it to PREPZY_LLM_PRICES "
                              "(calls to an unpriced model are refused in production)")
        if not get("PREPZY_ALERT_EMAIL"):
            warnings.append("PREPZY_ALERT_EMAIL not set: AI spend alerts are only logged")
        for name in ("PREPZY_AI_DAILY_CAP_USD", "PREPZY_AI_MONTHLY_CAP_USD"):
            if not get(name):
                warnings.append(f"{name} not set: using the default cap")
    return errors, warnings


def provider_from_env(env=None):
    """The one place the provider and model are chosen (PREPZY_LLM, PREPZY_LLM_MODEL), wrapped for
    metering. None when PREPZY_LLM is unset. A floating model id is refused in production and logged
    as a warning elsewhere."""
    from engine.providers.http import from_env
    env = os.environ if env is None else env
    if not (env.get("PREPZY_LLM") or "").strip():
        return None
    problem = pinned_problem(env.get("PREPZY_LLM_MODEL"), allow=env.get("PREPZY_UNPINNED_MODEL_ALLOW", ""))
    if problem:
        if env.get("PREPZY_ENV") == "production":
            raise ValueError(f"PREPZY_LLM_MODEL: {problem}")
        log.warning("PREPZY_LLM_MODEL is not pinned: %s", problem)
    return MeteredProvider(from_env(dict(env)))


HOLD_SECONDS = 600.0            # a system call's reservation expires if its process dies mid-call


# ------------------------------------------------------------------------------ attribution
@dataclass
class Attribution:
    student: str | None
    feature: str
    plan: str | None = None
    thread: str | None = None
    refused: str | None = None          # set when a call in this scope was refused (the reason)
    calls: int = 0                      # model calls metered in this scope
    cost_micro_usd: int = 0             # their cost (v0.19: generation jobs record it); unpriced calls add 0
    estimated: bool = False             # True when any call in this scope had no provider token counts


_CURRENT: contextvars.ContextVar[Attribution | None] = contextvars.ContextVar("prepzy_ai_attr", default=None)


def current() -> Attribution | None:
    return _CURRENT.get()


# ------------------------------------------------------------------------------ the ledger
class AICost:
    def __init__(self, store, env=None, mailer=None, clock: Callable[[], datetime] | None = None) -> None:
        self.db, self._env, self.mailer = store, env, mailer
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        with self.db.tx() as c:
            for stmt in SCHEMA:
                c.execute(stmt)
        # migration 0023: the model id each response named (absent on a store built without migrations)
        self._resolved = {r["name"] for r in self.db.all("PRAGMA table_info(ai_spend)")} >= {"resolved_models"} and \
            {r["name"] for r in self.db.all("PRAGMA table_info(llm_usage)")} >= {"resolved_model"}

    @property
    def env(self):
        return self._env if self._env is not None else os.environ

    @property
    def production(self) -> bool:
        return self.env.get("PREPZY_ENV") == "production"

    def settings(self) -> Settings:
        return settings(self.env)

    @contextmanager
    def attribute(self, student: str | None, feature: str, plan: str | None = None,
                  thread: str | None = None) -> Iterator[Attribution]:
        """Model calls inside this block are charged to `student` and `feature`."""
        attr = Attribution(student, feature, plan if plan in DEFAULT_BUDGETS else "free", thread)
        token = _CURRENT.set(attr)
        try:
            yield attr
        finally:
            _CURRENT.reset(token)

    # ----------------------------------------------------------- periods
    def _periods(self, now: datetime | None = None) -> dict[str, str]:
        now = (now or self.clock()).astimezone(timezone.utc)
        return {"now": now.strftime("%Y-%m-%d %H:%M:%S"), "day": now.strftime("%Y-%m-%d"),
                "day_ts": now.strftime("%Y-%m-%d 00:00:00"), "month": now.strftime("%Y-%m"),
                "month_day": now.strftime("%Y-%m-01"), "month_ts": now.strftime("%Y-%m-01 00:00:00")}

    @staticmethod
    def _spent(c, since_day: str, since_ts: str) -> int:
        settled = c.execute("SELECT COALESCE(SUM(cost_micro_usd), 0) FROM ai_spend WHERE day >= ?",
                            (since_day,)).fetchone()[0]
        held = c.execute("SELECT COALESCE(SUM(reserved_micro_usd), 0) FROM llm_usage WHERE status = 'reserved' "
                         "AND created >= ?", (since_ts,)).fetchone()[0]
        try:                                             # calls with no student reserve here (migration 0013)
            system = c.execute("SELECT COALESCE(SUM(micro_usd), 0) FROM ai_holds WHERE created >= ? AND expires > ?",
                               (since_ts, time.time())).fetchone()[0]
        except Exception:
            system = 0
        return int(settled or 0) + int(held or 0) + int(system or 0)

    @staticmethod
    def _tokens_used(c, student: str, since_ts: str) -> int:
        row = c.execute("SELECT COALESCE(SUM(CASE WHEN status = 'reserved' THEN reserved_tokens ELSE total_tokens END), 0) "
                        "FROM llm_usage WHERE student = ? AND created >= ?", (student, since_ts)).fetchone()
        return int(row[0] or 0)

    # ----------------------------------------------------------- one metered call
    def run(self, provider: "MeteredProvider", method: str, kw: dict[str, Any]):
        attr = current() or Attribution(None, "other")
        model = str(provider.model or "")
        pname = str(getattr(provider, "name", "") or "unknown")
        try:
            st = self.settings()
        except ValueError as exc:
            log.error("AI cost settings invalid, model call refused: %s", exc)
            return self._refuse(attr, "config")
        if attr.student:
            from prepzy_check import consent
            if consent.student_status(self.db, attr.student) != consent.ALLOWED:
                return self._refuse(attr, "consent")
        price = st.prices.get(model)
        if price is None and self.production:
            log.error("model call refused: no price for model %r (add it to PREPZY_LLM_PRICES)", model)
            return self._refuse(attr, "unpriced_model")
        est_in = (estimate_tokens(kw.get("system")) + estimate_tokens(kw.get("prompt"))
                  + IMAGE_TOKENS * len(kw.get("images") or []))
        max_out = int(kw.get("max_tokens") or (2000 if method == "complete_json" else 800))
        hold_tokens = est_in + max_out
        hold_micro = cost_micro_usd(price, est_in, max_out) if price else 0
        p = self._periods()
        refusal, row_id = None, None
        with self.db.tx() as c:
            if self._spent(c, p["day"], p["day_ts"]) + hold_micro > st.daily_cap_micro:
                refusal = "spend_cap_daily"
            elif self._spent(c, p["month_day"], p["month_ts"]) + hold_micro > st.monthly_cap_micro:
                refusal = "spend_cap_monthly"
            elif attr.student:
                daily, monthly = st.budgets[attr.plan or "free"]
                if self._tokens_used(c, attr.student, p["day_ts"]) + hold_tokens > daily:
                    refusal = "budget_daily"
                elif self._tokens_used(c, attr.student, p["month_ts"]) + hold_tokens > monthly:
                    refusal = "budget_monthly"
            if refusal is None and attr.student:
                row_id = c.execute(
                    "INSERT INTO llm_usage(student, thread_id, feature, provider, model, status, reserved_tokens, "
                    "reserved_micro_usd, created) VALUES (?,?,?,?,?,?,?,?,?)",
                    (attr.student, attr.thread, attr.feature, pname, model, "reserved", hold_tokens, hold_micro,
                     p["now"])).lastrowid
            hold_id = None
            if refusal is None and not attr.student and hold_micro:
                # no student row to carry the reservation: hold the cost against the global caps so
                # concurrent system calls cannot pass the cap together (expires if the process dies)
                hold_id = c.execute("INSERT INTO ai_holds(feature, micro_usd, created, expires) VALUES (?,?,?,?)",
                                    (attr.feature, hold_micro, p["now"], time.time() + HOLD_SECONDS)).lastrowid
        if refusal:
            if refusal.startswith("spend_cap"):
                self.check_alerts(force="day" if refusal.endswith("daily") else "month")
            return self._refuse(attr, refusal)
        try:
            response = getattr(provider.inner, method)(**kw)
        except Exception as exc:
            # The provider answered but its reply could not be parsed (no / invalid JSON, truncated): the vendor bills
            # it, so the cost is recorded, estimated at the full reservation (pilot smoke test, finding 11). Any other
            # failure (network, refusal, timeout) did not use the budget.
            if re.search(r"JSON|not a JSON object|truncat", str(exc)):
                self.record(attr, pname, model, est_in, max_out, estimated=True, price=price, row_id=row_id,
                            day=p["day"])
            elif row_id is not None:
                with self.db.tx() as c:
                    c.execute("DELETE FROM llm_usage WHERE id = ? AND status = 'reserved'", (row_id,))
            raise
        finally:
            if hold_id is not None:                      # settled into ai_spend by record() below, or failed
                with self.db.tx() as c:
                    c.execute("DELETE FROM ai_holds WHERE id = ?", (hold_id,))
        usage = getattr(response, "usage", None)
        tin = int(getattr(usage, "input_tokens", 0) or 0)
        tout = int(getattr(usage, "output_tokens", 0) or 0)
        estimated = tin == 0 and tout == 0
        if estimated:
            raw = getattr(response, "raw_text", "") or json.dumps(getattr(response, "payload", {}) or {}, default=str)
            tin, tout = est_in, estimate_tokens(raw)
        resolved = str(getattr(usage, "resolved_model", "") or "").strip() or None
        self.record(attr, pname, model, tin, tout, estimated=estimated, price=price, row_id=row_id, day=p["day"],
                    resolved_model=resolved)
        return response

    def _refuse(self, attr: Attribution, reason: str):
        attr.refused = reason
        log.info("AI call refused: feature=%s reason=%s", attr.feature, reason)
        raise AIRefused(reason)

    def record(self, attr: Attribution, provider: str, model: str, tin: int, tout: int, *, estimated: bool,
               price: tuple[Decimal, Decimal] | None | bool = False, row_id: int | None = None,
               day: str | None = None, resolved_model: str | None = None) -> int | None:
        """Settle one call: the student's llm_usage row and the student-free daily aggregate.
        `price=False` looks the model up in the price table. Returns the cost (None when unpriced).
        `resolved_model` is the model id the response named (Round 4: an undated alias must record what
        answered); it is kept per call in llm_usage and as a set per day x feature x model in ai_spend."""
        resolved_model = (str(resolved_model).replace(",", " ").strip()[:200] or None) if resolved_model else None
        if price is False:
            try:
                price = self.settings().prices.get(model)
            except ValueError:
                price = None
        cost = cost_micro_usd(price, tin, tout) if price else None
        p = self._periods()
        day = day or p["day"]
        status = "estimated" if estimated else "metered"
        usage_id = row_id
        with self.db.tx() as c:
            if row_id is not None:
                c.execute("UPDATE llm_usage SET provider=?, model=?, input_tokens=?, output_tokens=?, total_tokens=?, "
                          "cost_micro_usd=?, estimated=?, status=? WHERE id=?",
                          (provider, model, tin, tout, tin + tout, cost, int(estimated), status, row_id))
            elif attr.student:
                usage_id = c.execute("INSERT INTO llm_usage(student, thread_id, feature, provider, model, input_tokens, "
                          "output_tokens, total_tokens, cost_micro_usd, estimated, status, created) "
                          "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                          (attr.student, attr.thread, attr.feature, provider, model, tin, tout, tin + tout, cost,
                           int(estimated), status, p["now"])).lastrowid
            c.execute("INSERT INTO ai_spend(day, feature, provider, model, calls, input_tokens, output_tokens, "
                      "cost_micro_usd, estimated_calls, unpriced_calls) VALUES (?,?,?,?,1,?,?,?,?,?) "
                      "ON CONFLICT(day, feature, provider, model) DO UPDATE SET calls = ai_spend.calls + 1, "
                      "input_tokens = ai_spend.input_tokens + excluded.input_tokens, "
                      "output_tokens = ai_spend.output_tokens + excluded.output_tokens, "
                      "cost_micro_usd = ai_spend.cost_micro_usd + excluded.cost_micro_usd, "
                      "estimated_calls = ai_spend.estimated_calls + excluded.estimated_calls, "
                      "unpriced_calls = ai_spend.unpriced_calls + excluded.unpriced_calls",
                      (day, attr.feature, provider, model, tin, tout, cost or 0, int(estimated), int(cost is None)))
            if resolved_model and self._resolved:
                if usage_id is not None:
                    c.execute("UPDATE llm_usage SET resolved_model=? WHERE id=?", (resolved_model, usage_id))
                key = (day, attr.feature, provider, model)
                row = c.execute("SELECT resolved_models FROM ai_spend WHERE day=? AND feature=? AND provider=? "
                                "AND model=?", key).fetchone()
                seen = [x for x in str((row[0] if row else "") or "").split(",") if x]
                if resolved_model not in seen:
                    c.execute("UPDATE ai_spend SET resolved_models=? WHERE day=? AND feature=? AND provider=? "
                              "AND model=?", (",".join(seen + [resolved_model]), *key))
        attr.calls += 1
        attr.cost_micro_usd += cost or 0
        attr.estimated = attr.estimated or estimated
        self.check_alerts()
        return cost

    # ----------------------------------------------------------- caps and alerts
    def cap_status(self) -> dict[str, Any]:
        st, p = self.settings(), self._periods()
        with self.db.tx() as c:
            day = self._spent(c, p["day"], p["day_ts"])
            month = self._spent(c, p["month_day"], p["month_ts"])
        out: dict[str, Any] = {"alert_pct": float(st.alert_pct)}
        for name, spent, cap, period in (("daily", day, st.daily_cap_micro, p["day"]),
                                         ("monthly", month, st.monthly_cap_micro, p["month"])):
            pct = (100.0 * spent / cap) if cap else 100.0
            state = "reached" if spent >= cap else "alert" if pct >= float(st.alert_pct) else "ok"
            out[name] = {"period": period, "cap_usd": _usd(cap), "spent_usd": _usd(spent),
                         "used_pct": round(pct, 1), "state": state}
        out["paused"] = out["daily"]["state"] == "reached" or out["monthly"]["state"] == "reached"
        return out

    def check_alerts(self, force: str | None = None) -> list[tuple[str, str]]:
        """Send at most one alert per (period, level): `alert` at the threshold, `cap` at 100%. `force`
        ('day'/'month') records the cap level for a period whose cap refused a call. Never raises."""
        sent: list[tuple[str, str]] = []
        try:
            st, p = self.settings(), self._periods()
            for scope, key, since_day, since_ts, cap in (
                    ("day", "day:" + p["day"], p["day"], p["day_ts"], st.daily_cap_micro),
                    ("month", "month:" + p["month"], p["month_day"], p["month_ts"], st.monthly_cap_micro)):
                spent = self._spent_now(since_day, since_ts)
                levels = []
                if spent >= cap or force == scope:
                    levels.append("cap")
                if spent * 100 >= cap * st.alert_pct or "cap" in levels:
                    levels.append("alert")
                new = []
                for level in levels:
                    with self.db.tx() as c:
                        n = c.execute("INSERT OR IGNORE INTO ai_cost_alerts(period, level, spent_micro_usd, "
                                      "cap_micro_usd, sent_at) VALUES (?,?,?,?,?)",
                                      (key, level, spent, cap, p["now"])).rowcount
                    if n == 1:
                        new.append(level)
                if new:
                    level = "cap" if "cap" in new else "alert"
                    self._send_alert(scope, key, level, spent, cap, st)
                    sent.append((key, level))
        except Exception:
            log.exception("AI spend alert check failed")
        return sent

    def _spent_now(self, since_day: str, since_ts: str) -> int:
        with self.db.tx() as c:
            return self._spent(c, since_day, since_ts)

    def _send_alert(self, scope: str, key: str, level: str, spent: int, cap: int, st: Settings) -> None:
        pct = (100.0 * spent / cap) if cap else 100.0
        label = "daily" if scope == "day" else "monthly"
        if level == "cap":
            subject = f"Prepzy AI spend: {label} cap reached ({key})"
            action = ("AI answers are paused for every student until the period ends or the cap is raised "
                      f"(PREPZY_AI_{label.upper()}_CAP_USD). Students get the code-built answers meanwhile.")
            log.error("AI spend cap reached: period=%s spent_usd=%.4f cap_usd=%.2f", key, spent / 1e6, cap / 1e6)
        else:
            subject = f"Prepzy AI spend: {label} spend at {pct:.0f}% of the cap ({key})"
            action = (f"At 100% every AI feature falls back to code-built answers. Raise "
                      f"PREPZY_AI_{label.upper()}_CAP_USD if this spend is expected.")
            log.warning("AI spend alert: period=%s spent_usd=%.4f cap_usd=%.2f pct=%.1f", key, spent / 1e6,
                        cap / 1e6, pct)
        body = (f"{label.capitalize()} AI spend: ${spent / 1e6:,.2f} of a ${cap / 1e6:,.2f} cap ({pct:.1f}%), "
                f"period {key} (UTC).\n\n{action}\n\nDetails: GET /v1/admin/ai-cost with the admin token.\n"
                "This alert is sent once per period and level.")
        if st.alert_email and self.mailer is not None:
            try:
                self.mailer.send(st.alert_email, subject, body, kind="ops_alert")
            except Exception:
                log.exception("AI spend alert e-mail failed")

    # ----------------------------------------------------------- what a student sees
    def budget_status(self, student: str, plan: str) -> dict[str, Any]:
        plan = plan if plan in DEFAULT_BUDGETS else "free"
        st, p = self.settings(), self._periods()
        daily, monthly = st.budgets[plan]
        with self.db.tx() as c:
            used_d = self._tokens_used(c, student, p["day_ts"])
            used_m = self._tokens_used(c, student, p["month_ts"])
        now = self.clock().astimezone(timezone.utc)
        tomorrow = (now + timedelta(days=1)).strftime("%Y-%m-%dT00:00:00Z")
        nxt = (now.replace(day=28) + timedelta(days=4)).strftime("%Y-%m-01T00:00:00Z")
        return {"plan": plan, "daily_tokens": daily, "daily_used": used_d, "daily_remaining": max(0, daily - used_d),
                "monthly_tokens": monthly, "monthly_used": used_m, "monthly_remaining": max(0, monthly - used_m),
                "daily_resets_at": tomorrow, "monthly_resets_at": nxt,
                "paused": self.cap_status()["paused"]}

    # ----------------------------------------------------------- the admin report (no student ids)
    def report(self) -> dict[str, Any]:
        st = self.settings()
        now = self.clock().astimezone(timezone.utc)
        p = self._periods(now)
        last30 = (now - timedelta(days=29)).strftime("%Y-%m-%d")
        periods = {"today": p["day"], "this_month": p["month_day"], "last_30_days": last30}
        out: dict[str, Any] = {"generated_at": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "currency": "USD",
                               "timezone": "UTC", "periods": {}}
        for name, since in periods.items():
            rows = self.db.all("SELECT feature, provider, model, SUM(calls) calls, SUM(input_tokens) tin, "
                               "SUM(output_tokens) tout, SUM(cost_micro_usd) cost, SUM(estimated_calls) est, "
                               "SUM(unpriced_calls) unp FROM ai_spend WHERE day >= ? "
                               "GROUP BY feature, provider, model", (since,))
            out["periods"][name] = {"from": since, **_rollup(rows)}
        out["caps"] = self.cap_status()
        out["per_student_cost"] = self._per_student(last30 + " 00:00:00")
        model = (self.env.get("PREPZY_LLM_MODEL") or "").strip()
        out["model"] = {"provider": (self.env.get("PREPZY_LLM") or "").strip() or None, "model": model or None,
                        "pinned": model != "" and pinned_problem(model) is None,
                        "priced": model in st.prices}
        out["prices_usd_per_million_tokens"] = {k: {"input": float(a), "output": float(b)}
                                                for k, (a, b) in sorted(st.prices.items())}
        out["budgets_tokens"] = {k: {"daily": d, "monthly": m} for k, (d, m) in st.budgets.items()}
        out["notes"] = ("Costs are computed by code from the price table, rounded up per call. "
                        "estimated_calls had no provider token counts; their tokens are estimates "
                        f"({CHARS_PER_TOKEN} characters per token). unpriced_calls cost is unknown, not zero.")
        return out

    def _per_student(self, since_ts: str) -> dict[str, Any]:
        active: set[str] = set()
        for sql in ("SELECT DISTINCT student FROM attempts WHERE at >= ?",
                    "SELECT DISTINCT student FROM assistant_messages WHERE created >= ?",
                    "SELECT DISTINCT student FROM llm_usage WHERE created >= ?"):
            try:
                active |= {r[0] for r in self.db.all(sql, (since_ts,))}
            except Exception:                          # a table this deployment does not have
                continue
        costs = {r[0]: int(r[1] or 0) for r in self.db.all(
            "SELECT student, SUM(cost_micro_usd) FROM llm_usage WHERE created >= ? AND status <> 'reserved' "
            "GROUP BY student", (since_ts,))}
        values = sorted(costs.get(s, 0) for s in active)
        out: dict[str, Any] = {"window": "last_30_days", "active_students": len(values),
                               "students_with_ai_calls": sum(1 for s in active if s in costs),
                               "definition": "active = answered a question, chatted or used an AI feature in the "
                                             "window; students without AI calls count as 0"}
        if len(values) < MIN_STUDENTS_FOR_PERCENTILES:
            out.update({"p50_usd": None, "p90_usd": None, "p99_usd": None, "mean_usd": None,
                        "suppressed": f"fewer than {MIN_STUDENTS_FOR_PERCENTILES} active students"})
            return out
        out.update({f"p{q}_usd": _usd(_percentile(values, q)) for q in (50, 90, 99)})
        out["mean_usd"] = _usd(round(sum(values) / len(values)))
        return out


def _percentile(values: list[int], q: int) -> int:
    """Nearest-rank percentile of sorted values."""
    rank = max(1, math.ceil(q / 100 * len(values)))
    return values[rank - 1]


def _rollup(rows) -> dict[str, Any]:
    feats: dict[str, dict[str, int]] = {}
    models: dict[tuple[str, str], dict[str, int]] = {}
    total = {"calls": 0, "input_tokens": 0, "output_tokens": 0, "cost_micro_usd": 0, "estimated_calls": 0,
             "unpriced_calls": 0}
    for r in rows:
        vals = {"calls": int(r["calls"] or 0), "input_tokens": int(r["tin"] or 0), "output_tokens": int(r["tout"] or 0),
                "cost_micro_usd": int(r["cost"] or 0), "estimated_calls": int(r["est"] or 0),
                "unpriced_calls": int(r["unp"] or 0)}
        for bucket in (feats.setdefault(r["feature"], dict.fromkeys(total, 0)),
                       models.setdefault((r["provider"], r["model"]), dict.fromkeys(total, 0)), total):
            for k, v in vals.items():
                bucket[k] += v

    def shape(d: dict[str, int]) -> dict[str, Any]:
        return {**d, "cost_usd": _usd(d["cost_micro_usd"])}
    return {**shape(total),
            "by_feature": [{"feature": f, **shape(v)} for f, v in sorted(feats.items(), key=lambda x: -x[1]["cost_micro_usd"])],
            "by_model": [{"provider": pv, "model": m, **shape(v)}
                         for (pv, m), v in sorted(models.items(), key=lambda x: -x[1]["cost_micro_usd"])]}


# ------------------------------------------------------------------------------ the provider wrapper
class MeteredProvider:
    """Transparent wrapper: same methods and attributes as the provider it wraps, every call metered.
    Unbound (no ledger yet), calls pass straight through outside production and are refused in it."""

    def __init__(self, inner, ledger: AICost | None = None) -> None:
        self.__dict__["inner"] = inner
        self.ledger = ledger
        self.name = getattr(inner, "name", "unknown")
        # only the methods the provider really has (Assistant.ai_available tests for complete_text)
        if hasattr(inner, "complete_json"):
            self.complete_json = lambda **kw: self._call("complete_json", kw)
        if hasattr(inner, "complete_text"):
            self.complete_text = lambda **kw: self._call("complete_text", kw)

    @property
    def model(self):
        return getattr(self.inner, "model", None)

    def __getattr__(self, name: str):
        inner = self.__dict__.get("inner")
        if inner is None:                               # during copy/unpickle, before __init__ ran
            raise AttributeError(name)
        return getattr(inner, name)

    def bind(self, ledger: AICost) -> "MeteredProvider":
        self.ledger = ledger
        return self

    def _call(self, method: str, kw: dict[str, Any]):
        if self.ledger is None:
            if os.environ.get("PREPZY_ENV") == "production":
                raise AIRefused("unmetered")
            return getattr(self.inner, method)(**kw)
        return self.ledger.run(self, method, kw)


def metered(provider, ledger: AICost):
    """`provider` wrapped and bound to `ledger` (an already wrapped one is bound, not wrapped twice)."""
    if provider is None:
        return None
    if isinstance(provider, MeteredProvider):
        return provider.bind(ledger)
    return MeteredProvider(provider, ledger)


# ------------------------------------------------------------------------------ admin route
def build_ai_cost_router(ledger: AICost, env: dict | None = None):
    import hmac

    from fastapi import APIRouter, Header, HTTPException

    r = APIRouter()
    environ = env if env is not None else os.environ

    @r.get("/v1/admin/ai-cost")
    def admin_ai_cost(x_admin_token: str | None = Header(default=None)) -> dict:
        expected = (environ.get("PREPZY_ADMIN_TOKEN") or "").strip()
        if not expected:
            raise HTTPException(status_code=404, detail="not found")
        if not x_admin_token or not hmac.compare_digest(x_admin_token.encode(), expected.encode()):
            raise HTTPException(status_code=401, detail="admin token required")
        return ledger.report()

    return r
