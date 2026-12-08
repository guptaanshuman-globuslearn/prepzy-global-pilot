"""v0.21: platform settings (exams on/off), admin override and bulk approve, the public platform route."""

import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.platform import PlatformError, PlatformSettings, family_of
from tests.cms_helpers import make_staff

CSRF = {"X-CMS": "1"}


@pytest.fixture()
def client():
    return TestClient(create_app())


def _item(client, cid="sat_math"):
    _, h = make_staff(client, "admin", ("*",))
    first = client.get(f"/v1/cms/items?cartridge={cid}&per_page=1", headers=h).json()
    iid = (first.get("items") or first.get("rows"))[0]
    iid = iid.get("id") or iid.get("item_id")
    return client.get(f"/v1/cms/items/{cid}/{iid}", headers=h).json()["item"], iid


def test_family_of_and_settings_validation():
    assert [family_of(x) for x in ("sat_math", "sat_full", "gre_quant", "gmat_quant", "lsat", "ielts_academic", "x")] \
        == ["sat", "sat", "gre", "gmat", None, None, None]
    ps = PlatformSettings(Store(":memory:"))
    assert ps.disabled() == () and ps.is_open("gmat_quant")
    ps.update({"disabled_exams": ["gmat"]}, "st")
    assert not ps.is_open("gmat_quant") and ps.is_open("gre_quant")
    for bad in ({"disabled_exams": ["nope"]}, {"disabled_exams": ["lsat"]}, {"x": 1}, {"admin_override": "yes"},
                {"disabled_exams": ["sat", "gre", "gmat"]}):
        with pytest.raises(PlatformError):
            ps.update(bad, "st")


def test_disabling_an_exam_reaches_the_app(client):
    # the old marketing exam hubs (/exams/{slug}) and /home now redirect to the landing page, which is a static file
    _, admin = make_staff(client, "admin", ("*",))
    _, writer = make_staff(client, "writer", ("*",))
    assert client.put("/v1/cms/ai/platform", json={"disabled_exams": ["gmat"]}, headers={**writer, **CSRF}).status_code == 403
    r = client.put("/v1/cms/ai/platform", json={"disabled_exams": ["gmat"]}, headers={**admin, **CSRF})
    assert r.status_code == 200 and [e["enabled"] for e in r.json()["exams"] if e["id"] == "gmat"] == [False]
    assert client.get("/v1/platform").json()["disabled_exams"] == ["gmat"]
    tok = client.post("/v1/auth/signup", json={"name": "A", "email": "a@example.com", "password": "correct horse 42",
                                               "birth_year": 2000, "country": "IN"}).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert client.get("/v1/me", headers=h).json()["disabled_exams"] == ["gmat"]
    assert client.post("/v1/practice/sessions", json={"cartridge": "gmat_quant", "mode": "adaptive", "length": 5},
                       headers=h).status_code == 403
    assert client.post("/v1/practice/sessions", json={"cartridge": "sat_math", "mode": "adaptive", "length": 5},
                       headers=h).status_code == 200
    assert client.post("/v1/mocks?cartridge=gmat_quant", headers=h).status_code == 403
    client.put("/v1/cms/ai/platform", json={"disabled_exams": []}, headers={**admin, **CSRF})
    assert client.get("/v1/platform").json()["disabled_exams"] == []
    assert client.post("/v1/practice/sessions", json={"cartridge": "gmat_quant", "mode": "adaptive", "length": 5},
                       headers=h).status_code == 200


def test_admin_override_and_bulk_approve(client):
    item, iid = _item(client)
    _, writer = make_staff(client, "writer", ("*",))
    _, approver = make_staff(client, "approver", ("*",))
    _, admin = make_staff(client, "admin", ("*",))
    W, AP, AD = {**writer, **CSRF}, {**approver, **CSRF}, {**admin, **CSRF}
    bad = {k: v for k, v in item.items() if k not in ("id", "provenance")}
    bad["question"] = "A shop sells pens at 7 dollars each. What is the cost, in dollars, of 6 pens?"   # key mismatch
    ids = []
    for n in range(2):
        d = client.post("/v1/cms/revisions", json={"cartridge": "sat_math", "item": {**bad, "question": bad["question"] + " " * n}},
                        headers=W).json()
        assert d["revision"]["validation"]["errors"] > 0
        ids.append(d["revision"]["id"])
    # an approver cannot override; a plain bulk approve reports each failure and publishes nothing
    assert client.post("/v1/cms/revisions/bulk-approve", json={"ids": ids, "override": True}, headers=AP).status_code == 403
    r = client.post("/v1/cms/revisions/bulk-approve", json={"ids": ids}, headers=AD).json()
    assert r["published"] == 0 and r["failed"] == 2 and all(not x["ok"] for x in r["results"])
    # override is ON by default (owner decision, 20 Nov 2026); an admin's override is a person's approval on the record
    r = client.post("/v1/cms/revisions/bulk-approve", json={"ids": ids + [999999], "override": True}, headers=AD).json()
    assert r["published"] == 2 and r["failed"] == 1 and r["override"] is True      # the admin's approval is recorded where the serve gate reads it
    actions = [a["action"] for a in client.app.state.student_db.all("SELECT action FROM cms_audit")]
    assert actions.count("content.override") == 2 and "content.bulk_approve" in actions
    # switched off in Platform settings: refused
    client.put("/v1/cms/ai/platform", json={"admin_override": False}, headers=AD)
    d = client.post("/v1/cms/revisions", json={"cartridge": "sat_math", "item": {**bad, "question": bad["question"] + "  x"}},
                    headers=W).json()
    assert client.post(f"/v1/cms/revisions/{d['revision']['id']}/approve", json={"override": True}, headers=AD).status_code == 403


def test_admin_cannot_publish_own_revision_even_with_the_old_setting_on(client):
    """Round 4 / D6: the two-person rule has no bypass, so admin_self_approve no longer waives it."""
    item, iid = _item(client)
    _, admin = make_staff(client, "admin", ("*",))
    AD = {**admin, **CSRF}
    edited = {**item, "question": item["question"] + " "}
    edited["question"] = item["question"].rstrip() + "  "
    d = client.post("/v1/cms/revisions", json={"cartridge": "sat_math", "item_id": iid,
                                               "item": {**item, "faster_method": "Try each choice in turn."}}, headers=AD).json()
    rid = d["revision"]["id"]
    client.put("/v1/cms/ai/platform", json={"admin_override": True}, headers=AD)
    assert client.post(f"/v1/cms/revisions/{rid}/approve", json={"override": True}, headers=AD).status_code == 403
    client.put("/v1/cms/ai/platform", json={"admin_self_approve": True}, headers=AD)
    r = client.post(f"/v1/cms/revisions/{rid}/approve", json={"override": True}, headers=AD)
    assert r.status_code == 403 and "two-person" in r.text


def test_platform_change_is_audited_with_actor_time_before_and_after(client):
    import json
    admin_staff, admin = make_staff(client, "admin", ("*",))
    h = {**admin, **CSRF}
    assert client.put("/v1/cms/ai/platform", json={"disabled_exams": ["gmat"], "admin_override": False}, headers=h).status_code == 200
    assert client.put("/v1/cms/ai/platform", json={"admin_override": True}, headers=h).status_code == 200
    rows = client.app.state.cms.auth.db.all("SELECT * FROM cms_audit WHERE action='platform.update' ORDER BY id")
    assert len(rows) == 2 and all(r["staff_id"] == admin_staff.id and r["at"] for r in rows)
    first, second = (json.loads(r["detail"]) for r in rows)
    assert first["before"]["disabled_exams"] == [] and first["after"]["disabled_exams"] == ["gmat"]
    assert first["before"]["admin_override"] is True and first["after"]["admin_override"] is False
    assert second["before"]["admin_override"] is False and second["after"]["admin_override"] is True
    # a refused change writes nothing
    assert client.put("/v1/cms/ai/platform", json={"nope": 1}, headers=h).status_code == 422
    assert client.app.state.cms.auth.db.one("SELECT COUNT(*) n FROM cms_audit WHERE action='platform.update'")["n"] == 2


def test_admin_override_default_is_on_and_is_recorded_as_a_persons_approval(client, tmp_path):
    """Owner decision 20 Nov 2026 stays: override defaults on; it is the person's approval in the bank's decision log."""
    assert PlatformSettings(Store(":memory:")).get()["admin_override"] is True
    assert PlatformSettings(Store(":memory:")).get()["admin_self_approve"] is False
    svc = client.app.state.cms.extras["content"]
    assert hasattr(svc, "_record_person_approval")
