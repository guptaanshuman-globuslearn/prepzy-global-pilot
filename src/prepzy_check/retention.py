"""Data retention: how long short-lived student data may live, and the purge that enforces it.

All retention periods live in this one module so they can be reviewed, audited and changed in
one place. Everything here is HARD deletion (rows are removed, not flagged).

What is deliberately NOT purged here:
  * payment records (`checkouts` that were paid, `payment_events`, `subscriptions`): kept for
    tax/accounting law; they are pseudonymised, not deleted, on account erasure (erasure.py).
  * learning data (attempts, learning_events, mistakes, remediation_episodes, profile): kept while the account lives,
    removed on erasure. Whether an inactivity-based expiry is also needed is a policy decision
    for the company's lawyer (see docs/29_LAUNCH_READINESS_V013.md).

The purge runs (a) once at app start, (b) every PURGE_INTERVAL_SECONDS in a background task
(`purge_loop`, started from the app lifespan in api.py) and (c) on demand via `purge_expired`.
It never raises: a failing rule is logged and the remaining rules still run.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime, timedelta, timezone

from prepzy_check.db import Store
from prepzy_check.observability import METRICS

log = logging.getLogger("prepzy.retention")

# ---------------------------------------------------------------- retention periods (constants)
PURGE_INTERVAL_SECONDS = 600          # how often the background purge runs
PHOTO_PREVIEW_MINUTES = 20            # OCR text of a student's photo: readable 15 min, row gone at 20
GUIDED_SESSION_DAYS = 30              # Solve it step by step sessions (guided.py, migration 0021)
CHECK_ATTEMPT_DAYS = 1                # retry window for one logical check (check_attempts, migration 0018)
CHECK_OUTCOME_DAYS = 180              # daily verdict counts per student (check_outcomes, migration 0031)
VERDICT_REPORT_DAYS = 90              # "this verdict looks wrong" reports (check_verdict_reports, migration 0032)
FEEDBACK_RATING_DAYS = 365            # in-app ratings and comments (feedback_ratings, migration 0037): a year of trend
REQUEST_LATENCY_DAYS = 30             # route latency log (no student id is stored in it)
NOTIFICATION_AFTER_EXPIRY_DAYS = 7    # in-app messages: grace after their own expiry time
NOTIFICATION_MAX_AGE_DAYS = 90        # in-app messages with no expiry (e.g. payment receipts)
AUTH_SESSION_GRACE_DAYS = 1           # expired/revoked sign-in sessions and spent refresh tokens
AUTH_THROTTLE_SECONDS = 3600          # failed-login log; the longest rate-limit window is 1 hour
GUARDIAN_REQUEST_DAYS = 30            # expired or answered guardian-consent links
CHAT_RETENTION_DAYS = 30             # Ask Prepzy conversations
ITEM_REPORT_CLOSED_DAYS = 180         # closed question reports, counted from resolution; open ones are kept
ABANDONED_CHECKOUT_DAYS = 30          # checkout refs never paid (status 'created...', 'pending' or
                                      # 'failed'); paid ones are kept. Stripe delayed methods settle
                                      # well inside this window, so a pending row outlives its payment.
LLM_USAGE_DAYS = 90                   # per-call AI usage rows (student, feature, tokens, cost); totals stay in ai_spend
FUNNEL_DAYS = 396                     # Round 5 funnel events and outcomes (pseudonymous): 13 months, as analytics
UPGRADE_PROMPT_DAYS = 400             # Round 5 upgrade prompts shown (frequency limits need the last ones only)
DEMO_ATTEMPT_DAYS = 90                # Round 5 demo hand-off result (source 'demo'; never evidence)
ANALYTICS_EVENT_DAYS = 396            # v0.18 product analytics: 13 months (year-on-year + a month of slack)
STAFF_SESSION_GRACE_DAYS = 1          # v0.19 CMS staff sessions, after expiry or revocation (docs/48 s.8)
STAFF_LOGIN_FAILURE_DAYS = 1          # v0.19 CMS lockout log (hashed email / ip keys); the window is 15 min
TRANSCRIPTION_DEFAULT_DAYS = 30       # v0.22 maths transcription: originals, views, readings, versions (docs/54)
HANDWRITING_OPTIN_DAYS = 365          # D45: uploads of an adult who opted in to keeping their pages (handwriting_optin.py)
SITE_CONTACT_DAYS = 180               # Session 4.4: emails and messages from the public contact form / chat (site_chat.py)
DEMO_REQUEST_DAYS = 180              # 1 Dec: 'Request a demo' form on the home page (demo_requests.py, migration 0038)
SITE_CHAT_USAGE_DAYS = 2              # per-day marketing-chat counters (a keyed hash of the visitor, never the address)
OFFBANK_TEXT_DAYS = 30                # Task 6: the typed question and the first wrong line kept with an off-bank evidence record
PHONE_OTP_DAYS = 2                    # WhatsApp verification codes sent (whatsapp_otp.py); the longest send limit is 24 hours
JOB_RUN_DAYS = 90                      # scheduler job claims (no student data)

POLICY: dict[str, str] = {
    "phone_otps": (f"{PHONE_OTP_DAYS} days after the code was sent (salted code hash, keyed number and address hashes, "
                   "masked number; they double as the resend and daily-limit counters); removed on erasure"),
    "accounts.phone_*": ("the verified WhatsApp number is kept as a keyed hash plus a masked display value while the "
                         "account lives (never the full number); the student can remove it in Settings; removed on erasure"),
    "offbank_evidence": (f"the record (hashes, verdict, versions, proven error, diagnosis) lives with the account like "
                         f"learning_events; the question text and the wrong line's text are set to NULL after "
                         f"{OFFBANK_TEXT_DAYS} days; never in the research export; removed on erasure"),
    "tx_* (maths transcription)": (f"{TRANSCRIPTION_DEFAULT_DAYS} days by default "
                                   "(PREPZY_TRANSCRIPTION_RETENTION_DAYS): the whole submission, original photos "
                                   "and PDFs included, is deleted together; an upload made while an adult had opted "
                                   f"in to keeping their pages (D45) is kept {HANDWRITING_OPTIN_DAYS} days from upload, "
                                   "until they withdraw (then the next run deletes it once it is past the default)"),
    "handwriting_image_optin": ("kept while the account lives (each opt-in choice with its time and text version, "
                                "adults only); removed on erasure"),
    "job_runs": f"{JOB_RUN_DAYS} days (scheduler job claims; no student data)",
    "site_contacts": f"{SITE_CONTACT_DAYS} days (email and message a visitor gave the contact form; deleted on request)",
    "demo_requests": (f"{DEMO_REQUEST_DAYS} days (name, email, exam, role and message a visitor gave the Request a demo "
                      "form; deleted on request by email, and with an erased account's email)"),
    "site_chat_usage": f"{SITE_CHAT_USAGE_DAYS} days (marketing-chat rate-limit counters; no address, no text)",
    "assistant stuck-mode events": "kept with the learning ledger (learning_events chat:* rows); removed on erasure",
    "photo_check_previews": f"{PHOTO_PREVIEW_MINUTES} minutes after creation (OCR text of photos)",
    "guided_sessions": f"{GUIDED_SESSION_DAYS} days after the last step (the working typed in a guided solve)",
    "legal_acceptance": "for the life of the account (proof of which Terms, Privacy and research-consent versions "
                        "were accepted); deleted with the account",
    "check_attempts": f"{CHECK_ATTEMPT_DAYS} day after the check (retry window; history lives in attempts)",
    "check_outcomes": f"{CHECK_OUTCOME_DAYS} days (daily counts of check verdicts; no working or text)",
    "check_outcomes_exam": f"{CHECK_OUTCOME_DAYS} days (the same daily counts per exam section)",
    "check_verdict_reports": f"{VERDICT_REPORT_DAYS} days (a student's report that a verdict looks wrong, with that working)",
    "request_latency": f"{REQUEST_LATENCY_DAYS} days",
    "student_limit_overrides": "1 day after the override's expiry (every override has one, at most 90 days)",
    "assistant_messages": f"{CHAT_RETENTION_DAYS} days (Ask Prepzy chat)",
    "notifications": (f"{NOTIFICATION_AFTER_EXPIRY_DAYS} days after expiry, or "
                      f"{NOTIFICATION_MAX_AGE_DAYS} days after creation if they never expire"),
    "auth_sessions / refresh_tokens": f"{AUTH_SESSION_GRACE_DAYS} day after expiry or revocation",
    "auth_throttle": f"{AUTH_THROTTLE_SECONDS} seconds",
    "password_resets": f"{AUTH_SESSION_GRACE_DAYS} day after expiry",
    "sso_states / sso_exchanges": f"{AUTH_SESSION_GRACE_DAYS} day after expiry",
    "guardian_requests": f"{GUARDIAN_REQUEST_DAYS} days after expiry (consent evidence is kept with the account)",
    "report_prefs": "kept while the account lives (weekly-email opt-in); removed on erasure",
    "feedback_ratings": (f"{FEEDBACK_RATING_DAYS} days (a 1-5 rating, optional comment and the screen, exam and input mode "
                         "it was given on; a year is enough to compare like periods); removed on erasure"),
    "feedback_publish_consent": ("kept while the account lives (the student's own yes or no to being quoted on the "
                                 "website); withdrawing it clears every site approval; removed on erasure"),
    "review_reminders": ("kept while the account lives (reviews-due email on/off and the last day one was sent); "
                         "removed on erasure"),
    "item_reports": f"closed reports {ITEM_REPORT_CLOSED_DAYS} days after resolution; open reports kept until resolved",
    "checkouts (unpaid)": f"{ABANDONED_CHECKOUT_DAYS} days",
    "llm_usage": (f"{LLM_USAGE_DAYS} days (per-call AI usage; monthly budgets need the current month, the cost "
                  "report the last 30 days)"),
    "ai_spend / ai_cost_alerts": "kept: daily totals per feature and model and alert de-dupe, no student column",
    "analytics_events": (f"{ANALYTICS_EVENT_DAYS} days (13 months; pseudonymous product analytics, "
                         "adults only; removed on erasure)"),
    "funnel_events / funnel_outcomes": (f"{FUNNEL_DAYS} days (13 months; pseudonymous funnel events and ledger-derived "
                                        "outcomes, adults only; removed on erasure)"),
    "upgrade_prompts": f"{UPGRADE_PROMPT_DAYS} days (which upgrade prompts were shown, for the frequency limits)",
    "demo_attempts": f"{DEMO_ATTEMPT_DAYS} days (the site demo's result handed over at sign-up; never evidence)",
    "onboarding_state": "kept while the account lives (the first-use setup stage, so any device resumes); removed on erasure",
    "email_verifications": f"{AUTH_SESSION_GRACE_DAYS} day after expiry, or as soon as used (pending sign-ups)",
    "staff_sessions": f"{STAFF_SESSION_GRACE_DAYS} day after expiry or revocation (CMS staff, docs/48)",
    "staff_login_failures": f"{STAFF_LOGIN_FAILURE_DAYS} day (CMS lockout log; hashed email and ip keys)",
}


def _table_exists(conn, name: str) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                        (name,)).fetchone() is not None


def _iso(t: datetime) -> str:
    return t.astimezone(timezone.utc).isoformat()


def transcription_days(env=None) -> int:
    import os
    env = os.environ if env is None else env
    try:
        return max(1, int(env.get("PREPZY_TRANSCRIPTION_RETENTION_DAYS", TRANSCRIPTION_DEFAULT_DAYS)))
    except ValueError:
        return TRANSCRIPTION_DEFAULT_DAYS


def purge_expired(store: Store, now: datetime | None = None) -> dict[str, int]:
    """Hard-delete everything past retention. Returns {rule: rows_deleted}. Safe to call anytime."""
    now = now or datetime.now(timezone.utc)

    epoch = int(now.timestamp())

    def cut(**delta) -> str:  # SQLite datetime() text format
        return (now - timedelta(**delta)).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")

    rules: list[tuple[str, str, str, tuple]] = [
        ("photo_check_previews", "photo_check_previews", "created < ?",
         (cut(minutes=PHOTO_PREVIEW_MINUTES),)),
        ("guided_sessions", "guided_sessions", "updated < ?", (cut(days=GUIDED_SESSION_DAYS),)),
        # only finished or failed attempts: one whose downstream writes are still pending is finished first
        ("check_attempts", "check_attempts", "created < ? AND state IN ('completed', 'failed')",
         (cut(days=CHECK_ATTEMPT_DAYS),)),
        ("check_outcomes", "check_outcomes", "day < ?", (cut(days=CHECK_OUTCOME_DAYS)[:10],)),
        ("check_outcomes_exam", "check_outcomes_exam", "day < ?", (cut(days=CHECK_OUTCOME_DAYS)[:10],)),
        ("check_verdict_reports", "check_verdict_reports", "created < ?", (cut(days=VERDICT_REPORT_DAYS),)),
        ("feedback_ratings", "feedback_ratings", "created < ?", (cut(days=FEEDBACK_RATING_DAYS),)),
        ("request_latency", "request_latency", "created < ?", (cut(days=REQUEST_LATENCY_DAYS),)),
        ("assistant_messages", "assistant_messages", "created < ?", (cut(days=CHAT_RETENTION_DAYS),)),
        ("checkouts_unpaid", "checkouts",
         "created < ? AND (status IN ('created', 'pending', 'failed') "
         "OR status LIKE 'created:%')",
         (cut(days=ABANDONED_CHECKOUT_DAYS),)),
        ("notifications", "notifications",
         "(expires IS NOT NULL AND expires < ?) OR (expires IS NULL AND created < ?)",
         (_iso(now - timedelta(days=NOTIFICATION_AFTER_EXPIRY_DAYS)),
          _iso(now - timedelta(days=NOTIFICATION_MAX_AGE_DAYS)))),
        # auth lifecycle tables hold epoch seconds
        ("auth_sessions", "auth_sessions",
         "expires < ? OR (revoked_at IS NOT NULL AND revoked_at < ?)",
         (epoch - AUTH_SESSION_GRACE_DAYS * 86400, epoch - AUTH_SESSION_GRACE_DAYS * 86400)),
        ("refresh_tokens", "refresh_tokens", "expires < ?",
         (epoch - AUTH_SESSION_GRACE_DAYS * 86400,)),
        ("auth_throttle", "auth_throttle", "at < ?", (epoch - AUTH_THROTTLE_SECONDS,)),
        ("guardian_requests", "guardian_requests", "expires < ?",
         (epoch - GUARDIAN_REQUEST_DAYS * 86400,)),
        ("sso_states", "sso_states", "expires < ?", (epoch - AUTH_SESSION_GRACE_DAYS * 86400,)),
        ("sso_exchanges", "sso_exchanges", "expires < ?", (epoch - AUTH_SESSION_GRACE_DAYS * 86400,)),
        ("phone_otps", "phone_otps", "created < ?", (epoch - PHONE_OTP_DAYS * 86400,)),
        ("password_resets", "password_resets", "expires < ?",
         (epoch - AUTH_SESSION_GRACE_DAYS * 86400,)),
        ("item_reports", "item_reports", "status = 'closed' AND resolved_at < ?",
         (cut(days=ITEM_REPORT_CLOSED_DAYS),)),
        ("llm_usage", "llm_usage", "created < ?", (cut(days=LLM_USAGE_DAYS),)),
        ("job_runs", "job_runs", "started < ?", (cut(days=JOB_RUN_DAYS),)),
        ("site_contacts", "site_contacts", "created < ?", (cut(days=SITE_CONTACT_DAYS),)),
        ("demo_requests", "demo_requests", "created < ?", (cut(days=DEMO_REQUEST_DAYS),)),
        ("site_chat_usage", "site_chat_usage", "day < ?", ((now - timedelta(days=SITE_CHAT_USAGE_DAYS)).strftime("%Y-%m-%d"),)),   # scheduler claims (jobs.py)
        ("analytics_events", "analytics_events", "at < ?", (cut(days=ANALYTICS_EVENT_DAYS),)),
        ("funnel_events", "funnel_events", "at < ?", (cut(days=FUNNEL_DAYS),)),
        ("funnel_outcomes", "funnel_outcomes", "at < ?", (cut(days=FUNNEL_DAYS),)),
        ("upgrade_prompts", "upgrade_prompts", "shown_at < ?", (cut(days=UPGRADE_PROMPT_DAYS),)),
        ("demo_attempts", "demo_attempts", "created < ?", (cut(days=DEMO_ATTEMPT_DAYS),)),
        # v0.15: pending sign-ups (hashed password) and verification links
        ("email_verifications", "email_verifications", "expires < ? OR used = 1",
         (epoch - AUTH_SESSION_GRACE_DAYS * 86400,)),
        # v0.19 CMS staff (epoch seconds); cms_audit and content history are kept (docs/48 section 8)
        ("staff_sessions", "staff_sessions",
         "expires < ? OR (revoked_at IS NOT NULL AND revoked_at < ?)",
         (epoch - STAFF_SESSION_GRACE_DAYS * 86400, epoch - STAFF_SESSION_GRACE_DAYS * 86400)),
        ("staff_login_failures", "staff_login_failures", "at < ?",
         (epoch - STAFF_LOGIN_FAILURE_DAYS * 86400,)),
        # Round 4 session 4.6: a per-student limit override is gone once it has expired (plus a 1 day grace)
        ("student_limit_overrides", "student_limit_overrides", "expires < ?", (cut(days=1),)),
    ]
    try:                                          # text columns are blanked, the evidence record itself stays
        with store.tx() as conn:
            if _table_exists(conn, "offbank_evidence"):
                n = conn.execute("UPDATE offbank_evidence SET question_text=NULL, error_line_text=NULL WHERE created < ? "
                                 "AND (question_text IS NOT NULL OR error_line_text IS NOT NULL)",
                                 (cut(days=OFFBANK_TEXT_DAYS),)).rowcount
            else:
                n = 0
    except Exception:
        log.exception("retention rule failed: offbank_evidence_text")
        n = -1
    deleted: dict[str, int] = {"offbank_evidence_text": n}
    deleted.update(_purge_transcriptions(store, cut(days=transcription_days()), cut(days=HANDWRITING_OPTIN_DAYS)))
    for name, table, where, args in rules:
        try:
            with store.tx() as conn:
                if not _table_exists(conn, table):
                    deleted[name] = 0
                    continue
                deleted[name] = conn.execute(f"DELETE FROM {table} WHERE {where}", args).rowcount
        except Exception:                                   # one bad rule must not stop the rest
            log.exception("retention rule failed: %s", name)
            deleted[name] = -1
    return deleted


TX_CHILDREN = ("tx_assets", "tx_pages", "tx_runs", "tx_candidates", "tx_versions", "tx_handoffs")


def _purge_transcriptions(store: Store, tx_cut: str, keep_cut: str) -> dict[str, int]:
    """Delete whole transcription submissions past retention: the default period for everyone, or HANDWRITING_OPTIN_DAYS
    for an upload marked keep_images whose student is still opted in (D45). A withdrawn student's marks are cleared at
    withdrawal, so their uploads older than the default go on this run. Children first, in one transaction per chunk,
    so a submission is never half deleted."""
    out = {t: 0 for t in (*TX_CHILDREN, "tx_submissions")}
    try:
        with store.tx() as conn:
            if not _table_exists(conn, "tx_submissions"):
                return out
        from prepzy_check import handwriting_optin
        keepers = handwriting_optin.active_students(store)
        expired = [r["id"] for r in store.all("SELECT id, student, keep_images, created FROM tx_submissions "
                                                 "WHERE created < ?", (tx_cut,))
                   if not (r["keep_images"] and r["student"] in keepers and str(r["created"]) >= keep_cut)]
        for i in range(0, len(expired), 200):
            chunk = expired[i:i + 200]
            marks = ",".join("?" * len(chunk))
            with store.tx() as conn:
                for table in TX_CHILDREN:
                    if _table_exists(conn, table):
                        out[table] += conn.execute(f"DELETE FROM {table} WHERE submission_id IN ({marks})",
                                                   chunk).rowcount
                out["tx_submissions"] += conn.execute(f"DELETE FROM tx_submissions WHERE id IN ({marks})",
                                                      chunk).rowcount
    except Exception:                                       # one bad rule must not stop the rest
        log.exception("retention rule failed: tx_*")
        return {k: -1 for k in out}
    return out


async def purge_loop(store: Store, interval: float | None = None) -> None:
    """Background task: purge now, then every `interval` seconds until cancelled."""
    while True:
        try:
            result = await asyncio.to_thread(purge_expired, store)
            METRICS.retention_last_run = time.time()      # heartbeat read by /readyz
            if any(v > 0 for v in result.values()):
                log.info("retention purge: %s", {k: v for k, v in result.items() if v})
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("retention purge failed")
        await asyncio.sleep(PURGE_INTERVAL_SECONDS if interval is None else interval)
