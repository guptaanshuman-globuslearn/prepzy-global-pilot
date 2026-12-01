"""Pilot smoke test (25 Nov 2026) findings 1-3: the handwriting rollout cannot be opened to everyone by the order in
which the host sets things, and "Pause now" stops every photo read, not only /v1/transcriptions."""
import json

import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.flags import Flags
from prepzy_check.plugins import TranscriptReader
from prepzy_check.skill_profile import ProfileStore

IMAGE = b"rollout-safety-image"


def _set_flags(db, flags: dict) -> None:
    with db.tx() as c:
        c.execute("INSERT INTO cms_meta(key, value) VALUES('feature_flags', ?) "
                  "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (json.dumps(flags),))


@pytest.fixture()
def world(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.setenv("PREPZY_TRANSCRIPTION_V2", "1")
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "local")
    photo = TranscriptReader()
    photo.register(IMAGE, [("2x + 6 = 14", 0.99), ("x = 4", 0.99)])
    db = Store(":memory:")
    app = create_app(reader=photo, db=db, store=ProfileStore(tmp_path / "p", b"profile-secret-rollout-xxxx"))
    client = TestClient(app)
    r = client.post("/v1/auth/signup", json={"email": "adult@example.test", "password": "CorrectHorse9!",
                                             "birth_year": 1990})
    return client, db, app, {"Authorization": "Bearer " + r.json()["token"]}


def test_an_unconfigured_staged_flag_serves_nobody_in_production(monkeypatch):
    flags = Flags(Store(":memory:"))
    assert flags.allows("transcription_v2", "s1")                  # development and tests: the switch decides
    monkeypatch.setenv("PREPZY_ENV", "production")
    assert not flags.allows("transcription_v2", "s1")              # production: the CMS flag must be set first
    assert not flags.allows_any("transcription_v2", "s1", ["sat_math", "gre_quant"])
    assert flags.allows("assistant", "s1")                         # flags without staged rollout are unchanged


def test_me_offers_handwriting_when_the_flag_lists_an_exam(world, monkeypatch):
    monkeypatch.setattr("prepzy_check.flags.REFRESH_SECONDS", 0.0)
    client, db, app, h = world
    _set_flags(db, {"transcription_v2": {"on": True, "percent": 100, "exams": ["sat_math"]}})
    assert client.get("/v1/me", headers=h).json()["features"]["transcription_v2"] is True


def test_pause_now_also_stops_the_older_photo_preview(world, monkeypatch):
    monkeypatch.setattr("prepzy_check.flags.REFRESH_SECONDS", 0.0)       # read the flag store on every request
    client, db, app, h = world
    files = [("photos", ("w.jpg", IMAGE, "image/jpeg"))]
    ok = client.post("/v1/check/photo/preview", headers=h, data={"cartridge": "sat_math"}, files=files)
    assert ok.status_code == 200, ok.text                               # not configured: the older check works
    _set_flags(db, {"transcription_v2": {"on": True, "percent": 5, "paused": True}})
    paused = client.post("/v1/check/photo/preview", headers=h, data={"cartridge": "sat_math"}, files=files)
    assert paused.status_code == 503 and "paused" in paused.json()["detail"]
