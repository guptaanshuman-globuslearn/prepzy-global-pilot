from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.plugins import TranscriptReader
from prepzy_check.skill_profile import ProfileStore


def _app(tmp_path):
    image = b"photo-review-test-image"
    reader = TranscriptReader()
    reader.register(image, [
        ("3x + 5 = 20", 0.99),
        ("3x = 16", 0.62),
        ("x = 16/3", 0.98),
        ("Answer: C", 0.99),
    ])
    db = Store(":memory:")
    profiles = ProfileStore(tmp_path / "profiles", b"test-profile-secret-for-photo-review")
    app = create_app(reader=reader, store=profiles, db=db, serve_web=True)
    client = TestClient(app)
    signup = client.post("/v1/auth/signup", json={
        "email": "photo-review@example.test", "password": "CorrectHorse9!", "birth_year": 1990
    })
    assert signup.status_code == 200
    headers = {"Authorization": "Bearer " + signup.json()["token"]}
    return client, headers, db, image


def test_photo_review_preview_confirm_is_one_metered_check_and_one_use(tmp_path):
    client, headers, db, image = _app(tmp_path)
    preview = client.post(
        "/v1/check/photo/preview",
        headers=headers,
        data={"cartridge": "sat_math", "question_id": "sat-alg-001"},
        files=[("photos", ("working.jpg", image, "image/jpeg"))],
    )
    assert preview.status_code == 200, preview.text
    payload = preview.json()
    assert payload["preview_id"]
    assert len(payload["lines"]) == 4
    assert payload["lines"][1]["needs_attention"] is True
    assert "x-prepzy-latency-ms" in preview.headers
    restored = client.get(f"/v1/check/photo/preview/{payload['preview_id']}", headers=headers)
    assert restored.status_code == 200
    assert restored.json()["lines"] == payload["lines"]

    account_id = client.app.state.accounts.verify(headers["Authorization"][7:])
    used_before = db.one("SELECT n FROM usage WHERE student=? AND kind='check'", (account_id,))["n"]
    assert used_before == 1

    corrected = "3x + 5 = 20\n3x = 15\nx = 5\nAnswer: B"
    checked = client.post("/v1/check/photo/confirm", headers=headers, json={
        "preview_id": payload["preview_id"], "working": corrected,
    })
    assert checked.status_code == 200, checked.text
    result = checked.json()
    assert result["verdict"] == "correct"

    used_after = db.one("SELECT n FROM usage WHERE student=? AND kind='check'", (account_id,))["n"]
    assert used_after == 1, "photo transcription and confirmation must share one check unit"
    replay = client.post("/v1/check/photo/confirm", headers=headers, json={
        "preview_id": payload["preview_id"], "working": corrected,
    })
    assert replay.status_code == 200
    assert replay.json()["check_id"] == result["check_id"]
    assert replay.json()["verdict"] == result["verdict"]

    metrics = db.all("SELECT feature, status FROM request_latency ORDER BY id")
    assert [(row["feature"], row["status"]) for row in metrics] == [
        ("photo_read_preview", 200), ("photo_check_confirm", 200),
        ("photo_check_confirm", 200),
    ]


def test_photo_review_ticket_is_account_bound_and_expires(tmp_path):
    client, headers, db, image = _app(tmp_path)
    second = client.post("/v1/auth/signup", json={
        "email": "other-student@example.test", "password": "CorrectHorse9!", "birth_year": 1990
    })
    other_headers = {"Authorization": "Bearer " + second.json()["token"]}
    preview = client.post(
        "/v1/check/photo/preview", headers=headers,
        data={"cartridge": "sat_math", "question_id": "sat-alg-001"},
        files=[("photos", ("working.jpg", image, "image/jpeg"))],
    )
    assert preview.status_code == 200
    ticket = preview.json()["preview_id"]

    foreign = client.post("/v1/check/photo/confirm", headers=other_headers,
                          json={"preview_id": ticket, "working": "1+1=2"})
    assert foreign.status_code == 404

    with db.tx() as conn:
        conn.execute("UPDATE photo_check_previews SET created=datetime('now','-16 minutes') WHERE id=?",
                     (ticket,))
    expired = client.post("/v1/check/photo/confirm", headers=headers,
                          json={"preview_id": ticket, "working": "1+1=2"})
    assert expired.status_code == 404


def test_legacy_check_route_redirects_to_authenticated_student_app(tmp_path):
    client, headers, db, image = _app(tmp_path)
    response = client.get("/check")
    assert response.status_code == 200
    assert "Prepzy</title>" in response.text
    assert response.history and response.history[0].status_code == 307
    assert "/#check" in response.history[0].headers["location"]


def test_student_app_exposes_check_handoffs_and_photo_review_ui():
    from pathlib import Path
    html = (Path(__file__).resolve().parents[1] / "web" / "app.html").read_text()
    assert '"/v1/check/photo/preview"' in html
    assert '"/v1/check/photo/confirm"' in html
    assert "Review what Prepzy read" in html
    assert "Check my working" in html
    assert "data-check-item" in html
    assert "openCheckForQuestion" in html
    assert "pz_photo_review" in html, "student-edited OCR text should survive a page refresh"


def test_photo_reader_fails_closed_for_unknown_age_and_minor_without_consent(tmp_path):
    client, adult_headers, db, image = _app(tmp_path)
    unknown = client.post("/v1/auth/signup", json={
        "email": "unknown-age@example.test", "password": "CorrectHorse9!"
    })
    assert unknown.status_code == 200
    minor = client.post("/v1/auth/signup", json={
        "email": "minor-without-consent@example.test", "password": "CorrectHorse9!", "birth_year": 2010,
        "guardian_email": "guardian@example.test"
    })
    assert minor.status_code == 200
    for token in (unknown.json()["token"], minor.json()["token"]):
        response = client.post(
            "/v1/check/photo/preview", headers={"Authorization": "Bearer " + token},
            data={"cartridge": "sat_math", "question_id": "sat-alg-001"},
            files=[("photos", ("working.jpg", image, "image/jpeg"))],
        )
        assert response.status_code == 403
    # The photo-reader gate runs before billing; blocked students are not charged.
    for token in (unknown.json()["token"], minor.json()["token"]):
        student = client.app.state.accounts.verify(token)
        used = db.one("SELECT COALESCE(SUM(n),0) n FROM usage WHERE student=? AND kind='check'", (student,))["n"]
        assert used == 0



def test_expired_ocr_previews_are_deleted_on_startup():
    from prepzy_check.api import create_app
    from prepzy_check.db import Store
    db = Store(":memory:")
    with db.tx() as c:
        cols = [r[1] for r in c.execute("PRAGMA table_info(photo_check_previews)")]
        values = {k: "x" for k in cols}
        values.update(id="old", student="s", created="2020-01-01 00:00:00")
        c.execute(f"INSERT INTO photo_check_previews({','.join(values)}) VALUES "
                  f"({','.join('?' * len(values))})", tuple(values.values()))
    create_app(serve_web=False, db=db)
    assert db.one("SELECT COUNT(*) n FROM photo_check_previews")["n"] == 0
