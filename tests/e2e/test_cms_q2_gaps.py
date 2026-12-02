"""Freeze brief Q2 in a real browser: the dashboard's coverage view lists "Needed generation", and Generate opens a
draft request (a write batch) after a confirm dialog with a reason. No model call, nothing published."""
from __future__ import annotations

import pytest
from playwright.sync_api import expect
from test_cms_ui import check_page, ctx_for, new_staff, sign_in  # noqa: F401 (ctx_for is a fixture)

pytestmark = pytest.mark.e2e


def test_needed_generation_and_draft_request(live_server, server_app, ctx_for):  # noqa: F811 (pytest fixture imported by name)
    store = server_app.state.cms.store
    before = store.one("SELECT COUNT(*) AS n FROM review_batches WHERE kind='write'")["n"]
    jobs = store.one("SELECT COUNT(*) AS n FROM ai_generation_jobs")["n"]
    _, email = new_staff(server_app, "content_lead", exams=("*",))
    for width, dark in ((1280, False), (390, True)):
        pg = ctx_for(width=width, height=900 if width > 600 else 800, dark=dark)
        sign_in(pg, live_server, email if width == 1280 else new_staff(server_app, "content_lead", exams=("*",))[1])
        expect(pg.get_by_role("heading", name="Needed generation")).to_be_visible()
        table = pg.locator("table", has_text="Needed generation for")
        expect(table).to_be_visible()
        check_page(pg, f"dashboard gaps {width}")
    pg.get_by_role("button", name="Generate drafts for").first.click()
    dlg = pg.get_by_role("dialog")
    expect(dlg).to_contain_text("No model is called and nothing is published")
    dlg.get_by_label("Drafts to request").fill("2")
    dlg.get_by_label("Reason (audit trail)").fill("thin hard band")
    dlg.get_by_role("button", name="Open the draft request").click()
    expect(pg.get_by_text("Draft request opened: batch #")).to_be_visible()
    assert store.one("SELECT COUNT(*) AS n FROM review_batches WHERE kind='write'")["n"] == before + 1
    assert store.one("SELECT COUNT(*) AS n FROM ai_generation_jobs")["n"] == jobs
