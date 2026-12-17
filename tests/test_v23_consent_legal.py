"""Session 1: Terms/Privacy acceptance and research consent are recorded; the export honours research consent;
the guardian text says what the Privacy Notice says about photos."""
import pytest
from fastapi.testclient import TestClient

from prepzy_check import consent
from prepzy_check.api import create_app
from prepzy_check.db import Store


@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "t" * 32)
    monkeypatch.setenv("PREPZY_REQUIRE_TERMS", "1")
    return TestClient(create_app(serve_web=False, db=Store(":memory:")))


def _signup(c, email, **extra):
    return c.post("/v1/auth/signup", json={"email": email, "password": "CorrectHorse9!", "birth_year": 1990, **extra})


def test_signup_needs_the_terms_box_and_records_each_document(client):
    assert _signup(client, "no@example.test").status_code == 422
    r = _signup(client, "yes@example.test", accept_terms=True)
    assert r.status_code == 200
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    legal = client.get("/v1/me", headers=h).json()["legal"]
    assert legal["required"] == [] and legal["research"] is False          # research is off unless ticked
    rows = client.app.state.student_db.all("SELECT document, version, accepted, method FROM legal_acceptance")
    # research was not asked, so no answer is recorded for it (pilot technical notes, Dec 14, item 6)
    assert {(r["document"], r["accepted"]) for r in rows} == {("terms", 1), ("privacy", 1)}
    r = _signup(client, "shown@example.test", accept_terms=True, research_consent=False)
    rows = client.app.state.student_db.all("SELECT document, accepted FROM legal_acceptance WHERE student = ?",
                                           (r.json()["student_id"],))
    assert ("research", 0) in {(x["document"], x["accepted"]) for x in rows}


def test_a_new_version_asks_again_and_research_can_be_switched(client, monkeypatch):
    r = _signup(client, "again@example.test", accept_terms=True, research_consent=True)
    h = {"Authorization": f"Bearer {r.json()['token']}"}
    assert client.get("/v1/me", headers=h).json()["legal"]["research"] is True
    monkeypatch.setitem(consent.LEGAL_VERSIONS, "terms", "2099-01-01")
    assert client.get("/v1/me", headers=h).json()["legal"]["required"] == ["terms"]
    out = client.post("/v1/me/legal", headers=h, json={"accept": ["terms"], "research": False}).json()
    assert out["required"] == [] and out["research"] is False


def test_research_export_leaves_out_students_without_research_consent(tmp_path):
    db = Store(":memory:")
    for sid in ("a", "b"):
        with db.tx() as conn:
            conn.execute("INSERT INTO accounts(id, email, pw_hash, birth_year) VALUES (?,?,?,?)",
                         (sid, f"{sid}@x.test", "h", 1990))
    consent.record_acceptance(db, "a", "research", True, "settings")
    consent.record_acceptance(db, "b", "research", True, "settings")
    consent.record_acceptance(db, "b", "research", False, "settings")      # withdrawn: the latest choice wins
    assert consent.research_consenters(db) == {"a"}


def test_guardian_text_matches_the_privacy_notice_on_photos():
    text = consent.consent_text()
    assert consent.CONSENT_TEXT_VERSION == "2026-11-v2"
    assert "Original photos are not stored" not in text
    assert "30 days" in text and "20 minutes" in text


def test_a_yes_given_as_a_possible_minor_never_counts_later():
    db = Store(":memory:")
    with db.tx() as conn:
        conn.execute("INSERT INTO accounts(id, email, pw_hash, birth_year) VALUES ('kid','k@x.test','h',2010)")
        conn.execute("INSERT INTO legal_acceptance(student, document, version, accepted, method, at) "
                     "VALUES ('kid','research','v',1,'settings','2026-11-17 10:00:00')")
    assert consent.research_consenters(db) == set()                       # 16 when they said yes


def test_a_minor_needs_a_guardian_approval_of_the_text_that_discloses_photo_keeping():
    db = Store(":memory:")
    with db.tx() as conn:
        conn.execute("INSERT INTO accounts(id, email, pw_hash, birth_year) VALUES ('kid','k@x.test','h',2011)")
        conn.execute("INSERT INTO guardian_consents(id, student, request_id, guardian_email_hash, guardian_name, "
                     "confirmed_at, ip_hash, text_version, text_sha256) VALUES ('g1','kid','r','h','n',"
                     "'2026-11-10T10:00:00Z','i','2026-11-v1','s')")
    assert not consent.transcription_consent_ok(db, "kid")
    with db.tx() as conn:
        conn.execute("INSERT INTO guardian_consents(id, student, request_id, guardian_email_hash, guardian_name, "
                     "confirmed_at, ip_hash, text_version, text_sha256) VALUES ('g2','kid','r2','h','n',"
                     "'2026-11-17T10:00:00Z','i','2026-11-v2','s')")
    assert consent.transcription_consent_ok(db, "kid")
