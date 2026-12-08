"""Weekly backup restore check (backlog section 9): restore the latest dump into a SCRATCH database, then smoke-test it.

    PYTHONPATH=src python scripts/restore_check.py --dump-dir /srv/backups \
        --scratch-url postgresql://restore_user@db-host:25060/prepzy_restore_scratch?sslmode=require
    PYTHONPATH=src python scripts/restore_check.py --dump prepzy-2026-12-07.dump --scratch-url ...

Dumps: `pg_dump --format=custom` files (`*.dump`) are restored with `pg_restore --clean --if-exists --no-owner
--no-acl`; plain `*.sql` files with `psql -v ON_ERROR_STOP=1`. For local drills a SQLite scratch (`sqlite:///path`) also
works with a `*.sql` dump (sqlite3 `.dump`) or a `*.db` copy. The latest dump is the newest file by modification time.
Put the password in `~/.pgpass` or `PGPASSWORD`, not in the URL, so it never shows in the process list.

Safety: the scratch database is overwritten. The script refuses a scratch URL equal to DATABASE_URL, and a scratch
database whose name does not contain "scratch", "restore" or "test". It never writes anywhere else.

Smoke tests on the restored database (read-only):
  1. schema: no pending migration, no edited migration, nothing unknown (`migrate.status`)
  2. the core tables answer a count (accounts, attempts, check_verdict_reports, item_reports, schema_migrations)
  3. --min-accounts N: at least N accounts (default 1: an empty restore is a failed backup once the pilot is live)
  4. --max-age-hours H: the newest account or attempt is no older than H hours (default off)
Exit 0 when every check passes, 1 when one fails, 2 when the restore itself failed. Output names tables and counts
only, never a row or a URL password.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from prepzy_check import migrate  # noqa: E402
from prepzy_check.db import POSTGRES_PREFIXES, Store, redact_url  # noqa: E402

DUMP_SUFFIXES = (".dump", ".sql", ".db")
TABLES = ("schema_migrations", "accounts", "attempts", "check_verdict_reports", "item_reports")
SCRATCH_WORDS = ("scratch", "restore", "test")


class RestoreError(RuntimeError):
    pass


def latest_dump(directory: Path) -> Path:
    files = [p for p in Path(directory).iterdir() if p.is_file() and p.suffix in DUMP_SUFFIXES]
    if not files:
        raise RestoreError(f"no dump ({', '.join(DUMP_SUFFIXES)}) in {directory}")
    return max(files, key=lambda p: (p.stat().st_mtime, p.name))


def db_name(url: str) -> str:
    if url.startswith("sqlite:///"):
        return Path(url[len("sqlite:///"):]).name
    return urlsplit(url).path.lstrip("/")


def check_scratch(url: str, env=None) -> None:
    env = env if env is not None else os.environ
    live = (env.get("DATABASE_URL") or "").strip()
    if live and live == url.strip():
        raise RestoreError("the scratch URL is DATABASE_URL; refusing to overwrite the live database")
    name = db_name(url).lower()
    if not any(w in name for w in SCRATCH_WORDS):
        raise RestoreError(f"scratch database name '{name}' must contain one of {SCRATCH_WORDS}")
    if not (url.startswith(POSTGRES_PREFIXES) or url.startswith("sqlite:///")):
        raise RestoreError("scratch URL must start with postgresql:// (or postgres://, sqlite:///)")


def restore(dump: Path, url: str) -> None:
    if url.startswith("sqlite:///"):
        target = Path(url[len("sqlite:///"):])
        target.parent.mkdir(parents=True, exist_ok=True)
        for extra in ("", "-wal", "-shm"):
            Path(str(target) + extra).unlink(missing_ok=True)
        if dump.suffix == ".db":
            shutil.copyfile(dump, target)
        elif dump.suffix == ".sql":
            con = sqlite3.connect(target)
            try:
                con.executescript(dump.read_text(encoding="utf-8"))
                con.commit()
            except sqlite3.Error as e:
                raise RestoreError(f"sqlite restore failed: {e}") from None
            finally:
                con.close()
        else:
            raise RestoreError("a SQLite scratch needs a .sql or .db dump")
        return
    if dump.suffix == ".dump":
        cmd = ["pg_restore", "--clean", "--if-exists", "--no-owner", "--no-acl", "--exit-on-error",
               "--dbname", url, str(dump)]
    elif dump.suffix == ".sql":
        cmd = ["psql", "-v", "ON_ERROR_STOP=1", "--quiet", "--dbname", url, "-f", str(dump)]
    else:
        raise RestoreError("a PostgreSQL scratch needs a .dump (pg_dump --format=custom) or .sql dump")
    if shutil.which(cmd[0]) is None:
        raise RestoreError(f"{cmd[0]} is not installed (use the postgres:16 image, as the nightly backup does)")
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode != 0:
        tail = (done.stderr or "").replace(url, redact_url(url)).strip().splitlines()[-3:]
        raise RestoreError(f"{cmd[0]} failed ({done.returncode}): " + " | ".join(tail))


def smoke(url: str, *, min_accounts: int = 1, max_age_hours: float | None = None,
          now: datetime | None = None) -> list[tuple[str, bool, str]]:
    store = Store(url=url, migrate=False)
    try:          # closed at the end: on Windows an open SQLite file cannot be replaced by the next restore
        return _smoke(store, min_accounts, max_age_hours, now)
    finally:
        store.close()


def _smoke(store, min_accounts: int, max_age_hours: float | None, now: datetime | None) -> list[tuple[str, bool, str]]:
    out: list[tuple[str, bool, str]] = []
    s = migrate.status(store)
    bad = {k: s[k] for k in ("pending", "checksum_mismatch", "unknown_applied") if s[k]}
    out.append(("schema current", not bad, f"{len(s['applied'])} migrations applied" + (f"; {bad}" if bad else "")))
    counts: dict[str, int] = {}
    for t in TABLES:
        try:
            counts[t] = int(store.one(f"SELECT COUNT(*) n FROM {t}")["n"])
            out.append((f"table {t}", True, f"{counts[t]} rows"))
        except Exception as e:                                # noqa: BLE001 - a missing table is the finding
            out.append((f"table {t}", False, type(e).__name__))
    if "accounts" in counts:
        out.append(("accounts present", counts["accounts"] >= min_accounts,
                    f"{counts['accounts']} (minimum {min_accounts})"))
    if max_age_hours is not None:
        now = now or datetime.now(timezone.utc)
        newest = max((r["t"] for r in (store.one("SELECT MAX(created) t FROM accounts"),
                                         store.one("SELECT MAX(at) t FROM attempts")) if r and r["t"]), default=None)
        if newest is None:
            out.append(("fresh", False, "no account or attempt timestamps"))
        else:
            when = datetime.strptime(str(newest)[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)
            age = now - when
            out.append(("fresh", age <= timedelta(hours=max_age_hours),
                        f"newest row {age.total_seconds() / 3600:.1f} h old (limit {max_age_hours} h)"))
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--dump", type=Path)
    src.add_argument("--dump-dir", type=Path)
    ap.add_argument("--scratch-url", required=True, help="DATABASE_URL-style URL of the scratch database")
    ap.add_argument("--min-accounts", type=int, default=1)
    ap.add_argument("--max-age-hours", type=float)
    a = ap.parse_args(argv)
    try:
        check_scratch(a.scratch_url)
        dump = a.dump or latest_dump(a.dump_dir)
        print(f"restoring {dump.name} into {redact_url(a.scratch_url)}")
        restore(dump, a.scratch_url)
    except RestoreError as e:
        print(f"RESTORE FAILED: {e}", file=sys.stderr)
        return 2
    results = smoke(a.scratch_url, min_accounts=a.min_accounts, max_age_hours=a.max_age_hours)
    for name, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {name}: {detail}")
    ok = all(r[1] for r in results)
    print("restore check " + ("PASSED" if ok else "FAILED"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
