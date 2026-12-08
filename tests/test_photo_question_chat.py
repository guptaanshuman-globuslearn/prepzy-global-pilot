"""The "Find my mistake" chat: a photo of the question and of the working is read once, shown as editable
text, and checked only after the student confirms it. One metered check for the whole thing."""
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.plugins import TranscriptReader
from prepzy_check.skill_profile import ProfileStore

QUESTION_IMG, WORK_IMG = b"question-photo-bytes", b"working-photo-bytes"


def _app(tmp_path):
    reader = TranscriptReader()
    reader.register(QUESTION_IMG, [(r"If 3 x+5=20, what is the value of x?", 0.99)])
    reader.register(WORK_IMG, [(r"3 x+5=20", 0.99), (r"3 x=20+5", 0.95), (r"x=\frac{25}{3}", 0.97)])
    db = Store(":memory:")
    profiles = ProfileStore(tmp_path / "profiles", b"test-profile-secret-for-photo-question")
    client = TestClient(create_app(reader=reader, store=profiles, db=db, serve_web=True))
    r = client.post("/v1/auth/signup", json={"email": "chat@example.test", "password": "CorrectHorse9!",
                                             "birth_year": 1990, "accept_terms": True})
    assert r.status_code == 200, r.text
    return client, {"Authorization": "Bearer " + r.json()["token"]}, db, client.app.state.accounts.verify(r.json()["token"])


def _used(db, sid):
    return db.one("SELECT COALESCE(SUM(n),0) n FROM usage WHERE student=? AND kind='check'", (sid,))["n"]


def test_question_and_working_photos_are_read_into_editable_text_for_one_check(tmp_path):
    client, h, db, sid = _app(tmp_path)
    r = client.post("/v1/check/photo/preview", headers=h, data={"cartridge": "sat_math"},
                    files=[("question_photo", ("q.jpg", QUESTION_IMG, "image/jpeg")),
                           ("photos", ("w.jpg", WORK_IMG, "image/jpeg"))])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["question_text"].startswith("If 3") and body["question_text"].endswith("what is the value of x?")
    assert [ln["text"] for ln in body["lines"]] == ["3x + 5 = 20", "3x = 20 + 5", "x = 25/3"]
    assert _used(db, sid) == 1
    done = client.post("/v1/check/photo/confirm", headers=h, json={
        "preview_id": body["preview_id"], "working": "3x + 5 = 20\n3x = 20 + 5\nx = 25/3",
        "question_text": "If 3x + 5 = 20, what is the value of x?"})
    assert done.status_code == 200, done.text
    result = done.json()
    assert result["verdict"] != "correct"
    assert _used(db, sid) == 1                                   # reading both photos and checking: one unit


def test_a_question_photo_with_typed_working_needs_no_working_photo(tmp_path):
    client, h, db, sid = _app(tmp_path)
    r = client.post("/v1/check/photo/preview", headers=h,
                    data={"cartridge": "sat_math", "working_text": "3x + 5 = 20\n3x = 15\nx = 5"},
                    files=[("question_photo", ("q.jpg", QUESTION_IMG, "image/jpeg"))])
    assert r.status_code == 200, r.text
    assert [ln["text"] for ln in r.json()["lines"]] == ["3x + 5 = 20", "3x = 15", "x = 5"]
    assert "value of x" in r.json()["question_text"]


def test_nothing_to_read_is_refused_before_billing(tmp_path):
    client, h, db, sid = _app(tmp_path)
    r = client.post("/v1/check/photo/preview", headers=h,
                    data={"cartridge": "sat_math", "question_text": "1+1?", "working_text": "1+1=2"})
    assert r.status_code in (413, 422)
    assert _used(db, sid) == 0


def test_an_unreadable_question_photo_refunds_the_check(tmp_path):
    client, h, db, sid = _app(tmp_path)
    r = client.post("/v1/check/photo/preview", headers=h, data={"cartridge": "sat_math"},
                    files=[("question_photo", ("q.jpg", b"never-registered", "image/jpeg")),
                           ("photos", ("w.jpg", WORK_IMG, "image/jpeg"))])
    assert r.status_code >= 400
    assert _used(db, sid) == 0
