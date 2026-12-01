"""Read-through question source (docs/QUESTION_BANK_DATABASE.md).

PREPZY_BANK_SOURCE=files (default) leaves `cartridge.load_cartridge` exactly as it was. With `db`, load_cartridge
calls `load_from_db` here: the same Cartridge and Question objects are built from bank_item rows, every item still
goes through the serve gate (approvals from bank_decision) and retired / unapproved rows are never loaded.

FILES REMAIN THE SOURCE OF TRUTH until the team flips the switch.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path
from typing import Any

from prepzy_check import bank_db, serve_gate

log = logging.getLogger("prepzy.bank")
_LOCK = threading.Lock()
_CHECKED: set[str] = set()


class BankSourceError(RuntimeError):
    """The database bank cannot be used (not configured, empty, or not the version this release expects)."""


def source() -> str:
    v = (os.environ.get("PREPZY_BANK_SOURCE") or "files").strip().lower()
    if v not in ("files", "db"):
        raise BankSourceError(f"PREPZY_BANK_SOURCE must be `files` or `db`, got {v!r}")
    return v


def expected_hash() -> str | None:
    env = (os.environ.get("PREPZY_BANK_EXPECTED_HASH") or "").strip()
    if env:
        return env
    manifest = Path(__file__).resolve().parents[2] / "bank_export" / "manifest.json"
    if manifest.exists():
        return json.loads(manifest.read_text(encoding="utf-8")).get("bank_hash")
    return None


def _connect() -> bank_db.BankDB:
    url = (os.environ.get("PREPZY_BANK_DB_URL") or "").strip()
    if not url:
        raise BankSourceError("PREPZY_BANK_SOURCE=db but PREPZY_BANK_DB_URL is not set")
    return bank_db.BankDB(url)


def startup_check(db: bank_db.BankDB | None = None) -> str:
    """Refuse (BankSourceError) unless the database holds the bank this release expects. Returns the database hash.
    Runs once per process and database before the first read; call it at start-up to fail early."""
    own = db is None
    db = db or _connect()
    try:
        actual = db.meta("bank_hash")
        want = expected_hash()
        allow = (os.environ.get("PREPZY_BANK_ALLOW_MISMATCH") or "").strip().lower() in {"1", "true", "yes", "on"}
        if actual is None:
            raise BankSourceError("the bank database has no bank_hash: run scripts/bank_import.py first")
        if actual != want:
            msg = (f"bank database hash {actual[:12]} differs from the expected {str(want)[:12] if want else '(none set)'}; "
                   "import the matching export, set PREPZY_BANK_EXPECTED_HASH, or PREPZY_BANK_ALLOW_MISMATCH=1 to override")
            if not allow:
                raise BankSourceError(msg)
            log.warning("PREPZY_BANK_ALLOW_MISMATCH: %s", msg)
        return actual
    finally:
        if own:
            db.close()


def _ensure_checked(db: bank_db.BankDB) -> None:
    key = db.url
    with _LOCK:
        if key not in _CHECKED:
            startup_check(db)
            _CHECKED.add(key)


def reset_check() -> None:
    _CHECKED.clear()


def load_from_db(folder: Path, *, include_generated: bool, apply_level: bool, include_unserved: bool):
    """The Cartridge for `folder` (its name, or the id in its cartridge.json) built from the bank tables."""
    from prepzy_check import cartridge as cm

    folder = Path(folder)
    cid = folder.name
    if (folder / "cartridge.json").exists():
        try:
            cid = json.loads((folder / "cartridge.json").read_text(encoding="utf-8"))["id"]
        except (ValueError, KeyError):
            pass
    db = _connect()
    try:
        _ensure_checked(db)
        got = bank_db.fetch_cartridge(db, cid)
    finally:
        db.close()
    if got is None:
        raise cm.CartridgeError(f"{cid}: not in the bank database (run scripts/bank_import.py)")
    manifest, rows, decisions = got
    questions: dict[str, Any] = {}
    for r in rows:
        kind = (r["serve_reason"] or "").split(":", 1)[0] if r["serve_status"] == "withheld" else ""
        if kind in ("review_status", "invalid") or r["item"].get("review_status", "approved") != "approved":
            continue                                    # never approved / never valid: not loaded, as in files mode
        if not include_generated and "/" in r["source"]:       # generated/ and imported/ rows live in sub-folders
            continue
        reasons = (set((r["retired_reason"] or "").split(",")) - {""} or {"retired"}) if r["retired"] and include_generated else set()
        if not apply_level:
            reasons.discard("level")
        if reasons:
            continue
        item = r["item"]
        if not (include_generated and apply_level) and r["difficulty_original"] is not None:
            item = {**item, "difficulty": r["difficulty_original"]}
        q = cm._question(item, manifest, f"db:{cid}:{r['uid']}")
        if q.id in questions:
            raise cm.CartridgeError(f"db:{cid}: duplicate id {q.id}")
        questions[q.id] = q
    if cid in cm._GATED and not include_unserved:
        servable, _ = serve_gate.decide_with(serve_gate.approvals_from_decisions(decisions), questions)
        questions = {i: q for i, q in questions.items() if i in servable}
    return cm.Cartridge(id=manifest["id"], name=manifest["name"], exam=manifest["exam"], version=manifest["version"],
                        content_areas=tuple(manifest["content_areas"]), skills=manifest["skills"],
                        answer_formats=tuple(manifest["answer_formats"]), questions=questions,
                        source_note=manifest.get("source_note", ""), path=folder)
