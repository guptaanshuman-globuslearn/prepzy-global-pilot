"""The one-time complimentary tutor reply (Round 5, owner instruction 6; evaluation and cost model in docs/64_TUTOR_TRIAL.md).

Off by default (CMS setting `tutor_trial.enabled`, cms_settings.py). The free daily tutor allowance is NOT changed: the
plan limit for `tutor` stays 0 on the free plan, and this is a separate, single-use entitlement decided here in code.

Eligibility, all server-side (`status`); the client only displays it:
  1. the switch is on;                                     reason `off`
  2. the account is on the free plan (paid has the tutor); `paid`
  3. the AI/consent rules clear the student: an adult, or a minor with the guardian's approval (consent.student_status
     == ALLOWED; unknown age, under 13 and un-approved minors are refused);   `age_or_consent`
  4. the tutor is configured;                              `tutor_unavailable`
  5. the first learning loop is complete: the first mistake was fixed, read from the learning ledger
     (funnel_events.Funnel.first_loop_done_ledger), not from anything the client sends;  `first_loop_not_done`
  6. the trial has not been used;                          `used`
  7. today's trial count and trial spend are under their CMS caps;  `daily_limit`, `daily_spend`
The global AI caps and the student's token budget apply on top, in the metered provider (ai_cost.py), with the feature
name `tutor_trial` so its spend is reported on its own.

Single use and replay safety:
  * The ledger row is a row in the existing `usage` table: kind `tutor_trial`, day `lifetime`, n 1. Its primary key
    (student, kind, day) makes the claim atomic: two concurrent requests cannot both insert it.
  * The idempotency key (8 to 64 characters, from the client) fixes the thread id: `tt_trial_` + a hash of (student, key).
    Repeating the same key finds the stored thread and returns it WITHOUT a model call or a second claim. A different
    key after the trial was used is refused (`used`).
  * The claim is released when no reply was produced (the provider failed, or a spend cap or budget paused AI), so a
    student who never received a reply keeps the try. A reply that the answer guard replaced with the verified solution
    text counts as used: the model was called and paid for.
Per-interaction limits: output tokens `tutor_trial.max_output_tokens` (default 350, ceiling 700), and the tutor prompt is
refused if its estimated size is above MAX_PROMPT_TOKENS (measured prompts are about 450 to 570 tokens).
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from datetime import datetime, timezone

from prepzy_check import ai_cost as ai_cost_mod
from prepzy_check import consent

KIND = "tutor_trial"
LIFETIME_DAY = "lifetime"
FEATURE = "tutor_trial"
MAX_PROMPT_TOKENS = 3000
_KEY = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
PROMPT = ("Help me understand why my answer was wrong. Start from the recorded misconception and guide me one step at "
          "a time.")


class TrialRefused(Exception):
    def __init__(self, reason: str, detail: str) -> None:
        super().__init__(detail)
        self.reason, self.detail = reason, detail


def thread_id_for(student: str, key: str) -> str:
    return "tt_trial_" + hashlib.sha256(f"trial|{student}|{key}".encode()).hexdigest()[:24]


def valid_key(key: str | None) -> bool:
    return bool(key and _KEY.match(key))


class TutorTrial:
    def __init__(self, store, settings, funnel, *, tutor_ready=lambda: False, clock=None) -> None:
        self.db, self.settings, self.funnel, self.tutor_ready = store, settings, funnel, tutor_ready
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    # ------------------------------------------------------------------ eligibility
    def used(self, student: str) -> bool:
        return self.db.one("SELECT 1 FROM usage WHERE student=? AND kind=? AND day=?",
                           (student, KIND, LIFETIME_DAY)) is not None

    def _today(self) -> tuple[str, str]:
        now = self._clock().astimezone(timezone.utc)
        return now.strftime("%Y-%m-%d"), now.strftime("%Y-%m-%d 00:00:00")

    def spent_today_micro(self) -> int:
        day, day_ts = self._today()
        settled = self.db.one("SELECT COALESCE(SUM(cost_micro_usd), 0) n FROM ai_spend WHERE day=? AND feature=?",
                              (day, FEATURE))["n"]
        held = self.db.one("SELECT COALESCE(SUM(reserved_micro_usd), 0) n FROM llm_usage WHERE feature=? AND "
                           "status='reserved' AND created>=?", (FEATURE, day_ts))["n"]
        return int(settled or 0) + int(held or 0)

    def trials_today(self) -> int:
        _, day_ts = self._today()
        return int(self.db.one("SELECT COUNT(*) n FROM llm_usage WHERE feature=? AND created>=?",
                               (FEATURE, day_ts))["n"])

    def status(self, student: str, *, plan: str) -> dict:
        """{"eligible": bool, "reason": code, "show": bool}. `show` is whether the app may mention the trial at all:
        only when the switch is on and the student is not already on a pass."""
        def out(reason: str, eligible: bool = False) -> dict:
            return {"eligible": eligible, "reason": reason,
                    "show": reason not in ("off", "paid", "age_or_consent", "tutor_unavailable")}
        if not self.settings.get("tutor_trial.enabled"):
            return out("off")
        if plan != "free":
            return out("paid")
        if consent.student_status(self.db, student) != consent.ALLOWED:
            return out("age_or_consent")
        if not self.tutor_ready():
            return out("tutor_unavailable")
        if self.used(student):
            return out("used")
        if not self.funnel.first_loop_done_ledger(student):
            return out("first_loop_not_done")
        if self.trials_today() >= int(self.settings.get("tutor_trial.daily_trials")):
            return out("daily_limit")
        if self.spent_today_micro() >= int(float(self.settings.get("tutor_trial.daily_spend_cap_usd")) * 1_000_000):
            return out("daily_spend")
        return out("eligible", True)

    # ------------------------------------------------------------------ the single interaction
    def replay(self, student: str, thread: str) -> dict | None:
        row = self.db.one("SELECT history, guard_status FROM tutor_threads WHERE id=? AND student=?", (thread, student))
        if row is None:
            return None
        try:
            history = json.loads(row["history"])
        except (TypeError, ValueError):
            history = []
        return {"thread_id": thread, "messages": history, "guarded": bool(row["guard_status"]),
                "guard_reason": row["guard_status"], "replayed": True}

    def claim(self, student: str) -> bool:
        """Atomically take the one trial. False when it was already taken."""
        try:
            with self.db.tx() as c:
                c.execute("INSERT INTO usage(student, kind, day, n) VALUES (?,?,?,1)", (student, KIND, LIFETIME_DAY))
            return True
        except sqlite3.IntegrityError:
            return False
        except Exception as exc:                                  # noqa: BLE001 - PostgreSQL: unique violation
            if "unique" in str(exc).lower() or "duplicate" in str(exc).lower():
                return False
            raise

    def release(self, student: str) -> None:
        with self.db.tx() as c:
            c.execute("DELETE FROM usage WHERE student=? AND kind=? AND day=?", (student, KIND, LIFETIME_DAY))

    def run(self, student: str, key: str, payload: dict, *, tutor, ai_cost, store_reply) -> dict:
        """Run the one trial reply. `payload` is the server-built verified handoff for the student's own wrong attempt;
        `store_reply(thread_id, history, result)` persists the thread. Raises TrialRefused."""
        if not valid_key(key):
            raise TrialRefused("bad_key", "the idempotency key must be 8 to 64 letters, digits, hyphens or underscores")
        thread = thread_id_for(student, key)
        again = self.replay(student, thread)
        if again is not None:
            return again                                          # same key: the stored reply, no model call
        st = self.status(student, plan="free")
        if not st["eligible"]:
            raise TrialRefused(st["reason"], "the free tutor try is not available: " + st["reason"])
        import inspect
        if "max_tokens" not in inspect.signature(tutor.respond).parameters:
            raise TrialRefused("tutor_unavailable", "this tutor cannot enforce the trial's token limit")
        if ai_cost_mod.estimate_tokens(json.dumps(payload, ensure_ascii=False)) > MAX_PROMPT_TOKENS:
            raise TrialRefused("too_long", "this question is too long for the free try")
        if not self.claim(student):
            raise TrialRefused("used", "the free tutor try was already used")
        try:
            cap = int(self.settings.get("tutor_trial.max_output_tokens"))
            with ai_cost.attribute(student, FEATURE, "free", thread=thread) as attr:
                result = tutor.respond(payload, PROMPT, [], max_tokens=cap)
            if attr.refused:
                self.release(student)
                raise TrialRefused("ai_paused", "AI is paused for now: " + str(attr.refused))
            if result.get("guard_reason") == "provider_error":
                self.release(student)
                raise TrialRefused("model_unavailable", "the tutor could not answer: your free try is saved")
            if attr.calls == 0 and (result.get("input_tokens") or result.get("output_tokens")):
                ai_cost.record(attr, str(result.get("provider") or "unknown"), str(result.get("model") or ""),
                               int(result.get("input_tokens") or 0), int(result.get("output_tokens") or 0),
                               estimated=False)
            history = [{"role": "assistant", "content": result["message"]}]
            store_reply(thread, history, result)
        except TrialRefused:
            raise
        except Exception:
            self.release(student)                                 # nothing was shown: the try is not spent
            raise
        return {"thread_id": thread, "messages": history, "guarded": result["guarded"],
                "guard_reason": result["guard_reason"], "replayed": False,
                "note": "That was your one free tutor reply. A pass gives you the tutor every day."}
