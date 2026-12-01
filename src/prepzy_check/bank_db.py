"""The question-bank database: a tiny adapter for SQLite, PostgreSQL and MySQL, the importer and the reader.

    python scripts/bank_import.py --db sqlite:///bank.db --from bank_export/ [--dry-run]

No new dependency: SQLite is the standard library, PostgreSQL uses `psycopg` (the project's `postgres` extra) and
MySQL uses `pymysql` (install it only on a host that runs a MySQL bank). FILES REMAIN THE SOURCE OF TRUTH: this
store is filled from an export and the app reads it only when PREPZY_BANK_SOURCE=db (docs/QUESTION_BANK_DATABASE.md).
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import unquote, urlsplit

from prepzy_check import bank_export

SCHEMA_DIR = Path(__file__).resolve().parents[2] / "bank_export"
_JSON_COLS = {"manifest_json", "item_json", "decision_json"}


class BankDBError(RuntimeError):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


class BankDB:
    """One connection. SQL is written with `?` placeholders and `{json:col}` is not needed: JSON columns are
    written through `jsonp()` and read back through `jsonc()` so PostgreSQL can hold them as JSONB."""

    def __init__(self, url: str):
        self.url = url
        scheme = url.split(":", 1)[0].lower() if "://" in url else "sqlite"
        if scheme.startswith("sqlite"):
            import sqlite3
            self.dialect = "sqlite"
            path = re.sub(r"^sqlite:/{2,3}", "", url) if url.startswith("sqlite:") else url
            if url.startswith("sqlite:////"):
                path = "/" + path.lstrip("/")
            self.conn = sqlite3.connect(path or ":memory:")
        elif scheme in ("postgresql", "postgres"):
            try:
                import psycopg
            except ImportError as exc:
                raise BankDBError("PostgreSQL needs psycopg: pip install 'prepzy-check[postgres]'") from exc
            self.dialect = "postgres"
            self.conn = psycopg.connect(url)
        elif scheme.startswith("mysql"):
            try:
                import pymysql
            except ImportError as exc:
                raise BankDBError("MySQL needs pymysql: pip install pymysql") from exc
            u = urlsplit(url)
            self.dialect = "mysql"
            self.conn = pymysql.connect(host=u.hostname or "localhost", port=u.port or 3306, user=unquote(u.username or ""),
                                        password=unquote(u.password or ""), database=(u.path or "/").lstrip("/"), charset="utf8mb4")
        else:
            raise BankDBError(f"unsupported bank database URL scheme: {scheme}")

    # -- sql
    def _sql(self, sql: str) -> str:
        return sql if self.dialect == "sqlite" else sql.replace("?", "%s")

    def jsonp(self) -> str:
        return "CAST(? AS jsonb)" if self.dialect == "postgres" else "?"

    def jsonc(self, col: str) -> str:
        return f"CAST({col} AS text) AS {col}" if self.dialect == "postgres" else col

    def execute(self, sql: str, params: Iterable = ()) -> list[tuple]:
        cur = self.conn.cursor()
        cur.execute(self._sql(sql), tuple(params))
        rows = cur.fetchall() if cur.description else []
        cur.close()
        return rows

    def executemany(self, sql: str, rows: list[tuple]) -> None:
        if rows:
            cur = self.conn.cursor()
            cur.executemany(self._sql(sql), rows)
            cur.close()

    def commit(self) -> None:
        self.conn.commit()

    def rollback(self) -> None:
        self.conn.rollback()

    def close(self) -> None:
        self.conn.close()

    def init_schema(self) -> None:
        text = (SCHEMA_DIR / f"schema_{self.dialect}.sql").read_text(encoding="utf-8")
        text = "\n".join(l for l in text.splitlines() if not l.lstrip().startswith("--"))
        for stmt in text.split(";"):
            if stmt.strip():
                self.execute(stmt)
        self.commit()

    def meta(self, key: str) -> str | None:
        try:
            rows = self.execute("SELECT v FROM bank_meta WHERE k = ?", (key,))
        except Exception:                                   # noqa: BLE001  no tables yet
            self.rollback()
            return None
        return rows[0][0] if rows else None

    def set_meta(self, key: str, value: str) -> None:
        if self.execute("SELECT 1 FROM bank_meta WHERE k = ?", (key,)):
            self.execute("UPDATE bank_meta SET v = ? WHERE k = ?", (value, key))
        else:
            self.execute("INSERT INTO bank_meta (k, v) VALUES (?, ?)", (key, value))


# ------------------------------------------------------------------------------------------------ import
def _upsert_rows(db: BankDB, table: str, keys: tuple[str, ...], cols: tuple[str, ...], rows: list[dict], *, hash_col: str,
                 scope: tuple[str, Any] | None, dry: bool) -> dict:
    """Insert new rows, update rows whose content_hash differs, skip identical ones. Returns counts and stale keys."""
    where, params = ("", ())
    if scope:
        where, params = f" WHERE {scope[0]} = ?", (scope[1],)
    existing = {tuple(r[:-1]): r[-1] for r in db.execute(f"SELECT {', '.join(keys)}, {hash_col} FROM {table}{where}", params)}
    ins, upd, same, seen = [], [], 0, set()
    for r in rows:
        k = tuple(r[c] for c in keys)
        seen.add(k)
        if k not in existing:
            ins.append(r)
        elif existing[k] != r[hash_col]:
            upd.append(r)
        else:
            same += 1
    stale = [k for k in existing if k not in seen]
    if not dry:
        jp = db.jsonp()
        ph = ", ".join(jp if c in _JSON_COLS else "?" for c in cols)
        db.executemany(f"INSERT INTO {table} ({', '.join(cols)}) VALUES ({ph})", [tuple(r[c] for c in cols) for r in ins])
        nonkey = [c for c in cols if c not in keys]
        setc = ", ".join(f"{c} = {jp if c in _JSON_COLS else '?'}" for c in nonkey)
        cond = " AND ".join(f"{k} = ?" for k in keys)
        db.executemany(f"UPDATE {table} SET {setc} WHERE {cond}",
                       [tuple(r[c] for c in nonkey) + tuple(r[k] for k in keys) for r in upd])
    return {"insert": len(ins), "update": len(upd), "unchanged": same, "stale": stale}


def import_package(db: BankDB, pkg: Path, *, dry_run: bool = False, prune: bool = False, init: bool = True) -> dict:
    """Load an export folder into the database. Idempotent: rows are keyed by (cartridge, uid) and rewritten only when
    their content_hash changed. Items absent from the package are reported as stale and deleted only with prune."""
    manifest, carts, items, decisions = bank_export.read_package(Path(pkg))
    if init and not dry_run:
        db.init_schema()
    now = _now()
    report: dict[str, Any] = {"dry_run": dry_run, "bank_hash": manifest["bank_hash"], "cartridges": {}}
    try:
        for c in carts:
            cid = c["id"]
            crow = {"id": cid, "name": c["name"], "exam": c["exam"], "version": c["version"], "source_note": c["source_note"],
                    "manifest_json": bank_export.canon(c["manifest"]), "content_hash": c["content_hash"], "updated_at": now}
            r_c = _upsert_rows(db, "bank_cartridge", ("id",), tuple(crow), [crow], hash_col="content_hash",
                               scope=("id", cid), dry=dry_run)
            srows = [{"cartridge": cid, "skill": s, "name": i.get("name", s), "content_area": i["content_area"],
                      "content_hash": ""} for s, i in c["skills"].items()]
            if not dry_run:
                db.execute("DELETE FROM bank_skill WHERE cartridge = ?", (cid,))
                db.executemany("INSERT INTO bank_skill (cartridge, skill, name, content_area) VALUES (?, ?, ?, ?)",
                               [(s["cartridge"], s["skill"], s["name"], s["content_area"]) for s in srows])
            irows = []
            for seq, i in enumerate(x for x in items if x["cartridge"] == cid):
                irows.append({"uid": i["uid"], "id": i["id"], "cartridge": cid, "skill": i["skill"],
                              "content_area": i["content_area"], "difficulty": i["difficulty"],
                              "difficulty_original": i["difficulty_original"], "item_json": bank_export.canon(i["item"]),
                              "serve_status": i["serve_status"], "serve_reason": i["serve_reason"], "tier": i["tier"],
                              "retired": i["retired"], "retired_reason": i["retired_reason"], "content_hash": i["content_hash"],
                              "version": i["version"], "source": i["source"], "line": i["line"], "seq": seq, "updated_at": now})
            icols = tuple(irows[0]) if irows else ()
            r_i = _upsert_rows(db, "bank_item", ("cartridge", "uid"), icols, irows, hash_col="content_hash",
                               scope=("cartridge", cid), dry=dry_run) if irows else {"insert": 0, "update": 0, "unchanged": 0, "stale": []}
            drows = [{"cartridge": cid, "id": d["id"], "seq": d["seq"], "decision": d["decision"], "reviewer": d["reviewer"],
                      "decided_at": d["at"], "decision_json": bank_export.canon(d["decision_json"]),
                      "content_hash": d["content_hash"]} for d in decisions if d["cartridge"] == cid]
            r_d = _upsert_rows(db, "bank_decision", ("cartridge", "id", "seq"), tuple(drows[0]) if drows else (), drows,
                               hash_col="content_hash", scope=("cartridge", cid), dry=dry_run) \
                if drows else {"insert": 0, "update": 0, "unchanged": 0, "stale": []}
            if not dry_run and prune:
                db.executemany("DELETE FROM bank_item WHERE cartridge = ? AND uid = ?", r_i["stale"])
                db.executemany("DELETE FROM bank_decision WHERE cartridge = ? AND id = ? AND seq = ?", r_d["stale"])
            report["cartridges"][cid] = {"items": {k: (len(v) if k == "stale" else v) for k, v in r_i.items()},
                                         "decisions": {k: (len(v) if k == "stale" else v) for k, v in r_d.items()},
                                         "cartridge": r_c["insert"] + r_c["update"]}
        stale = sum(v["items"]["stale"] + v["decisions"]["stale"] for v in report["cartridges"].values())
        report["stale"], report["pruned"] = stale, bool(prune and not dry_run)
        # a database that still holds rows the package does not have is not that bank: do not stamp its hash
        report["hash_recorded"] = bool(not dry_run and (stale == 0 or prune))
        if report["hash_recorded"]:
            db.set_meta("bank_hash", manifest["bank_hash"])
            db.set_meta("schema_version", str(manifest["schema_version"]))
            db.set_meta("generated_at", manifest["generated_at"])
            db.set_meta("imported_at", now)
        if dry_run:
            db.rollback()
        else:
            db.commit()
    except Exception:
        db.rollback()
        raise
    return report


# ------------------------------------------------------------------------------------------------ read
def fetch_cartridge(db: BankDB, cid: str) -> tuple[dict, list[dict], list[dict]] | None:
    """(cartridge manifest dict, item rows in load order, decision dicts in file order), or None if absent."""
    c = db.execute(f"SELECT {db.jsonc('manifest_json')} FROM bank_cartridge WHERE id = ?", (cid,))
    if not c:
        return None
    cols = ("uid", "id", "skill", "difficulty", "difficulty_original", "serve_status", "serve_reason", "retired",
            "retired_reason", "source")
    rows = [dict(zip((*cols, "item_json"), r)) for r in
            db.execute(f"SELECT {', '.join(cols)}, {db.jsonc('item_json')} FROM bank_item WHERE cartridge = ? ORDER BY seq", (cid,))]
    for r in rows:
        r["item"] = json.loads(r.pop("item_json"))
    decisions = [json.loads(r[0]) for r in
                 db.execute(f"SELECT {db.jsonc('decision_json')} FROM bank_decision WHERE cartridge = ? ORDER BY seq", (cid,))]
    return json.loads(c[0][0]), rows, decisions
