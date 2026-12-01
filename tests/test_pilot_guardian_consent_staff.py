"""Closed pilot: the Owner records a guardian's signed paper consent in the CMS (POST /v1/cms/students/guardian-consent).
The consent is stored like the email flow's (same text version), audited, Owner-only, and never applies to under-13s
or adults."""
from fastapi.testclient import TestClient

from cms_helpers import make_staff
from prepzy_check import consent
from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore

PW = "CorrectHorse9!"
BODY = {"guardian_name": "Asha Rao", "guardian_email": "asha@example.test", "form_reference": "Pilot form 007",
        "signed_form_seen": True}


def _client(tmp_path):
    return TestClient(create_app(store=ProfileStore(tmp_path / "p", b"0123456789abcdef-secret"), serve_web=False,
                                 db=Store(":memory:")))


def _signup(client, email, **kw):
    r = client.post("/v1/auth/signup", json={"email": email, "password": PW, **kw})
    assert r.status_code == 200, r.text
    return r.json()["student_id"]


def test_owner_records_signed_consent_for_a_minor(tmp_path):
    client = _client(tmp_path)
    db = client.app.state.student_db
    sid = _signup(client, "minor@example.test", birth_year=2010, guardian_email="asha@example.test")
    assert consent.student_status(db, sid) == consent.NEEDS_CONSENT
    _, owner = make_staff(client, "owner", ["sat_math"])
    r = client.post("/v1/cms/students/guardian-consent", headers=owner,
                    json={"student_email": "minor@example.test", **BODY})
    assert r.status_code == 200, r.text
    assert r.json()["state"] == consent.ALLOWED and r.json()["text_version"] == consent.CONSENT_TEXT_VERSION
    row = db.one("SELECT request_id, ip_hash, text_version FROM guardian_consents WHERE student=?", (sid,))
    assert row["request_id"].startswith("staff:") and row["ip_hash"].startswith("staff_recorded:")
    assert db.one("SELECT COUNT(*) n FROM cms_audit WHERE action='guardian_consent_recorded' AND item_id=?",
                  (sid,))["n"] == 1


def test_only_the_owner_may_record_and_never_for_under_13_or_adults(tmp_path):
    client = _client(tmp_path)
    _signup(client, "minor2@example.test", birth_year=2010, guardian_email="g@example.test")
    _signup(client, "child@example.test", birth_year=2018, guardian_email="g@example.test")
    _signup(client, "adult@example.test", birth_year=1990)
    _, support = make_staff(client, "support", ["sat_math"])
    _, owner = make_staff(client, "owner", ["sat_math"])
    assert client.post("/v1/cms/students/guardian-consent", headers=support,
                       json={"student_email": "minor2@example.test", **BODY}).status_code == 403
    for email in ("child@example.test", "adult@example.test"):
        r = client.post("/v1/cms/students/guardian-consent", headers=owner, json={"student_email": email, **BODY})
        assert r.status_code == 409, (email, r.text)
    r = client.post("/v1/cms/students/guardian-consent", headers=owner,
                    json={"student_email": "minor2@example.test", **{**BODY, "signed_form_seen": False}})
    assert r.status_code == 422
