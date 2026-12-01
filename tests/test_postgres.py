"""Postgres-only behaviour of the Store. Skipped unless PREPZY_TEST_POSTGRES_URL points at a server
(CI starts a postgres service container; locally: any throw-away database). With that variable set the
rest of the suite also runs on Postgres, because every ephemeral Store becomes a schema there."""

import os
import threading
import uuid
from datetime import date, datetime

import pytest

URL = os.environ.get("PREPZY_TEST_POSTGRES_URL", "")
pytestmark = pytest.mark.skipif(not URL, reason="set PREPZY_TEST_POSTGRES_URL to run the Postgres tests")

from prepzy_check import db as dbmod  # noqa: E402
from prepzy_check.db import Store  # noqa: E402


@pytest.fixture
def store():
    s = Store(":memory:")
    assert s.dialect == "postgres"
    yield s
    s.close()


def test_rows_support_index_name_keys_and_dict(store):
    store.one("SELECT 1")
    with store.tx() as c:
        c.execute("INSERT INTO item_stats(item_id, cartridge, b) VALUES (?,?,?)", ("i1", "sat_math", 0.5))
    row = store.one("SELECT item_id, cartridge, b, n FROM item_stats WHERE item_id=?", ("i1",))
    assert row[0] == "i1" and row["cartridge"] == "sat_math" and row["b"] == 0.5 and row["n"] == 0
    assert row.keys() == ["item_id", "cartridge", "b", "n"] and dict(row)["b"] == 0.5
    assert store.one("SELECT 1 FROM item_stats WHERE item_id=?", ("nope",)) is None
    assert store.all("SELECT * FROM item_stats WHERE item_id=?", ("nope",)) == []


def test_lastrowid_for_serial_tables_and_sum_stays_an_int(store):
    with store.tx() as c:
        a = c.execute("INSERT INTO attempts(student, item_id, correct) VALUES (?,?,?)", ("s", "q", True)).lastrowid
        b = c.execute("INSERT INTO attempts(student, item_id, correct) VALUES (?,?,?)", ("s", "q", False)).lastrowid
    assert isinstance(a, int) and b == a + 1
    agg = store.one("SELECT SUM(correct) k, COUNT(*) n, AVG(correct) m FROM attempts WHERE student=?", ("s",))
    assert agg["k"] == 1 and type(agg["k"]) is int and agg["n"] == 2 and agg["m"] == 0.5
    assert store.one("SELECT 1 = 1 AS t")["t"] == 1                      # booleans read back as 0/1


def test_dates_nul_bytes_and_text_timestamps(store):
    with store.tx() as c:
        c.execute("INSERT INTO usage(student, kind, day, n) VALUES (?,?,?,?)", ("s", "k", date(2026, 11, 9), 1))
        c.execute("INSERT INTO accounts(id, email, pw_hash, name) VALUES (?,?,?,?)",
                  ("a1", "x@y.zz", "h", "nu\x00ll"))
    assert store.one("SELECT day FROM usage")["day"] == "2026-11-09"
    assert store.one("SELECT name FROM accounts WHERE id=?", ("a1",))["name"] == "null"
    created = store.one("SELECT created FROM accounts WHERE id=?", ("a1",))["created"]
    assert isinstance(created, str) and len(created) == 19               # 'YYYY-MM-DD HH:MM:SS' UTC text
    datetime.strptime(created, "%Y-%m-%d %H:%M:%S")
    assert store.one("SELECT 1 FROM accounts WHERE created >= datetime('now','-1 minutes')") is not None


def test_integrity_errors_carry_sqlite_wording(store):
    with store.tx() as c:
        c.execute("INSERT INTO accounts(id, email, pw_hash) VALUES ('a','dup@x.zz','h')")
    with pytest.raises(dbmod.DbIntegrityError, match="UNIQUE constraint failed"):
        with store.tx() as c:
            c.execute("INSERT INTO accounts(id, email, pw_hash) VALUES ('b','dup@x.zz','h')")
    assert store.one("SELECT COUNT(*) n FROM accounts")["n"] == 1        # the failed tx rolled back cleanly
    with store.tx() as c:                                                # and the connection is still usable
        c.execute("INSERT INTO accounts(id, email, pw_hash) VALUES ('c','other@x.zz','h')")


def test_upsert_and_insert_or_ignore_and_null_safe_equals(store):
    with store.tx() as c:
        for _ in range(3):
            c.execute("INSERT INTO usage(student, kind, day, n) VALUES (?,?,?,1) "
                      "ON CONFLICT(student, kind, day) DO UPDATE SET n=usage.n+1", ("s", "k", "d"))
        c.execute("INSERT OR IGNORE INTO payment_events(provider, event_id) VALUES ('p','e')")
        c.execute("INSERT OR IGNORE INTO payment_events(provider, event_id) VALUES ('p','e')")
    assert store.one("SELECT n FROM usage")["n"] == 3
    assert store.one("SELECT COUNT(*) n FROM payment_events")["n"] == 1
    with store.tx() as c:
        c.execute("INSERT INTO accounts(id, email, pw_hash, guardian_email) VALUES ('n1','n1@x.zz','h',NULL)")
    assert store.one("SELECT 1 FROM accounts WHERE id='n1' AND guardian_email IS ?", (None,))
    assert store.one("SELECT 1 FROM accounts WHERE id='n1' AND guardian_email IS NOT ?", (None,)) is None


def test_sqlite_master_and_pragma_shims(store):
    assert store.one("SELECT name FROM sqlite_master WHERE type='table' AND name=?", ("accounts",))
    assert store.one("SELECT name FROM sqlite_master WHERE type='table' AND name=?", ("nope",)) is None
    cols = {r["name"] for r in store.all("PRAGMA table_info(accounts)")}
    assert {"id", "email", "pw_hash", "email_verified_at"} <= cols


def test_connection_loss_is_survived(store):
    assert store.ping()
    import psycopg
    pid = store._b.conn.info.backend_pid
    with psycopg.connect(URL, autocommit=True) as admin:
        admin.execute("SELECT pg_terminate_backend(%s)", (pid,))
    assert store.one("SELECT 1") is not None                             # read: reconnect and retry once
    pid2 = store._b.conn.info.backend_pid
    assert pid2 != pid
    with psycopg.connect(URL, autocommit=True) as admin:
        admin.execute("SELECT pg_terminate_backend(%s)", (pid2,))
    with store.tx() as c:                                                # write: next tx reconnects
        c.execute("INSERT INTO usage(student, kind, day, n) VALUES ('s','k','d',1)")
    assert store.one("SELECT n FROM usage")["n"] == 1


def test_write_transactions_are_serialised_across_app_instances():
    """Two Stores (two app tasks) share one schema; read-modify-write with no other locking must not lose
    updates, exactly as SQLite's BEGIN IMMEDIATE guaranteed within one process."""
    schema = "t_ser_" + uuid.uuid4().hex[:10]
    a, b = Store(url=URL, schema=schema), Store(url=URL, schema=schema)
    try:
        a.one("SELECT 1")
        with a.tx() as c:
            c.execute("INSERT INTO usage(student, kind, day, n) VALUES ('s','k','d',0)")

        def bump(store):
            for _ in range(15):
                with store.tx() as c:
                    n = c.execute("SELECT n FROM usage").fetchone()["n"]
                    c.execute("UPDATE usage SET n=?", (n + 1,))

        threads = [threading.Thread(target=bump, args=(s,)) for s in (a, b, a, b)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        assert a.one("SELECT n FROM usage")["n"] == 60
    finally:
        import psycopg
        a.close(); b.close()
        with psycopg.connect(URL, autocommit=True) as admin:
            admin.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


def test_two_instances_migrating_at_once_apply_each_file_once():
    schema = "t_mig_" + uuid.uuid4().hex[:10]
    stores, errors = [], []

    def start():
        try:
            stores.append(Store(url=URL, schema=schema))
        except Exception as exc:                                         # pragma: no cover
            errors.append(exc)

    threads = [threading.Thread(target=start) for _ in range(4)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    try:
        assert not errors
        from prepzy_check import migrate
        rows = stores[0].all("SELECT version FROM schema_migrations")
        assert len(rows) == len(migrate.discover())
    finally:
        import psycopg
        for s in stores:
            s.close()
        with psycopg.connect(URL, autocommit=True) as admin:
            admin.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


def test_url_is_redacted_in_describe(store):
    assert "postgres" in store.describe()
    assert dbmod.redact_url("postgresql://u:secret@h:5432/d?sslmode=require") == "postgresql://u:***@h:5432/d"
