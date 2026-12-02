"""Freeze brief T1 rest in a real browser: a held-back item opens read-only with its banner, the preview draws a figure
and its data table, and the Owner's commercial settings and Checker V2 screens (confirm dialog, reason, audit)."""
from __future__ import annotations

import pytest
from playwright.sync_api import expect
from test_cms_ui import check_page, ctx_for, new_staff, sign_in  # noqa: F401 (ctx_for is a fixture)

pytestmark = pytest.mark.e2e

HELD = "sat-adv-001"


def test_held_back_item_and_figure_preview(live_server, server_app, ctx_for):  # noqa: F811 (pytest fixture imported by name)
    _, email = new_staff(server_app, "owner", exams=("*",))
    pg = ctx_for(width=1280)
    sign_in(pg, live_server, email)
    pg.goto(f"{live_server}/cms#/item/sat_math/{HELD}")
    expect(pg.locator("main h1")).to_have_text(HELD)
    expect(pg.locator("#held-back")).to_contain_text("Held back from students: ")
    expect(pg.locator("#held-back")).to_contain_text("no machine proof")
    assert pg.get_by_role("link", name="Edit", exact=True).count() == 0
    assert pg.get_by_role("button", name="Verify").count() == 0 and pg.get_by_role("button", name="Pull").count() == 0
    check_page(pg, "held-back item")
    fig = next(q.id for q in server_app.state.cartridges["sat_math"].questions.values()
               if isinstance(q.stimulus, dict) and q.stimulus.get("figure"))
    pg.goto(f"{live_server}/cms#/item/sat_math/{fig}/preview")
    img = pg.locator("figure.fig img")
    expect(img).to_be_visible()
    assert pg.evaluate("() => document.querySelector('figure.fig img').naturalWidth") > 0     # the data: SVG loaded
    assert img.get_attribute("alt")
    pg.get_by_text("Data behind this chart").click()
    expect(pg.locator("figure.fig table")).to_be_visible()
    check_page(pg, "figure preview")


def test_owner_commercial_and_checker_v2_screens(live_server, server_app, ctx_for):  # noqa: F811 (pytest fixture imported by name)
    _, email = new_staff(server_app, "owner", exams=("*",))
    for width, dark in ((1280, False), (390, True)):
        pg = ctx_for(width=width, height=900 if width > 600 else 800, dark=dark)
        sign_in(pg, live_server, email if width == 1280 else new_staff(server_app, "owner", exams=("*",))[1])
        pg.goto(f"{live_server}/cms#/commercial")
        expect(pg.locator("main h1")).to_have_text("Commercial settings")
        expect(pg.get_by_role("heading", name="Prices and pass lengths")).to_be_visible()
        expect(pg.get_by_role("heading", name="Settings that need a second person")).to_be_visible()
        check_page(pg, f"commercial {width}")
        pg.goto(f"{live_server}/cms#/checker-v2")
        expect(pg.locator("main h1")).to_have_text("Checker V2")
        check_page(pg, f"checker v2 {width}")
    pg.goto(f"{live_server}/cms#/commercial")
    pg.get_by_label("Practice questions per day").fill("17")
    pg.get_by_role("button", name="Save free allowances").click()
    dlg = pg.get_by_role("dialog")
    expect(dlg).to_contain_text("Practice questions")
    dlg.get_by_role("button", name="Save the change").click()
    expect(dlg).to_contain_text("Give a reason")                       # the reason is required before anything is sent
    dlg.get_by_label("Reason (audit trail)").fill("pilot week 2")
    dlg.get_by_role("button", name="Save the change").click()
    expect(pg.get_by_text("Free allowances saved")).to_be_visible()
    store = server_app.state.cms.store
    assert store.one("SELECT COUNT(*) AS n FROM cms_audit WHERE action='commercial.free_limits.update'")["n"] >= 1
    # a writer has no such pages
    _, writer = new_staff(server_app, "writer")
    pw = ctx_for(width=1280)
    sign_in(pw, live_server, writer)
    for route in ("commercial", "checker-v2"):
        pw.goto(f"{live_server}/cms#/{route}")
        expect(pw.get_by_text("Your role cannot use this section.")).to_be_visible()
