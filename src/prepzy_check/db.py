"""The one relational store for practice, ability, accounts and billing: SQLite for development and
tests, PostgreSQL for production.

Choosing the engine (first match wins):
  1. `Store(url=...)` or `DATABASE_URL=postgresql://user:pass@host:5432/dbname` (also `postgres://`)
  2. `Store(path)` / `PREPZY_DB=path` (default `.data/prepzy.db`; ":memory:" for tests) -> SQLite, WAL mode.
  A `sqlite:///relative.db` or `sqlite:////absolute.db` DATABASE_URL is accepted too.

The schema is not created here any more: it is the versioned SQL in `migrations/` applied by
`migrate.py` (on start by default; `PREPZY_AUTO_MIGRATE=0` verifies only).

PostgreSQL notes (docs/42):
  * Application code keeps writing portable SQLite-flavoured SQL; `sqlcompat.py` translates it. Result
    rows support both `row[0]` and `row["name"]`; SUM/AVG come back as int/float, booleans as 0/1, so
    callers see the same Python values on both engines.
  * Timestamps are UTC TEXT ('YYYY-MM-DD HH:MM:SS') on both engines. That keeps every comparison and the
    retention cut-offs identical; a move to timestamptz would be its own reviewed migration.
  * One connection per process guarded by a lock, exactly like the SQLite store, and `tx()` also takes a
    transaction-scoped advisory lock so write transactions are serialised across app instances as SQLite's
    BEGIN IMMEDIATE serialised them within one (set PREPZY_PG_SERIALIZE_TX=0 to opt out once a hot path has
    been audited for it). Broken connections (RDS failover, idle timeouts) are re-opened transparently.
  * Tests: with PREPZY_TEST_POSTGRES_URL set, every ephemeral (":memory:") store becomes a throw-away
    schema on that server, dropped when the store is closed or the process exits.
"""

from __future__ import annotations

import atexit
import logging
import os
import re
import sqlite3
import threading
import uuid
import weakref
import zlib
from datetime import date, datetime
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from typing import Iterator
from urllib.parse import urlsplit, urlunsplit

from prepzy_check import sqlcompat

log = logging.getLogger("prepzy.db")

POSTGRES_PREFIXES = ("postgresql://", "postgres://")


def _truthy(value: str | None, default: bool) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def redact_url(url: str) -> str:
    """The URL without its password, for logs and /readyz."""
    try:
        p = urlsplit(url)
        if p.password:
            netloc = f"{p.username}:***@{p.hostname}" + (f":{p.port}" if p.port else "")
            return urlunsplit((p.scheme, netloc, p.path, "", ""))
        return urlunsplit((p.scheme, p.netloc, p.path, "", ""))
    except ValueError:
        return "<unparseable database url>"


# ------------------------------------------------------------------------------ Postgres plumbing
class PgRow(tuple):
    """A result row that behaves like sqlite3.Row: row[0], row["col"], row.keys(), dict(row)."""

    __slots__ = ()
    _names: tuple = ()

    def __getitem__(self, key):
        if isinstance(key, str):
            try:
                return tuple.__getitem__(self, self._names.index(key))
            except ValueError:
                raise IndexError(f"No item with that key: {key!r}") from None
        return tuple.__getitem__(self, key)

    def keys(self) -> list[str]:
        return list(self._names)


@lru_cache(maxsize=512)
def _row_class(names: tuple):
    return type("PgRow", (PgRow,), {"__slots__": (), "_names": names})


def _make_row_factory():
    def factory(cursor):
        names = tuple(c.name for c in (cursor.description or ()))
        cls = _row_class(names)
        return lambda values: cls(values)
    return factory


class PgCursor:
    """The slice of sqlite3.Cursor the codebase uses: fetchone/fetchall/iteration/rowcount/lastrowid."""

    def __init__(self, cur, lastrowid=None) -> None:
        self._cur, self.lastrowid = cur, lastrowid
        self.rowcount = cur.rowcount

    def fetchone(self):
        return self._cur.fetchone() if self._cur.description else None

    def fetchall(self):
        return self._cur.fetchall() if self._cur.description else []

    def fetchmany(self, size: int = 1):
        return self._cur.fetchmany(size) if self._cur.description else []

    def __iter__(self):
        return iter(self.fetchall())


class PgConn:
    """What `store.tx()` yields on Postgres: `.execute(sql, args)` with SQLite-flavoured SQL."""

    def __init__(self, backend: "_PgBackend") -> None:
        self._b = backend

    def execute(self, sql: str, args=()) -> PgCursor:
        return self._b.run(sql, args)

    def executescript(self, script: str) -> None:
        for stmt in sqlcompat.split_statements(script):
            self._b.run(stmt, ())


def _param(a):
    """Bind values the way sqlite3 does, so callers see no difference between engines: booleans are
    0/1, dates and datetimes are ISO text (timestamps are TEXT columns), and NUL characters, which
    Postgres text cannot hold (SQLite stores them), are dropped so hostile input cannot cause a 500."""
    if isinstance(a, bool):
        return int(a)
    if isinstance(a, str):
        return a.replace("\x00", "") if "\x00" in a else a
    if isinstance(a, datetime):
        return a.isoformat(" ")
    if isinstance(a, date):
        return a.isoformat()
    return a


def _params(args) -> tuple:
    return tuple(_param(a) for a in args)


class DbIntegrityError(sqlite3.IntegrityError):
    """Raised for constraint violations on Postgres with SQLite's wording ("UNIQUE constraint failed"),
    which callers match on to turn a duplicate into a friendly answer."""


class _PgBackend:
    dialect = "postgres"

    def __init__(self, url: str, schema: str | None, drop_schema: bool) -> None:
        try:
            import psycopg  # noqa: F401
        except ImportError as exc:                       # pragma: no cover - environment
            raise RuntimeError("PostgreSQL needs the psycopg package: pip install 'psycopg[binary]' "
                               "(or pip install 'prepzy-check[postgres]')") from exc
        if schema is not None and not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]{0,62}", schema):
            raise ValueError("invalid schema name")
        self.url, self.schema = url, schema
        self.lock = threading.RLock()
        self.conn = None
        self.serialize = _truthy(os.environ.get("PREPZY_PG_SERIALIZE_TX"), True)
        self.statement_timeout_ms = int(os.environ.get("PREPZY_PG_STATEMENT_TIMEOUT_MS", "30000"))
        self.connect_timeout = int(os.environ.get("PREPZY_PG_CONNECT_TIMEOUT", "5"))
        self.lock_key = zlib.crc32((schema or "public").encode()) | 0x10000000000
        self._serial: dict = {}
        self._drop = schema if drop_schema else None
        self._connect()
        # close the connection (and drop a throw-away schema) when the Store is collected or at exit
        self._finalizer = weakref.finalize(self, _pg_shutdown, self.conn, self._drop, url)

    # --- connection
    def _connect(self) -> None:
        import psycopg
        from psycopg.adapt import Loader
        conn = psycopg.connect(self.url, autocommit=True, connect_timeout=self.connect_timeout,
                               row_factory=_make_row_factory(), application_name="prepzy")

        class Numeric(Loader):                          # SUM/AVG: ints stay ints, like SQLite
            def load(self, data):
                s = bytes(data).decode()
                return float(s) if "." in s else int(s)

        class Bool(Loader):
            def load(self, data):
                return 1 if bytes(data) == b"t" else 0

        conn.adapters.register_loader("numeric", Numeric)
        conn.adapters.register_loader("bool", Bool)
        if self.schema:
            # CREATE SCHEMA IF NOT EXISTS is not safe against a concurrent identical statement
            # (unique violation on pg_namespace); an advisory lock per schema name serialises it.
            conn.execute("SELECT pg_advisory_lock(hashtext(%s))", ("prepzy-schema:" + self.schema,))
            try:
                conn.execute(f'CREATE SCHEMA IF NOT EXISTS "{self.schema}"')
            finally:
                conn.execute("SELECT pg_advisory_unlock(hashtext(%s))", ("prepzy-schema:" + self.schema,))
            conn.execute(f'SET search_path TO "{self.schema}"')
        conn.execute(f"SET statement_timeout = {self.statement_timeout_ms}")
        conn.execute("SET idle_in_transaction_session_timeout = 60000")
        self.conn = conn
        self._serial.clear()

    def _healthy(self) -> bool:
        return self.conn is not None and not self.conn.closed and not self.conn.broken

    def _ensure(self) -> None:
        if not self._healthy():
            log.warning("database connection lost; reconnecting")
            try:
                if self.conn is not None:
                    self.conn.close()
            except Exception:
                pass
            self._connect()
            if hasattr(self, "_finalizer"):
                self._finalizer.detach()
                self._finalizer = weakref.finalize(self, _pg_shutdown, self.conn, self._drop, self.url)

    # --- execution
    def _is_serial(self, table: str) -> bool:
        known = self._serial.get(table)
        if known is None:
            row = self.conn.execute(
                "SELECT 1 FROM information_schema.columns WHERE table_schema = current_schema() "
                "AND table_name = %s AND column_name = 'id' AND column_default LIKE 'nextval(%%'",
                (table,)).fetchone()
            known = self._serial[table] = row is not None
        return known

    def _primary_key(self, table: str) -> list[str]:
        key = ("pk", table)
        if key not in self._serial:
            rows = self.conn.execute(
                "SELECT a.attname FROM pg_index i JOIN pg_attribute a ON a.attrelid = i.indrelid "
                "AND a.attnum = ANY(i.indkey) WHERE i.indisprimary AND i.indrelid = "
                "to_regclass(quote_ident(current_schema()) || '.' || quote_ident(%s))", (table,)).fetchall()
            self._serial[key] = [r[0] for r in rows]
        return self._serial[key]

    def run(self, sql: str, args=()) -> PgCursor:
        translated = _translate(sql)
        replace = sqlcompat.parse_or_replace(sql)
        if replace:
            table, cols = replace
            pk = self._primary_key(table)
            if not pk:
                raise ValueError(f"INSERT OR REPLACE needs a primary key on {table}")
            sets = [f"{c}=excluded.{c}" for c in cols if c not in pk]
            translated += (f" ON CONFLICT ({', '.join(pk)}) DO UPDATE SET {', '.join(sets)}" if sets
                           else f" ON CONFLICT ({', '.join(pk)}) DO NOTHING")
        table = sqlcompat.insert_table(translated)
        returning = bool(table and "RETURNING" not in translated.upper() and self._is_serial(table))
        if returning:
            translated += " RETURNING id"
        import psycopg
        cur = self.conn.cursor()
        try:
            if args:
                cur.execute(translated, _params(args))
            else:
                cur.execute(translated.replace("%%", "%"))
        except psycopg.errors.IntegrityError as exc:
            kind = ("UNIQUE" if isinstance(exc, psycopg.errors.UniqueViolation) else
                    "NOT NULL" if isinstance(exc, psycopg.errors.NotNullViolation) else
                    "FOREIGN KEY" if isinstance(exc, psycopg.errors.ForeignKeyViolation) else "CHECK")
            raise DbIntegrityError(f"{kind} constraint failed: {exc.diag.constraint_name or exc.diag.column_name}") from exc
        lastrowid = None
        if returning:
            row = cur.fetchone()
            lastrowid = row[0] if row else None
        return PgCursor(cur, lastrowid)

    @contextmanager
    def tx(self) -> Iterator[PgConn]:
        with self.lock:
            import psycopg
            self._ensure()
            conn = PgConn(self)
            for attempt in (0, 1):          # a connection that died while idle shows itself at BEGIN
                try:
                    self.conn.execute("BEGIN")
                    break
                except (psycopg.OperationalError, psycopg.InterfaceError):
                    if attempt:
                        raise
                    self._reset()
                    self._ensure()
            try:
                if self.serialize:
                    self.conn.execute("SELECT pg_advisory_xact_lock(%s)", (self.lock_key,))
                yield conn
            except BaseException:
                try:
                    self.conn.execute("ROLLBACK")
                except Exception:
                    pass
                raise
            self.conn.execute("COMMIT")

    def read(self, sql: str, args, many: bool):
        with self.lock:
            for attempt in (0, 1):
                try:
                    self._ensure()
                    cur = self.run(sql, args)
                    return cur.fetchall() if many else cur.fetchone()
                except Exception as exc:
                    import psycopg
                    retriable = isinstance(exc, (psycopg.OperationalError, psycopg.InterfaceError))
                    if attempt == 0 and retriable and not self._in_transaction():
                        self._reset()
                        continue
                    raise

    def _in_transaction(self) -> bool:
        import psycopg
        return self.conn is not None and not self.conn.closed and \
            self.conn.info.transaction_status != psycopg.pq.TransactionStatus.IDLE

    def _reset(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass

    def close(self) -> None:
        self._finalizer()


@lru_cache(maxsize=2048)
def _translate(sql: str) -> str:
    return sqlcompat.to_postgres(sql)


def _pg_shutdown(conn, drop_schema: str | None, url: str) -> None:
    try:
        if drop_schema and not conn.closed:
            conn.execute(f'DROP SCHEMA IF EXISTS "{drop_schema}" CASCADE')
    except Exception:
        pass
    try:
        if not conn.closed:
            conn.close()
    except Exception:
        pass


# ------------------------------------------------------------------------------ SQLite plumbing
class _SqliteBackend:
    dialect = "sqlite"

    def __init__(self, path: str) -> None:
        self.path = path
        self.lock = threading.RLock()
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        if path != ":memory:":
            self.conn.execute("PRAGMA journal_mode=WAL")
        self.conn.execute("PRAGMA foreign_keys=ON")

    @contextmanager
    def tx(self) -> Iterator[sqlite3.Connection]:
        with self.lock:
            self.conn.execute("BEGIN IMMEDIATE")
            try:
                yield self.conn
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise
            self.conn.execute("COMMIT")

    def read(self, sql: str, args, many: bool):
        with self.lock:
            cur = self.conn.execute(sql, args)
            return cur.fetchall() if many else cur.fetchone()

    def close(self) -> None:
        with self.lock:
            self.conn.close()


# ------------------------------------------------------------------------------ the Store
def resolve_target(path: str | None = None, url: str | None = None, env=None) -> tuple[str, str]:
    """('postgres', url) or ('sqlite', path) for the given arguments and environment."""
    env = env if env is not None else os.environ
    if url is None and path is None:
        url = (env.get("DATABASE_URL") or "").strip() or None
    if url:
        if url.startswith(POSTGRES_PREFIXES):
            return "postgres", url
        if url.startswith("sqlite:///"):
            return "sqlite", url[len("sqlite:///"):]
        raise ValueError("DATABASE_URL must start with postgresql:// (or postgres://, sqlite:///)")
    target = path or env.get("PREPZY_DB", ".data/prepzy.db")
    test_pg = (env.get("PREPZY_TEST_POSTGRES_URL") or "").strip()
    if target == ":memory:" and test_pg:
        return "postgres-ephemeral", test_pg
    return "sqlite", target


class Store:
    def __init__(self, path: str | None = None, *, url: str | None = None, schema: str | None = None,
                 migrate: bool | None = None) -> None:
        kind, target = resolve_target(path, url)
        if kind == "sqlite":
            self._b = _SqliteBackend(target)
            self.path = target
            self.url = None
        else:
            ephemeral = kind == "postgres-ephemeral"
            if ephemeral:
                schema = f"t_{uuid.uuid4().hex[:16]}"
            self._b = _PgBackend(target, schema, drop_schema=ephemeral)
            self.url = redact_url(target)
            self.path = self.url
        self.dialect = self._b.dialect
        do_migrate = migrate if migrate is not None else _truthy(os.environ.get("PREPZY_AUTO_MIGRATE"), True)
        from prepzy_check import migrate as migrator
        if do_migrate:
            migrator.apply(self)
            self._legacy_columns()
        elif migrate is None:                         # auto-migrate off: refuse to run on a stale schema
            migrator.verify(self)

    @property
    def _conn(self):                                   # kept for tests and tools that poke SQLite
        return self._b.conn

    def describe(self) -> str:
        return f"{self.dialect} {self.url or self.path}"

    def _legacy_columns(self) -> None:
        """Columns that pre-migration v0.9-v0.14 SQLite databases lack. The baseline already has
        them, so this only does work on an old file; it is additive and idempotent."""
        def cols(table: str) -> set[str]:
            return {row[1] for row in self.all(f"PRAGMA table_info({table})")}
        adds = [("accounts", "guardian_consent_at", "TEXT"),
                ("accounts", "token_version", "INTEGER NOT NULL DEFAULT 0"),
                ("checkouts", "provider_payment", "TEXT"), ("checkouts", "period_start", "TEXT"),
                ("checkouts", "period_end", "TEXT"),
                ("photo_check_previews", "lines_json", "TEXT NOT NULL DEFAULT '[]'"),
                ("photo_check_previews", "result_json", "TEXT")]
        have: dict[str, set[str]] = {}
        for table, col, ddl in adds:
            have.setdefault(table, cols(table))
            if col not in have[table]:
                with self.tx() as c:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl}")
        with self.tx() as c:
            c.execute("CREATE INDEX IF NOT EXISTS checkouts_payment ON checkouts(provider, provider_payment)")

    # ------------------------------------------------------------------ the interface callers use
    @contextmanager
    def tx(self):
        """One serialised transaction; commits on success, rolls back on error."""
        with self._b.tx() as conn:
            yield conn

    def one(self, sql: str, args: tuple = ()):
        return self._b.read(sql, args, many=False)

    def all(self, sql: str, args: tuple = ()) -> list:
        return self._b.read(sql, args, many=True)

    def ping(self) -> bool:
        """True when a trivial query succeeds (used by /readyz)."""
        try:
            return self.one("SELECT 1") is not None
        except Exception:
            return False

    def close(self) -> None:
        self._b.close()
