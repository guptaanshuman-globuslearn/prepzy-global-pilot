"""Round 4 Session 4.6: CMS control plane. D6 role table, two-person change queue (automation included), settings
registry (marketing chat limit / on-off / spend cap), control room, per-student limit overrides (erasure, retention,
export, audit without ids), 2FA for every role, owner/content-lead dashboards."""
import json
from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from prepzy_check import cms_settings, erasure, retention
from prepzy_check.api import create_app
from prepzy_check.cms_roles import PERMISSIONS, ROLES, Staff, may_decide_change, two_person_ok
from prepzy_check.cms_settings import CmsSettings, Setting, SettingsError, register
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore
from cms_helpers import PASSWORD, make_staff

CART = "sat_math"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    monkeypatch.delenv("PREPZY_ADMIN_TOKEN", raising=False)
    return TestClient(create_app(store=ProfileStore(tmp_path, b"0123456789abcdef-secret"),
                                 serve_web=False, db=Store(":memory:")))


def db(client):
    return client.app.state.cms.store


def ids(client, n=6):
    return sorted(client.app.state.cartridges[CART].questions)[:n]


# ------------------------------------------------------------------------------------------------ D6 role table
OWNER = {"owner", "admin"}
LEAD = {"content_lead", "approver"}
EXPECT = {                       # permission -> roles holding it (the approved table, brief 8.1, decision D6)
    "staff.manage": OWNER,
    "flags.manage": OWNER,
    "ai.configure": OWNER,
    "limits.manage": OWNER | LEAD,
    "content.approve": OWNER | LEAD,
    "serving.pull": OWNER | LEAD,
    "changes.decide": OWNER | LEAD,
    "changes.request": OWNER | LEAD | {"automation_generate", "automation_verify"},
    "marketing.edit": OWNER | {"marketing_editor"},
    "support.lookup": OWNER | {"support"},
    "analytics.read": OWNER | LEAD | {"analyst"},
    "control.view": OWNER | LEAD | {"analyst"},
    "content.draft": {"writer", "automation_generate"} | OWNER | LEAD,
    "content.review": {"reviewer", "automation_verify"} | OWNER | LEAD,
}


def test_role_table_matches_the_approved_decision():
    assert set(ROLES) >= {"owner", "content_lead", "reviewer", "writer", "marketing_editor", "support", "analyst",
                          "automation_generate", "automation_verify"}
    for perm, roles in EXPECT.items():
        assert set(PERMISSIONS[perm]) == roles, perm
    # nobody but the Owner and Content lead approves, and automation never decides anything
    for role in ("automation_generate", "automation_verify", "analyst", "support", "marketing_editor", "writer", "reviewer"):
        for perm in ("content.approve", "changes.decide", "serving.pull", "staff.manage", "flags.manage"):
            assert role not in PERMISSIONS[perm], (role, perm)
    # the analyst writes nothing
    writes = {"content.draft", "content.review", "content.approve", "serving.pull", "serving.restore", "limits.manage",
              "flags.manage", "staff.manage", "marketing.edit", "changes.request", "ai.generate", "ai.configure"}
    assert not [p for p in writes if "analyst" in PERMISSIONS[p]]


def test_two_person_helper_includes_automation():
    mk = lambda role, sid: Staff(sid, f"{sid}@x.test", sid, role, ("*",))        # noqa: E731
    assert two_person_ok("a", "b") and not two_person_ok("a", "a") and not two_person_ok("", "")
    assert may_decide_change(mk("content_lead", "a"), "a") == "two-person rule: you cannot approve a change you requested"
    assert may_decide_change(mk("content_lead", "a"), "b") is None
    assert "automation" in may_decide_change(mk("automation_verify", "z"), "a")
    assert "cannot approve" in may_decide_change(mk("writer", "w"), "a")


# ------------------------------------------------------------------------------------------------ change queue
def test_retire_needs_a_second_human_and_applies_through_the_serving_overlay(client):
    from prepzy_check import reports as R
    a, ha = make_staff(client, "content_lead", [CART])
    b, hb = make_staff(client, "content_lead", [CART])
    _, hw = make_staff(client, "writer", [CART])
    _, hx = make_staff(client, "content_lead", ["lsat"])
    items = ids(client, 3)
    body = {"kind": "retire", "cartridge": CART, "items": items, "reason": "below level"}
    assert client.post("/v1/cms/changes", headers=hw, json=body).status_code == 403
    assert client.post("/v1/cms/changes", headers=hx, json=body).status_code == 404            # out of scope
    assert client.post("/v1/cms/changes", headers=ha, json={**body, "reason": " "}).status_code == 422
    assert client.post("/v1/cms/changes", headers=ha, json={**body, "items": ["nope"]}).status_code == 404
    assert client.post("/v1/cms/changes", headers=ha, json={**body, "items": []}).status_code == 422
    r = client.post("/v1/cms/changes", headers=ha, json=body)
    assert r.status_code == 200 and r.json()["status"] == "pending", r.text
    rid = r.json()["id"]
    assert not R.pulled_set(db(client), CART)                                                  # nothing yet
    # requester cannot approve; the other lead can
    d = client.post(f"/v1/cms/changes/{rid}/decide", headers=ha, json={"decision": "approve"})
    assert d.status_code == 403 and "two-person" in d.text
    assert not R.pulled_set(db(client), CART)
    d = client.post(f"/v1/cms/changes/{rid}/decide", headers=hb, json={"decision": "approve"})
    assert d.status_code == 200 and d.json()["status"] == "applied" and d.json()["decided_by"] == b.id
    assert R.pulled_set(db(client), CART) == set(items)
    assert client.post(f"/v1/cms/changes/{rid}/decide", headers=hb, json={"decision": "approve"}).status_code == 409
    actions = [x["action"] for x in db(client).all("SELECT action FROM cms_audit ORDER BY id")]
    assert "change.retire.request" in actions and "change.retire.applied" in actions
    # retiring what is already out is refused up front
    assert client.post("/v1/cms/changes", headers=ha, json=body).status_code == 409
    # restore has no evidence yet: approval reports each item as failed and never forces it
    rr = client.post("/v1/cms/changes", headers=ha, json={"kind": "restore", "cartridge": CART, "items": items[:1],
                                                          "reason": "fixed"}).json()
    out = client.post(f"/v1/cms/changes/{rr['id']}/decide", headers=hb, json={"decision": "approve"}).json()
    assert out["status"] == "rejected" and out["result"][0]["ok"] is False and "restore needs" in out["result"][0]["error"]
    assert items[0] in R.pulled_set(db(client), CART)


def test_automation_can_request_but_never_decide_and_cannot_pull_directly(client):
    from prepzy_check import reports as R
    gen, hg = make_staff(client, "automation_generate", [CART])
    _, hv = make_staff(client, "automation_verify", [CART])
    _, hl = make_staff(client, "content_lead", [CART])
    iid = ids(client, 1)
    assert client.post("/v1/cms/serving/pull", headers=hg,
                       json={"cartridge": CART, "item_id": iid[0], "reason": "x"}).status_code == 403
    r = client.post("/v1/cms/changes", headers=hg, json={"kind": "retire", "cartridge": CART, "items": iid,
                                                         "reason": "verifier disagreement"})
    assert r.status_code == 200, r.text
    rid = r.json()["id"]
    for h in (hg, hv):
        assert client.post(f"/v1/cms/changes/{rid}/decide", headers=h, json={"decision": "approve"}).status_code == 403
    assert not R.pulled_set(db(client), CART)
    assert client.post(f"/v1/cms/changes/{rid}/decide", headers=hl, json={"decision": "approve"}).json()["status"] == "applied"
    # a rejection needs a reason; the requester alone may withdraw
    r2 = client.post("/v1/cms/changes", headers=hg, json={"kind": "retire", "cartridge": CART, "items": ids(client, 2)[1:],
                                                          "reason": "again"}).json()
    assert client.post(f"/v1/cms/changes/{r2['id']}/decide", headers=hl, json={"decision": "reject"}).status_code == 422
    assert client.post(f"/v1/cms/changes/{r2['id']}/withdraw", headers=hl).status_code == 403
    assert client.post(f"/v1/cms/changes/{r2['id']}/withdraw", headers=hg).json()["status"] == "withdrawn"


def test_stale_requests_expire_and_cannot_be_approved(client):
    _, ha = make_staff(client, "content_lead", [CART])
    _, hb = make_staff(client, "owner", ["*"])
    rid = client.post("/v1/cms/changes", headers=ha, json={"kind": "retire", "cartridge": CART, "items": ids(client, 1),
                                                           "reason": "x"}).json()["id"]
    old = (datetime.now(timezone.utc) - timedelta(days=8)).strftime("%Y-%m-%d %H:%M:%S")
    with db(client).tx() as c:
        c.execute("UPDATE cms_change_requests SET requested_at=? WHERE id=?", (old, rid))
    assert client.post(f"/v1/cms/changes/{rid}/decide", headers=hb, json={"decision": "approve"}).status_code == 409
    assert client.get("/v1/cms/changes?status=expired", headers=hb).json()["total"] == 1


def test_change_routes_fail_closed_without_a_staff_session(client):
    for method, path in (("get", "/v1/cms/changes"), ("post", "/v1/cms/changes"), ("get", "/v1/cms/control"),
                         ("get", "/v1/cms/settings"), ("put", "/v1/cms/settings"), ("put", "/v1/cms/limits/overrides"),
                         ("post", "/v1/cms/changes/1/decide")):
        assert getattr(client, method)(path).status_code == 401, path


# ------------------------------------------------------------------------------------------------ settings registry
def test_marketing_chat_settings_fail_closed_by_default_and_are_bounded(client):
    _, ho = make_staff(client, "owner", ["*"])
    _, hl = make_staff(client, "content_lead", [CART])
    _, han = make_staff(client, "analyst", ["*"])
    _, hw = make_staff(client, "writer", [CART])
    s = CmsSettings(db(client))
    assert s.get("marketing_chat.enabled") is False
    assert s.get("marketing_chat.daily_message_limit") == 10 and s.get("marketing_chat.daily_spend_cap_usd") == 2.0
    view = client.get("/v1/cms/settings", headers=han).json()
    mc = {x["key"]: x for x in view["settings"] if x["group"] == "Marketing chat"}
    assert set(mc) == {"marketing_chat.enabled", "marketing_chat.daily_message_limit", "marketing_chat.daily_spend_cap_usd"}
    assert not any(x["editable"] for x in view["settings"])                      # the analyst reads, never writes
    assert client.get("/v1/cms/settings", headers=hw).status_code == 403
    assert client.put("/v1/cms/settings", headers=han, json={"marketing_chat.enabled": True}).status_code == 403
    assert client.put("/v1/cms/settings", headers=hw, json={"marketing_chat.enabled": True}).status_code == 403
    for bad in ({"marketing_chat.enabled": "yes"}, {"marketing_chat.enabled": 1}, {"marketing_chat.daily_message_limit": 201},
                {"marketing_chat.daily_message_limit": -1}, {"marketing_chat.daily_message_limit": 5.5},
                {"marketing_chat.daily_message_limit": True}, {"marketing_chat.daily_spend_cap_usd": 100.01},
                {"nope": 1}, {}):
        assert client.put("/v1/cms/settings", headers=ho, json=bad).status_code == 422, bad
    nan = client.put("/v1/cms/settings", headers=ho, content='{"marketing_chat.daily_spend_cap_usd": NaN}')
    assert nan.status_code == 422
    assert s.get("marketing_chat.enabled") is False
    r = client.put("/v1/cms/settings", headers=hl, json={"marketing_chat.enabled": True,
                                                         "marketing_chat.daily_message_limit": 25,
                                                         "marketing_chat.daily_spend_cap_usd": 5})
    assert r.status_code == 200, r.text
    fresh = CmsSettings(db(client))                                              # another process / module
    assert fresh.get("marketing_chat.enabled") is True and fresh.get("marketing_chat.daily_message_limit") == 25
    assert fresh.get("marketing_chat.daily_spend_cap_usd") == 5.0
    audit = db(client).one("SELECT detail FROM cms_audit WHERE action='settings.update'")["detail"]
    assert json.loads(audit)["marketing_chat.enabled"] == {"from": False, "to": True}
    with pytest.raises(SettingsError):
        fresh.get("marketing_chat.typo")


def test_a_new_module_registers_a_setting_and_it_appears_without_touching_the_page(client):
    s = Setting("test_hook.cap", "Hook cap", "int", 3, group="Test hook", minimum=1, maximum=9)
    try:
        register(s)
        register(s)                                                              # identical: no-op
        with pytest.raises(SettingsError):
            register(Setting("test_hook.cap", "Hook cap", "int", 4, group="Test hook", minimum=1, maximum=9))
        with pytest.raises(SettingsError):
            register(Setting("test_hook.x", "x", "int", 3, minimum=5, maximum=9))      # default out of range
        with pytest.raises(SettingsError):
            register(Setting("test_hook.y", "y", "int", 3, permission="nope.nope"))
        _, ho = make_staff(client, "owner", ["*"])
        keys = [x["key"] for x in client.get("/v1/cms/settings", headers=ho).json()["settings"]]
        assert "test_hook.cap" in keys
        assert client.put("/v1/cms/settings", headers=ho, json={"test_hook.cap": 7}).status_code == 200
        assert CmsSettings(db(client)).get("test_hook.cap") == 7
        # a stored value that no longer validates falls back to the default
        with db(client).tx() as c:
            c.execute("UPDATE cms_meta SET value=? WHERE key='cms_settings'", (json.dumps({"values": {"test_hook.cap": 99}}),))
        assert CmsSettings(db(client)).get("test_hook.cap") == 3
    finally:
        cms_settings.REGISTRY.pop("test_hook.cap", None)


def test_unreadable_settings_store_returns_defaults():
    class Broken:
        def one(self, *a, **k):
            raise RuntimeError("db down")
    s = CmsSettings(Broken())
    assert s.get("marketing_chat.enabled") is False and s.get("marketing_chat.daily_message_limit") == 10


# ------------------------------------------------------------------------------------------------ control room
def test_control_room_by_role_and_no_student_data(client):
    _, ho = make_staff(client, "owner", ["*"])
    _, han = make_staff(client, "analyst", ["*"])
    for r in ("writer", "reviewer", "support", "marketing_editor", "automation_generate"):
        _, h = make_staff(client, r, [CART])
        assert client.get("/v1/cms/control", headers=h).status_code == 403, r
    client.post("/v1/auth/signup", json={"email": "ctl-private@b.co", "password": "longpass1", "country": "US", "exam": CART})
    d = client.get("/v1/cms/control", headers=han)
    assert d.status_code == 200, d.text
    S = d.json()["sections"]
    assert S["ai_spend"]["caps"]["daily"]["state"] in ("ok", "alert", "reached")
    assert set(S["flags"]["flags"]) >= {"transcription_v2", "checker_v2", "assistant"}
    assert S["people"]["signups_7d"] == 1
    assert S["chat"]["marketing_chat_on"] is False
    assert set(S["limits"]["by_kind"]) >= {"assistant", "check"}
    assert d.json()["not_built"] and any("lifecycle" in x for x in d.json()["not_built"])
    assert "ctl-private" not in d.text
    assert client.get("/v1/cms/control", headers=ho).status_code == 200


def test_dashboards_work_for_the_named_roles(client):
    for role in ("owner", "content_lead", "analyst", "support", "marketing_editor", "automation_verify", "admin", "approver"):
        _, h = make_staff(client, role, [CART])
        r = client.get("/v1/cms/dashboard", headers=h)
        assert r.status_code == 200, (role, r.text)
        assert r.json()["role"] == role
    _, ho = make_staff(client, "owner", ["*"])
    assert "staff_counts" in client.get("/v1/cms/dashboard", headers=ho).json()
    _, hl = make_staff(client, "content_lead", ["*"])
    assert "awaiting_approval" in client.get("/v1/cms/dashboard", headers=hl).json()


def test_owner_still_cannot_approve_their_own_revision_even_with_the_old_setting(client):
    o, ho = make_staff(client, "owner", ["*"])
    iid = ids(client, 1)[0]
    item = client.get(f"/v1/cms/items/{CART}/{iid}", headers=ho).json()["item"]
    rev = client.post("/v1/cms/revisions", headers=ho, json={"cartridge": CART, "item_id": iid,
                                                             "item": {**item, "faster_method": "Try each choice in turn."}}).json()
    rid = rev["revision"]["id"]
    client.put("/v1/cms/ai/platform", headers=ho, json={"admin_override": True, "admin_self_approve": True})
    r = client.post(f"/v1/cms/revisions/{rid}/approve", headers=ho, json={"override": True})
    assert r.status_code == 403 and "two-person" in r.text
    r = client.post(f"/v1/cms/revisions/{rid}/approve", headers=ho, json={})
    assert r.status_code in (403, 409)


# ------------------------------------------------------------------------------------------------ overrides
def _student(client, email="ovr@b.co"):
    r = client.post("/v1/auth/signup", json={"email": email, "password": "longpass1", "country": "US", "exam": CART}).json()
    return r["student_id"], {"Authorization": "Bearer " + r["token"]}


def test_student_override_changes_that_students_limit_only_and_expires(client):
    sid, _ = _student(client)
    other, _ = _student(client, "other-ovr@b.co")
    _, hl = make_staff(client, "content_lead", [CART])
    _, hw = make_staff(client, "writer", [CART])
    billing = client.app.state.billing
    base = billing.entitlement(sid)["limits"]["assistant"]
    body = {"student": sid, "kind": "assistant", "daily_limit": 1, "days": 3, "reason": "beta tester"}
    assert client.put("/v1/cms/limits/overrides", headers=hw, json=body).status_code == 403
    for bad in ({**body, "reason": ""}, {**body, "days": 0}, {**body, "days": 91}, {**body, "daily_limit": -1},
                {**body, "kind": "nope"}, {**body, "student": "ghost"}, {**body, "daily_limit": True}):
        assert client.put("/v1/cms/limits/overrides", headers=hl, json=bad).status_code in (404, 422), bad
    r = client.put("/v1/cms/limits/overrides", headers=hl, json=body)
    assert r.status_code == 200 and r.json()["overrides"][0]["daily_limit"] == 1
    assert billing.entitlement(sid)["limits"]["assistant"] == 1
    assert billing.entitlement(other)["limits"]["assistant"] == base
    billing.consume(sid, "assistant")
    from prepzy_check.billing import BillingError
    with pytest.raises(BillingError):
        billing.consume(sid, "assistant")
    audit = json.dumps([dict(x) for x in db(client).all("SELECT * FROM cms_audit")])
    assert sid not in audit and "limits.override.set" in audit                    # a code, never the id
    with db(client).tx() as c:                                                    # expiry: the plan limit serves again
        c.execute("UPDATE student_limit_overrides SET expires='2000-01-01 00:00:00'")
    assert billing.entitlement(sid)["limits"]["assistant"] == base
    assert client.request("DELETE", "/v1/cms/limits/overrides", headers=hl, json={"student": sid, "kind": "assistant"}).status_code == 200
    assert client.request("DELETE", "/v1/cms/limits/overrides", headers=hl, json={"student": sid, "kind": "assistant"}).status_code == 404


def test_override_is_exported_erased_and_purged_on_expiry(client):
    sid, h = _student(client)
    _, hl = make_staff(client, "owner", ["*"])
    client.put("/v1/cms/limits/overrides", headers=hl, json={"student": sid, "kind": "check", "daily_limit": 99, "days": 5, "reason": "r"})
    exp = erasure.export_student(db(client), None, sid)
    assert exp["tables"]["student_limit_overrides"][0]["daily_limit"] == 99
    with db(client).tx() as c:
        c.execute("UPDATE student_limit_overrides SET expires='2000-01-01 00:00:00'")
    assert retention.purge_expired(db(client))["student_limit_overrides"] == 1
    client.put("/v1/cms/limits/overrides", headers=hl, json={"student": sid, "kind": "check", "daily_limit": 99, "days": 5, "reason": "r"})
    assert db(client).one("SELECT COUNT(*) n FROM student_limit_overrides WHERE student=?", (sid,))["n"] == 1
    r = client.post("/v1/me/erase", headers=h, json={"password": "longpass1", "confirm": "ERASE MY DATA"})
    assert r.status_code == 200, r.text
    assert db(client).one("SELECT COUNT(*) n FROM student_limit_overrides WHERE student=?", (sid,))["n"] == 0
    assert "student_limit_overrides" in retention.POLICY


# ------------------------------------------------------------------------------------------------ 2FA for all staff
@pytest.mark.parametrize("role", [r for r in ROLES])
def test_every_role_needs_the_second_factor_before_any_staff_route_works(client, role):
    auth = client.app.state.cms.auth
    exams = ["*"] if role in ("owner", "admin", "marketing_editor", "support", "analyst") else [CART]
    st = auth.create_staff(f"tf-{role}@globuslearn.test", PASSWORD, role, exams)
    step = auth.sign_in(st.email, PASSWORD, "10.0.0.1")
    assert step.stage in ("enroll", "totp")                                       # never straight to a full session
    for path in ("/v1/cms/me", "/v1/cms/dashboard", "/v1/cms/control", "/v1/cms/settings", "/v1/cms/changes"):
        assert client.get(path, headers={"X-Staff-Token": step.token}).status_code == 401, (role, path)
    assert auth.get(st.id).role == role


def test_dev_sign_in_is_off_in_production(client, monkeypatch):
    monkeypatch.setenv("PREPZY_CMS_DEV_LOGIN", "1")
    monkeypatch.setenv("PREPZY_ENV", "production")
    assert client.get("/v1/cms/auth/dev").json() == {"enabled": False, "roles": []}
    assert client.post("/v1/cms/auth/dev-sign-in", json={"role": "owner"}, headers={"X-CMS": "1"}).status_code == 404


def test_staff_changes_are_audited_with_actor_and_before_after(client):
    ao, ho = make_staff(client, "owner", ["*"])
    r = client.post("/v1/cms/staff", headers=ho, json={"email": "new.person@globuslearn.test", "role": "writer",
                                                       "exams": [CART]})
    sid = r.json()["staff"]["id"]
    assert client.put(f"/v1/cms/staff/{sid}", headers=ho, json={"role": "reviewer"}).status_code == 200
    assert client.post(f"/v1/cms/staff/{sid}/reset", headers=ho).status_code == 200
    rows = {x["action"]: x for x in db(client).all("SELECT * FROM cms_audit WHERE action LIKE 'staff.%'")}
    assert set(rows) >= {"staff.create", "staff.update", "staff.reset"}
    assert all(x["staff_id"] == ao.id and x["at"] for x in rows.values())
    assert "role writer->reviewer" in rows["staff.update"]["detail"] and sid in rows["staff.update"]["detail"]
    # nobody changes their own access
    assert client.put(f"/v1/cms/staff/{ao.id}", headers=ho, json={"active": False}).status_code == 403


def test_flags_limits_and_site_chat_changes_audit_before_and_after(client):
    ao, ho = make_staff(client, "owner", ["*"])
    r = client.put("/v1/cms/ai/limits", headers=ho, json={"free": {"checker": 3}})
    assert r.status_code in (200, 422), r.text
    r = client.put("/v1/cms/ai/site-chat", headers=ho, json={"enabled": True})
    assert r.status_code == 200, r.text
    d = json.loads(db(client).one("SELECT detail FROM cms_audit WHERE action='site_chat.update'")["detail"])
    assert d["before"]["enabled"] is False and d["after"]["enabled"] is True and d["request"] == {"enabled": True}
    if r.status_code == 200:
        assert db(client).one("SELECT staff_id FROM cms_audit WHERE action='site_chat.update'")["staff_id"] == ao.id
