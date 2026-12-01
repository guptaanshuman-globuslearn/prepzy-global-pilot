"""The SQLite -> PostgreSQL translator (sqlcompat.py). Pure string tests: no database needed."""

import pytest

from prepzy_check import sqlcompat as S


def test_placeholders_and_percent_literals():
    assert S.to_postgres("SELECT * FROM t WHERE a=? AND b=?") == "SELECT * FROM t WHERE a=%s AND b=%s"
    # a LIKE pattern is a string literal: its % must be doubled so psycopg does not read it as a placeholder
    assert S.to_postgres("SELECT 1 FROM t WHERE k LIKE 'attempt:%' AND s=?") == \
        "SELECT 1 FROM t WHERE k LIKE 'attempt:%%' AND s=%s"
    # a ? inside a string is not a placeholder
    assert S.to_postgres("SELECT 'why?' , ?") == "SELECT 'why?' , %s"
    assert S.to_postgres("SELECT 'it''s ? fine', ?") == "SELECT 'it''s ? fine', %s"


def test_types_and_autoincrement():
    out = S.to_postgres("CREATE TABLE a (id INTEGER PRIMARY KEY AUTOINCREMENT, n INTEGER NOT NULL DEFAULT 0, "
                        "x REAL, t TEXT)")
    assert out == "CREATE TABLE a (id BIGSERIAL PRIMARY KEY, n BIGINT NOT NULL DEFAULT 0, x DOUBLE PRECISION, t TEXT)"


def test_datetime_now_and_offsets():
    ts = "to_char(timezone('utc', now()), 'YYYY-MM-DD HH24:MI:SS')"
    assert S.to_postgres("SELECT datetime('now')") == f"SELECT {ts}"
    assert S.to_postgres("created < datetime('now','-20 minutes')") == \
        "created < to_char(timezone('utc', now()) - interval '20 minute', 'YYYY-MM-DD HH24:MI:SS')"
    assert "+ interval '1 day'" in S.to_postgres("review_due=datetime('now','+1 day')")
    assert "- interval '7 day'" in S.to_postgres("at>=datetime('now','-7 days')")
    assert "DEFAULT (to_char(" in S.to_postgres("c TEXT DEFAULT (datetime('now'))")
    assert S.to_postgres("SELECT datetime('now') >= datetime(?)").endswith(
        "to_char((%s)::timestamp, 'YYYY-MM-DD HH24:MI:SS')")


def test_null_safe_equality_and_or_replace():
    assert S.to_postgres("WHERE a=? AND m IS ? AND z IS NOT ? AND q IS NULL") == \
        "WHERE a=%s AND m IS NOT DISTINCT FROM %s AND z IS DISTINCT FROM %s AND q IS NULL"
    assert S.parse_or_replace("INSERT OR REPLACE INTO t(id, Name) VALUES (?,?)") == ("t", ["id", "name"])
    assert S.to_postgres("INSERT OR REPLACE INTO t(id) VALUES (?)") == "INSERT INTO t(id) VALUES (%s)"


def test_strftime_now():
    assert S.to_postgres("SELECT strftime('%Y-%m-%d','now'), ?") == \
        "SELECT to_char(timezone('utc', now()), 'YYYY-MM-DD'), %s"


def test_date_now():
    assert S.to_postgres("created >= date('now')") == \
        "created >= to_char(timezone('utc', now()), 'YYYY-MM-DD')"
    assert "- interval '3 day'" in S.to_postgres("d > date('now','-3 days')")


def test_date_of_column_stays_text():
    out = S.to_postgres("SELECT 1 FROM attempts WHERE date(at)=date('now')")
    assert out == ("SELECT 1 FROM attempts WHERE to_char((at)::timestamp, 'YYYY-MM-DD')="
                   "to_char(timezone('utc', now()), 'YYYY-MM-DD')")


def test_named_patches_apply():
    out = S.to_postgres("SELECT thread FROM assistant_messages m WHERE student=? GROUP BY thread ORDER BY last DESC LIMIT 20")
    assert "GROUP BY thread, m.student ORDER BY last DESC" in out
    assert all(why for _p, _r, why in S.PATCHES)


def test_pragma_and_sqlite_master():
    info = S.to_postgres("PRAGMA table_info(accounts)")
    assert "information_schema.columns" in info and "table_name = 'accounts'" in info and "AS name" in info
    assert S.to_postgres("PRAGMA foreign_keys=ON") == "SELECT 1"
    sm = S.to_postgres("SELECT name FROM sqlite_master WHERE type='table' AND name=?")
    assert "information_schema.tables" in sm and sm.endswith("AS sqlite_master WHERE type='table' AND name=%s")
    assert S.to_postgres("BEGIN IMMEDIATE") == "BEGIN"


def test_insert_or_ignore_becomes_on_conflict():
    out = S.to_postgres("INSERT OR IGNORE INTO e(a,b) VALUES (?,?)")
    assert out == "INSERT INTO e(a,b) VALUES (%s,%s) ON CONFLICT DO NOTHING"
    keep = S.to_postgres("INSERT INTO e(a) VALUES (?) ON CONFLICT(a) DO UPDATE SET a=excluded.a")
    assert keep.count("ON CONFLICT") == 1


def test_insert_table_detection():
    assert S.insert_table("  insert into Attempts(a) values (?)") == "attempts"
    assert S.insert_table("INSERT OR IGNORE INTO x(a) VALUES (1)") == "x"
    assert S.insert_table("UPDATE attempts SET a=1") is None


def test_split_statements_ignores_semicolons_in_comments_and_strings():
    script = """
    -- a comment; with a semicolon
    CREATE TABLE a (x TEXT DEFAULT 'a;b');   -- trailing; comment
    CREATE INDEX i ON a(x);
    INSERT INTO a VALUES ('it''s; ok')
    """
    stmts = S.split_statements(script)
    assert len(stmts) == 3
    assert "'a;b'" in stmts[0] and stmts[1].startswith("CREATE INDEX") and "'it''s; ok'" in stmts[2]


def test_every_shipped_migration_translates_without_leftovers():
    from prepzy_check import migrate
    for m in migrate.discover():
        for stmt in S.split_statements(m.sql):
            pg = S.to_postgres(stmt)
            assert "AUTOINCREMENT" not in pg and "datetime(" not in pg
            assert " INTEGER" not in pg.upper().replace("BIGINTEGER", "")
            assert "?" not in pg.replace("'?'", "")
