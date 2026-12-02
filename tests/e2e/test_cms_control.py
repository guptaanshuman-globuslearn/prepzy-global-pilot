"""CMS control plane UI (Round 4 Session 4.6) in a real browser against the REAL routes: control room, feature flags,
the generated Settings page (marketing chat limit, on/off, spend cap), usage-limit overrides and the two-person change
queue. As the Owner, two Content leads, an Analyst and a Writer. At 1280 px light and 390 px dark with reduced motion:
no horizontal overflow, no console or CSP errors, every control labelled, keyboard reachable."""

from __future__ import annotations

import re

import pytest
from playwright.sync_api import expect
from test_cms_ui import check_page, ctx_for, new_staff, real_errors, sign_in  # noqa: F401 (ctx_for is a fixture)

pytestmark = pytest.mark.e2e

RETIRE_A = "sat-math-fig-pyth_hyp-001"
RETIRE_B = "sat-math-fig-pyth_hyp-002"


def test_owner_pages_at_both_sizes_and_themes(live_server, server_app, ctx_for):  # noqa: F811 (pytest fixture imported by name)
    _, email = new_staff(server_app, "owner", exams=("*",), name="Olive Owner")
    for width, dark in ((1280, False), (390, True)):
        pg = ctx_for(width=width, height=900 if width > 600 else 800, dark=dark, reduced_motion=True)
        sign_in(pg, live_server, email if width == 1280 else new_staff(server_app, "owner", exams=("*",))[1])
        for route, heading in (("control", "Control room"), ("flags", "Feature flags"), ("settings", "Settings"),
                               ("changes", "Change requests"), ("limits", "Usage limits")):
            pg.goto(f"{live_server}/cms#/{route}")
            expect(pg.locator("main h1")).to_have_text(heading)
            check_page(pg, f"{route} {width}")
        # the nav reaches each page by keyboard-focusable links, and the page has no unnamed controls
        pg.goto(f"{live_server}/cms#/control")
        expect(pg.get_by_role("heading", name="AI spend against the caps")).to_be_visible()
        expect(pg.get_by_role("heading", name="Not built yet")).to_be_visible()


def test_settings_page_saves_marketing_chat_and_refuses_bad_values(live_server, server_app, ctx_for):  # noqa: F811 (pytest fixture imported by name)
    _, email = new_staff(server_app, "owner", exams=("*",))
    pg = ctx_for()
    sign_in(pg, live_server, email, path="#/settings")
    pg.goto(f"{live_server}/cms#/settings")
    expect(pg.get_by_role("heading", name="Marketing chat", exact=True)).to_be_visible()
    pg.get_by_label("Messages per visitor per day (messages)").fill("500")
    pg.get_by_role("button", name="Save settings").click()
    expect(pg.get_by_role("alert")).to_contain_text("between")                     # the server's 422, shown
    pg.get_by_label("Messages per visitor per day (messages)").fill("25")
    pg.get_by_label("Marketing chat spend cap per day (US$)").fill("4.5")
    pg.get_by_label("Marketing chat on").check()
    pg.get_by_role("button", name="Save settings").click()
    expect(pg.get_by_text("Settings saved")).to_be_visible()
    from prepzy_check.cms_settings import CmsSettings
    s = CmsSettings(server_app.state.cms.store)
    assert s.get("marketing_chat.enabled") is True
    assert s.get("marketing_chat.daily_message_limit") == 25 and s.get("marketing_chat.daily_spend_cap_usd") == 4.5
    check_page(pg, "settings saved", allow=(401, 422))


def test_analyst_reads_settings_but_cannot_change_and_writer_has_no_control_pages(live_server, server_app, ctx_for):  # noqa: F811 (pytest fixture imported by name)
    _, analyst = new_staff(server_app, "analyst", exams=("*",))
    pg = ctx_for(width=390, dark=True)
    sign_in(pg, live_server, analyst)
    pg.goto(f"{live_server}/cms#/settings")
    expect(pg.get_by_text("Your role can read these settings but not change them.")).to_be_visible()
    assert pg.get_by_label("Messages per visitor per day (messages)").is_disabled()
    assert pg.get_by_role("button", name="Save settings").count() == 0
    pg.goto(f"{live_server}/cms#/control")
    expect(pg.locator("main h1")).to_have_text("Control room")
    pg.goto(f"{live_server}/cms#/flags")
    assert pg.locator("input[type=checkbox]").first.is_disabled()
    _, writer = new_staff(server_app, "writer")
    pg2 = ctx_for(width=1280)
    sign_in(pg2, live_server, writer)
    for route in ("control", "settings", "changes", "flags"):
        pg2.goto(f"{live_server}/cms#/{route}")
        expect(pg2.get_by_text("Your role cannot use this section.")).to_be_visible()
    assert pg2.locator('a[data-nav="control"]').count() == 0


def test_flag_change_and_two_person_retire_through_the_ui(live_server, server_app, ctx_for):  # noqa: F811 (pytest fixture imported by name)
    _, owner = new_staff(server_app, "owner", exams=("*",))
    pg = ctx_for()
    sign_in(pg, live_server, owner)
    pg.goto(f"{live_server}/cms#/flags")
    cb = pg.get_by_label("Repair step on the writing pad: on")
    cb.uncheck()
    pg.get_by_role("button", name="Save Repair step on the writing pad").click()
    expect(pg.get_by_text("saved. It applies within 5 seconds.")).to_be_visible()
    assert server_app.state.cms.extras["feature_flags"].get("writing_pad_repair")["on"] is False
    cb2 = pg.get_by_label("Repair step on the writing pad: on")
    expect(cb2).not_to_be_checked()
    cb2.check()
    pg.get_by_role("button", name="Save Repair step on the writing pad").click()
    expect(pg.get_by_text("saved. It applies within 5 seconds.")).to_be_visible()

    _, lead_a = new_staff(server_app, "approver", exams=("sat_math",), name="Alma Lead")
    _, lead_b = new_staff(server_app, "approver", exams=("sat_math",), name="Boris Lead")
    a = ctx_for()
    sign_in(a, live_server, lead_a)
    a.goto(f"{live_server}/cms#/changes")
    a.get_by_label("Item ids (one per line or separated by commas, up to 200)").fill(f"{RETIRE_A}, {RETIRE_B}")
    a.get_by_label("Reason").fill("below the level audit")
    a.get_by_role("button", name="Request change").click()
    expect(a.get_by_text("Requested. A different person must approve it.")).to_be_visible()
    expect(a.get_by_text("Waiting for someone else")).to_be_visible()
    assert a.get_by_role("button", name="Approve request 1").count() == 0           # the requester is never offered Approve
    check_page(a, "changes with a pending request")
    from prepzy_check.reports import pulled_set
    assert not {RETIRE_A, RETIRE_B} & pulled_set(server_app.state.cms.store, "sat_math")

    b = ctx_for(width=390, dark=True, reduced_motion=True)
    sign_in(b, live_server, lead_b)
    b.goto(f"{live_server}/cms#/changes")
    b.get_by_role("button", name=re.compile(r"^Approve request")).first.click()
    expect(b.get_by_role("dialog")).to_be_visible()
    b.get_by_role("button", name="Approve and apply").click()
    expect(b.get_by_text("applied.")).to_be_visible()
    assert {RETIRE_A, RETIRE_B} <= pulled_set(server_app.state.cms.store, "sat_math")
    b.goto(f"{live_server}/cms#/changes?status=applied")
    expect(b.get_by_text("2/2 applied")).to_be_visible()
    check_page(b, "changes applied 390 dark")


def test_student_override_panel(live_server, server_app, ctx_for):  # noqa: F811 (pytest fixture imported by name)
    import httpx
    r = httpx.post(live_server + "/v1/auth/signup", json={"email": "ovr-e2e@b.co", "password": "longpass1",
                                                          "country": "US", "exam": "sat_math"})
    sid = r.json()["student_id"]
    _, owner = new_staff(server_app, "owner", exams=("*",))
    pg = ctx_for()
    sign_in(pg, live_server, owner)
    pg.goto(f"{live_server}/cms#/limits")
    pg.get_by_label("Student id").fill(sid)
    pg.get_by_label("Daily limit").fill("3")
    pg.get_by_label("Reason").fill("beta tester")
    pg.get_by_role("button", name="Set override").click()
    expect(pg.get_by_text("Override set.")).to_be_visible()
    expect(pg.get_by_role("button", name="Clear assistant override")).to_be_visible()
    assert server_app.state.billing.entitlement(sid)["limits"]["assistant"] == 3
    check_page(pg, "overrides")
