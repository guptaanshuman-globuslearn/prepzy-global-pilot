"""SQL dialect bridge: the application writes portable SQLite-flavoured SQL; this module turns it
into PostgreSQL when `DATABASE_URL` points at Postgres (db.py).

Why a translator instead of two query sets: every module already speaks one dialect and is covered
by the test suite; the translation surface is small, explicit and unit-tested (tests/test_sqlcompat.py).
Anything not listed here is passed through untouched, so a construct that only one engine
understands fails loudly in the Postgres CI job rather than silently misbehaving.

Translations (code outside string literals unless noted):
  ?                              -> %s            (literal % is doubled, also inside strings)
  INTEGER PRIMARY KEY AUTOINCREMENT -> BIGSERIAL PRIMARY KEY
  INTEGER / REAL                 -> BIGINT / DOUBLE PRECISION
  datetime('now'[, '+N unit'])   -> UTC 'YYYY-MM-DD HH24:MI:SS' text (timestamps stay TEXT on both engines)
  date('now'[, '-N unit'])       -> the same, as 'YYYY-MM-DD' text
  date(col)                      -> 'YYYY-MM-DD' text of the column (SQLite returns text, not a date)
  strftime('%Y-%m-%d','now')     -> to_char(now in UTC, 'YYYY-MM-DD') for the common numeric codes
  datetime(?)                    -> the same text format of the bound value
  BEGIN IMMEDIATE                -> BEGIN
  INSERT OR IGNORE INTO ...      -> INSERT INTO ... ON CONFLICT DO NOTHING
  INSERT OR REPLACE INTO t(cols) -> ... ON CONFLICT (primary key) DO UPDATE SET ... (clause built in db.py)
  col IS ? / IS NOT ?            -> IS NOT DISTINCT FROM ? / IS DISTINCT FROM ? (null-safe equality)
  FROM sqlite_master             -> a view over information_schema.tables (columns name, type)
  PRAGMA table_info(t)           -> information_schema.columns shaped like SQLite's (cid, name, type, ...)
  PRAGMA <anything else>         -> SELECT 1 (no-op)
"""

from __future__ import annotations

import re

TS_FORMAT = "YYYY-MM-DD HH24:MI:SS"
_NOW_PG = f"timezone('utc', now())"

_DATETIME_NOW = re.compile(
    r"datetime\(\s*'now'\s*(?:,\s*'([+-]?\d+)\s+(second|minute|hour|day|month|year)s?'\s*)?\)", re.I)
_DATE_NOW = re.compile(
    r"\bdate\(\s*'now'\s*(?:,\s*'([+-]?\d+)\s+(second|minute|hour|day|month|year)s?'\s*)?\)", re.I)
_DATE_COL = re.compile(r"\bdate\(\s*([A-Za-z_][A-Za-z0-9_.]*)\s*\)", re.I)
_STRFTIME_NOW = re.compile(r"strftime\(\s*'([^']*)'\s*,\s*'now'\s*\)", re.I)
_STRFTIME_CODES = {"%Y": "YYYY", "%m": "MM", "%d": "DD", "%H": "HH24", "%M": "MI", "%S": "SS"}
_DATETIME_ARG = re.compile(r"datetime\(\s*\?\s*\)", re.I)
_PRAGMA_TABLE_INFO = re.compile(r"^\s*PRAGMA\s+table_info\(\s*['\"]?(\w+)['\"]?\s*\)\s*;?\s*$", re.I)
_PRAGMA_ANY = re.compile(r"^\s*PRAGMA\b.*$", re.I | re.S)
_SERIAL = re.compile(r"\bINTEGER\s+PRIMARY\s+KEY\s+AUTOINCREMENT\b", re.I)
_INTEGER = re.compile(r"\bINTEGER\b", re.I)
_REAL = re.compile(r"\bREAL\b", re.I)
_BEGIN = re.compile(r"^\s*BEGIN\s+IMMEDIATE\s*;?\s*$", re.I)
_OR_IGNORE = re.compile(r"\bINSERT\s+OR\s+IGNORE\s+INTO\b", re.I)
_IS_PARAM = re.compile(r"\bIS\s+NOT\s+\?", re.I)
_IS_PARAM_EQ = re.compile(r"\bIS\s+\?", re.I)
_OR_REPLACE = re.compile(r"^\s*INSERT\s+OR\s+REPLACE\s+INTO\s+(\w+)\s*\(([^)]*)\)", re.I)
# Narrow, named rewrites for SQLite-only idioms in code another track owns. Each one should be fixed at the
# source; until then the translator keeps Postgres working and a unit test pins the rewrite.
PATCHES: list[tuple[re.Pattern, str, str]] = [
    (re.compile(r"GROUP BY thread ORDER BY last DESC", re.I), "GROUP BY thread, m.student ORDER BY last DESC",
     "assistant.py threads(): subquery uses m.student, which SQLite allows ungrouped; Postgres needs it grouped"),
]
_SQLITE_MASTER = re.compile(r"\bFROM\s+sqlite_master\b", re.I)

_SQLITE_MASTER_PG = ("FROM (SELECT table_name AS name, 'table' AS type FROM information_schema.tables "
                     "WHERE table_schema = current_schema() AND table_type = 'BASE TABLE') AS sqlite_master")


def _datetime_now(m: re.Match, fmt: str = TS_FORMAT) -> str:
    base = _NOW_PG
    if m.group(1):
        n = int(m.group(1))
        sign = "-" if n < 0 else "+"
        base = f"{base} {sign} interval '{abs(n)} {m.group(2).lower()}'"
    return f"to_char({base}, '{fmt}')"


def strip_comments(sql: str) -> str:
    """Remove `-- ...` line comments that are outside string literals (an apostrophe inside a
    comment must not be mistaken for the start of a string)."""
    out, i, n = [], 0, len(sql)
    while i < n:
        ch = sql[i]
        if ch == "'":
            j = i + 1
            while j < n:
                if sql[j] == "'":
                    if j + 1 < n and sql[j + 1] == "'":
                        j += 2
                        continue
                    break
                j += 1
            out.append(sql[i:j + 1])
            i = j + 1
        elif ch == "-" and sql.startswith("--", i):
            j = sql.find("\n", i)
            i = n if j < 0 else j          # keep the newline
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _strftime_now(m: re.Match) -> str:
    fmt = m.group(1)
    for code, pg in _STRFTIME_CODES.items():
        fmt = fmt.replace(code, pg)
    if "%" in fmt:
        raise ValueError(f"strftime format not supported on PostgreSQL: {m.group(1)!r}")
    return f"to_char({_NOW_PG}, '{fmt}')"


def _segments(sql: str):
    """Yield (is_string_literal, text). SQLite and Postgres share '' as the quote escape."""
    i, n, start = 0, len(sql), 0
    while i < n:
        if sql[i] == "'":
            if i > start:
                yield False, sql[start:i]
            j = i + 1
            while j < n:
                if sql[j] == "'":
                    if j + 1 < n and sql[j + 1] == "'":
                        j += 2
                        continue
                    break
                j += 1
            yield True, sql[i:j + 1]
            i = start = j + 1
        else:
            i += 1
    if start < n:
        yield False, sql[start:]


def split_statements(script: str) -> list[str]:
    """Split a migration file into statements. Comments are dropped (outside strings), and a ';'
    inside a string or comment never ends a statement."""
    out, cur = [], []
    for is_str, text in _segments(strip_comments(script)):
        if is_str:
            cur.append(text)
            continue
        parts = text.split(";")
        for k, part in enumerate(parts):
            cur.append(part)
            if k < len(parts) - 1:
                stmt = "".join(cur).strip()
                if stmt:
                    out.append(stmt)
                cur = []
    tail = "".join(cur).strip()
    if tail:
        out.append(tail)
    return out


def to_postgres(sql: str) -> str:
    """Translate one statement. `?` placeholders become `%s`; every literal `%` is doubled, so the
    result must be passed to psycopg together with parameters (db.py strips the doubling when a
    statement is run without parameters)."""
    sql = strip_comments(sql)
    for pattern, replacement, _why in PATCHES:
        sql = pattern.sub(replacement, sql)
    m = _PRAGMA_TABLE_INFO.match(sql)
    if m:
        return ("SELECT ordinal_position - 1 AS cid, column_name AS name, data_type AS type, "
                "0 AS notnull, NULL AS dflt_value, 0 AS pk FROM information_schema.columns "
                f"WHERE table_schema = current_schema() AND table_name = '{m.group(1).lower()}' "
                "ORDER BY ordinal_position")
    if _PRAGMA_ANY.match(sql):
        return "SELECT 1"
    if _BEGIN.match(sql):
        return "BEGIN"

    sql = _DATETIME_NOW.sub(_datetime_now, sql)
    sql = _DATE_NOW.sub(lambda m: _datetime_now(m, 'YYYY-MM-DD'), sql)
    sql = _DATE_COL.sub(r"to_char((\1)::timestamp, 'YYYY-MM-DD')", sql)
    sql = _STRFTIME_NOW.sub(_strftime_now, sql)
    sql = _DATETIME_ARG.sub(f"to_char((?)::timestamp, '{TS_FORMAT}')", sql)
    ignore = bool(_OR_IGNORE.search(sql))
    if ignore:
        sql = _OR_IGNORE.sub("INSERT INTO", sql)
    sql = re.sub(r"\bINSERT\s+OR\s+REPLACE\s+INTO\b", "INSERT INTO", sql, flags=re.I)

    out = []
    for is_str, text in _segments(sql):
        if is_str:
            out.append(text.replace("%", "%%"))
            continue
        text = _SERIAL.sub("BIGSERIAL PRIMARY KEY", text)
        text = _IS_PARAM.sub("IS DISTINCT FROM ?", text)
        text = _IS_PARAM_EQ.sub("IS NOT DISTINCT FROM ?", text)
        text = _INTEGER.sub("BIGINT", text)
        text = _REAL.sub("DOUBLE PRECISION", text)
        text = _SQLITE_MASTER.sub(_SQLITE_MASTER_PG, text)
        out.append(text.replace("%", "%%").replace("?", "%s"))
    result = "".join(out).strip().rstrip(";")
    if ignore and "ON CONFLICT" not in result.upper():
        result += " ON CONFLICT DO NOTHING"
    return result


def parse_or_replace(sql: str) -> tuple[str, list[str]] | None:
    """(table, columns) of an `INSERT OR REPLACE INTO t(a, b) ...`, else None. Postgres needs the table's
    primary key to express it, so db.py builds the ON CONFLICT clause from the catalogue."""
    m = _OR_REPLACE.match(sql)
    return (m.group(1).lower(), [c.strip().lower() for c in m.group(2).split(",")]) if m else None


_INSERT_TABLE = re.compile(r"^\s*INSERT\s+(?:OR\s+\w+\s+)?INTO\s+(\w+)", re.I)


def insert_table(sql: str) -> str | None:
    """The target table of an INSERT, or None for any other statement."""
    m = _INSERT_TABLE.match(sql)
    return m.group(1).lower() if m else None
