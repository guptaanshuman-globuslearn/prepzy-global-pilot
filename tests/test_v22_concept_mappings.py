"""Round 2: SME sign-off for cross-exam concept mappings, through the CMS."""
import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore
from cms_helpers import make_staff


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    return TestClient(create_app(store=ProfileStore(tmp_path, b"0123456789abcdef-secret"),
                                 serve_web=False, db=Store(":memory:")))


def test_every_mapping_starts_unreviewed_and_lists_what_it_shares(client):
    _, h = make_staff(client, "writer", ("gmat_quant",))
    body = client.get("/v1/cms/concept-mappings", headers=h).json()
    rows = body["mappings"]
    assert rows and {r["cartridge"] for r in rows} == {"gmat_quant"}                # exam scope applies
    assert all(r["status"] == "unreviewed" for r in rows) and body["counts"] == {"unreviewed": len(rows)}
    pct = next(r for r in rows if r["mapping"] == "gmat_quant:percents")
    assert pct["concept"] == "quant.percent" and "gre_quant" in pct["shared_with"]


def test_only_an_approver_in_scope_can_sign_off_and_it_is_audited(client):
    _, writer = make_staff(client, "writer", ("gmat_quant",))
    r = client.post("/v1/cms/concept-mappings/gmat_quant:percents/review", headers=writer, json={"decision": "approved"})
    assert r.status_code == 403
    _, other = make_staff(client, "approver", ("sat_math",))
    assert client.post("/v1/cms/concept-mappings/gmat_quant:percents/review", headers=other,
                       json={"decision": "approved"}).status_code == 403
    staff, ap = make_staff(client, "approver", ("gmat_quant",))
    r = client.post("/v1/cms/concept-mappings/gmat_quant:percents/review", headers=ap, json={"decision": "approved"})
    assert r.status_code == 200 and r.json()["concept"] == "quant.percent"
    rows = {m["mapping"]: m for m in client.get("/v1/cms/concept-mappings", headers=ap).json()["mappings"]}
    assert rows["gmat_quant:percents"]["status"] == "approved"
    assert rows["gmat_quant:percents"]["review"]["reviewer"] == staff.id
    db = client.app.state.cms.store
    assert db.one("SELECT COUNT(*) n FROM cms_audit WHERE action='concept_mapping.approved'")["n"] == 1


def test_bad_decisions_are_refused(client):
    _, ap = make_staff(client, "approver", ("gmat_quant",))
    url = "/v1/cms/concept-mappings/gmat_quant:percents/review"
    assert client.post(url, headers=ap, json={"decision": "maybe"}).status_code == 422
    assert client.post(url, headers=ap, json={"decision": "rejected"}).status_code == 422          # needs a reason
    assert client.post("/v1/cms/concept-mappings/gmat_quant:nope/review", headers=ap,
                       json={"decision": "approved"}).status_code == 404
    assert client.post(url, headers=ap, json={"decision": "rejected", "note": "too broad"}).status_code == 200
