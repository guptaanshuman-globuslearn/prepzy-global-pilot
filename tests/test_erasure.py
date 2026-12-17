"""Account export and complete erasure; schema-driven coverage guard."""

import json

import pytest
from fastapi.testclient import TestClient

from prepzy_check import erasure
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore

CONFIRM = "ERASE MY DATA"


def _make(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    db = Store(":memory:")
    profiles = ProfileStore(tmp_path, b"0123456789abcdef-secret")
    client = TestClient(create_app(store=profiles, serve_web=False, db=db))
    return client, db, profiles


def _student(client, email):
    r = client.post("/v1/auth/signup", json={"email": email, "password": "longpass1",
                                             "country": "US", "exam": "sat_math", "accept_terms": True}).json()
    return r["student_id"], {"Authorization": "Bearer " + r["token"]}


def _wrong_answer_flow(client, h):
    carts = client.app.state.cartridges
    s = client.post("/v1/practice/sessions", json={"cartridge": "sat_math", "length": 5},
                    headers=h).json()
    for _ in range(3):
        item = client.get(f"/v1/practice/sessions/{s['session_id']}/next", headers=h).json()["item"]
        q = carts["sat_math"].questions[item["id"]]
        wrong = next((t.answer for t in q.traps if t.misconception), None) or "zzz"
        client.post(f"/v1/practice/sessions/{s['session_id']}/answer", headers=h,
                    json={"item_id": item["id"], "response": str(wrong), "seconds": 5})


def _populate(client, db, sid, h):
    _wrong_answer_flow(client, h)
    client.put("/v1/notifications/preferences", json={"daily_cap": 3}, headers=h)
    client.get("/v1/notifications", params={"cartridge": "sat_math"}, headers=h)
    assert client.post("/v1/mocks", params={"cartridge": "sat_math"}, headers=h).status_code == 200
    with db.tx() as c:
        c.execute("INSERT INTO tutor_threads(id, student, attempt_id, payload, history) "
                  "VALUES ('tt_1', ?, 1, '{\"q\":1}', '[{\"role\":\"user\",\"content\":\"hi\"}]')", (sid,))
        c.execute("INSERT INTO llm_usage(student, feature) VALUES (?, 'talk_it_through')", (sid,))
        c.execute("INSERT INTO consent_log(student, purpose, granted, at, text_version, source) "
                  "VALUES (?, 'marketing_email', 1, '2026-11-01T00:00:00+00:00', 'v', 'settings')", (sid,))
        c.execute("INSERT INTO photo_check_previews(id, student, cartridge, lines_json) "
                  "VALUES ('p1', ?, 'sat_math', '[{\"text\":\"x=1\"}]')", (sid,))
        c.execute("INSERT INTO check_attempts(student, attempt_key, input_mode) VALUES (?, 'typed:k1', 'typed')", (sid,))
        c.execute("INSERT INTO check_outcomes(student, day, verdict, input_mode, n) VALUES (?, '2026-11-30', 'needs_review', 'typed', 1)", (sid,))
        c.execute("INSERT INTO check_outcomes_exam(student, day, cartridge, verdict, input_mode, n) VALUES (?, '2026-11-30', 'sat_math', 'abstain', 'typed', 1)", (sid,))
        c.execute("INSERT INTO check_verdict_reports(id, student, check_id, verdict, working) VALUES ('cvr_t', ?, 'abc123abc123', 'incorrect', 'x = 1')", (sid,))
        c.execute("INSERT INTO guided_sessions(id, student, cartridge, item_id) VALUES ('gs_x', ?, 'sat_math', 'q')", (sid,))
        c.execute("INSERT INTO mistake_spacing(mistake_id, student, start_step) VALUES ('mk_e', ?, 1)", (sid,))
        c.execute("INSERT INTO memory_resets(student, at, counts) VALUES (?, '2026-12-01 10:00:00', '{}')", (sid,))
        c.execute("INSERT INTO subscriptions(student, plan, status, provider, provider_ref, "
                  "current_period_end) VALUES (?, 'pass_month', 'active', 'stripe', 'co_paid', "
                  "'2099-01-01T00:00:00+00:00')", (sid,))
        c.execute("INSERT INTO checkouts(ref, student, plan, provider, currency, amount, status)"
                  " VALUES ('co_paid', ?, 'pass_month', 'stripe', 'USD', 1400, 'paid')", (sid,))
        c.execute("INSERT INTO checkouts(ref, student, plan, provider, currency, amount, status)"
                  " VALUES ('co_open', ?, 'pass_month', 'stripe', 'USD', 1400, 'created')", (sid,))
        c.execute("INSERT OR IGNORE INTO targeted_mistake_sessions(session, student, cartridge, "
                  "twin_id) VALUES ('tm1', ?, 'sat_math', 'tw1')", (sid,))
        c.execute("INSERT OR IGNORE INTO mistake_progress(student, cartridge, misconception) "
                  "VALUES (?, 'sat_math', 'm1')", (sid,))
        c.execute("INSERT OR IGNORE INTO ability(student, scope, theta) VALUES (?, 'sat_math', 0.1)",
                  (sid,))
        c.execute("INSERT INTO notifications(id, student, kind, category, priority, title, body, "
                  "created, deliver_after) VALUES ('n_x', ?, 'k', 'transactional', 'normal', 't', "
                  "'b', 'x', 'x')", (sid,))
        c.execute("INSERT INTO payment_events(provider, event_id, type) VALUES ('stripe','evt_1','x')")
        c.execute("INSERT INTO password_resets(id, student, created, expires) VALUES ('pr_x', ?, 0, 0)",
                  (sid,))
        c.execute("INSERT INTO sso_identities(provider, sub, student, email) VALUES ('google', 'sub-x', ?, "
                  "'e@example.test')", (sid,))
        c.execute("INSERT INTO sso_exchanges(code_hash, student, created, expires) VALUES ('hx', ?, 0, 0)",
                  (sid,))
        c.execute("INSERT INTO guardian_requests(id, student, guardian_email, created, expires) "
                  "VALUES ('gq_x', ?, 'g@example.test', 0, 0)", (sid,))
        c.execute("INSERT INTO email_verifications(token_hash, student, email, kind, expires) "
                  "VALUES ('ev_x', ?, 'a@b.co', 'verify', 0)", (sid,))
        c.execute("INSERT INTO student_limit_overrides(student, kind, daily_limit, reason, expires, created_by) "
                  "VALUES (?, 'assistant', 50, 'beta tester', '2099-01-01 00:00:00', 'staff1')", (sid,))   # migration 0024
        c.execute("INSERT INTO goals(student, exam, hours_per_week) VALUES (?, 'sat', 5)", (sid,))
        c.execute("INSERT INTO exam_goals(student, exam, hours_per_week) VALUES (?, 'sat', 5)", (sid,))
        c.execute("INSERT INTO report_prefs(student, weekly_email) VALUES (?, 1)", (sid,))
        c.execute("INSERT INTO review_reminders(student, email, last_sent_day) VALUES (?, 1, '2026-12-01')", (sid,))   # 0036
        c.execute("INSERT INTO feedback_ratings(id, student, day, rating, comment, screen) "
                  "VALUES ('fr_x', ?, '2026-12-01', 5, 'very helpful', 'fix_success')", (sid,))   # 0037
        c.execute("INSERT INTO feedback_publish_consent(student, consent) VALUES (?, 1)", (sid,))   # 0037
        c.execute("INSERT INTO handwriting_image_optin(student, accepted, text_version, method) "
                  "VALUES (?, 1, 'handwriting-images-2026-12-v1', 'settings')", (sid,))   # 0039 (D45)
        c.execute("INSERT INTO item_reports(student, cartridge, item_id, reason, note) "
                  "VALUES (?, 'sat_math', 'q1', 'other', 'note')", (sid,))
        c.execute("INSERT INTO assistant_messages(student, thread, role, content) VALUES (?, 'th_x', 'user', 'hi')", (sid,))
        c.execute("INSERT INTO essays(id, student, prompt_id, text) VALUES ('es_x', ?, 'gre-issue-01', 'draft')", (sid,))
        c.execute("INSERT INTO guardian_consents(id, student, request_id, guardian_email_hash, "
                  "confirmed_at, ip_hash, text_version, text_sha256) VALUES ('gcn_x', ?, 'gq_x', "
                  "'h', 'x', 'h', 'v', 'h')", (sid,))
        # v0.22 maths transcription (synthetic rows; no real student image)
        c.execute("INSERT INTO tx_submissions(id, student, cartridge, modality, status) "
                  "VALUES ('txs_x', ?, 'sat_math', 'photo', 'review')", (sid,))
        c.execute("INSERT INTO tx_assets(id, submission_id, student, asset_index, media_type, size_bytes, sha256, "
                  "data_b64) VALUES ('txa_x', 'txs_x', ?, 0, 'image/png', 1, 'h', 'AA==')", (sid,))
        c.execute("INSERT INTO tx_pages(id, submission_id, student, page_index, asset_id, original_width, "
                  "original_height, view_width, view_height, transform_json, view_b64) "
                  "VALUES ('txp_x', 'txs_x', ?, 0, 'txa_x', 1, 1, 1, 1, '{}', 'AA==')", (sid,))
        c.execute("INSERT INTO tx_runs(id, submission_id, student, page_index, reader, status) "
                  "VALUES ('txr_x', 'txs_x', ?, 0, 'transcript', 'read')", (sid,))
        c.execute("INSERT INTO tx_candidates(run_id, submission_id, student, line_key, rank, latex, score_type) "
                  "VALUES ('txr_x', 'txs_x', ?, 'p0-l0', 1, 'x=1', 'fixture')", (sid,))
        c.execute("INSERT INTO tx_versions(submission_id, student, version_no, method, actor, lines_json, "
                  "parser_version, status) VALUES ('txs_x', ?, 1, 'recognition', 'reader', '[]', 'p', 'accepted')",
                  (sid,))
        c.execute("INSERT INTO tx_handoffs(submission_id, student, version_no, signature, verifier_version) "
                  "VALUES ('txs_x', ?, 1, 's', 'v')", (sid,))
        # Round 5 (migration 0027): the demo hand-off and upgrade prompts shown
        c.execute("INSERT INTO demo_attempts(student, sample_id, exam, outcome, first_wrong_line, misconception_id) "
                  "VALUES (?, 'sat-001', 'sat_math', 'found_error', 2, 'm1')", (sid,))
        c.execute("INSERT INTO upgrade_prompts(student, trigger, ref, exam, shown_at) "
                  "VALUES (?, 'pattern', 'mk_x', 'sat_math', '2026-11-17 10:00:00')", (sid,))
        # Round 5 completion (migration 0028): the server-held first-use setup stage
        c.execute("INSERT INTO onboarding_state(student, stage) VALUES (?, 'done')", (sid,))
        # WhatsApp verification (migration 0030): a code sent (hashes only) and the verified number on the account
        c.execute("INSERT INTO phone_otps(id, student, phone_hash, phone_masked, ip_hash, salt, code_hash, status, "
                  "created, expires) VALUES ('otp_x', ?, 'ph', '+91*******210', 'ih', 'salt', 'ch', 'sent', 0, 600)", (sid,))
        c.execute("UPDATE accounts SET phone_hash='ph_x', phone_masked='+91*******210', "
                  "phone_verified_at='2026-11-01 00:00:00' WHERE id=?", (sid,))
        # Task 6 (migration 0026): the learning evidence of a check on a question that is not in the bank
        c.execute("INSERT INTO offbank_evidence(id, student, attempt_id, input_mode, cartridge, question_hash, "
                  "question_text, working_hash, verdict, proven_error) VALUES ('oe_x', ?, 'ob:x', 'typed', "
                  "'sat_math', 'h', 'a question', 'w', 'incorrect', '{\"line\": 1}')", (sid,))


def test_every_student_keyed_table_is_covered_by_erasure(tmp_path, monkeypatch):
    """Fails if anyone adds a table with a `student` column without deciding what erasure does."""
    _, db, _ = _make(tmp_path, monkeypatch)
    tables = erasure.student_tables(db)
    uncovered = sorted(set(tables) - set(erasure.COVERAGE))
    assert not uncovered, f"tables keyed on a student are not covered by erasure: {uncovered}"
    stale = sorted(set(erasure.COVERAGE) - set(tables))
    assert not stale, f"COVERAGE names tables that no longer exist: {stale}"
    names = {r["name"] for r in db.all("SELECT name FROM sqlite_master WHERE type='table'")}
    leftovers = names - set(tables) - erasure.NOT_STUDENT_DATA - set(erasure.PSEUDONYMOUS) - {"sqlite_sequence"}
    assert not leftovers, f"unclassified tables (not student keyed, not in NOT_STUDENT_DATA): {leftovers}"
    assert {"learning_events", "mistakes", "notifications", "tutor_threads", "usage",
            "llm_usage", "mocks", "attempts"} <= set(tables)


def test_unknown_future_table_is_still_erased(tmp_path, monkeypatch):
    client, db, profiles = _make(tmp_path, monkeypatch)
    sid, h = _student(client, "a@b.co")
    with db.tx() as c:
        c.execute("CREATE TABLE future_thing (student TEXT, v TEXT)")
        c.execute("INSERT INTO future_thing VALUES (?, 'x')", (sid,))
    erasure.erase_student(db, profiles, sid, b"k" * 32)
    assert db.one("SELECT COUNT(*) n FROM future_thing")["n"] == 0


def test_export_is_authenticated_complete_and_has_no_secrets(tmp_path, monkeypatch):
    client, db, _ = _make(tmp_path, monkeypatch)
    sid, h = _student(client, "a@b.co")
    _, h2 = _student(client, "other@b.co")
    _populate(client, db, sid, h)
    assert client.get("/v1/me/export").status_code == 401
    assert client.get("/v1/me/export", headers={"Authorization": "Bearer forged.1.x"}).status_code == 401
    r = client.get("/v1/me/export", headers=h)
    assert r.status_code == 200 and "attachment" in r.headers["content-disposition"]
    data = r.json()
    t = data["tables"]
    assert data["student_id"] == sid
    assert t["accounts"][0]["email"] == "a@b.co"
    assert "pw_hash" not in t["accounts"][0] and "scrypt" not in r.text
    assert len(t["attempts"]) == 3 and t["learning_events"] and t["mistakes"]
    assert t["tutor_threads"][0]["history"][0]["content"] == "hi"
    assert t["checkouts"] and t["subscriptions"] and t["mocks"] and t["notification_prefs"]
    assert data["skill_profile"]["skills"]
    other = client.get("/v1/me/export", headers=h2).json()
    assert other["tables"]["attempts"] == []                      # nothing of a's leaks to b
    assert "a@b.co" not in json.dumps(other)


def test_erasure_requires_password_and_confirmation(tmp_path, monkeypatch):
    client, db, _ = _make(tmp_path, monkeypatch)
    sid, h = _student(client, "a@b.co")
    assert client.post("/v1/me/erase", json={"password": "longpass1", "confirm": CONFIRM}
                       ).status_code == 401
    assert client.post("/v1/me/erase", json={"password": "wrong-pass", "confirm": CONFIRM},
                       headers=h).status_code == 403
    assert client.post("/v1/me/erase", json={"password": "longpass1", "confirm": "yes"},
                       headers=h).status_code == 422
    assert db.one("SELECT 1 FROM accounts WHERE id=?", (sid,)) is not None


def test_erasure_removes_everything_across_every_table_but_keeps_pseudonymised_payments(
        tmp_path, monkeypatch):
    client, db, profiles = _make(tmp_path, monkeypatch)
    sid, h = _student(client, "a@b.co")
    other_id, h2 = _student(client, "other@b.co")
    _populate(client, db, sid, h)
    _wrong_answer_flow(client, h2)
    other_attempts = db.one("SELECT COUNT(*) n FROM attempts WHERE student=?", (other_id,))["n"]
    key_file = profiles.folder / f"{profiles._key(sid)}.json"
    assert key_file.exists()
    tables = erasure.student_tables(db)
    for table, key in tables.items():                             # populated precondition
        if table in ("notification_prefs",):
            continue
        assert db.one(f"SELECT COUNT(*) n FROM {table} WHERE {key}=?", (sid,))["n"] > 0, table
    r = client.post("/v1/me/erase", json={"password": "longpass1", "confirm": CONFIRM}, headers=h)
    assert r.status_code == 200 and r.json()["erased"] is True
    for table, key in tables.items():
        assert db.one(f"SELECT COUNT(*) n FROM {table} WHERE {key}=?", (sid,))["n"] == 0, table
    assert not key_file.exists()
    kept = db.all("SELECT * FROM checkouts")
    assert len(kept) == 1 and kept[0]["ref"] == "co_paid" and kept[0]["status"] == "paid"
    assert kept[0]["student"].startswith("erased_") and sid not in kept[0]["student"]
    # no trace of the identity anywhere in the database
    for t in db.all("SELECT name FROM sqlite_master WHERE type='table'"):
        for row in db.all(f"SELECT * FROM {t['name']}"):
            assert "a@b.co" not in json.dumps(dict(row), default=str)
            if t["name"] != "checkouts":
                assert sid not in json.dumps(dict(row), default=str), t["name"]
    assert client.get("/v1/me", headers=h).status_code == 401      # token is dead
    assert client.post("/v1/auth/signin", json={"email": "a@b.co", "password": "longpass1"}
                       ).status_code == 401
    assert db.one("SELECT COUNT(*) n FROM attempts WHERE student=?", (other_id,))["n"] == other_attempts
    assert client.get("/v1/me", headers=h2).status_code == 200    # other student untouched
    assert client.get("/v1/me/export", headers=h).status_code == 401
