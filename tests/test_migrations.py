"""The migration runner (migrate.py) and the schema it owns. Runs on SQLite always, and on Postgres too
when PREPZY_TEST_POSTGRES_URL is set (then every ephemeral Store is a Postgres schema)."""

import shutil
import sqlite3

import pytest

from prepzy_check import migrate
from prepzy_check.db import Store


def _tables(store):
    names = sorted(r["name"] for r in store.all("SELECT name FROM sqlite_master WHERE type='table'"))
    return {t: sorted(r["name"] for r in store.all(f"PRAGMA table_info({t})")) for t in names}


def test_fresh_store_records_every_migration_once(tmp_path):
    path = str(tmp_path / "a.db")
    s = Store(path)
    versions = [m.version for m in migrate.discover()]
    rows = [r["version"] for r in s.all("SELECT version FROM schema_migrations ORDER BY version")]
    assert rows == versions and versions[0] == "0001"
    assert migrate.apply(s) == []                     # second run applies nothing
    s.close()
    s2 = Store(path)                                   # reopening the file does not re-apply either
    assert s2.one("SELECT COUNT(*) AS n FROM schema_migrations")["n"] == len(versions)
    assert migrate.status(s2)["pending"] == []


def test_applied_migration_that_was_edited_is_refused(tmp_path):
    d = tmp_path / "m"
    shutil.copytree(migrate.MIGRATIONS_DIR, d)
    s = Store(":memory:", migrate=False)
    migrate.apply(s, d)
    (d / "0002_feature_tables.sql").write_text((d / "0002_feature_tables.sql").read_text() + "\n-- edited\n")
    with pytest.raises(migrate.MigrationError, match="edited"):
        migrate.apply(s, d)
    with pytest.raises(migrate.MigrationError, match="edited"):
        migrate.verify(s, d)


def test_new_migration_is_applied_on_top_and_failure_rolls_back(tmp_path):
    d = tmp_path / "m"
    shutil.copytree(migrate.MIGRATIONS_DIR, d)
    s = Store(":memory:", migrate=False)
    migrate.apply(s, d)
    (d / "0099_gap.sql").write_text("SELECT 1;")
    with pytest.raises(migrate.MigrationError, match="consecutive"):
        migrate.discover(d)
    (d / "0099_gap.sql").unlink()
    n = len(migrate.discover(d)) + 1
    (d / f"{n:04d}_extra.sql").write_text(
        "CREATE TABLE extra_ok (id TEXT PRIMARY KEY);\nINSERT INTO no_such_table VALUES (1);")
    with pytest.raises(Exception):
        migrate.apply(s, d)
    assert "extra_ok" not in _tables(s)              # the whole file rolled back, nothing half-applied
    assert migrate.status(s, d)["pending"] == [f"{n:04d}"]
    (d / f"{n:04d}_extra.sql").write_text("CREATE TABLE extra_ok (id TEXT PRIMARY KEY);")
    assert migrate.apply(s, d) == [f"{n:04d}"]
    assert "extra_ok" in _tables(s)


def test_bad_file_names_are_rejected(tmp_path):
    (tmp_path / "init.sql").write_text("SELECT 1;")
    with pytest.raises(migrate.MigrationError, match="bad migration file name"):
        migrate.discover(tmp_path)


def test_auto_migrate_off_verifies_instead_of_changing(tmp_path, monkeypatch):
    path = str(tmp_path / "v.db")
    monkeypatch.setenv("PREPZY_AUTO_MIGRATE", "0")
    with pytest.raises(migrate.MigrationError, match="pending"):
        Store(path)                                   # never migrated: refuse to start
    Store(path, migrate=True).close()                 # the release step (what `migrate up` does)
    Store(path).close()                               # now the verify-only start succeeds


@pytest.mark.skipif(__import__("os").environ.get("PREPZY_TEST_POSTGRES_URL") is not None,
                    reason="builds a SQLite file by hand")
def test_a_v015_database_without_a_ledger_is_adopted_with_its_data(tmp_path):
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.executescript(migrate.discover()[0].sql)      # the v0.15 schema, no schema_migrations table
    con.execute("INSERT INTO accounts(id, email, pw_hash) VALUES ('s1', 'a@b.co', 'x')")
    con.commit()
    con.close()
    s = Store(str(path))
    assert s.one("SELECT email FROM accounts WHERE id='s1'")["email"] == "a@b.co"
    assert migrate.status(s)["pending"] == []


def test_a_database_ahead_of_the_build_is_refused(tmp_path, monkeypatch):
    s = Store(":memory:")
    s.one("SELECT 1")
    with s.tx() as c:
        c.execute("INSERT INTO schema_migrations(version, name, checksum) VALUES ('9999','future','x')")
    with pytest.raises(migrate.MigrationError, match="ahead"):
        migrate.verify(s)


def test_module_ensure_steps_are_no_ops_after_the_migrations(monkeypatch, tmp_path):
    """The feature modules still run their own CREATE TABLE IF NOT EXISTS. They must change nothing:
    the migrations alone describe the complete schema."""
    from prepzy_check.api import create_app
    from prepzy_check.skill_profile import ProfileStore
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "s" * 32)
    s = Store(":memory:")
    before = _tables(s)
    create_app(serve_web=False, db=s, store=ProfileStore(tmp_path / "p", b"profile-secret-for-migrations"))
    assert _tables(s) == before
    for expected in ("accounts", "attempts", "mocks", "essays", "goals", "learning_events", "mistakes",
                     "notifications", "notification_prefs", "assistant_messages", "email_verifications",
                     "schema_migrations"):
        assert expected in before
