"""Tables of migration 0014: original assets, page views, recognition runs and candidates, versioned
transcriptions and handoffs to the checker.

Append-only where the spec asks for it: runs and candidates are only inserted; a confirmation or edit
inserts a new version (UNIQUE(submission_id, version_no) makes two concurrent confirmations of the same
version impossible: the second fails and the route answers 409). Every read is scoped to the student.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets

from prepzy_check.db import Store
from prepzy_check.transcribe.ingest import Asset, Page

TABLES = ("tx_submissions", "tx_assets", "tx_pages", "tx_runs", "tx_candidates", "tx_versions", "tx_handoffs")


class VersionConflict(Exception):
    """Someone (another tab) already confirmed this version."""


def new_id() -> str:
    return secrets.token_urlsafe(18)


def create_submission(db: Store, student: str, cartridge: str, question_id: str | None,
                      question_text: str | None, assets: list[Asset], pages: list[Page]) -> str:
    sid = new_id()
    from prepzy_check.transcribe.ingest import INK_MEDIA_TYPE
    modality = ("ink" if any(a.media_type == INK_MEDIA_TYPE for a in assets) else
                "pdf" if any(a.media_type == "application/pdf" for a in assets) else "photo")
    # D45: an adult who opted in when this upload was made keeps its images 12 months (retention.py); nobody else does
    from prepzy_check import handwriting_optin
    keep = int(handwriting_optin.active(db, student))
    with db.tx() as conn:
        conn.execute("INSERT INTO tx_submissions(id, student, cartridge, question_id, question_text, modality, "
                     "status, unit_state, keep_images) VALUES (?,?,?,?,?,?,'reading','held',?)",
                     (sid, student, cartridge, question_id, question_text, modality, keep))
        asset_ids = {}
        for a in assets:
            aid = new_id()
            asset_ids[a.index] = aid
            conn.execute("INSERT INTO tx_assets(id, submission_id, student, asset_index, media_type, size_bytes, "
                         "sha256, data_b64) VALUES (?,?,?,?,?,?,?,?)",
                         (aid, sid, student, a.index, a.media_type, len(a.data), a.sha256,
                          base64.b64encode(a.data).decode("ascii")))
        for p in pages:
            conn.execute("INSERT INTO tx_pages(id, submission_id, student, page_index, asset_id, source_page, "
                         "original_width, original_height, view_width, view_height, transform_json, "
                         "quality_json, view_b64) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                         (new_id(), sid, student, p.index, asset_ids[p.asset_index], p.source_page,
                          p.original_width, p.original_height, p.view_width, p.view_height,
                          json.dumps(p.transform), json.dumps(p.quality),
                          base64.b64encode(p.view).decode("ascii")))
    return sid


def set_status(db: Store, sid: str, status: str, unit_state: str | None = None) -> None:
    with db.tx() as conn:
        if unit_state:
            conn.execute("UPDATE tx_submissions SET status=?, unit_state=? WHERE id=?", (status, unit_state, sid))
        else:
            conn.execute("UPDATE tx_submissions SET status=? WHERE id=?", (status, sid))


def record_reading(db: Store, sid: str, student: str, reading, config: dict) -> None:
    """One run per page with its candidate rows. Never updates an existing run."""
    run_id = new_id()
    with db.tx() as conn:
        conn.execute("INSERT INTO tx_runs(id, submission_id, student, page_index, reader, model, config_json, "
                     "status, error, latency_ms) VALUES (?,?,?,?,?,?,?,?,?,?)",
                     (run_id, sid, student, reading.page_index, reading.reader, reading.model,
                      json.dumps(config), reading.status, reading.error, reading.latency_ms))
        for line in reading.lines:
            for c in line["candidates"]:
                conn.execute("INSERT INTO tx_candidates(run_id, submission_id, student, line_key, rank, latex, "
                             "checkable, score, score_type, anchor_json) VALUES (?,?,?,?,?,?,?,?,?,?)",
                             (run_id, sid, student, line["key"], c["rank"], c["latex"], c["checkable"],
                              c["score"], c["score_type"], json.dumps(line["anchor"]) if c["rank"] == 1 else "{}"))


def add_version(db: Store, sid: str, student: str, *, parent_no: int | None, method: str, actor: str,
                lines: list[dict], structures: list[dict], parser_version: str, status: str) -> int:
    """Insert the next version. With a parent, fails with VersionConflict unless the parent is the latest."""
    try:
        with db.tx() as conn:
            row = conn.execute("SELECT MAX(version_no) AS v FROM tx_versions WHERE submission_id=?",
                               (sid,)).fetchone()
            latest = row["v"] if row and row["v"] is not None else 0
            if parent_no is not None and parent_no != latest:
                raise VersionConflict(latest)
            number = latest + 1
            conn.execute("INSERT INTO tx_versions(submission_id, student, version_no, parent_no, method, actor, "
                         "lines_json, structures_json, parser_version, status) VALUES (?,?,?,?,?,?,?,?,?,?)",
                         (sid, student, number, parent_no, method, actor, json.dumps(lines, ensure_ascii=False),
                          json.dumps(structures), parser_version, status))
            # a newer version makes every earlier check result stale (it was about different text)
            conn.execute("UPDATE tx_handoffs SET stale=1 WHERE submission_id=? AND version_no < ?", (sid, number))
            return number
    except VersionConflict:
        raise
    except Exception as exc:          # UNIQUE(submission_id, version_no): a concurrent confirmation won
        if "UNIQUE" in str(exc).upper() or "DUPLICATE" in str(exc).upper():
            raise VersionConflict(None) from exc
        raise


def submission(db: Store, sid: str, student: str):
    return db.one("SELECT * FROM tx_submissions WHERE id=? AND student=?", (sid, student))


def pages(db: Store, sid: str, student: str, with_view: bool = False) -> list:
    cols = "*" if with_view else ("page_index, source_page, original_width, original_height, view_width, "
                                  "view_height, transform_json, quality_json")
    return db.all(f"SELECT {cols} FROM tx_pages WHERE submission_id=? AND student=? ORDER BY page_index",
                  (sid, student))


def page_view(db: Store, sid: str, student: str, index: int) -> bytes | None:
    row = db.one("SELECT view_b64 FROM tx_pages WHERE submission_id=? AND student=? AND page_index=?",
                 (sid, student, index))
    return base64.b64decode(row["view_b64"]) if row else None


def assets(db: Store, sid: str, student: str) -> list:
    return db.all("SELECT asset_index, media_type, size_bytes, sha256 FROM tx_assets WHERE submission_id=? "
                  "AND student=? ORDER BY asset_index", (sid, student))


def runs(db: Store, sid: str, student: str) -> list:
    return db.all("SELECT page_index, reader, model, status, error, latency_ms, created FROM tx_runs "
                  "WHERE submission_id=? AND student=? ORDER BY created, page_index", (sid, student))


def candidates(db: Store, sid: str, student: str) -> dict[str, list[dict]]:
    """{line_key: [candidates by rank]} from the latest run of each page."""
    rows = db.all("SELECT c.line_key, c.rank, c.latex, c.checkable, c.score, c.score_type FROM tx_candidates c "
                  "WHERE c.submission_id=? AND c.student=? ORDER BY c.id", (sid, student))
    out: dict[str, list[dict]] = {}
    for r in rows:
        out.setdefault(r["line_key"], [])
        out[r["line_key"]] = [c for c in out[r["line_key"]] if c["rank"] != r["rank"]] + [
            {"rank": r["rank"], "latex": r["latex"], "checkable": r["checkable"], "score": r["score"],
             "score_type": r["score_type"]}]
    for key in out:
        out[key].sort(key=lambda c: c["rank"])
    return out


def latest_version(db: Store, sid: str, student: str):
    return db.one("SELECT * FROM tx_versions WHERE submission_id=? AND student=? ORDER BY version_no DESC "
                  "LIMIT 1", (sid, student))


def versions(db: Store, sid: str, student: str) -> list:
    return db.all("SELECT version_no, parent_no, method, actor, status, created FROM tx_versions "
                  "WHERE submission_id=? AND student=? ORDER BY version_no", (sid, student))


def signature(lines: list[str], verifier_version: str) -> str:
    """What exactly was checked: the handed-off lines and the verifier release."""
    body = json.dumps({"lines": lines, "verifier": verifier_version}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(body.encode("utf-8")).hexdigest()


def handoff_for(db: Store, sid: str, student: str, version_no: int, sig: str):
    return db.one("SELECT * FROM tx_handoffs WHERE submission_id=? AND student=? AND version_no=? AND signature=? "
                  "AND stale=0 ORDER BY id DESC LIMIT 1", (sid, student, version_no, sig))


def record_handoff(db: Store, sid: str, student: str, version_no: int, sig: str, verifier_version: str,
                   result_json: str) -> None:
    with db.tx() as conn:
        conn.execute("INSERT INTO tx_handoffs(submission_id, student, version_no, signature, verifier_version, "
                     "result_json) VALUES (?,?,?,?,?,?)",
                     (sid, student, version_no, sig, verifier_version, result_json))


def handoffs(db: Store, sid: str, student: str) -> list:
    return db.all("SELECT version_no, signature, verifier_version, stale, created FROM tx_handoffs "
                  "WHERE submission_id=? AND student=? ORDER BY id", (sid, student))


def delete_submission(db: Store, sid: str, student: str) -> bool:
    """Delete one submission and everything derived from it (the student discarded it). True if it existed."""
    with db.tx() as conn:
        row = conn.execute("SELECT 1 FROM tx_submissions WHERE id=? AND student=?", (sid, student)).fetchone()
        if row is None:
            return False
        for table in TABLES[1:]:
            conn.execute(f"DELETE FROM {table} WHERE submission_id=? AND student=?", (sid, student))
        conn.execute("DELETE FROM tx_submissions WHERE id=? AND student=?", (sid, student))
        # pilot friction counter (freeze brief M3): a count only, no text; erased with the student (check_outcomes)
        conn.execute("INSERT INTO check_outcomes(student, day, verdict, input_mode, n) VALUES (?, date('now'), "
                     "'tx_cancelled', 'handwriting', 1) ON CONFLICT(student, day, verdict, input_mode) DO UPDATE "
                     "SET n = check_outcomes.n + 1", (student,))
    return True


def discard_evidence(db: Store, sid: str, student: str) -> None:
    """Delete everything derived from one upload except its submission row (a failed read keeps only the
    record that its unit was refunded)."""
    with db.tx() as conn:
        for table in TABLES[1:]:
            conn.execute(f"DELETE FROM {table} WHERE submission_id=? AND student=?", (sid, student))
