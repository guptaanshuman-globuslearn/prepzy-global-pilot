"""Marketing copy in the CMS: one default per string, served on every page, changed only by a two-person approval,
claims refused, rollback available (docs/48 section 4.6c, first slice)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prepzy_check import marketing_copy as MC
from prepzy_check import site_routes
from prepzy_check.api import create_app
from prepzy_check.db import Store

sys.path.insert(0, str(Path(__file__).parent))
from cms_helpers import make_staff  # noqa: E402

WEB = Path(__file__).resolve().parents[1] / "web"


@pytest.fixture(scope="module")
def _app():
    mp = pytest.MonkeyPatch()
    mp.setenv("PREPZY_AUTH_SECRET", "f" * 32)
    db = Store(":memory:")
    client = TestClient(create_app(serve_web=False, db=db), raise_server_exceptions=False)
    yield client, db
    mp.undo()
    MC._store = None


@pytest.fixture()
def world(_app):
    """One app for the module (building the app loads the whole bank); each test starts from the defaults."""
    client, db = _app
    with db.tx() as c:
        c.execute("DELETE FROM cms_meta WHERE key=?", (MC.META_KEY,))
    MC.attach(db)
    yield client, db
    MC._values.clear()
    MC._bump()


def _publish(client, ha, hb, copy, reason="wording"):
    rid = client.post("/v1/cms/marketing-copy/changes", headers=ha, json={"copy": copy, "reason": reason}).json()["id"]
    return client.post(f"/v1/cms/changes/{rid}/decide", headers=hb, json={"decision": "approve"})


def test_every_token_has_a_default_and_pages_hold_only_tokens():
    pages = list(WEB.rglob("*.html"))
    assert pages
    for p in pages:
        for key in {k for k in MC.REGISTRY if ("{{COPY:" + k + "}}") in p.read_text(encoding="utf-8")}:
            assert MC.REGISTRY[key].default
    # the old home page carried the hero and closing blocks; the legal pages still carry the footer block
    page = (WEB / "legal" / "terms.html").read_text(encoding="utf-8")
    assert "{{COPY:footer_tagline}}" in page
    rendered = MC.apply_to_text(page)
    assert "{{COPY:" not in rendered and MC.REGISTRY["footer_tagline"].default.replace("'", "&#x27;") in rendered


def test_change_needs_a_second_person_then_shows_on_every_page_and_rolls_back(world):
    client, _ = world
    _, ha = make_staff(client, "marketing_editor", ["*"])
    _, hb = make_staff(client, "owner", ["*"])
    new = "Type your working and see the first wrong line."
    rid = client.post("/v1/cms/marketing-copy/changes", headers=ha, json={"copy": {"footer_tagline": new}, "reason": "shorter"}).json()["id"]
    assert MC.get("footer_tagline") == MC.REGISTRY["footer_tagline"].default            # nothing live yet
    assert client.post(f"/v1/cms/changes/{rid}/decide", headers=ha, json={"decision": "approve"}).status_code == 403
    d = client.post(f"/v1/cms/changes/{rid}/decide", headers=hb, json={"decision": "approve"})
    assert d.status_code == 200 and d.json()["status"] == "applied", d.text
    footer_pages = [p for p in ("legal/terms.html", "legal/privacy.html", "404.html") if (WEB / p).exists()]
    assert footer_pages
    for p in footer_pages:
        assert new in site_routes.render_page(p), p
    view = client.get("/v1/cms/marketing-copy", headers=hb).json()
    assert next(b for b in view["blocks"] if b["key"] == "footer_tagline")["changed"] is True
    # rollback is a change too
    rb = client.post("/v1/cms/marketing-copy/rollback", headers=ha, json={"reason": "undo"}).json()["id"]
    assert client.post(f"/v1/cms/changes/{rb}/decide", headers=hb, json={"decision": "approve"}).status_code == 200
    assert MC.get("footer_tagline") == MC.REGISTRY["footer_tagline"].default
    assert new not in site_routes.render_page("legal/terms.html")


def test_contact_email_changes_everywhere(world):
    client, _ = world
    _, ha = make_staff(client, "marketing_editor", ["*"])
    _, hb = make_staff(client, "owner", ["*"])
    assert _publish(client, ha, hb, {"contact_email": "help@prepzy.ai"}).status_code == 200
    for page in ("legal/terms.html", "legal/privacy.html"):
        html = site_routes.render_page(page)
        assert "help@prepzy.ai" in html and "contact@prepzy.ai" not in html
    assert "help@prepzy.ai" in site_routes.render_llms_txt() if hasattr(site_routes, "render_llms_txt") else True


@pytest.mark.parametrize("bad", ["Raise your score by 30%", "We guarantee a higher score", "The best SAT prep", "Official practice",
                                 "99% accurate checker", "<b>hi</b>", "see {{BASE_URL}}", "+100 points"])
def test_claims_and_markup_are_refused(world, bad):
    client, _ = world
    _, ha = make_staff(client, "marketing_editor", ["*"])
    r = client.post("/v1/cms/marketing-copy/changes", headers=ha, json={"copy": {"hero_lede": bad}, "reason": "x"})
    assert r.status_code == 422, r.text


def test_permissions_and_limits(world):
    client, _ = world
    _, writer = make_staff(client, "writer", ["sat_math"])
    assert client.post("/v1/cms/marketing-copy/changes", headers=writer, json={"copy": {"hero_lede": "Hello there"}, "reason": "x"}).status_code == 403
    _, ha = make_staff(client, "marketing_editor", ["*"])
    assert client.post("/v1/cms/marketing-copy/changes", headers=ha, json={"copy": {"nope": "x"}, "reason": "x"}).status_code == 422
    assert client.post("/v1/cms/marketing-copy/changes", headers=ha, json={"copy": {"footer_tagline": "x" * 500}, "reason": "x"}).status_code == 422
    assert client.post("/v1/cms/marketing-copy/changes", headers=ha, json={"copy": {"contact_email": "not-an-email"}, "reason": "x"}).status_code == 422
    assert client.post("/v1/cms/marketing-copy/changes", headers=ha, json={"copy": {"hero_lede": "Hello there"}}).status_code == 422


def test_edits_in_one_process_reach_another(world):
    client, db = world
    _, ha = make_staff(client, "marketing_editor", ["*"])
    _, hb = make_staff(client, "owner", ["*"])
    _publish(client, ha, hb, {"footer_tagline": "Type your working. We find the first line that is wrong."})
    MC._values.clear()
    MC._loaded_at = 0.0
    assert MC.get("footer_tagline").startswith("Type your working. We find")
