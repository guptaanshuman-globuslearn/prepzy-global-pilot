"""R7 step 5: contrast (WCAG AA), 44 px tap targets and reduced motion on the landing page and the student screens, light and dark,
at 360 and 390 px."""
from __future__ import annotations

import pytest
from audit_helpers import audit
from conftest import call, new_account, no_horizontal_overflow, sign_in

pytestmark = pytest.mark.e2e
WIDTHS = [360, 390]


def theme_page(page_for, live_server, width, dark, route=None):
    pg = page_for(width=width, dark=dark)
    return pg


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
@pytest.mark.parametrize("width", WIDTHS)
def test_landing_page_contrast_and_tap_targets(live_server, page_for, width, dark):
    pg = page_for(width=width, dark=dark)
    pg.goto(live_server + "/home")
    pg.wait_for_selector("#check:not([disabled])")
    res = audit(pg)
    pg.click("#check"); pg.wait_for_selector("#verdict.show")
    after = audit(pg)
    pg.click("#verdict >> text=Save this as my first attempt")
    saved = audit(pg)
    pg.evaluate("window.scrollTo(0, 0)")
    if pg.locator("details.menu summary").is_visible():
        pg.click("details.menu summary")
    menu = audit(pg)
    for r in (res, after, saved, menu):
        assert not r["low"], r["low"][:8]
        assert not r["small"], r["small"][:8]
    assert no_horizontal_overflow(pg)


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("route", ["#home", "#check", "#practice", "#learning", "#plans", "#welcome"])
def test_student_screens_contrast_and_tap_targets(live_server, page_for, width, dark, route, monkeypatch):
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "local")
    acct = new_account(live_server)
    call(live_server, acct["token"], "PUT", "/v1/goals", {"exam": "sat", "target": 1350, "test_date": None, "hours_per_week": 6})
    pg = page_for(width=width, dark=dark)
    sign_in(pg, live_server, acct, route=route)
    pg.wait_for_timeout(900)
    res = audit(pg)
    assert not res["low"], (route, res["low"][:8])
    assert not res["small"], (route, res["small"][:8])


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
@pytest.mark.parametrize("width", WIDTHS)
def test_no_line_panel_contrast_tap_targets_and_reduced_motion(live_server, browser, width, dark, monkeypatch):
    monkeypatch.setenv("PREPZY_LIMITS_PROFILE", "local")
    acct = new_account(live_server)
    call(live_server, acct["token"], "PUT", "/v1/goals", {"exam": "sat", "target": 1350, "test_date": None, "hours_per_week": 6})
    ctx = browser.new_context(viewport={"width": width, "height": 844}, color_scheme="dark" if dark else "light", reduced_motion="reduce")
    pg = ctx.new_page()
    sign_in(pg, live_server, acct, route="#check")
    pg.wait_for_load_state("networkidle")                 # the first /v1/platform answer may redraw the screen once
    pg.wait_for_selector("#checkresult", state="attached")
    pg.evaluate("""renderCheckResult({verdict:'incorrect',headline:'Your answer is incorrect.',answer_status:'incorrect',first_wrong_step:null,
      lines:[{text:'d = 60 + 45',status:'unchecked'}],remediation:[],lines_to_confirm:[],question:null,misconception:null,
      explanation:{full_solution:['d^2 = 60^2 + 45^2 = 5625','d = 75']}})""")
    pg.wait_for_selector("#noline")
    res = audit(pg)
    assert not res["low"], res["low"][:8]
    assert not res["small"], res["small"][:8]
    # reduced motion: the panel and its buttons carry no running animation or long transition
    assert pg.evaluate("""[...document.querySelectorAll('#noline, #noline *')].every(e => { const s = getComputedStyle(e);
        return parseFloat(s.animationDuration) < .05 && parseFloat(s.transitionDuration) < .05 })""")
    ctx.close()
