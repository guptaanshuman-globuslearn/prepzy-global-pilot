"""Owner-check fixes: a failed admin-override publish records no approval; marketing editors can open the
site-copy page; the change-request error for the wrong role is readable."""
import copy
import shutil
from pathlib import Path

import pytest
from cms_helpers import make_staff
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore

ROOT = Path(__file__).resolve().parents[1]
H = {"X-CMS": "1"}


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    shutil.copytree(ROOT / "cartridges" / "sat_math", tmp_path / "cart" / "sat_math")
    c = TestClient(create_app(store=ProfileStore(tmp_path / "p", b"0123456789abcdef-secret"), serve_web=False,
                              db=Store(":memory:"), cartridges_dir=tmp_path / "cart"))
    c.cart = tmp_path / "cart" / "sat_math"
    return c


def _log(client):
    p = client.cart / "review" / "decisions.jsonl"
    db = client.app.state.cms.extras["content"].db
    rows = db.all("SELECT cartridge, item_id, reviewer FROM content_person_approvals ORDER BY id")
    return (p.read_text() if p.exists() else "") + repr([tuple(r) for r in rows])


def test_override_approval_is_written_to_the_database_not_the_file(client):
    """Freeze brief T1: a person's override approval lives in content_person_approvals; the decision file is untouched."""
    _, owner = make_staff(client, "admin")
    svc = client.app.state.cms.extras["content"]
    p = client.cart / "review" / "decisions.jsonl"
    before = p.read_text() if p.exists() else None

    class Staff:
        id, email = "staff-1", "owner@example.test"
    svc._record_person_approval(Staff(), "sat_math", "sat-alg-001")
    assert (p.read_text() if p.exists() else None) == before
    assert "sat-alg-001" in svc.person_approvals("sat_math", client.cart)


def test_failed_override_publish_leaves_no_approval_on_record(client):
    _, w = make_staff(client, "writer")
    _, lead = make_staff(client, "approver")
    _, owner = make_staff(client, "admin")
    item = client.get("/v1/cms/items/sat_math/sat-alg-001", headers=owner).json()["item"]
    unproved = copy.deepcopy(item)
    unproved["givens"] = []
    unproved.pop("key_values", None)
    r_bad = client.post("/v1/cms/revisions", headers=w, json={"cartridge": "sat_math", "item_id": "sat-alg-001",
                                                              "item": unproved}).json()["revision"]["id"]
    # a second revision of the same item is published first, which supersedes the first one
    ok = copy.deepcopy(item)
    ok["question"] = ok["question"] + " "
    ok["question"] = ok["question"].strip() + " Choose one."
    r_ok = client.post("/v1/cms/revisions", headers=w, json={"cartridge": "sat_math", "item_id": "sat-alg-001",
                                                             "item": ok}).json()["revision"]["id"]
    _, rv = make_staff(client, "reviewer")
    assert client.post(f"/v1/cms/revisions/{r_ok}/submit", headers=w).status_code == 200
    assert client.post(f"/v1/cms/revisions/{r_ok}/review", headers=rv,
                       json={"decision": "pass", "warnings_ack": True}).status_code == 200
    assert client.post(f"/v1/cms/revisions/{r_ok}/approve", headers=lead, json={}).status_code == 200
    before = _log(client)
    r = client.post(f"/v1/cms/revisions/{r_bad}/approve", headers=owner, json={"override": True})
    assert r.status_code == 409, r.text
    assert _log(client) == before                         # nothing was published, so no approval is recorded


def test_marketing_editor_can_open_the_site_copy_page(client):
    _, mk = make_staff(client, "marketing_editor", exams=("*",))
    r = client.get("/v1/cms/marketing-copy", headers=mk)
    assert r.status_code == 200 and r.json()["blocks"]
    _, w = make_staff(client, "writer")
    assert client.get("/v1/cms/marketing-copy", headers=w).status_code == 403


def test_lead_deciding_a_site_copy_change_gets_a_readable_message(client):
    _, mk = make_staff(client, "marketing_editor", exams=("*",))
    _, lead = make_staff(client, "approver")
    key = client.get("/v1/cms/marketing-copy", headers=mk).json()["blocks"][0]["key"]
    rid = client.post("/v1/cms/marketing-copy/changes", headers={**mk, **H},
                      json={"copy": {key: "Practise a little every day"}, "reason": "tone"}).json()["id"]
    r = client.post(f"/v1/cms/changes/{rid}/decide", headers={**lead, **H}, json={"decision": "approve"})
    assert r.status_code == 403
    assert "Owner" in r.json()["detail"] and "marketing copy" in r.json()["detail"]
