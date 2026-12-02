"""CMS: export of handwritten solution images kept with consent (owner decision D45, 2 Dec 2026; handwriting_optin.py).

  GET  /v1/cms/handwriting-images          handwriting.export  counts only (students opted in, uploads kept)
  POST /v1/cms/handwriting-images/export   handwriting.export  ZIP of the kept uploads of students who are opted in
                                                               now, with manifest.json; every export is audited

Owner only (the `handwriting.export` permission). The ZIP holds the original files (photos, PDF pages, the raw pen
strokes of on-screen writing) and the page renders, plus a manifest per upload: a pseudonymous learner id (an HMAC
under a random key made for this export and never stored, so it cannot be traced back or linked across exports), the
exam, the question id, the confirmed transcription lines, the verdict, the input mode and the upload date. It holds NO
name, email, student id or birth year, and nothing from a student who withdrew, may be a minor or never opted in."""
from __future__ import annotations

import base64
import hashlib
import hmac
import io
import json
import secrets
import zipfile
from datetime import datetime, timezone

from fastapi import APIRouter, Request
from fastapi.responses import Response

from prepzy_check import handwriting_optin

EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp", "image/heic": "heic", "image/heif": "heif",
       "application/pdf": "pdf", "application/vnd.prepzy.ink+json": "ink.json"}


def kept_submissions(db) -> list:
    keepers = handwriting_optin.active_students(db)
    if not keepers:
        return []
    return [r for r in db.all("SELECT id, student, cartridge, question_id, modality, created FROM tx_submissions "
                              "WHERE keep_images=1 ORDER BY created") if r["student"] in keepers]


def _confirmed_lines(db, sid: str) -> list[str]:
    row = db.one("SELECT lines_json FROM tx_versions WHERE submission_id=? AND status='accepted' "
                 "ORDER BY version_no DESC LIMIT 1", (sid,))
    if not row:
        return []
    return [str(ln.get("latex") or "") for ln in json.loads(row["lines_json"]) if ln.get("state") != "removed"]


def _verdict(db, sid: str) -> str | None:
    row = db.one("SELECT result_json FROM tx_handoffs WHERE submission_id=? AND stale=0 ORDER BY id DESC LIMIT 1",
                 (sid,))
    try:
        return json.loads(row["result_json"]).get("verdict") if row and row["result_json"] else None
    except ValueError:
        return None


def build_zip(db, key: bytes | None = None) -> tuple[bytes, int]:
    key = key or secrets.token_bytes(32)                       # never stored: pseudonyms cannot be reversed
    pseud = lambda kind, x: kind + "_" + hmac.new(key, f"{kind}:{x}".encode(), hashlib.sha256).hexdigest()[:16]  # noqa: E731
    manifest = []
    buf = io.BytesIO()
    subs = kept_submissions(db)
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for s in subs:
            up = pseud("upload", s["id"])
            files = []
            for a in db.all("SELECT asset_index, media_type, data_b64 FROM tx_assets WHERE submission_id=? "
                            "ORDER BY asset_index", (s["id"],)):
                name = f"{up}/original_{a['asset_index']}.{EXT.get(a['media_type'], 'bin')}"
                z.writestr(name, base64.b64decode(a["data_b64"]))
                files.append(name)
            for p in db.all("SELECT page_index, view_b64 FROM tx_pages WHERE submission_id=? ORDER BY page_index",
                            (s["id"],)):
                name = f"{up}/page_{p['page_index']}.jpg"
                z.writestr(name, base64.b64decode(p["view_b64"]))
                files.append(name)
            manifest.append({"upload": up, "learner": pseud("learner", s["student"]), "exam": s["cartridge"],
                             "question_id": s["question_id"], "confirmed_lines": _confirmed_lines(db, s["id"]),
                             "verdict": _verdict(db, s["id"]), "input_mode": s["modality"],
                             "date": str(s["created"])[:10], "files": files})
        z.writestr("manifest.json", json.dumps({
            "format": "prepzy-handwriting-images-v1", "exported": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
            "consent_text_version": handwriting_optin.TEXT_VERSION,
            "note": ("Uploads of adult students who opted in to keeping their handwritten pages (D45) and have not "
                     "withdrawn. Pseudonyms are valid inside this export only. No name, email or account id."),
            "uploads": manifest}, ensure_ascii=False, indent=1))
    return buf.getvalue(), len(subs)


def build_cms_handwriting_router(ctx) -> APIRouter:
    r = APIRouter(prefix="/v1/cms/handwriting-images")

    @r.get("")
    def summary(request: Request) -> dict:
        ctx.auth.require(request, "handwriting.export")
        subs = kept_submissions(ctx.store)
        return {"students": len({s["student"] for s in subs}), "uploads": len(subs),
                "consent_text": handwriting_optin.TEXT, "consent_text_version": handwriting_optin.TEXT_VERSION,
                "note": ("Adults who opted in and have not withdrawn. Each export is written to the audit log. The ZIP "
                         "holds no name or email.")}

    @r.post("/export")
    def export(request: Request) -> Response:
        staff = ctx.auth.require(request, "handwriting.export")
        data, n = build_zip(ctx.store)
        ctx.auth.audit(staff.id, "handwriting_images_exported",
                       detail=f"{n} uploads; sha256 {hashlib.sha256(data).hexdigest()[:16]}")
        day = datetime.now(timezone.utc).strftime("%Y%m%d")
        return Response(content=data, media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="prepzy-handwriting-{day}.zip"',
                                 "Cache-Control": "private, no-store"})

    return r
