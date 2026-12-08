"""Freeze brief, T1 rest: held-back items open read-only in the CMS, the preview draws figures and tables safely, and the
owner-only commercial settings and Checker V2 resume screens (audited; two-person rules unchanged)."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.flags import Flags
from prepzy_check.skill_profile import ProfileStore
from cms_helpers import make_staff

ROOT = Path(__file__).resolve().parents[1]
CART = "sat_math"
HELD = "sat-adv-001"          # in the file bank, withheld by the serve gate (no machine proof, no person's approval)


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    return TestClient(create_app(store=ProfileStore(tmp_path, b"0123456789abcdef-secret"),
                                 serve_web=False, db=Store(":memory:")))


def audit_actions(client):
    return [r["action"] for r in client.app.state.cms.store.all("SELECT action FROM cms_audit ORDER BY id")]


# ------------------------------------------------------------------------------------------------ held-back items
def test_held_back_item_opens_read_only_with_the_gate_reason(client):
    assert HELD not in client.app.state.cartridges[CART].questions          # students never get it
    _, hd = make_staff(client, "writer")
    r = client.get(f"/v1/cms/items/{CART}/{HELD}", headers=hd)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["read_only"] is True and d["held_back"]["tier"] == "human_review_required"
    assert "no machine proof" in d["held_back"]["reason"]
    assert d["item"]["id"] == HELD and "validation" in d
    assert client.get(f"/v1/cms/items/{CART}/{HELD}/preview", headers=hd).status_code == 200
    assert client.get(f"/v1/cms/items/{CART}/{HELD}/history", headers=hd).status_code == 200
    served = sorted(client.app.state.cartridges[CART].questions)[0]
    d2 = client.get(f"/v1/cms/items/{CART}/{served}", headers=hd).json()
    assert d2["held_back"] is None and d2["read_only"] is False
    assert client.get(f"/v1/cms/items/{CART}/no-such-item", headers=hd).status_code == 404


def test_held_back_item_gets_no_shortcut_around_the_revision_flow(client):
    _, hd = make_staff(client, "writer")
    item = client.get(f"/v1/cms/items/{CART}/{HELD}", headers=hd).json()["item"]
    # the existing revision flow is unchanged: no edit of a non-served item, no verdict, no pull from this page
    assert client.post("/v1/cms/revisions", json={"cartridge": CART, "item_id": HELD, "item": item},
                       headers=hd).status_code == 404
    _, rv = make_staff(client, "reviewer")
    assert client.post(f"/v1/cms/items/{CART}/{HELD}/verify", json={"verdict": "pass", "checklist": {}},
                       headers=rv).status_code == 404
    assert HELD not in client.app.state.cartridges[CART].questions


def test_cms_item_page_shows_the_held_back_banner_and_no_edit_actions():
    html = (ROOT / "web" / "cms.html").read_text(encoding="utf-8")
    assert '"Held back from students: "' in html
    assert 'if(!held&&canIn("content.verify",cid))' in html and 'if(!held&&sv.state!=="pulled"&&canIn("serving.pull",cid))' in html


# ------------------------------------------------------------------------------------------------ preview figures
def test_cms_preview_draws_figures_and_tables_without_innerhtml():
    html = (ROOT / "web" / "cms.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "static" / "js" / "app" / "ui.js").read_text(encoding="utf-8")     # the student app's figures
    i, j = html.index("const FIG_SRC="), html.index("function previewView(p){")
    block = html[i:j]
    assert "innerHTML" not in block and "insertAdjacentHTML" not in block and "DOMParser" not in block
    # the same image allow-list as the student app: this server or a data: image, never a remote URL
    assert r"(data:image\/(png|jpeg|gif|webp|svg\+xml);base64,|\/[^\/])" in block
    assert r"(data:image\/(png|jpeg|gif|webp|svg\+xml);base64,|\/[^/])" in app
    assert "stimExtras(b.stimulus)" in html
    assert "figure.fig img{" in html                       # sized by the stylesheet: the CMS CSP forbids style attributes


def test_preview_api_returns_the_figure_and_table_the_page_draws(client):
    _, hd = make_staff(client, "writer")
    fig = next(q for q in client.app.state.cartridges[CART].questions.values()
               if isinstance(q.stimulus, dict) and q.stimulus.get("figure"))
    r = client.get(f"/v1/cms/items/{CART}/{fig.id}/preview", headers=hd).json()
    f = r["before"]["stimulus"]["figure"]
    assert f["src"].startswith("data:image/svg+xml;base64,") and f["alt"]
    assert isinstance(f["data_table"]["rows"], list)


# ------------------------------------------------------------------------------------------------ commercial settings
def test_commercial_screen_is_owner_only(client):
    for role in ("content_lead", "analyst", "writer"):
        _, hd = make_staff(client, role, exams=("*",) if role != "writer" else (CART,))
        assert client.get("/v1/cms/owner/commercial", headers=hd).status_code == 403
        assert client.put("/v1/cms/owner/commercial/free-limits", json={"free": {"practice": 99}, "reason": "x"},
                          headers=hd).status_code == 403
        assert client.get("/v1/cms/owner/checker-v2", headers=hd).status_code == 403
    assert client.get("/v1/cms/owner/commercial").status_code == 401


def test_owner_reads_prices_and_changes_free_allowances_with_an_audit_entry(client):
    _, hd = make_staff(client, "owner", exams=("*",))
    d = client.get("/v1/cms/owner/commercial", headers=hd).json()
    month = next(p for p in d["plans"] if p["id"] == "pass_month")
    assert month["days"] == 30 and month["price"]["USD"] > 0
    assert {x["kind"] for x in d["free_limits"]} >= {"practice", "check"}
    # a paid override set earlier survives a free-only change
    assert client.put("/v1/cms/ai/limits", json={"paid": {"check": 40}}, headers=hd).status_code == 200
    assert client.put("/v1/cms/owner/commercial/free-limits", json={"free": {"practice": 20}},
                      headers=hd).status_code == 422                       # a reason is required
    assert client.put("/v1/cms/owner/commercial/free-limits", json={"free": {"practice": -1}, "reason": "pilot"},
                      headers=hd).status_code == 422
    assert client.put("/v1/cms/owner/commercial/free-limits", json={"free": {"bogus": 1}, "reason": "pilot"},
                      headers=hd).status_code == 422
    r = client.put("/v1/cms/owner/commercial/free-limits", json={"free": {"practice": 20}, "reason": "pilot week 2"},
                   headers=hd)
    assert r.status_code == 200, r.text
    assert next(x for x in r.json()["free_limits"] if x["kind"] == "practice")["effective"] == 20
    lim = client.app.state.cms.extras.get("usage_limits")
    over = lim.overrides(force=True)
    assert over["free"]["practice"] == 20 and over["paid"]["check"] == 40
    row = client.app.state.cms.store.one("SELECT detail FROM cms_audit WHERE action='commercial.free_limits.update'")
    detail = json.loads(row["detail"])
    assert detail["reason"] == "pilot week 2" and detail["before"]["practice"] is None and detail["after"]["practice"] == 20


def test_two_person_commercial_settings_still_need_the_change_queue(client):
    _, hd = make_staff(client, "owner", exams=("*",))
    r = client.put("/v1/cms/settings", json={"upgrade.prompts_enabled": False}, headers=hd)
    assert r.status_code in (403, 422) and "two-person" in r.text
    assert client.put("/v1/cms/owner/commercial/free-limits", json={"free": {"upgrade.prompts_enabled": False}, "reason": "x"},
                      headers=hd).status_code == 422


# ------------------------------------------------------------------------------------------------ Checker V2 resume
def _paused_checker(client):
    store = client.app.state.cms.store
    flags = client.app.state.cms.extras.get("feature_flags") or Flags(store)
    client.app.state.cms.extras["feature_flags"] = flags
    flags.alert_sender = lambda *a: None
    flags.update({"checker_v2": {"on": True, "percent": 5}}, "test")
    with store.tx() as c:
        c.execute("INSERT INTO checker_v2_audit(id, evidence_id, outcome, source, reviewer, note) "
                  "VALUES ('cva_t1', 'ev1', 'wrong_verdict', 'staff', 'Rae', 'line 2 was right')")
    flags.check_checker_v2()
    assert flags.get("checker_v2")["paused"] is True
    return flags


def test_checker_v2_resume_is_refused_while_an_error_is_unresolved_then_audited(client):
    flags = _paused_checker(client)
    _, hd = make_staff(client, "owner", exams=("*",))
    st = client.get("/v1/cms/owner/checker-v2", headers=hd).json()
    assert st["flag"]["paused"] is True and st["unresolved"]["wrong_verdict"] == 1 and st["may_resume"] is False
    assert st["unresolved_rows"][0]["id"] == "cva_t1"
    assert client.post("/v1/cms/owner/checker-v2/resume", json={"reason": "fixed"}, headers=hd).status_code == 409
    assert flags.get("checker_v2")["paused"] is True
    from prepzy_check import checker_rollout
    checker_rollout.resolve(client.app.state.cms.store, "cva_t1", "Rae", "cause: sign slip in rule; fix shipped")
    assert client.post("/v1/cms/owner/checker-v2/resume", json={}, headers=hd).status_code == 422   # reason required
    r = client.post("/v1/cms/owner/checker-v2/resume", json={"reason": "rule fixed and re-tested"}, headers=hd)
    assert r.status_code == 200, r.text
    f = flags.get("checker_v2")
    assert f["paused"] is False and f["percent"] == 5 and "paused_reason" not in f
    assert "checker_v2.resume" in audit_actions(client)
    assert client.post("/v1/cms/owner/checker-v2/resume", json={"reason": "again"}, headers=hd).status_code == 409


def test_cms_has_owner_only_nav_for_the_two_screens():
    html = (ROOT / "web" / "cms.html").read_text(encoding="utf-8")
    assert '["commercial","Commercial settings","limits",()=>can("flags.manage")]' in html
    assert '["checker-v2","Checker V2","platform",()=>can("flags.manage")]' in html
    assert 'PAGES.commercial={perm:()=>can("flags.manage")' in html
