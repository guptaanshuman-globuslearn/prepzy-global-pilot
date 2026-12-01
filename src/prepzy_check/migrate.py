"""A tiny schema migration runner: versioned SQL files, each applied once and recorded.

    PYTHONPATH=src python -m prepzy_check.migrate status     # applied / pending, exit 1 if pending
    PYTHONPATH=src python -m prepzy_check.migrate up         # apply what is pending (needs DDL rights)

Files live in `src/prepzy_check/migrations/NNNN_name.sql` (four digits, then a name). They are written
in the portable SQLite dialect and translated for Postgres by sqlcompat.py, so one file serves both
engines. Rules:

  * Applied files are immutable. Each is recorded in `schema_migrations` with a SHA-256 of its text;
    if an applied file is later edited, startup fails (add a new numbered file instead).
  * Each file runs in one transaction (Postgres DDL is transactional; so is SQLite's here), so a failed
    file leaves nothing half-applied and is retried on the next start.
  * On Postgres, concurrent starters are serialised with an advisory lock; the loser finds the work done.
  * `PREPZY_AUTO_MIGRATE=0` makes the app only verify: it refuses to start while migrations are pending,
    so a locked-down runtime role can be used and `migrate up` runs as a separate release step.

The baseline (0001) uses IF NOT EXISTS everywhere, so a database created by v0.15 simply records it.
"""

from __future__ import annotations

import hashlib
import logging
import re
import sys
from dataclasses import dataclass
from pathlib import Path

from prepzy_check import sqlcompat

log = logging.getLogger("prepzy.migrate")

MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"
FILE_RE = re.compile(r"^(\d{4})_([a-z0-9_]+)\.sql$")
LEDGER = ("CREATE TABLE IF NOT EXISTS schema_migrations (version TEXT PRIMARY KEY, name TEXT NOT NULL, "
          "checksum TEXT NOT NULL, applied_at TEXT NOT NULL DEFAULT (datetime('now')))")
ADVISORY_KEY = 0x50524D49          # 'PRMI'


class MigrationError(RuntimeError):
    pass


@dataclass(frozen=True)
class Migration:
    version: str
    name: str
    sql: str

    @property
    def checksum(self) -> str:
        return hashlib.sha256(self.sql.encode("utf-8")).hexdigest()


def discover(directory: Path | None = None) -> list[Migration]:
    """Migration files in version order; a gap, duplicate or badly named file is an error."""
    directory = directory or MIGRATIONS_DIR
    found: list[Migration] = []
    for p in sorted(directory.glob("*.sql")):
        m = FILE_RE.match(p.name)
        if not m:
            raise MigrationError(f"bad migration file name: {p.name} (want 0001_name.sql)")
        found.append(Migration(m.group(1), m.group(2), p.read_text(encoding="utf-8")))
    versions = [m.version for m in found]
    if len(set(versions)) != len(versions):
        raise MigrationError("duplicate migration version")
    for i, v in enumerate(versions, start=1):
        if int(v) != i:
            raise MigrationError(f"migration versions must be consecutive from 0001; got {v} at position {i}")
    return found


def _ledger(store) -> dict[str, tuple[str, str]]:
    rows = store.all("SELECT version, name, checksum FROM schema_migrations ORDER BY version")
    return {r["version"]: (r["name"], r["checksum"]) for r in rows}


def status(store, directory: Path | None = None) -> dict:
    """{'applied': [...], 'pending': [...], 'checksum_mismatch': [...]} for this store."""
    migrations = discover(directory)
    try:
        applied = _ledger(store)
    except Exception:                                  # the ledger table does not exist yet
        applied = {}
    return {
        "applied": [m.version for m in migrations if m.version in applied],
        "pending": [m.version for m in migrations if m.version not in applied],
        "checksum_mismatch": [m.version for m in migrations
                              if m.version in applied and applied[m.version][1] != m.checksum],
        "unknown_applied": sorted(set(applied) - {m.version for m in migrations}),
    }


def verify(store, directory: Path | None = None) -> None:
    """Raise unless the database is exactly at the latest version (used when auto-migrate is off)."""
    s = status(store, directory)
    if s["checksum_mismatch"]:
        raise MigrationError(f"applied migration was edited after it ran: {s['checksum_mismatch']}")
    if s["unknown_applied"]:
        raise MigrationError(f"database is ahead of this build (unknown migrations {s['unknown_applied']}); "
                             "deploy the newer release or roll the database back")
    if s["pending"]:
        raise MigrationError(f"pending migrations {s['pending']}: run `python -m prepzy_check.migrate up`")


def apply(store, directory: Path | None = None) -> list[str]:
    """Apply pending migrations in order. Returns the versions applied by this call."""
    migrations = discover(directory)
    done: list[str] = []
    with store.tx() as c:
        if store.dialect == "postgres":
            # one runner at a time across all app instances; released when the transaction ends
            c.execute("SELECT pg_advisory_xact_lock(?)", (ADVISORY_KEY,))
        c.execute(LEDGER)
    for mig in migrations:
        with store.tx() as c:
            if store.dialect == "postgres":
                c.execute("SELECT pg_advisory_xact_lock(?)", (ADVISORY_KEY,))
            row = c.execute("SELECT checksum FROM schema_migrations WHERE version=?",
                            (mig.version,)).fetchone()
            if row is not None:
                if row["checksum"] != mig.checksum:
                    raise MigrationError(f"migration {mig.version}_{mig.name} was edited after it was "
                                         "applied; add a new numbered file instead")
                continue
            for stmt in sqlcompat.split_statements(mig.sql):
                c.execute(stmt)
            c.execute("INSERT INTO schema_migrations(version, name, checksum) VALUES (?,?,?)",
                      (mig.version, mig.name, mig.checksum))
            done.append(mig.version)
            log.info("applied migration %s_%s", mig.version, mig.name)
    return done


def main(argv: list[str] | None = None) -> int:
    from prepzy_check.db import Store
    args = argv if argv is not None else sys.argv[1:]
    cmd = args[0] if args else "status"
    if cmd not in {"status", "up"}:
        print("usage: python -m prepzy_check.migrate [status|up]", file=sys.stderr)
        return 2
    store = Store(migrate=False)
    print(f"database: {store.describe()}")
    if cmd == "up":
        done = apply(store)
        print("applied: " + (", ".join(done) if done else "nothing (already current)"))
    s = status(store)
    print(f"applied={s['applied']} pending={s['pending']}")
    return 1 if (s["pending"] or s["checksum_mismatch"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())
