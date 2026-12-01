"""Migration replay and schema-parity checks (docs/51). Used by CI and `scripts/regression.sh`.

    PYTHONPATH=src python scripts/migration_check.py replay                 # on DATABASE_URL, else a SQLite temp file
    PYTHONPATH=src python scripts/migration_check.py replay --url postgresql://...
    PYTHONPATH=src python scripts/migration_check.py parity --url postgresql://...   # SQLite vs this Postgres
    PYTHONPATH=src python scripts/migration_check.py dump [--url ...]       # the normalised schema as JSON

replay
  1. fresh database -> `migrate.apply` -> fingerprint A; `migrate.status` has nothing pending.
  2. apply again: nothing is applied and the fingerprint is still A (idempotent re-run, as every app start does).
  3. for every prefix N of the migration list: a fresh database at version N (an older release), then a full
     upgrade -> the fingerprint equals A. So an upgrade from any earlier release reaches the same schema as a
     fresh install, and no migration depends on a later one.
parity
  The SQLite and Postgres schemas built by the same migrations have the same tables, columns, type families,
  NOT NULL flags, primary keys and named indexes (sqlcompat translates one file for both engines).

On Postgres every database is a throw-away schema on the given server, dropped afterwards. Exit status 0 when
every check passes; differences are printed.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from prepzy_check import migrate  # noqa: E402
from prepzy_check.db import Store  # noqa: E402

TYPE_FAMILIES = (
    (re.compile(r"int|serial", re.I), "integer"),
    (re.compile(r"real|double|float|numeric|decimal", re.I), "real"),
    (re.compile(r"blob|bytea", re.I), "blob"),
    (re.compile(r"char|text|clob|^$", re.I), "text"),
    (re.compile(r"bool", re.I), "integer"),
    (re.compile(r"date|time", re.I), "text"),
)


def type_family(declared: str) -> str:
    for rx, fam in TYPE_FAMILIES:
        if rx.search(declared or ""):
            return fam
    return (declared or "").lower()


def _is_pg(store: Store) -> bool:
    return store.dialect == "postgres"


def fingerprint(store: Store) -> dict:
    """{table: {"columns": {name: [family, notnull]}, "pk": [...], "indexes": {name: [unique, [cols]]}}}
    for every application table (the migration ledger is left out: it differs by apply time)."""
    out: dict = {}
    if _is_pg(store):
        cols = store.all(
            "SELECT table_name, column_name, data_type, is_nullable FROM information_schema.columns "
            "WHERE table_schema = current_schema() ORDER BY table_name, ordinal_position")
        for r in cols:
            t = out.setdefault(r[0], {"columns": {}, "pk": [], "indexes": {}})
            t["columns"][r[1]] = [type_family(r[2]), r[3] == "NO"]
        idx = store.all(
            "SELECT t.relname, i.relname, ix.indisunique, ix.indisprimary, "
            "array_to_string(array(SELECT a.attname FROM unnest(ix.indkey) WITH ORDINALITY k(n, o) "
            "JOIN pg_attribute a ON a.attrelid = t.oid AND a.attnum = k.n ORDER BY k.o), ','), "
            "EXISTS (SELECT 1 FROM pg_constraint pc WHERE pc.conindid = ix.indexrelid) "
            "FROM pg_index ix JOIN pg_class t ON t.oid = ix.indrelid JOIN pg_class i ON i.oid = ix.indexrelid "
            "JOIN pg_namespace ns ON ns.oid = t.relnamespace WHERE ns.nspname = current_schema()")
        for table, name, unique, primary, colstr, constraint in idx:
            if table not in out:
                continue
            columns = [c for c in (colstr or "").split(",") if c]
            if primary:
                out[table]["pk"] = columns
            elif constraint:                         # a UNIQUE (...) table constraint, not a named index
                out[table].setdefault("unique_constraints", []).append(columns)
            else:
                out[table]["indexes"][name] = [bool(unique), columns]
    else:
        tables = [r["name"] for r in store.all(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        for table in tables:
            t = out.setdefault(table, {"columns": {}, "pk": [], "indexes": {}})
            info = store.all(f"PRAGMA table_info({table})")
            for r in info:
                # SQLite lets an INTEGER PRIMARY KEY be NULL in metadata; Postgres makes every PK NOT NULL
                t["columns"][r["name"]] = [type_family(r["type"]), bool(r["notnull"]) or bool(r["pk"])]
            t["pk"] = [r["name"] for r in sorted((r for r in info if r["pk"]), key=lambda r: r["pk"])]
            for il in store.all(f"PRAGMA index_list({table})"):
                cols = [c["name"] for c in store.all(f"PRAGMA index_info({il['name']})")]
                if il["origin"] == "c":
                    t["indexes"][il["name"]] = [bool(il["unique"]), cols]
                elif il["origin"] == "u":
                    t.setdefault("unique_constraints", []).append(cols)
    out.pop("schema_migrations", None)
    for t in out.values():
        t["unique_constraints"] = sorted(t.get("unique_constraints", []))
    return out


def diff(a: dict, b: dict, la: str = "a", lb: str = "b") -> list[str]:
    """Human-readable differences between two fingerprints (empty when identical)."""
    problems: list[str] = []
    for t in sorted(set(a) - set(b)):
        problems.append(f"table {t}: only in {la}")
    for t in sorted(set(b) - set(a)):
        problems.append(f"table {t}: only in {lb}")
    for t in sorted(set(a) & set(b)):
        ca, cb = a[t]["columns"], b[t]["columns"]
        for c in sorted(set(ca) - set(cb)):
            problems.append(f"{t}.{c}: only in {la}")
        for c in sorted(set(cb) - set(ca)):
            problems.append(f"{t}.{c}: only in {lb}")
        for c in sorted(set(ca) & set(cb)):
            if ca[c] != cb[c]:
                problems.append(f"{t}.{c}: {la} {ca[c]} != {lb} {cb[c]}")
        if a[t]["pk"] != b[t]["pk"]:
            problems.append(f"{t} primary key: {la} {a[t]['pk']} != {lb} {b[t]['pk']}")
        if a[t]["indexes"] != b[t]["indexes"]:
            problems.append(f"{t} indexes: {la} {a[t]['indexes']} != {lb} {b[t]['indexes']}")
        if a[t]["unique_constraints"] != b[t]["unique_constraints"]:
            problems.append(f"{t} unique constraints: {la} {a[t]['unique_constraints']} != "
                            f"{lb} {b[t]['unique_constraints']}")
    return problems


class Factory:
    """Fresh, empty databases of one engine: SQLite temp files, or throw-away schemas on a Postgres server."""

    def __init__(self, url: str | None) -> None:
        self.url = url if url and url.startswith(("postgresql://", "postgres://")) else None
        self.tmp = Path(tempfile.mkdtemp(prefix="prepzy-migcheck-"))
        self.stores: list[Store] = []

    @property
    def engine(self) -> str:
        return "postgres" if self.url else "sqlite"

    def new(self) -> Store:
        if self.url:
            s = Store(url=self.url, schema=f"mc_{uuid.uuid4().hex[:16]}", migrate=False)
        else:
            s = Store(str(self.tmp / f"{uuid.uuid4().hex}.db"), migrate=False)
        self.stores.append(s)
        return s

    def close(self) -> None:
        for s in self.stores:
            try:
                if self.url:
                    s._b._drop = s._b.schema                 # drop the throw-away schema on close
                    s._b._finalizer.detach()
                    from prepzy_check.db import _pg_shutdown
                    _pg_shutdown(s._b.conn, s._b.schema, self.url)
                else:
                    s.close()
            except Exception:
                pass
        shutil.rmtree(self.tmp, ignore_errors=True)


def replay(url: str | None, *, verbose: bool = True) -> list[str]:
    f = Factory(url)
    problems: list[str] = []
    say = print if verbose else (lambda *a, **k: None)
    try:
        migrations = migrate.discover()
        s = f.new()
        applied = migrate.apply(s)
        if applied != [m.version for m in migrations]:
            problems.append(f"fresh apply applied {applied}, expected every migration")
        st = migrate.status(s)
        if st["pending"] or st["checksum_mismatch"] or st["unknown_applied"]:
            problems.append(f"status after up is not clean: {st}")
        ref = fingerprint(s)
        say(f"[{f.engine}] fresh apply: {len(applied)} migrations, {len(ref)} tables")
        again = migrate.apply(s)
        if again:
            problems.append(f"second apply re-applied {again}")
        problems += [f"after second apply: {p}" for p in diff(ref, fingerprint(s), "first", "second")]
        say(f"[{f.engine}] second apply: {'nothing applied' if not again else again}")
        for n in range(1, len(migrations)):
            d = f.tmp / f"prefix_{n:04d}"
            d.mkdir()
            for m in migrations[:n]:
                shutil.copy(migrate.MIGRATIONS_DIR / f"{m.version}_{m.name}.sql", d)
            old = f.new()
            migrate.apply(old, d)                           # the database as release N left it
            rest = migrate.apply(old)                       # upgrade to this build
            want = [m.version for m in migrations[n:]]
            if rest != want:
                problems.append(f"upgrade from {migrations[n - 1].version}: applied {rest}, expected {want}")
            problems += [f"upgrade from {migrations[n - 1].version}: {p}"
                         for p in diff(ref, fingerprint(old), "fresh", "upgraded")]
        say(f"[{f.engine}] upgrade from each of {len(migrations) - 1} earlier versions: "
            f"{'identical schema' if not problems else 'DIFFERENCES'}")
    finally:
        f.close()
    return problems


def parity(url: str, *, verbose: bool = True) -> list[str]:
    lite, pg = Factory(None), Factory(url)
    try:
        a, b = lite.new(), pg.new()
        migrate.apply(a)
        migrate.apply(b)
        fa, fb = fingerprint(a), fingerprint(b)
        problems = diff(fa, fb, "sqlite", "postgres")
        if verbose:
            print(f"parity: sqlite {len(fa)} tables, postgres {len(fb)} tables, {len(problems)} differences")
        return problems
    finally:
        lite.close()
        pg.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["replay", "parity", "dump"])
    ap.add_argument("--url", default=None, help="database URL (default: DATABASE_URL, then PREPZY_TEST_POSTGRES_URL)")
    a = ap.parse_args(argv)
    url = a.url or os.environ.get("DATABASE_URL") or os.environ.get("PREPZY_TEST_POSTGRES_URL") or None
    if a.command == "dump":
        f = Factory(url)
        try:
            s = f.new()
            migrate.apply(s)
            print(json.dumps(fingerprint(s), indent=1, sort_keys=True))
        finally:
            f.close()
        return 0
    if a.command == "parity":
        if not url or not url.startswith(("postgresql://", "postgres://")):
            print("parity needs a Postgres URL (--url, DATABASE_URL or PREPZY_TEST_POSTGRES_URL)", file=sys.stderr)
            return 2
        problems = parity(url)
    else:
        problems = replay(url)
    for p in problems:
        print("DIFF", p)
    print("OK" if not problems else f"FAILED: {len(problems)} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
