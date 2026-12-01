from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.plugins import ScriptedLLM, TranscriptReader
from prepzy_check.skill_profile import ProfileStore


def _signup(client, email, *, birth_year=None, guardian_email=None):
    payload = {"email": email, "password": "CorrectHorse9!"}
    if birth_year is not None:
        payload["birth_year"] = birth_year
    if guardian_email is not None:
        payload["guardian_email"] = guardian_email
    response = client.post("/v1/auth/signup", json=payload)
    assert response.status_code == 200, response.text
    token = response.json()["token"]
    return response.json(), {"Authorization": f"Bearer {token}"}


def test_external_check_features_are_fail_closed_for_unknown_age_and_minors(tmp_path):
    llm = ScriptedLLM({"steps": [], "concept_tags": []})
    db = Store(":memory:")
    reader = TranscriptReader()
    app = create_app(
        llm=llm, reader=reader, db=db, serve_web=True,
        store=ProfileStore(tmp_path / "profiles", b"profile-secret-for-feature-gates"),
    )
    client = TestClient(app)

    _, unknown_headers = _signup(client, "unknown-age-gate@example.test")
    _, minor_headers = _signup(client, "minor-gate@example.test", birth_year=2010,
                                guardian_email="guardian@example.test")
    _, adult_headers = _signup(client, "adult-gate@example.test", birth_year=1990)

    for headers in (unknown_headers, minor_headers):
        me = client.get("/v1/me", headers=headers)
        assert me.status_code == 200
        assert me.json()["features"]["photo_check"] is False
        assert me.json()["features"]["typed_check"] is False

        # a bank question is checked by code alone (no model); a question outside the bank needs the model: refused
        typed = client.post("/v1/check", headers=headers, json={
            "cartridge": "sat_math", "question_id": sorted(app.state.cartridges["sat_math"].questions)[0],
            "working": "3x + 5 = 20\n3x = 15\nx = 5",
        })
        assert typed.status_code == 200 and typed.json()["checked_by"] == "code_only", typed.text
        offbank = client.post("/v1/check", headers=headers, json={
            "cartridge": "sat_math", "question_text": "Solve 3x + 5 = 20 for x.",
            "working": "3x + 5 = 20\n3x = 15\nx = 5",
        })
        assert offbank.status_code == 403, offbank.text

        photo = client.post("/v1/check/photo/preview", headers=headers,
                            data={"cartridge": "sat_math", "question_id": "sat-alg-001"},
                            files=[("photos", ("working.jpg", b"not-read", "image/jpeg"))])
        assert photo.status_code == 403, photo.text

    # Consent gates run before model calls and before consuming a check unit.
    assert llm.calls == []
    for headers in (unknown_headers, minor_headers):
        student = client.app.state.accounts.verify(headers["Authorization"][7:])
        used = db.one("SELECT COALESCE(SUM(n),0) n FROM usage WHERE student=? AND kind='check'",
                      (student,))["n"]
        assert used == 1     # the code-only bank check only: refused calls use no unit

    adult = client.get("/v1/me", headers=adult_headers)
    assert adult.json()["features"]["photo_check"] is True
    assert adult.json()["features"]["typed_check"] is True


def test_photo_check_is_not_advertised_when_no_reader_is_configured(tmp_path):
    client = TestClient(create_app(
        db=Store(":memory:"), serve_web=True,
        store=ProfileStore(tmp_path / "profiles", b"profile-secret-for-no-reader"),
    ))
    _, headers = _signup(client, "no-reader@example.test", birth_year=1990)
    features = client.get("/v1/me", headers=headers).json()["features"]
    assert features["photo_check_available"] is False
    assert features["photo_check"] is False
    # Deterministic typed checking can still be used without an external LLM.
    assert features["typed_check"] is True
