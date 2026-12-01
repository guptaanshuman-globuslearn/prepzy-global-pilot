"""AI configuration and routing (docs/48 section 9): which provider and model each AI feature uses.

The CMS admin chooses, per feature, a provider and a pinned model (or the on-device `browser`, or `off`).
Every model call resolves its feature here AT CALL TIME, so a change made in the CMS takes effect in
every app process within REFRESH_SECONDS, without a restart.

  resolve(feature, cartridge=None, content_area=None, skill=None) -> Resolution
        (provider, model, params, enabled) plus where it came from (`source`):
          route  a question-generation route (most specific of cartridge | content_area | skill wins)
          cms    a feature row saved from the CMS (table ai_feature_config)
          env    no row: the environment decides, exactly as in v0.18 (PREPZY_LLM, PREPZY_LLM_MODEL), and
                 the provider object the app was started with is used unchanged. tts and stt: `browser`.

  RoutedProvider(routing, feature, default)
        what each feature holds instead of the raw provider. Per call it resolves the feature and sends the
        call to: the start-up provider (source env), or a provider built lazily for (provider, model,
        temperature) and wrapped in ai_cost.MeteredProvider, so budgets, caps, the consent re-check, cost
        recording (llm_usage and ai_spend record the model actually called) and fail-closed refusals work
        exactly as in v0.18. A feature that is `off` or disabled raises ai_cost.AIRefused("feature_off"),
        which every feature already turns into its code-built answer.

  Master switch. The routed providers are installed when the app starts with a model provider (PREPZY_LLM
  set, or one passed to create_app). The CMS then chooses among the providers whose API key is configured.
  Without PREPZY_LLM the app runs keyless as before and the CMS rows are stored but not used until restart.

Validation of a choice (PUT, 422 otherwise): the provider is known and, for anthropic/openai, its API key is
set in the environment (keys are never stored or shown: the catalog says key_configured yes/no); the model is
pinned (ai_cost.pinned_problem), has a price (ai_cost price table incl. PREPZY_LLM_PRICES) and is in the
catalog with the capability the feature needs (chat, vision, tts, stt; PREPZY_AI_CATALOG extends it).

Speech (tts, stt). Today the app speaks and listens ON THE DEVICE (Web Speech API in web/app.html; the IELTS
and TOEFL speaking pages promise that Prepzy never receives audio). The default stays `browser`. Server speech
is NOT enabled in this release: choosing a server provider for tts or stt is refused (422) and no student
speech endpoint exists, so no audio can leave the device. The catalog lists the speech models so the screen
can show them.

Question generation (`generate`): see the function. Generated items only ever become DRAFT revisions through
cms_content (two-person review and approval as for any other draft).
"""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable

from engine.providers.base import ProviderError
from prepzy_check import ai_cost

log = logging.getLogger("prepzy.ai_routing")

VERSION_KEY = "ai_config_version"          # in cms_meta, bumped on every change
REFRESH_SECONDS = 5.0
CAPABILITIES = ("chat", "vision", "tts", "stt")
SERVER_PROVIDERS = ("anthropic", "openai")
PROVIDERS: dict[str, dict[str, Any]] = {
    "anthropic": {"label": "Anthropic", "key_env": "ANTHROPIC_API_KEY"},
    "openai": {"label": "OpenAI", "key_env": "OPENAI_API_KEY"},
    "browser": {"label": "On the device (browser)", "key_env": None, "capabilities": ["tts", "stt"]},
    "off": {"label": "Off (code-built answers only)", "key_env": None, "capabilities": []},
}
KIND_NEEDS: dict[str, tuple[str, ...]] = {"llm": ("chat",), "vision": ("chat", "vision"), "tts": ("tts",),
                                          "stt": ("stt",), "generation": ("chat",)}
SPEECH_KINDS = ("tts", "stt")
SERVER_SPEECH_ENABLED = False              # see the module docstring; flip only with a server speech path


@dataclass(frozen=True)
class Feature:
    id: str
    label: str
    kind: str
    cost_feature: str | None               # the ai_cost feature its calls are recorded under

    @property
    def needs(self) -> tuple[str, ...]:
        return KIND_NEEDS[self.kind]


FEATURES: dict[str, Feature] = {f.id: f for f in (
    Feature("assistant_chat", "Study assistant chat", "llm", "assistant"),
    Feature("ask_question", "Ask about this question", "llm", "ask_question"),
    Feature("site_chat", "Marketing chat on the public site (facts only)", "llm", "site_chat"),
    Feature("talk_it_through", "Talk it through (tutor)", "llm", "talk_it_through"),
    Feature("photo_reading", "Photo reading (working and question photos)", "vision", "photo_check"),
    Feature("typed_extraction", "Typed checking (question extraction, step judge)", "llm", "check"),
    Feature("english_scoring", "English writing scoring", "llm", "english_score"),
    Feature("tts", "Text to speech (listening recordings)", "tts", None),
    Feature("stt", "Speech to text (speaking practice)", "stt", None),
    Feature("question_generation", "Question generation (drafts for review)", "generation", "question_generation"),
    # Round 4: Checker v2 for typed questions not in the bank. Two DIFFERENT models must formalise the question and
    # agree on the key; a third feature parses the working (model A when it is not set). Off unless the checker_v2 flag is on (flags.py).
    Feature("checker_v2_primary", "Checker v2: formalise and parse (model A)", "llm", "check"),
    Feature("checker_v2_second", "Checker v2: second formalisation (model B, must differ from A)", "llm", "check"),
    Feature("checker_v2_parse", "Checker v2: read the working into relations (defaults to model A)", "llm", "check"),
)}

# Built-in catalog: model id -> (provider, capabilities). Chat models mirror ai_cost.DEFAULT_PRICES.
# Speech model ids are listed for the screen only (server speech is not enabled) [CONFIRM ids and prices
# against the vendor pages before enabling server speech].
BUILTIN_CATALOG: dict[str, tuple[str, tuple[str, ...]]] = {
    "claude-sonnet-4-5-20250929": ("anthropic", ("chat", "vision")),
    "claude-haiku-4-5-20251001": ("anthropic", ("chat", "vision")),
    "claude-opus-4-1-20250805": ("anthropic", ("chat", "vision")),
    "claude-sonnet-4-20250514": ("anthropic", ("chat", "vision")),
    "claude-3-5-haiku-20241022": ("anthropic", ("chat",)),
    "gpt-4o-2024-08-06": ("openai", ("chat", "vision")),
    "gpt-4o-mini-2024-07-18": ("openai", ("chat", "vision")),
    "gpt-4.1-2025-04-14": ("openai", ("chat", "vision")),
    "gpt-4.1-mini-2025-04-14": ("openai", ("chat", "vision")),
    "gpt-5.4-2026-03-05": ("openai", ("chat",)),          # Checker v2 (Round 4) [CONFIRM capabilities]
    "gpt-5.4-mini-2026-03-17": ("openai", ("chat",)),
    "gpt-4o-mini-tts-2025-03-20": ("openai", ("tts",)),
    "gpt-4o-mini-transcribe-2025-03-20": ("openai", ("stt",)),
}

PARAM_KINDS = {"temperature": ("llm", "vision", "generation"), "max_tokens": ("llm", "vision", "generation"),
               "voice": ("tts",), "language": ("tts", "stt")}
MAX_TOKENS_LIMIT = 16000
_LANG = re.compile(r"^[a-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")
_VOICE = re.compile(r"^[A-Za-z0-9_-]{1,40}$")

DEFAULT_MAX_ITEMS_PER_RUN = 10
DEFAULT_DAILY_ITEM_CAP = 50
MAX_ITEMS_PER_RUN_LIMIT = 50
DAILY_ITEM_CAP_LIMIT = 1000
EXAMPLES_MIN, EXAMPLES_MAX = 3, 5
EXAMPLE_CHARS = 4000                        # an example longer than this is left out of the prompt
INSTRUCTIONS_MAX = 1000
TOO_CLOSE = 0.5                             # 5-gram overlap with an example above this: rejected


class RoutingError(Exception):
    """A refused configuration change or request: HTTP status, message, field-level errors."""

    def __init__(self, status: int, message: str, errors: list[dict[str, str]] | None = None, **extra: Any) -> None:
        super().__init__(message)
        self.status, self.message, self.errors, self.extra = status, message, errors or [], extra


# ------------------------------------------------------------------------------ catalog
def parse_catalog(raw: str | None) -> dict[str, tuple[str, tuple[str, ...]]]:
    """BUILTIN_CATALOG plus PREPZY_AI_CATALOG: {"model id": {"provider": "openai", "capabilities": ["chat"]}}.
    ValueError names the first bad entry."""
    out = dict(BUILTIN_CATALOG)
    if not raw or not raw.strip():
        return out
    try:
        data = json.loads(raw)
    except ValueError as exc:
        raise ValueError("PREPZY_AI_CATALOG: not valid JSON") from exc
    if not isinstance(data, dict):
        raise ValueError("PREPZY_AI_CATALOG: must be a JSON object keyed by model id")
    for model, v in data.items():
        if not isinstance(v, dict):
            raise ValueError(f"PREPZY_AI_CATALOG[{model}]: want {{\"provider\": ..., \"capabilities\": [...]}}")
        provider = str(v.get("provider") or "").strip().lower()
        caps = v.get("capabilities")
        if provider not in SERVER_PROVIDERS:
            raise ValueError(f"PREPZY_AI_CATALOG[{model}].provider: must be one of {', '.join(SERVER_PROVIDERS)}")
        if not isinstance(caps, list) or not caps or any(c not in CAPABILITIES for c in caps):
            raise ValueError(f"PREPZY_AI_CATALOG[{model}].capabilities: a non-empty list of {', '.join(CAPABILITIES)}")
        out[str(model)] = (provider, tuple(dict.fromkeys(caps)))
    return out


def config_problems(env) -> list[str]:
    """Errors for the production start-up check (config.check)."""
    try:
        parse_catalog(env.get("PREPZY_AI_CATALOG"))
    except ValueError as exc:
        return [str(exc)]
    return []


def default_factory(provider: str, model: str, *, temperature: float | None = None, env=None):
    """A real HTTP provider for (provider, model). ValueError when the key is missing."""
    from engine.providers.http import AnthropicProvider, OpenAIProvider
    env = os.environ if env is None else env
    if provider == "anthropic":
        return AnthropicProvider(model, env.get("ANTHROPIC_API_KEY", ""), temperature=temperature)
    if provider == "openai":
        return OpenAIProvider(model, env.get("OPENAI_API_KEY", ""), temperature=temperature,
                              reasoning_effort=env.get("PREPZY_LLM_REASONING_EFFORT") or None)
    raise ValueError(f"no server provider {provider!r}")


# ------------------------------------------------------------------------------ resolution
@dataclass(frozen=True)
class Resolution:
    feature: str
    provider: str
    model: str
    params: dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    source: str = "env"                     # route | cms | env
    route_key: str = ""
    max_items_per_run: int = DEFAULT_MAX_ITEMS_PER_RUN
    daily_item_cap: int = DEFAULT_DAILY_ITEM_CAP

    def __iter__(self):                     # provider, model, params, enabled = resolve(...)
        return iter((self.provider, self.model, self.params, self.enabled))

    @property
    def calls_a_server(self) -> bool:
        return self.enabled and self.provider in SERVER_PROVIDERS and bool(self.model)


def _now_sql() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def _route_key(r: dict[str, Any]) -> str:
    return f"{r['cartridge']}|{r['content_area']}|{r['skill']}"


class AIRouting:
    """Feature -> provider/model, from the database (cached) with the environment as fallback."""

    def __init__(self, store, *, env=None, ledger: ai_cost.AICost | None = None, base=None,
                 factory: Callable[..., Any] | None = None, refresh_seconds: float = REFRESH_SECONDS) -> None:
        self.db, self._env, self.ledger, self.base = store, env, ledger, base
        self.factory = factory or default_factory
        self.refresh_seconds = refresh_seconds
        self._lock = threading.RLock()
        self._instances: dict[tuple, Any] = {}
        self._rows: dict[str, dict[str, Any]] = {}
        self._routes: list[dict[str, Any]] = []
        self._version: int | None = None
        self._checked = 0.0
        self.reload()

    # ----------------------------------------------------------- environment
    @property
    def env(self):
        return self._env if self._env is not None else os.environ

    def _get(self, name: str) -> str:
        return (self.env.get(name) or "").strip()

    def catalog_map(self) -> dict[str, tuple[str, tuple[str, ...]]]:
        try:
            return parse_catalog(self.env.get("PREPZY_AI_CATALOG"))
        except ValueError as exc:
            log.error("PREPZY_AI_CATALOG ignored: %s", exc)
            return dict(BUILTIN_CATALOG)

    def prices(self) -> dict:
        try:
            return ai_cost.settings(self.env).prices
        except ValueError:
            try:
                return ai_cost.parse_prices(self.env.get("PREPZY_LLM_PRICES"))
            except ValueError:
                return ai_cost.parse_prices(None)

    def key_configured(self, provider: str) -> bool:
        key_env = PROVIDERS.get(provider, {}).get("key_env")
        return bool(key_env and self._get(key_env))

    # ----------------------------------------------------------- cache
    def _read_version(self) -> int:
        try:
            row = self.db.one("SELECT value FROM cms_meta WHERE key=?", (VERSION_KEY,))
            return int(row["value"]) if row else 0
        except Exception:                                   # noqa: BLE001 - no table yet: nothing configured
            return 0

    def reload(self) -> None:
        with self._lock:
            version = self._read_version()
            try:
                rows = self.db.all("SELECT * FROM ai_feature_config")
                routes = self.db.all("SELECT * FROM ai_generation_routes ORDER BY id")
            except Exception:                               # noqa: BLE001 - schema not migrated: env only
                rows, routes = [], []
            self._rows = {r["feature"]: self._row_dict(r) for r in rows if r["feature"] in FEATURES}
            self._routes = [self._route_dict(r) for r in routes]
            self._version = version
            self._checked = time.monotonic()

    def maybe_refresh(self, *, force: bool = False) -> bool:
        """Reload when another process changed the configuration; reads the version at most every
        `refresh_seconds`."""
        now = time.monotonic()
        if not force and now - self._checked < self.refresh_seconds:
            return False
        with self._lock:
            self._checked = now
            if self._read_version() == self._version:
                return False
            self.reload()
            return True

    @staticmethod
    def _bump(c) -> None:
        c.execute("INSERT INTO cms_meta(key, value) VALUES (?, '1') ON CONFLICT(key) DO UPDATE SET "
                  "value=CAST(CAST(cms_meta.value AS INTEGER) + 1 AS TEXT)", (VERSION_KEY,))

    @staticmethod
    def _row_dict(r) -> dict[str, Any]:
        return {"feature": r["feature"], "provider": r["provider"], "model": r["model"] or "",
                "params": json.loads(r["params_json"] or "{}"), "enabled": bool(r["enabled"]),
                "version": int(r["version"]), "updated": r["updated"], "updated_by": r["updated_by"] or ""}

    @staticmethod
    def _route_dict(r) -> dict[str, Any]:
        return {"id": int(r["id"]), "cartridge": r["cartridge"], "content_area": r["content_area"],
                "skill": r["skill"], "provider": r["provider"], "model": r["model"] or "",
                "params": json.loads(r["params_json"] or "{}"), "enabled": bool(r["enabled"]),
                "max_items_per_run": int(r["max_items_per_run"]), "daily_item_cap": int(r["daily_item_cap"]),
                "updated": r["updated"], "updated_by": r["updated_by"] or ""}

    # ----------------------------------------------------------- resolve
    def resolve(self, feature: str, cartridge: str | None = None, content_area: str | None = None,
                skill: str | None = None) -> Resolution:
        if feature not in FEATURES:
            raise KeyError(feature)
        self.maybe_refresh()
        if feature == "question_generation" and cartridge:
            route = self.match_route(cartridge, content_area, skill)
            if route is not None:
                return Resolution(feature, route["provider"], route["model"], dict(route["params"]),
                                  route["enabled"], "route", _route_key(route), route["max_items_per_run"],
                                  route["daily_item_cap"])
        row = self._rows.get(feature)
        if row is not None:
            return Resolution(feature, row["provider"], row["model"], dict(row["params"]), row["enabled"], "cms")
        return self.env_resolution(feature)

    def env_resolution(self, feature: str) -> Resolution:
        f = FEATURES[feature]
        if f.kind in SPEECH_KINDS:
            return Resolution(feature, "browser", "", {}, True, "env")
        provider = self._get("PREPZY_LLM").lower() or str(getattr(self.base, "name", "") or "")
        model = self._get("PREPZY_LLM_MODEL") or str(getattr(self.base, "model", "") or "")
        if not provider:
            return Resolution(feature, "off", "", {}, False, "env")
        return Resolution(feature, provider, model, {}, True, "env")

    def match_route(self, cartridge: str, content_area: str | None, skill: str | None) -> dict[str, Any] | None:
        """The most specific route for the request: skill > content_area > cartridge (`*` = any)."""
        best, best_score = None, -1
        for r in self._routes:
            if r["cartridge"] not in ("*", cartridge):
                continue
            if r["content_area"] != "*" and r["content_area"] != content_area:
                continue
            if r["skill"] != "*" and r["skill"] != skill:
                continue
            score = (4 if r["skill"] != "*" else 0) + (2 if r["content_area"] != "*" else 0) + \
                    (1 if r["cartridge"] != "*" else 0)
            if score > best_score:
                best, best_score = r, score
        return best

    # ----------------------------------------------------------- providers
    def instance(self, provider: str, model: str, params: dict[str, Any] | None = None):
        """The metered provider for (provider, model, temperature), built once and kept."""
        temp = (params or {}).get("temperature")
        base = self.base
        if (base is not None and temp is None and getattr(base, "name", None) == provider
                and getattr(base, "model", None) == model):
            return base
        key = (provider, model, temp)
        with self._lock:
            hit = self._instances.get(key)
            if hit is None:
                try:
                    inner = self.factory(provider, model, temperature=temp, env=self.env)
                except ValueError as exc:
                    log.error("AI provider %s/%s unavailable: %s", provider, model, exc)
                    raise ai_cost.AIRefused("provider_unavailable") from exc
                hit = ai_cost.MeteredProvider(inner, self.ledger) if self.ledger is not None else \
                    ai_cost.MeteredProvider(inner)
                self._instances[key] = hit
            return hit

    def target(self, res: Resolution, default=None):
        """What a call for this resolution goes to; None when the feature is off. With no CMS row (source
        env) it is the provider the feature was started with, exactly as before v0.19."""
        if FEATURES[res.feature].kind in SPEECH_KINDS:
            return None                       # no server speech path (module docstring)
        if res.source == "env":
            return default if default is not None else self.base
        if not res.calls_a_server:
            return None
        return self.instance(res.provider, res.model, res.params)

    def routed(self, feature: str, default=None) -> "RoutedProvider":
        return RoutedProvider(self, feature, default)

    # ----------------------------------------------------------- read views (API shapes)
    def feature_view(self, feature: str) -> dict[str, Any]:
        f = FEATURES[feature]
        self.maybe_refresh()
        row = self._rows.get(feature)
        if row is not None:
            out = {"provider": row["provider"], "model": row["model"], "params": row["params"],
                   "enabled": row["enabled"], "source": "cms", "updated": row["updated"],
                   "updated_by": row["updated_by"], "version": row["version"]}
        else:
            r = self.env_resolution(feature)
            out = {"provider": r.provider, "model": r.model, "params": {}, "enabled": r.enabled, "source": "env",
                   "updated": None, "updated_by": None, "version": 0}
        return {"feature": feature, "label": f.label, "kind": f.kind, **out, "needs": list(f.needs),
                "key_configured": self.key_configured(out["provider"]) if out["provider"] in SERVER_PROVIDERS
                else None}

    def features(self) -> list[dict[str, Any]]:
        return [self.feature_view(f) for f in FEATURES]

    def history(self, feature: str) -> list[dict[str, Any]]:
        rows = self.db.all("SELECT * FROM ai_feature_history WHERE feature=? ORDER BY version DESC, id DESC",
                           (feature,))
        return [{"version": int(r["version"]), "provider": r["provider"], "model": r["model"] or "",
                 "params": json.loads(r["params_json"] or "{}"), "enabled": bool(r["enabled"]),
                 "by": r["changed_by"], "at": r["at"]} for r in rows]

    def catalog(self) -> dict[str, Any]:
        cat, prices = self.catalog_map(), self.prices()
        models = []
        for model, (provider, caps) in sorted(cat.items(), key=lambda kv: (kv[1][0], kv[0])):
            price = prices.get(model)
            models.append({"provider": provider, "model": model, "capabilities": list(caps),
                           "price_in": float(price[0]) if price else None,
                           "price_out": float(price[1]) if price else None,
                           "pinned": ai_cost.pinned_problem(model) is None})
        providers = []
        for pid, meta in PROVIDERS.items():
            caps = meta.get("capabilities")
            if caps is None:
                caps = sorted({c for p, cs in cat.values() if p == pid for c in cs},
                              key=CAPABILITIES.index)
            providers.append({"id": pid, "label": meta["label"],
                              "key_configured": self.key_configured(pid) if meta["key_env"] else None,
                              "capabilities": list(caps)})
        return {"providers": providers, "models": models,
                "price_unit": "USD per million tokens (input, output)",
                "server_speech_enabled": SERVER_SPEECH_ENABLED}

    def routes(self) -> list[dict[str, Any]]:
        self.maybe_refresh()
        return [{k: v for k, v in r.items()} for r in self._routes]

    # ----------------------------------------------------------- validation
    def check_choice(self, kind: str, provider: Any, model: Any, params: Any, enabled: Any,
                     where: str = "") -> dict[str, Any]:
        """The cleaned choice, or RoutingError(422) listing every problem."""
        errors: list[dict[str, str]] = []

        def bad(fld: str, msg: str) -> None:
            errors.append({"field": where + fld, "message": msg})

        provider = str(provider or "").strip().lower()
        model = str(model or "").strip()
        if not isinstance(enabled, bool):
            bad("enabled", "must be true or false")
            enabled = True
        if provider not in PROVIDERS:
            bad("provider", f"must be one of {', '.join(PROVIDERS)}")
        elif provider == "browser" and kind not in SPEECH_KINDS:
            bad("provider", "browser (on-device) is only for tts and stt")
        elif provider in SERVER_PROVIDERS and kind in SPEECH_KINDS and not SERVER_SPEECH_ENABLED:
            bad("provider", "server speech is not enabled in this release: speech stays on the device "
                            "(choose browser or off; docs/48 section 9)")
        elif provider in SERVER_PROVIDERS:
            key_env = PROVIDERS[provider]["key_env"]
            if not self.key_configured(provider):
                bad("provider", f"{provider}: no API key configured ({key_env} is not set on the server)")
            problem = ai_cost.pinned_problem(model)
            if problem:
                bad("model", f"not a pinned model id: {problem}")
            else:
                entry = self.catalog_map().get(model)
                if entry is None:
                    bad("model", f"{model!r} is not in the model catalog (add it with PREPZY_AI_CATALOG)")
                elif entry[0] != provider:
                    bad("model", f"{model!r} is a {entry[0]} model, not {provider}")
                else:
                    missing = [c for c in KIND_NEEDS[kind] if c not in entry[1]]
                    if missing:
                        bad("model", f"{model!r} lacks the capability this feature needs: {', '.join(missing)}")
                if model not in self.prices():
                    bad("model", f"no price for {model!r}: add it to PREPZY_LLM_PRICES (an unpriced model is "
                                 "refused, cost is never assumed to be 0)")
        if provider in ("browser", "off"):
            model = ""
        clean_params: dict[str, Any] = {}
        if params is None:
            params = {}
        if not isinstance(params, dict):
            bad("params", "must be a JSON object")
            params = {}
        for k, v in params.items():
            if k not in PARAM_KINDS:
                bad(f"params.{k}", f"unknown parameter (allowed: {', '.join(PARAM_KINDS)})")
            elif kind not in PARAM_KINDS[k]:
                bad(f"params.{k}", f"not used by a {kind} feature")
            elif v is None:
                continue
            elif k == "temperature":
                if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 2:
                    bad("params.temperature", "a number from 0 to 2")
                else:
                    clean_params[k] = float(v)
            elif k == "max_tokens":
                if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= MAX_TOKENS_LIMIT:
                    bad("params.max_tokens", f"a whole number from 1 to {MAX_TOKENS_LIMIT}")
                else:
                    clean_params[k] = v
            elif k == "voice":
                if not isinstance(v, str) or not _VOICE.match(v):
                    bad("params.voice", "letters, digits, - or _ (at most 40)")
                else:
                    clean_params[k] = v
            elif k == "language":
                if not isinstance(v, str) or not _LANG.match(v):
                    bad("params.language", "a language tag such as en or en-GB")
                else:
                    clean_params[k] = v
        if errors:
            raise RoutingError(422, "; ".join(f"{e['field']}: {e['message']}" for e in errors), errors)
        return {"provider": provider, "model": model, "params": clean_params, "enabled": enabled}

    # ----------------------------------------------------------- writes
    def set_feature(self, feature: str, body: Any, staff_id: str) -> dict[str, Any]:
        if feature not in FEATURES:
            raise RoutingError(404, "no such AI feature")
        if not isinstance(body, dict):
            raise RoutingError(422, "the request body must be a JSON object")
        unknown = sorted(set(body) - {"provider", "model", "params", "enabled"})
        if unknown:
            raise RoutingError(422, f"unknown field(s): {', '.join(unknown)}")
        choice = self.check_choice(FEATURES[feature].kind, body.get("provider"), body.get("model"),
                                   body.get("params"), body.get("enabled", True))
        now = _now_sql()
        params_json = json.dumps(choice["params"], sort_keys=True)
        with self._lock, self.db.tx() as c:
            row = c.execute("SELECT version FROM ai_feature_config WHERE feature=?", (feature,)).fetchone()
            last = c.execute("SELECT MAX(version) FROM ai_feature_history WHERE feature=?", (feature,)).fetchone()
            version = max(int(row[0]) if row else 0, int(last[0] or 0) if last else 0) + 1
            c.execute("INSERT INTO ai_feature_config(feature, provider, model, params_json, enabled, version, "
                      "updated, updated_by) VALUES (?,?,?,?,?,?,?,?) ON CONFLICT(feature) DO UPDATE SET "
                      "provider=excluded.provider, model=excluded.model, params_json=excluded.params_json, "
                      "enabled=excluded.enabled, version=excluded.version, updated=excluded.updated, "
                      "updated_by=excluded.updated_by",
                      (feature, choice["provider"], choice["model"], params_json, int(choice["enabled"]), version,
                       now, staff_id))
            c.execute("INSERT INTO ai_feature_history(feature, version, provider, model, params_json, enabled, "
                      "changed_by, at) VALUES (?,?,?,?,?,?,?,?)",
                      (feature, version, choice["provider"], choice["model"], params_json, int(choice["enabled"]),
                       staff_id, now))
            self._bump(c)
        self.reload()
        return self.feature_view(feature)

    def set_routes(self, body: Any, staff_id: str, cartridges: dict[str, Any]) -> list[dict[str, Any]]:
        if not isinstance(body, dict) or not isinstance(body.get("routes"), list):
            raise RoutingError(422, "send {routes: [...]} (the full list; it replaces the current one)")
        clean: list[dict[str, Any]] = []
        errors: list[dict[str, str]] = []
        seen: set[tuple[str, str, str]] = set()
        allowed = {"id", "cartridge", "content_area", "skill", "provider", "model", "params", "enabled",
                   "max_items_per_run", "daily_item_cap"}
        for i, r in enumerate(body["routes"]):
            where = f"routes[{i}]."
            if not isinstance(r, dict):
                errors.append({"field": f"routes[{i}]", "message": "must be a JSON object"})
                continue
            unknown = sorted(set(r) - allowed)
            if unknown:
                errors.append({"field": f"routes[{i}]", "message": f"unknown field(s): {', '.join(unknown)}"})
            cid = str(r.get("cartridge") or "").strip()
            ca = str(r.get("content_area") or "*").strip() or "*"
            sk = str(r.get("skill") or "*").strip() or "*"
            cart = cartridges.get(cid)
            if cid != "*" and cart is None:
                errors.append({"field": where + "cartridge", "message": "unknown cartridge (or * for any)"})
            elif cid == "*" and (ca != "*" or sk != "*"):
                errors.append({"field": where + "cartridge", "message": "a route for any cartridge (*) must also "
                                                                        "use * for content_area and skill"})
            elif cart is not None:
                if ca != "*" and ca not in cart.content_areas:
                    errors.append({"field": where + "content_area", "message": f"not a content area of {cid}"})
                if sk != "*":
                    sdef = cart.skills.get(sk)
                    if sdef is None:
                        errors.append({"field": where + "skill", "message": f"not a skill of {cid}"})
                    elif ca != "*" and sdef.get("content_area") != ca:
                        errors.append({"field": where + "skill", "message": f"{sk} is not in the content area {ca}"})
            key = (cid, ca, sk)
            if key in seen:
                errors.append({"field": f"routes[{i}]", "message": "duplicate route (same cartridge, content_area "
                                                                   "and skill)"})
            seen.add(key)
            limits = {}
            for name, default, hi in (("max_items_per_run", DEFAULT_MAX_ITEMS_PER_RUN, MAX_ITEMS_PER_RUN_LIMIT),
                                      ("daily_item_cap", DEFAULT_DAILY_ITEM_CAP, DAILY_ITEM_CAP_LIMIT)):
                v = r.get(name, default)
                if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= hi:
                    errors.append({"field": where + name, "message": f"a whole number from 1 to {hi}"})
                    v = default
                limits[name] = v
            try:
                choice = self.check_choice("generation", r.get("provider"), r.get("model"), r.get("params"),
                                           r.get("enabled", True), where)
            except RoutingError as exc:
                errors.extend(exc.errors)
                continue
            clean.append({"cartridge": cid, "content_area": ca, "skill": sk, **choice, **limits})
        if errors:
            raise RoutingError(422, "; ".join(f"{e['field']}: {e['message']}" for e in errors), errors)
        now = _now_sql()
        with self._lock, self.db.tx() as c:
            c.execute("DELETE FROM ai_generation_routes")
            for r in clean:
                c.execute("INSERT INTO ai_generation_routes(cartridge, content_area, skill, provider, model, "
                          "params_json, enabled, max_items_per_run, daily_item_cap, updated, updated_by) "
                          "VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                          (r["cartridge"], r["content_area"], r["skill"], r["provider"], r["model"],
                           json.dumps(r["params"], sort_keys=True), int(r["enabled"]), r["max_items_per_run"],
                           r["daily_item_cap"], now, staff_id))
            self._bump(c)
        self.reload()
        return self.routes()


# ------------------------------------------------------------------------------ the per-feature provider
class RoutedProvider:
    """Stands in for the model provider of one feature: resolves the feature on every call (docstring)."""

    def __init__(self, routing: AIRouting, feature: str, default=None) -> None:
        if feature not in FEATURES:
            raise KeyError(feature)
        self.__dict__.update(routing=routing, feature=feature, default=default)
        # mirror the methods the start-up provider has (Assistant.ai_available tests for complete_text)
        for method in ("complete_json", "complete_text"):
            if default is None or hasattr(default, method):
                self.__dict__[method] = (lambda m: (lambda **kw: self._call(m, kw)))(method)

    def resolution(self) -> Resolution:
        return self.routing.resolve(self.feature)

    @property
    def name(self) -> str:
        r = self.resolution()
        if r.source == "env" and self.default is not None:
            return getattr(self.default, "name", r.provider)
        return r.provider

    @property
    def model(self) -> str | None:
        r = self.resolution()
        if r.source == "env" and self.default is not None:
            return getattr(self.default, "model", r.model)
        return r.model or None

    def __getattr__(self, name: str):
        default = self.__dict__.get("default")
        if default is None:
            raise AttributeError(name)
        return getattr(default, name)

    def _call(self, method: str, kw: dict[str, Any]):
        res = self.resolution()
        target = self.routing.target(res, self.default)
        if target is None:
            attr = ai_cost.current()
            if attr is not None:
                attr.refused = "feature_off"
            raise ai_cost.AIRefused("feature_off")
        cap = res.params.get("max_tokens")
        if cap:
            kw = dict(kw)
            kw["max_tokens"] = min(int(kw.get("max_tokens") or cap), int(cap))
        fn = getattr(target, method, None)
        if fn is None:
            raise ProviderError(f"{res.provider}/{res.model} has no {method}")
        return fn(**kw)


# ------------------------------------------------------------------------------ question generation
GEN_SYSTEM = ("You write ORIGINAL practice questions for {exam} test preparation. Examples you are given show the "
              "JSON format and the house style only: never copy, reword or closely paraphrase an example, never "
              "reuse its scenario or numbers, and never reproduce an official or published exam question. Every "
              "question has exactly one defensible answer. Return one JSON object only.")


def _today() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _examples(content_svc, store, cart, skill: str | None, content_area: str) -> list[dict[str, Any]]:
    """3-5 live items of the skill (or content area) as style examples, spread over the bank."""
    from prepzy_check.reports import pulled_set
    pulled = pulled_set(store, cart.id)
    pool = sorted((q for q in cart.questions.values()
                   if q.id not in pulled and (q.skill == skill if skill else q.content_area == content_area)),
                  key=lambda q: q.id)
    if not pool:
        return []
    step = max(1, len(pool) // EXAMPLES_MAX)
    out: list[dict[str, Any]] = []
    for q in pool[::step]:
        try:
            item = content_svc.item_dict(cart.id, q.id) if content_svc is not None else None
        except Exception:                                   # noqa: BLE001 - an odd item is skipped
            item = None
        if not isinstance(item, dict):
            continue
        item = {k: v for k, v in item.items() if k not in ("id", "provenance")}
        if len(json.dumps(item, ensure_ascii=False)) > EXAMPLE_CHARS:
            continue
        out.append({"_id": q.id, "item": item})
        if len(out) >= EXAMPLES_MAX:
            break
    return out


def build_prompt(cart, content_area: str, skill: str | None, count: int, examples: list[dict[str, Any]],
                 instructions: str = "") -> str:
    skills = {k: v.get("name", k) for k, v in cart.skills.items()
              if (k == skill if skill else v.get("content_area") == content_area)}
    spec = {
        "task": f"Write {count} new, original {cart.exam} practice question(s).",
        "cartridge": cart.id, "exam": cart.exam, "content_area": content_area,
        "skill": skill, "allowed_skills": skills,
        "answer_formats": list(cart.answer_formats),
        "rules": [
            "Use exactly the fields and structure of the examples (the cartridge item schema): content_area, "
            "skill, answer_format, question, choices (when the format has choices), answer, solution (list of "
            "steps), traps (one per wrong choice: answer, error_type, why, corrected_step, misconception), "
            "difficulty, faster_method, and stimulus or key_values/givens when the examples use them.",
            "Do not include id or provenance fields; the CMS sets them.",
            "Each question must be new: a different scenario, different numbers and different wording from every "
            "example. Do not copy any sentence from an example.",
            "Exactly one answer is correct and the solution proves it; each trap explains a specific mistake.",
            "Stay within the content area and skill given.",
        ],
        "examples": [e["item"] for e in examples],
        "output": {"items": [f"{count} item object(s)"]},
    }
    text = json.dumps(spec, ensure_ascii=False)
    if instructions:
        text += ("\n<staff_instructions>" + instructions[:INSTRUCTIONS_MAX].replace("<", "&lt;") +
                 "</staff_instructions>\nFollow the staff instructions only where they agree with the rules above.")
    return text


def _overlap(a: str, b: str) -> float:
    from prepzy_check.provenance import _ngrams
    mine = _ngrams(a)
    return len(mine & _ngrams(b)) / max(1, len(mine))


def generate(*, routing: AIRouting, content_svc, store, cartridges: dict[str, Any], staff, cartridge: str,
             content_area: str, skill: str | None, count: int, instructions: str = "",
             audit: Callable[..., None] | None = None, limits=None) -> dict[str, Any]:
    """Run one generation job. Raises RoutingError for a refused request (nothing recorded) and records a
    job row for every run that reached the model (also failed or refused ones).

    1. The route (most specific of cartridge | content_area | skill) decides provider, model and limits;
       off or disabled -> 409. count > max_items_per_run -> 422; today's created items for the route + count
       > daily_item_cap -> 429.
    2. Prompt: the skill / content-area definition and 3-5 live items of that skill as style examples, with
       an instruction to be original. The call is attributed to feature "question_generation" with no student
       (global caps apply, no student budget) and metered like every other call.
    3. Each returned item: forced into the requested cartridge/content area/skill (a different one is rejected),
       too close to an example or a duplicate of a live item -> rejected, then the CMS validation pipeline;
       errors -> rejected with the reasons; otherwise a NEW draft revision authored by the requesting staff
       member with provenance {source: original_author, author_kind: helper, provider, model, job_id,
       generated_at}. Drafts follow the normal review and two-person approval.
    """
    cart = cartridges.get(cartridge)
    if cart is None:
        raise RoutingError(404, "no such cartridge")
    if content_area not in cart.content_areas:
        raise RoutingError(422, f"content_area must be one of: {', '.join(cart.content_areas)}")
    if skill:
        sdef = cart.skills.get(skill)
        if sdef is None:
            raise RoutingError(422, f"{skill!r} is not a skill of {cartridge}")
        if sdef.get("content_area") != content_area:
            raise RoutingError(422, f"{skill!r} is not in the content area {content_area!r}")
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise RoutingError(422, "count must be a whole number of at least 1")
    res = routing.resolve("question_generation", cartridge, content_area, skill)
    if not res.calls_a_server:
        raise RoutingError(409, "question generation is off for this cartridge, content area or skill")
    # v0.20: the usage-limits settings (CMS override or the local profile) can raise a route's caps
    max_run, daily_cap = res.max_items_per_run, res.daily_item_cap
    if limits is not None:
        max_run, daily_cap = limits.generation(max_run, daily_cap)
    if count > max_run:
        raise RoutingError(422, f"count is above this route's max_items_per_run ({max_run})")
    route_key = res.route_key or "default"
    day = _today()
    row = store.one("SELECT COALESCE(SUM(created), 0) AS n FROM ai_generation_jobs WHERE day=? AND route_key=?",
                    (day, route_key))
    done_today = int(row["n"] or 0) if row else 0
    if done_today + count > daily_cap:
        raise RoutingError(429, f"daily item cap reached for this route: {done_today} of {daily_cap} "
                                "items already generated today (UTC)")
    target = routing.target(res)
    if target is None:
        raise RoutingError(409, "no model is configured for question generation")
    job_id = "job-" + secrets.token_hex(6)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with store.tx() as c:
        c.execute("INSERT INTO ai_generation_jobs(id, cartridge, content_area, skill, route_key, provider, model, "
                  "requested, status, staff_id, day, at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                  (job_id, cartridge, content_area, skill or "", route_key, res.provider, res.model, count,
                   "running", staff.id, day, _now_sql()))
    examples = _examples(content_svc, store, cart, skill, content_area)
    prompt = build_prompt(cart, content_area, skill, count, examples, instructions)
    max_tokens = int(res.params.get("max_tokens") or min(MAX_TOKENS_LIMIT, 1800 * count + 500))
    created: list[int] = []
    rejected: list[dict[str, Any]] = []
    status, payload, attr = "done", None, None
    ledger = routing.ledger
    try:
        if ledger is not None:
            with ledger.attribute(None, "question_generation") as attr:
                payload = target.complete_json(system=GEN_SYSTEM.format(exam=cart.exam), prompt=prompt,
                                               max_tokens=max_tokens).payload
        else:
            payload = target.complete_json(system=GEN_SYSTEM.format(exam=cart.exam), prompt=prompt,
                                           max_tokens=max_tokens).payload
    except ai_cost.AIRefused as exc:
        status = "refused"
        rejected.append({"reason": f"AI call refused: {exc.reason}"})
    except ProviderError as exc:
        status = "failed"
        rejected.append({"reason": f"model call failed: {str(exc)[:200]}"})
    items = payload.get("items") if isinstance(payload, dict) else None
    if status == "done" and not isinstance(items, list):
        status = "failed"
        rejected.append({"reason": "the model returned no items list"})
        items = []
    for i, raw in enumerate((items or [])[:count]):
        reason, errors = _check_generated(content_svc, cart, raw, content_area, skill, examples)
        if reason:
            rejected.append({"index": i, "reason": reason, **({"errors": errors} if errors else {})})
            continue
        item = dict(raw)
        item.pop("id", None)
        item["exam"] = cart.exam
        item["provenance"] = {"source": "original_author", "author_kind": "helper", "provider": res.provider,
                              "model": res.model, "job_id": job_id, "generated_at": generated_at,
                              "notes": "Written by an AI helper from the skill definition; style examples only. "
                                       "Needs human review and approval."}
        try:
            rev = content_svc.create_revision(staff, cartridge, item,
                                              note=f"AI draft: job {job_id}, {res.provider}/{res.model}")
        except Exception as exc:                            # noqa: BLE001 - one bad item never sinks the job
            rejected.append({"index": i, "reason": f"could not save the draft: {exc}"})
            continue
        created.append(rev)
    if items and len(items) > count:
        rejected.append({"reason": f"{len(items) - count} item(s) beyond the requested count were ignored"})
    cost = attr.cost_micro_usd if attr is not None else 0
    estimated = bool(attr.estimated) if attr is not None else False
    n_rejected = count if status != "done" else sum(1 for r in rejected if "index" in r)
    with store.tx() as c:
        c.execute("UPDATE ai_generation_jobs SET created=?, rejected=?, status=?, cost_micro_usd=?, estimated=?, "
                  "detail_json=? WHERE id=?",
                  (len(created), n_rejected, status, cost, int(estimated),
                   json.dumps({"revisions": created, "rejected": rejected[:50],
                               "examples": [e["_id"] for e in examples]}), job_id))
    if audit is not None:
        audit(staff.id, "ai.generate", cartridge, "",
              f"job {job_id} {status}: {len(created)} draft(s), {len(rejected)} rejected, "
              f"{res.provider}/{res.model}")
    return {"job_id": job_id, "status": status, "created": created, "rejected": rejected,
            "provider": res.provider, "model": res.model, "cost_usd": round(cost / 1e6, 6),
            "estimated": estimated}


def _check_generated(content_svc, cart, raw: Any, content_area: str, skill: str | None,
                     examples: list[dict[str, Any]]) -> tuple[str | None, list[dict[str, str]]]:
    """(reason, validation errors) when a generated item is rejected; (None, []) when it can be a draft."""
    if not isinstance(raw, dict):
        return "not a JSON object", []
    item = {k: v for k, v in raw.items() if k not in ("id", "provenance")}
    if skill:
        item.setdefault("skill", skill)
        if item.get("skill") != skill:
            return f"skill {item.get('skill')!r} is not the requested skill {skill!r}", []
    item.setdefault("content_area", content_area)
    if item.get("content_area") != content_area:
        return f"content area {item.get('content_area')!r} is not the requested {content_area!r}", []
    sdef = cart.skills.get(str(item.get("skill")))
    if sdef is not None and sdef.get("content_area") != content_area:
        return f"skill {item.get('skill')!r} is not in the content area {content_area!r}", []
    text = str(item.get("question") or "")
    for e in examples:
        ex_text = str(e["item"].get("question") or "")
        if text and ex_text and _overlap(text, ex_text) > TOO_CLOSE:
            return f"too close to the example {e['_id']} (copied wording)", []
    raw.clear()
    raw.update(item)
    tmp = f"cms-{cart.id}-{secrets.token_hex(4)}"
    probe = {**item, "id": tmp, "exam": cart.exam,
             "provenance": {"source": "original_author", "author_kind": "helper"}}
    v = content_svc.validate(cart.id, probe, item_id=tmp, is_new=True)
    if any(w.get("code") == "duplicate_question" for w in v.get("warnings", [])):
        return "the same question text is already live", []
    if not v.get("ok"):
        errs = v.get("errors", [])
        return ("failed validation: " + "; ".join(f"{e.get('code')}: {e.get('message')}" for e in errs[:5]),
                errs)
    return None, []
