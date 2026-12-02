"""D45: handwritten solution images kept 12 months only with a separate, explicit adult opt-in (handwriting_optin.py,
cms_handwriting_routes.py, migration 0039). Images are synthetic (Pillow); the reader is scripted."""
from __future__ import annotations

import io
import json
import zipfile
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from cms_helpers import make_staff
from prepzy_check import erasure, handwriting_optin, retention
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore
from test_v22_transcription import S, ScriptedReader, _image

YEAR = datetime.now().year
_n = [0]


@pytest.fixture()
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.setenv("PREPZY_TRANSCRIPTION_V2", "1")
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "local")
    from prepzy_check.api import create_app
    reader = ScriptedReader([])
    db = Store(":memory:")
    app = create_app(reader=reader, db=db, store=ProfileStore(tmp_path / "p", b"profile-secret-handwriting-x"))
    return TestClient(app, raise_server_exceptions=False), db, reader


def account(client, birth_year=1990, name="Ravi Kumar"):
    _n[0] += 1
    body = {"email": f"hw{_n[0]}@example.test", "password": "CorrectHorse9!", "name": name}
    if birth_year is not None:
        body["birth_year"] = birth_year
        if birth_year > YEAR - 19:
            body["guardian_email"] = f"g{_n[0]}@example.test"
    r = client.post("/v1/auth/signup", json=body)
    assert r.status_code == 200, r.text
    return r.json()["student_id"], {"Authorization": "Bearer " + r.json()["token"]}, body["email"]


def upload(client, reader, h, text="x = 5"):
    reader.pages = [[S(text)]]
    r = client.post("/v1/transcriptions", headers=h, data={"cartridge": "sat_math", "question_id": "sat-alg-001"},
                    files=[("files", ("p.png", _image("PNG"), "image/png"))])
    assert r.status_code == 200, r.text
    return r.json()["id"]


def age(db, days):
    return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%d %H:%M:%S")


def test_opt_in_is_off_by_default_and_shows_the_exact_text(world):
    client, db, reader = world
    sid, h, _ = account(client)
    st = client.get("/v1/me/handwriting-images", headers=h).json()
    assert st["offered"] is True and st["opted_in"] is False and st["decided"] is False
    assert st["text"] == ("Keep my handwritten pages for 12 months to help improve Prepzy's handwriting reading. "
                          "You can withdraw any time: kept pages older than 30 days are then deleted, and newer pages "
                          "within 30 days of upload, as for everyone.")
    tid = upload(client, reader, h)
    assert db.one("SELECT keep_images FROM tx_submissions WHERE id=?", (tid,))["keep_images"] == 0
    r = client.put("/v1/me/handwriting-images", headers=h, json={"keep": True, "method": "review_screen"}).json()
    assert r["opted_in"] is True and r["keep_days"] == 365
    row = db.one("SELECT accepted, text_version, method, at FROM handwriting_image_optin WHERE student=?", (sid,))
    assert (row["accepted"], row["text_version"], row["method"]) == (1, handwriting_optin.TEXT_VERSION, "review_screen")
    assert row["at"]
    tid2 = upload(client, reader, h)
    assert db.one("SELECT keep_images FROM tx_submissions WHERE id=?", (tid2,))["keep_images"] == 1
    assert db.one("SELECT keep_images FROM tx_submissions WHERE id=?", (tid,))["keep_images"] == 0  # not retroactive
    for truthy in ("yes", 1, "true"):                    # only an explicit boolean true opts in
        assert client.put("/v1/me/handwriting-images", headers=h, json={"keep": truthy}).json()["opted_in"] is False


@pytest.mark.parametrize("birth_year", [None, YEAR - 15, YEAR - 18])
def test_possible_minors_and_unknown_ages_are_never_offered_and_never_retained(world, birth_year):
    client, db, reader = world
    sid, h, _ = account(client, birth_year=birth_year)
    st = client.get("/v1/me/handwriting-images", headers=h).json()
    assert st["offered"] is False and st["text"] == "" and st["opted_in"] is False
    assert client.put("/v1/me/handwriting-images", headers=h, json={"keep": True}).status_code == 403
    assert db.one("SELECT COUNT(*) n FROM handwriting_image_optin WHERE student=? AND accepted=1", (sid,))["n"] == 0
    # even a row written behind the API's back never makes a possible minor's upload kept
    with db.tx() as c:
        c.execute("INSERT INTO handwriting_image_optin(student, accepted, text_version, method) VALUES (?,1,?,?)",
                  (sid, handwriting_optin.TEXT_VERSION, "settings"))
        c.execute("INSERT INTO tx_submissions(id, student, cartridge, modality, status, keep_images, created) "
                  "VALUES ('m1', ?, 'sat_math', 'photo', 'review', 1, ?)", (sid, age(db, 40)))
    assert handwriting_optin.active(db, sid) is False and sid not in handwriting_optin.active_students(db)
    retention.purge_expired(db)
    assert db.one("SELECT 1 FROM tx_submissions WHERE id='m1'") is None


def test_retention_is_12_months_for_opted_in_uploads_and_30_days_for_everyone_else(world):
    client, db, reader = world
    _, h, _ = account(client)
    _, h_other, _ = account(client)
    client.put("/v1/me/handwriting-images", headers=h, json={"keep": True})
    kept = upload(client, reader, h)
    plain = upload(client, reader, h_other)
    with db.tx() as c:
        c.execute("UPDATE tx_submissions SET created=?", (age(db, 200),))
    out = retention.purge_expired(db)
    assert out["tx_submissions"] == 1 and out["tx_assets"] == 1
    assert db.one("SELECT 1 FROM tx_submissions WHERE id=?", (plain,)) is None
    assert db.one("SELECT COUNT(*) n FROM tx_assets WHERE submission_id=?", (kept,))["n"] == 1
    assert db.one("SELECT COUNT(*) n FROM tx_pages WHERE submission_id=?", (kept,))["n"] == 1
    with db.tx() as c:
        c.execute("UPDATE tx_submissions SET created=?", (age(db, 366),))
    retention.purge_expired(db)
    assert db.one("SELECT 1 FROM tx_submissions WHERE id=?", (kept,)) is None
    for t in ("tx_assets", "tx_pages", "tx_runs", "tx_versions"):
        assert db.one(f"SELECT COUNT(*) n FROM {t}")["n"] == 0, t


def test_withdrawal_deletes_retained_images_at_the_next_run(world):
    client, db, reader = world
    sid, h, _ = account(client)
    client.put("/v1/me/handwriting-images", headers=h, json={"keep": True, "method": "settings"})
    old, new = upload(client, reader, h), upload(client, reader, h)
    with db.tx() as c:
        c.execute("UPDATE tx_submissions SET created=? WHERE id=?", (age(db, 90), old))
    retention.purge_expired(db)
    assert db.one("SELECT 1 FROM tx_submissions WHERE id=?", (old,)) is not None
    r = client.put("/v1/me/handwriting-images", headers=h, json={"keep": False}).json()
    assert r["opted_in"] is False and r["decided"] is True
    assert [x["accepted"] for x in db.all("SELECT accepted FROM handwriting_image_optin WHERE student=? ORDER BY id",
                                          (sid,))] == [1, 0]
    retention.purge_expired(db)
    assert db.one("SELECT 1 FROM tx_submissions WHERE id=?", (old,)) is None
    assert db.one("SELECT COUNT(*) n FROM tx_assets WHERE submission_id=?", (old,))["n"] == 0
    assert db.one("SELECT keep_images FROM tx_submissions WHERE id=?", (new,))["keep_images"] == 0   # back to 30 days


def test_export_and_erasure_cover_the_choice(world):
    client, db, reader = world
    sid, h, _ = account(client)
    client.put("/v1/me/handwriting-images", headers=h, json={"keep": True})
    upload(client, reader, h)
    exported = json.dumps(erasure.export_student(db, None, sid))
    assert "handwriting_image_optin" in exported and handwriting_optin.TEXT_VERSION in exported
    assert erasure.COVERAGE["handwriting_image_optin"] == erasure.DELETE and "handwriting_image_optin" in retention.POLICY
    assert client.post("/v1/me/erase", headers=h, json={"password": "CorrectHorse9!",
                                                         "confirm": "ERASE MY DATA"}).status_code == 200
    for t in ("handwriting_image_optin", "tx_submissions", "tx_assets", "tx_pages"):
        assert db.one(f"SELECT COUNT(*) n FROM {t} WHERE student=?", (sid,))["n"] == 0, t


def test_staff_export_is_owner_only_audited_and_has_no_name_or_email(world):
    client, db, reader = world
    sid, h, email = account(client, name="Zara Quill")
    _, h_no, email_no = account(client, name="Noel Optout")
    minor, h_minor, _ = account(client, birth_year=YEAR - 15)
    client.put("/v1/me/handwriting-images", headers=h, json={"keep": True})
    tid = upload(client, reader, h, "3x = 15")
    client.post(f"/v1/transcriptions/{tid}/confirm", headers=h,
                json={"version": 1, "actions": [{"key": "p0-l0", "action": "confirm"}]})
    client.post(f"/v1/transcriptions/{tid}/check", headers=h, json={"version": 2})
    upload(client, reader, h_no)
    owner_staff, owner = make_staff(client, "owner", ["*"])
    for role in ("support", "analyst", "content_lead", "writer"):
        _, hdr = make_staff(client, role, ["*"] if role in ("support", "analyst") else ["sat_math"])
        assert client.get("/v1/cms/handwriting-images", headers=hdr).status_code == 403, role
        assert client.post("/v1/cms/handwriting-images/export", headers={**hdr, "X-CMS": "1"}).status_code == 403, role
    s = client.get("/v1/cms/handwriting-images", headers=owner).json()
    assert (s["students"], s["uploads"]) == (1, 1)
    r = client.post("/v1/cms/handwriting-images/export", headers={**owner, "X-CMS": "1"})
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip"
    z = zipfile.ZipFile(io.BytesIO(r.content))
    man = json.loads(z.read("manifest.json"))
    assert len(man["uploads"]) == 1
    u = man["uploads"][0]
    assert set(u) == {"upload", "learner", "exam", "question_id", "confirmed_lines", "verdict", "input_mode", "date",
                      "files"}
    assert u["exam"] == "sat_math" and u["question_id"] == "sat-alg-001" and u["input_mode"] == "photo"
    assert [x.replace(" ", "") for x in u["confirmed_lines"]] == ["3x=15"] and u["verdict"]
    assert all(f in z.namelist() for f in u["files"]) and any(f.endswith(".png") for f in u["files"])
    blob = r.content + z.read("manifest.json")
    for secret in (email, email_no, "Zara", "Quill", "Noel", sid, minor, str(YEAR - 15)):
        assert secret.encode() not in blob, secret
    audit = db.all("SELECT action, detail FROM cms_audit WHERE staff_id=? AND action='handwriting_images_exported'",
                   (owner_staff.id,))
    assert len(audit) == 1 and audit[0]["detail"].startswith("1 uploads")
    client.put("/v1/me/handwriting-images", headers=h, json={"keep": False})        # withdrawn: out of the export
    man = json.loads(zipfile.ZipFile(io.BytesIO(client.post("/v1/cms/handwriting-images/export",
                                                            headers={**owner, "X-CMS": "1"}).content)).read("manifest.json"))
    assert man["uploads"] == []
