"""dev(7) review P0.2: one logical check = one unit, one checker run, one complete record, even when a write fails
part-way or the same request arrives twice at once."""
import pytest

from test_v22_modalities import QID, WRONG, world  # noqa: F401  (fixture)

BODY = {"cartridge": "sat_math", "question_id": QID, "working": "\n".join(WRONG)}


def _counts(db, sid):
    one = lambda sql: db.one(sql, (sid,))["n"] or 0  # noqa: E731
    return {"units": one("SELECT SUM(n) n FROM usage WHERE student=? AND kind='check'"),
            "events": one("SELECT COUNT(*) n FROM learning_events WHERE student=? AND kind LIKE 'attempt:%'"),
            "attempts": one("SELECT COUNT(*) n FROM attempts WHERE student=?"),
            # analytics rows are pseudonymous (no student id); each test has one account in a fresh database
            "analytics": db.one("SELECT COUNT(*) n FROM analytics_events WHERE event='answer_checked'")["n"],
            "state": (dict(db.one("SELECT state FROM check_attempts WHERE student=?", (sid,)) or {})).get("state")}


def _once(target, name, monkeypatch):
    """Make target.name fail on its first call only."""
    real, calls = getattr(target, name), {"n": 0}

    def flaky(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("injected failure")
        return real(*a, **k)
    monkeypatch.setattr(target, name, flaky)
    return calls


@pytest.mark.parametrize("where", ["learning", "analytics", "profile"])
def test_a_failure_between_stores_is_finished_by_the_retry_without_duplicates(world, monkeypatch, where):
    client, db, app, account = world
    sid, h = account(f"fault-{where}@example.test")
    target, name = {"learning": (app.state.learning, "observe"), "analytics": (app.state.analytics, "answer"),
                    "profile": (app.state.profiles, "save")}[where]
    _once(target, name, monkeypatch)
    checked_calls = {"n": 0}
    real_check = app.state.checker.check

    def counting(*a, **k):
        checked_calls["n"] += 1
        return real_check(*a, **k)
    monkeypatch.setattr(app.state.checker, "check", counting)
    body = {**BODY, "attempt_key": f"fault-key-{where}"}
    r1 = client.post("/v1/check", headers=h, json=body)
    assert r1.status_code == 200 and r1.json()["verdict"] == "incorrect"     # the stored result is still returned
    assert _counts(db, sid)["state"] == "checked"                              # ... and a write is still pending
    r2 = client.post("/v1/check", headers=h, json=body)
    assert r2.status_code == 200 and r2.json()["check_id"] == r1.json()["check_id"]
    c = _counts(db, sid)
    assert c == {"units": 1, "events": 1, "attempts": 1, "analytics": 1, "state": "completed"}, c
    assert checked_calls["n"] == 1                                             # the checker ran once


def test_reconciliation_finishes_a_half_recorded_check_without_a_retry(world, monkeypatch):
    client, db, app, account = world
    sid, h = account("reconcile@example.test")
    _once(app.state.analytics, "answer", monkeypatch)
    client.post("/v1/check", headers=h, json={**BODY, "attempt_key": "reconcile-key-1"})
    assert _counts(db, sid)["state"] == "checked"
    assert app.state.reconcile_checks()["finished"] == 1
    assert _counts(db, sid) == {"units": 1, "events": 1, "attempts": 1, "analytics": 1, "state": "completed"}
    assert app.state.reconcile_checks()["finished"] == 0                        # nothing left to do


def test_a_checker_failure_refunds_and_the_retry_is_billed_once(world, monkeypatch):
    client, db, app, account = world
    sid, h = account("checkerfail@example.test")
    _once(app.state.checker, "check", monkeypatch)
    body = {**BODY, "attempt_key": "checker-fail-1"}
    with pytest.raises(RuntimeError):
        client.post("/v1/check", headers=h, json=body)
    assert _counts(db, sid)["units"] == 0 and _counts(db, sid)["state"] == "failed"
    assert client.post("/v1/check", headers=h, json=body).status_code == 200
    assert _counts(db, sid) == {"units": 1, "events": 1, "attempts": 1, "analytics": 1, "state": "completed"}


def test_a_duplicate_while_the_first_is_running_is_refused_not_rechecked(world, monkeypatch):
    client, db, app, account = world
    sid, h = account("dup@example.test")
    seen = {}

    def during(*a, **k):                     # the duplicate arrives while the first request is inside the checker
        seen["dup"] = client.post("/v1/check", headers=h, json={**BODY, "attempt_key": "dup-key-0001"})
        return real(*a, **k)
    real = app.state.checker.check
    monkeypatch.setattr(app.state.checker, "check", during)
    first = client.post("/v1/check", headers=h, json={**BODY, "attempt_key": "dup-key-0001"})
    assert first.status_code == 200
    assert seen["dup"].status_code == 409 and seen["dup"].json()["code"] == "check_in_progress"
    assert _counts(db, sid) == {"units": 1, "events": 1, "attempts": 1, "analytics": 1, "state": "completed"}


def test_a_claim_left_by_a_dead_request_is_taken_over_and_billed_once(world):
    client, db, app, account = world
    sid, h = account("dead@example.test")
    with db.tx() as c:                       # a request claimed, paid and died before a result
        c.execute("INSERT INTO check_attempts(student, attempt_key, input_mode, state, lease_until, billed) "
                  "VALUES (?,?,?,?,?,1)", (sid, "typed:dead-key-0001", "typed", "processing", "2000-01-01 00:00:00"))
        c.execute("INSERT INTO usage(student, kind, day, n) VALUES (?, 'check', date('now'), 1)", (sid,))
    r = client.post("/v1/check", headers=h, json={**BODY, "attempt_key": "dead-key-0001"})
    assert r.status_code == 200
    assert _counts(db, sid) == {"units": 1, "events": 1, "attempts": 1, "analytics": 1, "state": "completed"}
