"""CMS settings registry (Round 4 Session 4.6d): named, typed, bounded settings that any module registers in code
and staff change in the CMS, with no edit to web/cms.html.

    from prepzy_check.cms_settings import Setting, register, CmsSettings
    register(Setting("my_feature.limit", "Messages per visitor per day", "int", 10, group="My feature",
                     minimum=0, maximum=200))
    value = CmsSettings(store).get("my_feature.limit")       # typed; the default when unset, invalid or unreadable

The CMS "Settings" page and `GET/PUT /v1/cms/settings` are generated from the registry. Rules:
* Code decides: a value is validated against the declared kind and bounds; anything else is refused (422), never
  coerced. A stored value that no longer validates (bounds changed, key retired) is ignored and the default serves.
* Fail closed: the defaults of the marketing chat switch it off and cap it low. An unreadable store returns defaults.
* Each setting names the permission needed to change it (default `limits.manage`: Owner or Content lead) and every
  change is written to the audit log with the old and new value. Values are never secrets: this is not for keys.
* Stored as JSON in cms_meta under `cms_settings`; read at most every 5 seconds per process, like limits and flags.
"""
from __future__ import annotations

import json
import threading
import time
from dataclasses import dataclass, field
from typing import Any

META_KEY = "cms_settings"
REFRESH_SECONDS = 5.0
KINDS = ("bool", "int", "float", "text", "choice")
TEXT_MAX = 500


class SettingsError(ValueError):
    pass


@dataclass(frozen=True)
class Setting:
    key: str
    label: str
    kind: str
    default: Any
    group: str = "General"
    help: str = ""
    unit: str = ""
    minimum: float | None = None
    maximum: float | None = None
    choices: tuple[str, ...] = ()
    permission: str = "limits.manage"
    two_person: bool = False        # changed only through the two-person change queue (cms_control.py)
    extras: dict = field(default_factory=dict, compare=False, hash=False)

    def __post_init__(self) -> None:
        if not self.key or not all(c.isalnum() or c in "._-" for c in self.key) or self.key != self.key.lower():
            raise SettingsError(f"bad setting key {self.key!r}")
        if self.kind not in KINDS:
            raise SettingsError(f"{self.key}: kind must be one of {KINDS}")
        if self.kind == "choice" and not self.choices:
            raise SettingsError(f"{self.key}: a choice setting needs choices")
        try:
            self.check(self.default)
        except SettingsError as exc:
            raise SettingsError(f"{self.key}: the default is invalid ({exc})") from None

    def check(self, value: Any) -> Any:
        """The value, or SettingsError. Strict: no coercion between types."""
        if self.kind == "bool":
            if not isinstance(value, bool):
                raise SettingsError(f"{self.label} must be true or false")
            return value
        if self.kind in ("int", "float"):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise SettingsError(f"{self.label} must be a number")
            if self.kind == "int" and (not isinstance(value, int)):
                raise SettingsError(f"{self.label} must be a whole number")
            if value != value or value in (float("inf"), float("-inf")):
                raise SettingsError(f"{self.label} must be a finite number")
            if self.minimum is not None and value < self.minimum or self.maximum is not None and value > self.maximum:
                raise SettingsError(f"{self.label} must be between {self.minimum} and {self.maximum}")
            return float(value) if self.kind == "float" else value
        if not isinstance(value, str):
            raise SettingsError(f"{self.label} must be text")
        if self.kind == "choice":
            if value not in self.choices:
                raise SettingsError(f"{self.label} must be one of {', '.join(self.choices)}")
            return value
        if len(value) > TEXT_MAX:
            raise SettingsError(f"{self.label} is longer than {TEXT_MAX} characters")
        return value.strip()

    def public(self) -> dict[str, Any]:
        return {"key": self.key, "label": self.label, "kind": self.kind, "default": self.default,
                "group": self.group, "help": self.help, "unit": self.unit, "min": self.minimum,
                "max": self.maximum, "choices": list(self.choices), "permission": self.permission,
                "two_person": self.two_person}


REGISTRY: dict[str, Setting] = {}


def register(setting: Setting) -> Setting:
    """Add a setting. Registering the identical setting again is a no-op; a different one under the same key is
    an error (two modules must not fight over one key)."""
    from prepzy_check.cms_roles import PERMISSIONS
    if setting.permission not in PERMISSIONS:
        raise SettingsError(f"{setting.key}: unknown permission {setting.permission}")
    have = REGISTRY.get(setting.key)
    if have is not None and have != setting:
        raise SettingsError(f"setting {setting.key} is already registered differently")
    REGISTRY[setting.key] = setting
    return setting


# ---- the marketing chat (owner decision D16; Session 4.4 owns the chat itself and reads these) -------------------
# Fail closed: off, a small per-visitor limit and a small daily spend cap until staff change them.
register(Setting("marketing_chat.enabled", "Marketing chat on", "bool", False, group="Marketing chat",
                 help="Off by default. The chat answers only from site facts (owner decision D16). Switching it off "
                      "stops new messages within 5 seconds."))
register(Setting("marketing_chat.daily_message_limit", "Messages per visitor per day", "int", 10,
                group="Marketing chat", minimum=0, maximum=200, unit="messages",
                help="0 means no messages. Counted by the chat, per anonymous visitor, per UTC day."))
register(Setting("marketing_chat.daily_spend_cap_usd", "Marketing chat spend cap per day", "float", 2.0,
                group="Marketing chat", minimum=0, maximum=100, unit="US$",
                help="The chat stops for the rest of the UTC day when its model spend reaches this. It is in "
                     "addition to, never instead of, the global AI caps (PREPZY_AI_DAILY_CAP_USD)."))


# ---- Round 5 (A5): upgrade prompts and the one-time tutor trial (docs/64_TUTOR_TRIAL.md) ------------------------------
# The trial is OFF by default (fail closed). Prompts follow the same frequency limits for everyone, server-side.
register(Setting("upgrade.prompts_enabled", "Upgrade prompts at value moments", "bool", True, group="Upgrade prompts", two_person=True,
                 help="A prompt is offered only after the first mistake is fixed and only at a value moment (a repeat "
                      "mistake pattern, a review that is due). Off stops every prompt; the pricing page stays."))
register(Setting("upgrade.prompt_min_days", "Days between upgrade prompts", "int", 7, group="Upgrade prompts", two_person=True,
                 minimum=1, maximum=90, unit="days",
                 help="At least this long since the last prompt; after a dismissal it is doubled."))
register(Setting("upgrade.prompt_max_total", "Most upgrade prompts per student, ever", "int", 5,
                 group="Upgrade prompts", two_person=True, minimum=0, maximum=50, unit="prompts",
                 help="0 means no prompts. A prompt is never shown twice for the same moment."))
register(Setting("pilot.small_cells", "Pilot: show groups smaller than 5", "bool", False, group="Pilot",
                 permission="flags.manage",
                 help="Closed pilot only. Off by default. When on, the staff Pilot metrics page shows loop and funnel "
                      "figures for groups of 1 to 4 students (with n and intervals). Never applies to exports, "
                      "public pages or anything a student sees. Every change is in the audit log."))
register(Setting("tutor_trial.enabled", "One-time free tutor try", "bool", False, group="Tutor trial", two_person=True,
                 help="Off by default. When on, a free adult (or guardian-approved) account gets ONE tutor reply after "
                      "its first mistake is fixed. The free daily tutor allowance is not changed. Switching it off "
                      "stops new trials within 5 seconds."))
register(Setting("tutor_trial.max_output_tokens", "Tutor trial reply limit", "int", 350, group="Tutor trial", two_person=True,
                 minimum=100, maximum=700, unit="tokens",
                 help="Output token ceiling for the single trial reply (the paid tutor uses 700)."))
register(Setting("tutor_trial.daily_trials", "Tutor trials per day (all students)", "int", 100, group="Tutor trial", two_person=True,
                 minimum=0, maximum=10000, unit="trials",
                 help="0 means none. Counted per UTC day from the AI usage ledger."))
register(Setting("tutor_trial.daily_spend_cap_usd", "Tutor trial spend cap per day", "float", 1.0, group="Tutor trial", two_person=True,
                 minimum=0, maximum=100, unit="US$",
                 help="The trial stops for the rest of the UTC day when its model spend reaches this. It is in "
                      "addition to, never instead of, the global AI caps (PREPZY_AI_DAILY_CAP_USD)."))

# ---- Round 7 (docs/64 section 8): a practice question pasted into the general chat. Owner decision D30 is open; the
# safer behaviour is the default and a missing or invalid value serves it.
register(Setting("chat.pasted_question_policy", "Practice question pasted into the chat", "choice", "withhold",
                 group="Ask Prepzy", two_person=True, choices=("withhold", "allow"),
                 help="withhold (default): the chat teaches the approach and never states the key or the complete solution of a "
                      "question a student pastes in; code checks every reply. allow: the chat may solve a pasted question, as "
                      "it did before. Stuck-mode and the timed-section rule do not depend on this."))


class CmsSettings:
    def __init__(self, store) -> None:
        self.db = store
        self._lock = threading.Lock()
        self._cached: dict[str, Any] = {}
        self._read_at = 0.0

    def _stored(self, force: bool = False) -> dict[str, Any]:
        now = time.monotonic()
        with self._lock:
            if not force and self._read_at and now - self._read_at < REFRESH_SECONDS:
                return self._cached
        try:
            row = self.db.one("SELECT value FROM cms_meta WHERE key=?", (META_KEY,))
            data = json.loads(row["value"]) if row and row["value"] else {}
        except Exception:                                   # noqa: BLE001 - unreadable: defaults (fail closed)
            data = {}
        with self._lock:
            self._cached, self._read_at = (data if isinstance(data, dict) else {}), now
        return self._cached

    def get(self, key: str) -> Any:
        """The effective value. An unknown key raises (a typo must not silently read as a default)."""
        setting = REGISTRY.get(key)
        if setting is None:
            raise SettingsError(f"unknown setting {key}")
        values = self._stored().get("values")
        if isinstance(values, dict) and key in values:
            try:
                return setting.check(values[key])
            except SettingsError:
                pass                                         # no longer valid: the default serves
        return setting.default

    def view(self, can=None) -> dict[str, Any]:
        """Every setting with its value. `can(permission)` marks which ones the caller may change."""
        stored = self._stored(force=True)
        out = []
        for s in sorted(REGISTRY.values(), key=lambda x: (x.group, x.label)):
            row = s.public()
            row["value"] = self.get(s.key)
            row["is_default"] = row["value"] == s.default
            row["editable"] = bool(can(s.permission)) if can else False
            out.append(row)
        return {"settings": out, "updated": stored.get("updated"), "updated_by": stored.get("updated_by"),
                "note": "Changes apply within 5 seconds. Values outside the allowed range are refused."}

    def update(self, body: Any, staff, via_queue: bool = False) -> tuple[dict[str, Any], dict[str, tuple[Any, Any]]]:
        """Apply {key: value}. All or nothing. Returns (view, {key: (old, new)}) for the audit log."""
        if not isinstance(body, dict) or not body:
            raise SettingsError("send an object of setting: value")
        changes: dict[str, tuple[Any, Any]] = {}
        clean: dict[str, Any] = {}
        for key, raw in body.items():
            setting = REGISTRY.get(key)
            if setting is None:
                raise SettingsError(f"unknown setting {key}")
            if setting.two_person and not via_queue:
                raise SettingsError(f"{key} changes through the two-person change queue: request it under "
                                    "Funnel and commercial, and a different person approves")
            if not staff.can(setting.permission):
                from prepzy_check.cms_roles import PermissionDenied
                raise PermissionDenied(f"your role ({staff.role}) cannot change {key}")
            clean[key] = setting.check(raw)
            changes[key] = (self.get(key), clean[key])
        stored = dict(self._stored(force=True))
        values = dict(stored.get("values") or {})
        values.update(clean)
        stored.update(values=values, updated=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                      updated_by=staff.id)
        with self.db.tx() as c:
            c.execute("INSERT INTO cms_meta(key, value) VALUES (?,?) ON CONFLICT(key) DO UPDATE SET "
                      "value=excluded.value", (META_KEY, json.dumps(stored, sort_keys=True)))
        self._stored(force=True)
        return self.view(staff.can), changes
