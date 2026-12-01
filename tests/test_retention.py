"""Retention purge: expired OCR rows, tickets and logs are hard-deleted; live data is kept."""

import asyncio
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from prepzy_check import retention
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.notifications import Notifications
from prepzy_check.skill_profile import ProfileStore


def _ts(**delta):
    return (datetime.now(timezone.utc) - timedelta(**delta)).strftime("%Y-%m-%d %H:%M:%S")


def _seed(db):
    n = Notifications(db)
    with db.tx() as c:
        for pid, age in (("old", {"minutes": 30}), ("fresh", {"minutes": 1})):
            c.execute("INSERT INTO photo_check_previews(id, student, cartridge, question_text, "
                      "lines_json, created) VALUES (?,?,?,?,?,?)",
                      (pid, "s_1", "sat_math", "q", '[{"text":"x=2"}]', _ts(**age)))
        for age in ({"days": 31}, {"days": 1}):
            c.execute("INSERT INTO request_latency(feature, duration_ms, status, created) "
                      "VALUES ('typed_check', 5, 200, ?)", (_ts(**age),))
        for ref, status, age in (("co_old", "created", 40), ("co_old2", "created:order_1", 40),
                                 ("co_paid", "paid", 400), ("co_new", "created", 1)):
            c.execute("INSERT INTO checkouts(ref, student, plan, provider, currency, amount, "
                      "status, created) VALUES (?,?,?,?,?,?,?,?)",
                      (ref, "s_1", "pass_month", "stripe", "USD", 1400, status, _ts(days=age)))
    now = datetime.now(timezone.utc)
    n.notify("s_1", "streak", "reminder", "old", "b", dedupe="a", expires_in=timedelta(days=1),
             now=now - timedelta(days=10))                       # expired 9 days ago
    n.notify("s_1", "streak", "reminder", "recent", "b", dedupe="b", expires_in=timedelta(days=7))
    n.notify("s_1", "payment", "transactional", "receipt-old", "b", dedupe="c", expires_in=None,
             now=now - timedelta(days=100))
    n.notify("s_1", "payment", "transactional", "receipt-new", "b", dedupe="d", expires_in=None)


def test_purge_deletes_only_expired_rows():
    db = Store(":memory:")
    _seed(db)
    out = retention.purge_expired(db)
    assert out["photo_check_previews"] == 1 and out["request_latency"] == 1
    assert out["checkouts_unpaid"] == 2 and out["notifications"] == 2
    assert [r["id"] for r in db.all("SELECT id FROM photo_check_previews")] == ["fresh"]
    assert db.one("SELECT COUNT(*) n FROM request_latency")["n"] == 1
    assert {r["ref"] for r in db.all("SELECT ref FROM checkouts")} == {"co_paid", "co_new"}
    assert {r["title"] for r in db.all("SELECT title FROM notifications")} == \
        {"recent", "receipt-new"}
    assert retention.purge_expired(db) == {k: 0 for k in out}      # idempotent


def test_purge_tolerates_missing_optional_tables_and_never_raises():
    db = Store(":memory:")             # notifications table not created yet
    assert retention.purge_expired(db)["notifications"] == 0


def test_every_period_is_defined_in_the_constants_module():
    for name in ("PURGE_INTERVAL_SECONDS", "PHOTO_PREVIEW_MINUTES", "REQUEST_LATENCY_DAYS",
                 "NOTIFICATION_AFTER_EXPIRY_DAYS", "NOTIFICATION_MAX_AGE_DAYS",
                 "ABANDONED_CHECKOUT_DAYS"):
        assert getattr(retention, name) > 0
    assert set(retention.POLICY) >= {"photo_check_previews", "request_latency", "notifications"}


def test_purge_loop_runs_repeatedly_in_background():
    db = Store(":memory:")

    async def scenario():
        task = asyncio.create_task(retention.purge_loop(db, interval=0.05))
        await asyncio.sleep(0.02)
        with db.tx() as c:
            c.execute("INSERT INTO request_latency(feature, duration_ms, status, created) "
                      "VALUES ('x', 1, 200, ?)", (_ts(days=60),))
        await asyncio.sleep(0.3)               # next tick must remove it
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    asyncio.run(scenario())
    assert db.one("SELECT COUNT(*) n FROM request_latency")["n"] == 0


def test_app_startup_starts_the_scheduled_purge(tmp_path, monkeypatch):
    monkeypatch.setattr(retention, "PURGE_INTERVAL_SECONDS", 0.05)
    db = Store(":memory:")
    app = create_app(store=ProfileStore(tmp_path, b"0123456789abcdef-secret"),
                     serve_web=False, db=db)
    with TestClient(app):                      # entering the context runs the lifespan
        with db.tx() as c:
            c.execute("INSERT INTO photo_check_previews(id, student, cartridge, lines_json, created)"
                      " VALUES ('p','s_1','sat_math','[]',?)", (_ts(minutes=45),))
        import time
        for _ in range(40):
            if db.one("SELECT COUNT(*) n FROM photo_check_previews")["n"] == 0:
                break
            time.sleep(0.05)
    assert db.one("SELECT COUNT(*) n FROM photo_check_previews")["n"] == 0
