"""Round 1: every input modality converges into ONE attempt model (Final brief s14, acceptance 1).

Typed working, a direct photo check, a photo the student reviewed and confirmed, a handwriting transcription
(photo pages) and the on-screen writing pad all reach the same learning engine through the same checker and
the same `remember` path, with the input mode recorded on the evidence. Uncertain readings never become
evidence until the student confirms them."""
import json

import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.plugins import TranscriptReader
from prepzy_check.skill_profile import ProfileStore
from test_v22_transcription import S, ScriptedReader, _image, _ink

QID = "sat-psd-001"                                   # the jacket question; wrong-base working is a known trap
WRONG = ["20% of 40 = 8", "40 + 8 = 48", "Answer: B"]
IMAGE = b"modality-test-image"


@pytest.fixture()
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.setenv("PREPZY_TRANSCRIPTION_V2", "1")
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "local")
    photo = TranscriptReader()
    photo.register(IMAGE, [(t, 0.99) for t in WRONG])
    db = Store(":memory:")
    app = create_app(reader=photo, db=db, store=ProfileStore(tmp_path / "p", b"profile-secret-modalities-xx"))
    client = TestClient(app)

    def account(email):
        r = client.post("/v1/auth/signup", json={"email": email, "password": "CorrectHorse9!", "birth_year": 1990})
        return r.json()["student_id"], {"Authorization": "Bearer " + r.json()["token"]}
    return client, db, app, account


def _events(db, sid):
    return db.all("SELECT kind, detail, mistake_id FROM learning_events WHERE student=? AND kind LIKE 'attempt:%'",
                  (sid,))


def _modes(db, sid):
    return [json.loads(e["detail"] or "{}").get("input_mode") for e in _events(db, sid)]


def _pattern(client, h):
    ms = client.get("/v1/learning/mistakes", params={"cartridge": "sat_math"}, headers=h).json()["mistakes"]
    return [(m["misconception"], m["evidence"]) for m in ms]


def test_typed_working_reaches_the_engine(world):
    client, db, _, account = world
    sid, h = account("typed@example.test")
    r = client.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": QID, "working": "\n".join(WRONG)})
    assert r.json()["verdict"] == "incorrect"
    assert _modes(db, sid) == ["typed"] and _pattern(client, h)[0][0] == "pct.wrong_base"


PROVEN = [("0.8P = 40", 0.99), ("P = 40*0.8", 0.99), ("P = 32", 0.99), ("Answer: A", 0.99)]
UNSURE = [("0.8P = 40", 0.99), ("P = 40*0.8", 0.40), ("P = 32", 0.45), ("Answer: A", 0.99)]


def _direct(client, h, image, key):
    return client.post("/v1/check/photo", headers=h, data={"cartridge": "sat_math", "question_id": QID, "attempt_key": key},
                       files=[("photos", ("w.jpg", image, "image/jpeg"))])


def test_a_confidently_read_direct_photo_reaches_the_engine_in_every_store(world):
    client, db, app, account = world
    app.state.checker.reader.register(b"proven-photo", PROVEN)
    sid, h = account("photo@example.test")
    r = _direct(client, h, b"proven-photo", "photo-key-0001")
    assert r.status_code == 200 and r.json()["verdict"] == "incorrect"
    assert _modes(db, sid) == ["photo"] and _pattern(client, h)[0][0] == "pct.subtracted_again"
    assert db.one("SELECT COUNT(*) n FROM attempts WHERE student=?", (sid,))["n"] == 1
    _direct(client, h, b"proven-photo", "photo-key-0001")                     # a retry: nothing new anywhere
    assert len(_events(db, sid)) == 1 and db.one("SELECT COUNT(*) n FROM attempts WHERE student=?", (sid,))["n"] == 1


def test_an_uncertain_direct_photo_is_never_evidence(world):
    client, db, app, account = world
    app.state.checker.reader.register(b"unsure-photo", UNSURE)
    sid, h = account("unsure@example.test")
    r = _direct(client, h, b"unsure-photo", "photo-key-0002")
    assert r.json()["verdict"] == "confirm_reading" and r.json()["lines_to_confirm"]
    assert _events(db, sid) == [] and _pattern(client, h) == []


def test_a_reviewed_and_confirmed_photo_reaches_the_engine(world):
    client, db, _, account = world
    sid, h = account("confirm@example.test")
    p = client.post("/v1/check/photo/preview", headers=h, data={"cartridge": "sat_math", "question_id": QID},
                    files=[("photos", ("w.jpg", IMAGE, "image/jpeg"))]).json()
    r = client.post("/v1/check/photo/confirm", headers=h, json={"preview_id": p["preview_id"], "working": "\n".join(WRONG)})
    assert r.json()["verdict"] == "incorrect"
    assert _modes(db, sid) == ["photo_confirmed"] and _pattern(client, h)[0][0] == "pct.wrong_base"
    client.post("/v1/check/photo/confirm", headers=h, json={"preview_id": p["preview_id"], "working": "\n".join(WRONG)})
    assert len(_events(db, sid)) == 1                                   # a replayed ticket is one attempt


@pytest.mark.parametrize("ink", [False, True], ids=["photo pages", "writing pad"])
def test_handwriting_transcription_reaches_the_engine_only_after_confirmation(tmp_path, monkeypatch, ink):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.setenv("PREPZY_TRANSCRIPTION_V2", "1")
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "local")
    reader = ScriptedReader([[S(WRONG[0], 0.97), S(WRONG[1], 0.55, alternatives=["40 + 8 = 46"]), S(WRONG[2], 0.97)]])
    db = Store(":memory:")
    client = TestClient(create_app(reader=reader, db=db, store=ProfileStore(tmp_path / "p", b"profile-secret-ink-xxxxxx")))
    r = client.post("/v1/auth/signup", json={"email": "hw@example.test", "password": "CorrectHorse9!", "birth_year": 1990})
    sid, h = r.json()["student_id"], {"Authorization": "Bearer " + r.json()["token"]}
    files = [("files", ("p.png", _image("PNG"), "image/png"))] + ([("files", ("ink.json", _ink(), "application/json"))]
                                                                   if ink else [])
    body = client.post("/v1/transcriptions", headers=h, data={"cartridge": "sat_math", "question_id": QID},
                       files=files).json()
    assert body["modality"] == ("ink" if ink else "photo")
    assert client.post(f"/v1/transcriptions/{body['id']}/check", headers=h, json={"version": 1}).status_code == 409
    assert _events(db, sid) == []                                       # uncertain: nothing is evidence yet
    acts = [{"key": ln["key"], "action": "confirm"} for ln in body["lines"]]
    v = client.post(f"/v1/transcriptions/{body['id']}/confirm", headers=h, json={"version": 1, "actions": acts}).json()
    res = client.post(f"/v1/transcriptions/{body['id']}/check", headers=h, json={"version": v["version"]}).json()
    assert res["verdict"] == "incorrect"
    assert _modes(db, sid) == [f"transcription:{body['modality']}"]
    ms = client.get("/v1/learning/mistakes", params={"cartridge": "sat_math"}, headers=h).json()["mistakes"]
    assert ms[0]["misconception"] == "pct.wrong_base"


def test_typed_and_photographed_working_are_two_attempts_unless_the_same_key_is_sent(world):
    """Text that happens to match is NOT the same attempt (dev(6) review): only the same attempt key is."""
    client, db, _, account = world
    sid, h = account("both@example.test")
    client.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": QID, "working": "\n".join(WRONG),
                                              "attempt_key": "same-key-123"})
    p = client.post("/v1/check/photo/preview", headers=h, data={"cartridge": "sat_math", "question_id": QID},
                    files=[("photos", ("w.jpg", IMAGE, "image/jpeg"))]).json()
    client.post("/v1/check/photo/confirm", headers=h, json={"preview_id": p["preview_id"], "working": "\n".join(WRONG)})
    assert len(_events(db, sid)) == 2
    client.post("/v1/check", headers=h, json={"cartridge": "sat_math", "question_id": QID, "working": "\n".join(WRONG),
                                              "attempt_key": "same-key-123"})
    assert len(_events(db, sid)) == 2


def test_analytics_name_the_real_input_mode(world):
    client, db, _, account = world
    sid, h = account("modes@example.test")
    p = client.post("/v1/check/photo/preview", headers=h, data={"cartridge": "sat_math", "question_id": QID},
                    files=[("photos", ("w.jpg", IMAGE, "image/jpeg"))]).json()
    client.post("/v1/check/photo/confirm", headers=h, json={"preview_id": p["preview_id"], "working": "\n".join(WRONG)})
    props = [json.loads(r["props"]) for r in db.all("SELECT props FROM analytics_events WHERE event='answer_checked'")]
    assert all(pr["source"] == "photo_confirmed" for pr in props)
