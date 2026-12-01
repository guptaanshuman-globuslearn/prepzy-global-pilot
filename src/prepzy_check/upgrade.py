"""The free-versus-paid decision and the upgrade prompts (Round 5, A5; brief 4.8; owner instruction 7).

Principles, all enforced here in code and never in the client:
  * No hard paywall before the first full loop. A prompt needs the first mistake fixed (the ledger, funnel_events.py),
    a free plan, a student the AI/consent rules clear (an adult, or a minor with the guardian's approval) and a region
    where payment can be taken. Practice, checks and the mistake-fixing loop never stop for a prompt.
  * Value moments only: `pattern` (the same mistake confirmed, so a fixed pattern exists) and `due_review` (a spaced
    review is due). A prompt is never shown twice for the same moment, and the frequency is limited server-side
    (upgrade.prompt_min_days, doubled after a dismissal, and upgrade.prompt_max_total), both CMS settings.
  * Pay once, no auto-renewal: every plan is one payment for a fixed number of days (billing.PLANS, mode=payment).
  * The decision screen says what is free, what is paid and what is NOT available yet, from the live limits and the
    live flags. It never advertises Checker V2, Transcription V2 (handwriting reading and repair), a photo-check
    allowance or full mock exams: where one of them is off or not generally available it is listed under "not
    available yet", where it is on it is simply not mentioned. The tutor is listed as a paid feature only when it is
    configured; the one-time tutor try is mentioned only when its CMS switch is on and the student is eligible.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from prepzy_check import catalog, consent
from prepzy_check.billing import PLANS
from prepzy_check.cms_settings import CmsSettings
from prepzy_check.funnel_events import Funnel

TRIGGERS = ("pattern", "due_review")
NEVER_ADVERTISED = ("checker_v2", "transcription_v2", "handwriting_repair", "photo_check_allowance", "full_mocks")


def currency_for(country: str | None) -> str:
    return "INR" if (country or "").upper() == "IN" else "USD"


def payments_ready(env: dict, currency: str) -> bool:
    """Whether a checkout can be opened for this region (the provider keys billing.checkout needs)."""
    keys = ("RAZORPAY_KEY_ID", "RAZORPAY_KEY_SECRET") if currency == "INR" else ("STRIPE_SECRET_KEY",)
    return all(env.get(k) for k in keys)


def _n(v: int, one: str, many: str) -> str:
    return f"Unlimited {many}" if v >= 1000 else f"{v} {one if v == 1 else many}"


def advertised_features(features, tutor_ready: bool) -> list[str]:
    """The pass feature lines the app may show: a line about photo checks or full mocks is never advertised (those sit
    behind flags and account eligibility) and the tutor line only when the tutor is configured."""
    out = []
    for f in features:
        low = f.lower()
        if "photo" in low or "handwrit" in low or "checker v2" in low:
            continue
        if "full timed sections" in low:
            f = "More timed sections each day"
        if "tutor" in low and not tutor_ready:
            continue
        out.append(f)
    return out


class Upgrade:
    def __init__(self, store, billing, funnel: Funnel, settings: CmsSettings, flags, *, tutor_ready=lambda: False,
                 clock=None) -> None:
        self.db, self.billing, self.funnel, self.settings, self.flags = store, billing, funnel, settings, flags
        self.tutor_ready = tutor_ready
        self._clock = clock or (lambda: datetime.now(timezone.utc))

    # ------------------------------------------------------------------ the decision screen
    def decision(self, student: str, *, plan: str, country: str | None, exam: str | None, trial: dict | None) -> dict:
        free = self.billing.plan_limits(False)
        paid = self.billing.plan_limits(True)
        cur = currency_for(country)
        ready = payments_ready(self.billing.env, cur)
        free_lines = [
            {"key": "practice", "text": _n(free["practice"], "practice question a day", "practice questions a day")},
            {"key": "loop", "text": "Fix a mistake step by step: see what went wrong, get hints, then try a fresh question"},
            {"key": "check", "text": _n(free["check"], "working check a day", "working checks a day")},
            {"key": "section", "text": _n(free["section"], "timed section a day", "timed sections a day")},
            {"key": "plan", "text": "A list of your mistakes, a plan and what to do next"},
        ]
        if self.flags.enabled("assistant", student, exam=exam, plan=plan):
            free_lines.append({"key": "assistant", "text": f"Ask Prepzy: {free['assistant']} messages a day"})
        paid_lines = [
            {"key": "practice", "text": _n(paid["practice"], "practice question a day", "practice questions a day")},
            {"key": "check", "text": _n(paid["check"], "working check a day", "working checks a day")},
            {"key": "section", "text": _n(paid["section"], "timed section a day", "timed sections a day")},
        ]
        if self.flags.enabled("assistant", student, exam=exam, plan="paid"):
            paid_lines.append({"key": "assistant", "text": f"Ask Prepzy: {paid['assistant']} messages a day"})
        not_yet: list[dict] = []
        if self.tutor_ready():
            paid_lines.append({"key": "tutor", "text": f"Talk it through, the step-by-step tutor: {paid['tutor']} "
                                                       "messages a day (adults, or with a parent or guardian's approval)"})
        else:
            not_yet.append({"key": "tutor", "text": "Talk it through, the step-by-step tutor",
                            "reason": "not switched on for this service yet"})
        # features that are behind flags or account eligibility: never advertised, only named as not generally available
        if not self.flags.enabled("transcription_v2", student, exam=exam, plan=plan):
            not_yet.append({"key": "handwriting", "text": "Reading handwritten working from a photo",
                            "reason": "not generally available yet"})
        if not self.flags.enabled("checker_v2", student, exam=exam, plan=plan):
            not_yet.append({"key": "checker_v2", "text": "Checking your working on any question you type in",
                            "reason": "not generally available yet"})
        if not all(catalog.full_mock_open(e) for e in catalog.LIVE):      # open for every live exam, or not promised
            not_yet.append({"key": "full_mocks", "text": "Full-length mock exams", "reason": "not available yet"})
        plans = [{"id": p.id, "name": p.name, "days": p.days, "price": p.price.get(cur), "currency": cur,
                  "note": f"{p.days} days of access, one payment, never renews by itself"} for p in PLANS.values()]
        out = {"pay_once": True, "auto_renew": False, "currency": cur, "region": (country or "").upper() or None,
               "payments_ready": ready, "plan": plan, "free": free_lines, "paid": paid_lines, "not_yet": not_yet,
               "plans": plans,
               "note": "Free stays free. A pass is one payment for its days and does not renew by itself. Nothing on "
                       "this list is a promise about your exam score." +
                       ("" if ready else " Payment is not open for your region yet, so nothing can be bought now.")}
        if trial and trial.get("show"):
            out["trial"] = {"available": True, "text": "After you fix your first mistake you get one free tutor "
                                                       "reply to try the tutor. It is a single reply, not a plan."}
        return out

    # ------------------------------------------------------------------ prompts
    def _candidates(self, student: str) -> list[dict]:
        now = self._clock().astimezone(timezone.utc).isoformat()
        rows: list[dict] = []
        for r in self.db.all("SELECT id, cartridge, evidence FROM mistakes WHERE student=? AND evidence='confirmed' "
                             "AND state NOT IN ('mastered') ORDER BY last_seen DESC LIMIT 5", (student,)):
            rows.append({"trigger": "pattern", "ref": r["id"], "exam": r["cartridge"]})
        for r in self.db.all("SELECT id, cartridge FROM mistakes WHERE student=? AND state='review_due' "
                             "AND review_due IS NOT NULL AND review_due <= ? ORDER BY review_due LIMIT 5", (student, now)):
            rows.append({"trigger": "due_review", "ref": r["id"], "exam": r["cartridge"]})
        return rows

    def consider(self, student: str, *, plan: str, country: str | None, commit: bool = True) -> dict:
        """May a prompt be shown now? {"show": bool, "reason": code, ...}. With commit, a shown prompt is recorded
        (and an upgrade_view event written) so the frequency limits count it."""
        def no(reason: str) -> dict:
            return {"show": False, "reason": reason}
        if not self.settings.get("upgrade.prompts_enabled"):
            return no("prompts_off")
        if plan != "free":
            return no("already_paid")
        if consent.student_status(self.db, student) != consent.ALLOWED:
            return no("age_or_consent")
        if not self.funnel.first_loop_done_ledger(student):
            return no("first_loop_not_done")
        if not payments_ready(self.billing.env, currency_for(country)):
            return no("region_not_open")
        cap = int(self.settings.get("upgrade.prompt_max_total"))
        days = int(self.settings.get("upgrade.prompt_min_days"))
        shown = self.db.all("SELECT trigger, ref, shown_at, dismissed_at FROM upgrade_prompts WHERE student=? "
                            "ORDER BY id DESC", (student,))
        if len(shown) >= cap:
            return no("lifetime_cap")
        now = self._clock()
        if shown:
            last = shown[0]
            wait = timedelta(days=days * (2 if last["dismissed_at"] else 1))
            at = datetime.strptime(last["shown_at"][:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
            if now - at < wait:
                return no("cooldown")
        seen = {(r["trigger"], r["ref"]) for r in shown}
        pick = next((c for c in self._candidates(student) if (c["trigger"], c["ref"]) not in seen), None)
        if pick is None:
            return no("no_value_moment")
        text = {"pattern": "You keep making this same mistake. A pass gives you more practice and checks each day to "
                           "stay on it.",
                "due_review": "A review of a fixed mistake is due. A pass gives you more practice and checks a day "
                              "to keep it fixed."}[pick["trigger"]]
        if commit:
            with self.db.tx() as c:
                c.execute("INSERT OR IGNORE INTO upgrade_prompts(student, trigger, ref, exam, shown_at) "
                          "VALUES (?,?,?,?,?)", (student, pick["trigger"], pick["ref"], pick["exam"],
                                                 now.strftime("%Y-%m-%d %H:%M:%S")))
            self.funnel.safe(student, "upgrade_view", {"surface": "prompt", "trigger": pick["trigger"]},
                             exam=pick["exam"] if pick["exam"] in catalog.LIVE else None)
        return {"show": True, "reason": "value_moment", "trigger": pick["trigger"], "ref": pick["ref"],
                "exam": pick["exam"], "text": text, "dismissible": True,
                "note": "One payment, no auto-renewal. Everything you use now stays free."}

    def dismiss(self, student: str) -> bool:
        with self.db.tx() as c:
            n = c.execute("UPDATE upgrade_prompts SET dismissed_at=? WHERE id=(SELECT id FROM upgrade_prompts "
                          "WHERE student=? AND dismissed_at IS NULL ORDER BY id DESC LIMIT 1)",
                          (self._clock().strftime("%Y-%m-%d %H:%M:%S"), student)).rowcount
        return bool(n)
