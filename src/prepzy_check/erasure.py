"""Student data export (portability / access) and complete erasure (right to erasure).

Both work from the live database schema, not from a hand-kept table list, so a table added
later cannot silently escape either of them:

  * export_student  returns every column of every row keyed on the student, minus secrets
                    (EXPORT_REDACT), plus the file-based skill profile.
  * erase_student   deletes every row keyed on the student in ONE transaction, then deletes the
                    skill-profile file. The only things kept are those payment/tax law requires:
                    PAID checkouts, rewritten to a pseudonym (REASON in KEEP_PSEUDONYMISED).
                    Any student-keyed table not named in COVERAGE is still deleted from (fail
                    safe) and logged; tests/test_erasure.py fails until it is named there.

A column is "keyed on the student" if it is named `student` (every table but `accounts`) or it
is `accounts.id`. `payment_events` has no student column: it holds provider event ids only.

Pseudonymous tables (PSEUDONYMOUS) hold a keyed hash of the student id instead of the id itself
(v0.18 `analytics_events`, see analytics.py). They are still personal data: erasure deletes the
student's rows and the export includes them, both by recomputing the hash from the student id.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
from datetime import datetime, timezone

from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore

log = logging.getLogger("prepzy.erasure")

STUDENT_COLUMN = "student"
ACCOUNT_TABLE = "accounts"            # keyed by its own `id`

# table -> what erasure does. Every student-keyed table must appear (enforced by a test).
DELETE = "delete"
KEEP_PSEUDONYMISED = "keep_pseudonymised"
COVERAGE: dict[str, str] = {
    "accounts": DELETE,
    "ability": DELETE,
    "attempts": DELETE,
    "sessions": DELETE,
    "targeted_mistake_sessions": DELETE,
    "mistake_progress": DELETE,
    "subscriptions": DELETE,              # an entitlement, not a legal record
    "usage": DELETE,
    "checkouts": KEEP_PSEUDONYMISED,      # paid rows only: payment/tax law; unpaid rows deleted
    "tutor_threads": DELETE,
    "llm_usage": DELETE,                  # per-call AI usage and cost (v0.18 ai_cost.py); totals live on in ai_spend
    "photo_check_previews": DELETE,
    "learning_events": DELETE,
    "mistakes": DELETE,
    "remediation_episodes": DELETE,      # v0.22.1 (migration 0017)
    "check_attempts": DELETE,            # v0.22.1 (migration 0018)
    "check_outcomes": DELETE,            # migration 0031: daily verdict counts (pilot monitor)
    "check_outcomes_exam": DELETE,       # migration 0034: the same counts per exam section
    "check_verdict_reports": DELETE,     # migration 0032: "this verdict looks wrong" reports
    "guided_sessions": DELETE,           # v0.22.1 (migration 0021): Solve it step by step
    "student_limit_overrides": DELETE,     # migration 0024: a per-student limit with reason and expiry (CMS)
    "legal_acceptance": DELETE,          # migration 0022: Terms, Privacy and research-consent records
    "notifications": DELETE,
    "notification_prefs": DELETE,
    "mocks": DELETE,
    "auth_sessions": DELETE,              # signed-in devices
    "refresh_tokens": DELETE,
    "password_resets": DELETE,            # reset links
    "guardian_requests": DELETE,          # consent links
    "guardian_consents": DELETE,          # consent evidence goes with the account it belongs to
    "sso_identities": DELETE,             # provider subject ids linked to the account
    "sso_exchanges": DELETE,              # one-time sign-in hand-off codes
    "goals": DELETE,
    "exam_goals": DELETE,                 # one goal per exam (migration 0040)
    "assistant_messages": DELETE,         # v0.15 Ask Prepzy chat (30-day retention)                      # v0.15 study goal (exam, target, date, hours)
    "essays": DELETE,                     # v0.15 writing workspace drafts
    "email_verifications": DELETE,        # v0.15 sign-up verification links
    "report_prefs": DELETE,               # v0.17 weekly-report email opt-in (memory.py)
    "review_reminders": DELETE,           # migration 0036: reviews-due email preference and last day sent (B4)
    "feedback_ratings": DELETE,           # migration 0037: in-app ratings, optional comments, site approvals
    "feedback_publish_consent": DELETE,   # migration 0037: the student's consent to be quoted on the website
    "consent_log": DELETE,                # v0.16 marketing-email consent grants / withdrawals
    "item_reports": DELETE,               # v0.17 question reports (free-text note is personal data)
    # v0.22 maths transcription (migration 0014, docs/54): original photos/PDFs, page views, readings,
    # versions and check hand-offs. All deleted; the export lists them (image bytes as base64).
    "tx_submissions": DELETE,
    "tx_assets": DELETE,
    "tx_pages": DELETE,
    "tx_runs": DELETE,
    "tx_candidates": DELETE,
    "tx_versions": DELETE,
    "tx_handoffs": DELETE,
    # D45 (migration 0039): each choice to keep handwritten pages 12 months (adults only); the marked uploads are tx_* above
    "handwriting_image_optin": DELETE,
    # Round 5 (migration 0027, A5/A6): the demo hand-off (source 'demo', never evidence) and upgrade prompts shown
    "demo_attempts": DELETE,
    "upgrade_prompts": DELETE,
    # Round 5 completion (migration 0028): the server-held first-use setup stage (replaces a browser-only flag)
    "onboarding_state": DELETE,
    # Task 6 (migration 0026): the learning evidence of a check on a question that is not in the bank
    "offbank_evidence": DELETE,
    # WhatsApp phone verification (migration 0030): one row per code sent (salted code hash, keyed phone and address
    # hashes, masked number). The verified number itself lives on the accounts row, which is deleted whole.
    "phone_otps": DELETE,
    # backlog section 5 (migration 0035, personal.py): the spacing ladder restart point and the student's own resets
    "mistake_spacing": DELETE,
    "memory_resets": DELETE,
}
# Tables keyed by a pseudonym of the student (analytics.subject_key), not by the raw id.
# {table: key column}. Erased (DELETE) and exported by recomputing the key.
PSEUDONYMOUS: dict[str, str] = {
    "analytics_events": "subject",        # v0.18 product analytics (13-month retention)
    "funnel_events": "subject",           # Round 5 funnel events (funnel_events.py), same pseudonym
    "funnel_outcomes": "subject",         # Round 5 learning outcomes derived from the ledger, same pseudonym
}
# Tables with no student column and nothing personal, intentionally outside erasure.
NOT_STUDENT_DATA = {"schema_migrations", "skill_profiles", "item_stats", "payment_events", "request_latency", "auth_throttle",
                    "sso_states",
                    "item_status", "item_audit",
                    "ai_spend", "ai_cost_alerts",
                    "checker_v2_audit",       # Round 5: reviewed rollout outcomes, keyed by an opaque evidence id only
                    # v0.19 CMS (migration 0009, docs/48): staff accounts, content and work allocation. No student
                    # column; staff data is employment data with its own retention (retention.py, docs/48).
                    "staff_users", "staff_sessions", "staff_login_failures", "cms_audit", "cms_meta",
                    "content_revisions", "content_published", "revision_comments", "item_reviews",
                    "review_batches", "review_assignments", "mock_locks", "job_runs", "ai_holds",
                    "content_person_approvals",   # freeze brief T1 (migration 0033): staff approvals, no student column
                    # v0.19 AI configuration (migration 0010, ai_routing.py): features, models, routes, jobs
                    "ai_feature_config", "ai_feature_history", "ai_generation_routes", "ai_generation_jobs",
                    # v0.22.1 learning ledger reconciliation watermark (migration 0015): no student column
                    "learning_ledger_meta",
                    # Session 4.4 (migration 0025): the marketing chat has no account. Counters (keyed hash, no text) and
                    # the email a visitor chose to give; retention.py deletes both, SiteChat.delete_contacts erases by email
                    "site_chat_usage", "site_contacts",
                    # 1 Dec 2026 (migration 0038): "Request a demo" from a visitor with no account. retention.py deletes it,
                    # DemoRequests.erase_email erases by email, and erase_student below deletes the rows for the account email
                    "demo_requests",
                    # v0.22.1 Round 2 (migration 0019): staff sign-off of cross-exam concept mappings
                    "concept_mapping_reviews",
                    # Round 4 session 4.6 (migration 0024): two-person change queue; item and staff ids only
                    "cms_change_requests"}  # v0.18 AI cost: daily totals and alert de-dupe, no student column   # v0.17 question state + audit: no student column, by design           # sign-in handshake: random nonce and verifier, no student id

# secrets never leave the server; the phone pseudonym, salts, code hashes and address hashes are server-side keyed
# values of no use to the student (the export still shows the masked number and when it was verified)
EXPORT_REDACT = {("accounts", "pw_hash"), ("accounts", "phone_hash"),
                 ("phone_otps", "phone_hash"), ("phone_otps", "ip_hash"), ("phone_otps", "salt"),
                 ("phone_otps", "code_hash")}
JSON_COLUMNS = {"props", "payload", "history", "state", "lines_json", "result_json", "items",
                "distinct_items", "detail", "action", "channels",
                "transform_json", "quality_json", "config_json", "anchor_json", "structures_json",
                "proven_error", "diagnosis", "counts"}


def student_tables(store: Store) -> dict[str, str]:
    """{table: key column} for every table in the database keyed on a student."""
    out: dict[str, str] = {}
    for t in store.all("SELECT name FROM sqlite_master WHERE type='table' "
                       "AND name NOT LIKE 'sqlite_%'"):
        cols = {r["name"] for r in store.all(f"PRAGMA table_info({t['name']})")}
        if t["name"] == ACCOUNT_TABLE:
            out[t["name"]] = "id"
        elif STUDENT_COLUMN in cols:
            out[t["name"]] = STUDENT_COLUMN
    return out


def pseudonym(secret: bytes, student: str) -> str:
    """Stable, non-reversible stand-in id for retained payment rows (keyed hash)."""
    return "erased_" + hmac.new(secret, f"erase|{student}".encode(), hashlib.sha256).hexdigest()[:20]


def _decode(col: str, value):
    if col in JSON_COLUMNS and isinstance(value, str):
        try:
            return json.loads(value)
        except ValueError:
            return value
    return value


def _table_exists(store: Store, table: str) -> bool:
    return store.one("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)) is not None


def pseudonymous_keys(student: str, secret: bytes | None) -> dict[str, str]:
    """{table: the student's key in that table} for PSEUDONYMOUS tables (needs the server secret)."""
    if secret is None:
        return {}
    from prepzy_check import analytics
    key = analytics.subject_key(analytics.analytics_secret(secret), student)
    return {table: key for table in PSEUDONYMOUS}


def export_student(store: Store, profiles: ProfileStore | None, student: str,
                   pseudonym_secret: bytes | None = None) -> dict:
    out: dict = {"format": "prepzy-export-v1",
                 "exported_at": datetime.now(timezone.utc).isoformat(),
                 "student_id": student, "tables": {}}
    for table, key in sorted(student_tables(store).items()):
        rows = []
        for row in store.all(f"SELECT * FROM {table} WHERE {key}=?", (student,)):
            rows.append({c: _decode(c, row[c]) for c in row.keys()
                         if (table, c) not in EXPORT_REDACT})
        out["tables"][table] = rows
    for table, value in pseudonymous_keys(student, pseudonym_secret).items():
        if _table_exists(store, table):
            key = PSEUDONYMOUS[table]
            out["tables"][table] = [{c: _decode(c, row[c]) for c in row.keys() if c != "id"}
                                    for row in store.all(f"SELECT * FROM {table} WHERE {key}=? ORDER BY id",
                                                         (value,))]
    if profiles is not None:
        p = profiles.load(student, profiles.issue_token(student))
        out["skill_profile"] = {"skills": {k: {"mastery": v.mastery, "observations": v.observations,
                                               "last_verdict": v.last_verdict}
                                           for k, v in p.skills.items()},
                                "misconceptions": p.misconceptions, "history": p.history}
    out["notes"] = ("Payment records are included without provider secrets. Answer keys and "
                    "content are not student data and are not included. analytics_events, funnel_events and "
                    "funnel_outcomes are product-analytics records stored under a pseudonymous key instead of your id.")
    return out


def erase_student(store: Store, profiles: ProfileStore | None, student: str,
                  pseudonym_secret: bytes) -> dict:
    """Erase everything about the student. Returns counts per table. Idempotent."""
    tables = student_tables(store)
    pseud = pseudonym(pseudonym_secret, student)
    counts: dict[str, int] = {}
    with store.tx() as c:
        # a demo request is keyed by email, not by student: delete those made with this account's email (migration 0038)
        if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='demo_requests'").fetchone():
            row = c.execute(f"SELECT email FROM {ACCOUNT_TABLE} WHERE id=?", (student,)).fetchone()
            if row and row[0]:
                counts["demo_requests"] = c.execute("DELETE FROM demo_requests WHERE email=?",
                                                    (str(row[0]).strip().lower(),)).rowcount
        for table, key in tables.items():
            if table == "checkouts":
                c.execute("UPDATE checkouts SET student=? WHERE student=? AND status='paid'",
                          (pseud, student))
                counts[table] = c.execute("DELETE FROM checkouts WHERE student=?",
                                          (student,)).rowcount
                continue
            if table not in COVERAGE:
                log.error("erasure: table %s has a student column but is not in COVERAGE; "
                          "deleting from it anyway", table)
            counts[table] = c.execute(f"DELETE FROM {table} WHERE {key}=?", (student,)).rowcount
        for table, value in pseudonymous_keys(student, pseudonym_secret).items():
            if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
                counts[table] = c.execute(f"DELETE FROM {table} WHERE {PSEUDONYMOUS[table]}=?",
                                          (value,)).rowcount
    if profiles is not None:
        profiles.erase(student, profiles.issue_token(student))
    return {"erased": True, "rows_deleted": counts,
            "retained": "paid payment records, pseudonymised, as required by payment/tax law"}
