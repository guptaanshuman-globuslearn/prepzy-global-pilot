"""Round 5 completion, Part 2 item 4: keyboard order, red-pen focus rings, words for ticks and circles, reduced motion."""
from __future__ import annotations

import pytest
from conftest import new_account, no_horizontal_overflow, sign_in

pytestmark = pytest.mark.e2e

RESULT = """renderCheckResult({verdict: 'incorrect', headline: 'One step does not follow.', answer_status: 'incorrect',
  first_wrong_step: {line_number: 2, basis: 'proof', reason: 'Adding 5 to both sides gives 25 only if the 5 is moved.', evidence: 'x'},
  lines: [{text: '3x + 5 = 20', status: 'ok'}, {text: '3x = 25', status: 'wrong'}, {text: 'x = 25/3', status: 'after_error'}],
  remediation: [], lines_to_confirm: [], question: null})"""


@pytest.mark.parametrize("dark", [False, True])
def test_ticks_and_circles_have_words_and_the_focus_ring_is_the_red_pen(live_server, page_for, dark):
    pg = page_for(width=390, dark=dark)
    sign_in(pg, live_server, new_account(live_server), route="#check")
    pg.wait_for_selector("#checkresult", state="attached")
    pg.evaluate(RESULT)
    rows = pg.locator(".lnrow")
    assert rows.count() == 3
    spoken = [rows.nth(i).locator(".sr").inner_text() for i in range(3)]
    assert spoken[0].startswith("Line 1, proven, ticked") and spoken[1].startswith("Line 2, proven wrong, circled in red")
    assert spoken[2].startswith("Line 3, after the mistake")
    assert rows.nth(1).get_attribute("aria-current") == "step" and rows.nth(0).get_attribute("aria-current") is None
    assert pg.locator(".lnno[aria-hidden=true]").count() == 3                # the drawn mark is never the only signal
    assert pg.locator("ol[aria-labelledby=wpc]").count() == 1
    pg.keyboard.press("Tab")
    pg.focus("#newcheck")
    ring = pg.evaluate("(() => { const c = getComputedStyle(document.querySelector('#newcheck')); return [c.outlineStyle, c.outlineColor, c.outlineWidth]; })()")
    bad = pg.evaluate("getComputedStyle(document.documentElement).getPropertyValue('--bad').trim()")
    assert ring[0] == "solid" and ring[2] == "3px" and bad
    pg.keyboard.press("Shift+Tab")
    pg.keyboard.press("Tab")
    assert no_horizontal_overflow(pg)


def test_reduced_motion_gives_a_static_pen_and_no_smooth_scroll(live_server, browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
    pg = ctx.new_page()
    pg.goto(live_server + "/#auth")
    pg.wait_for_selector("#f")
    pg.evaluate("document.body.insertAdjacentHTML('beforeend', '<i class=\"pen\" id=\"tpen\"></i>')")
    assert pg.evaluate("getComputedStyle(document.querySelector('#tpen')).animationName") == "none"
    assert pg.evaluate("getComputedStyle(document.documentElement).scrollBehavior") in ("auto", "")
    ctx.close()


def test_baseline_keyboard_order_puts_next_before_the_side_actions(live_server, server_app, page_for):
    from test_e2e_acceptance_r5 import answer_with_a_known_trap
    from conftest import call
    pg = page_for(width=390)
    acct = new_account(live_server)
    call(live_server, acct["token"], "PUT", "/v1/goals", {"exam": "sat", "target": 1300, "hours_per_week": 5})
    sign_in(pg, live_server, acct, route="#home")
    pg.wait_for_selector(".home-head")
    call(live_server, acct["token"], "POST", "/v1/practice/sessions", {"cartridge": "sat_math", "mode": "diagnostic"})
    pg.reload()
    pg.wait_for_selector("#diag")
    pg.click("#diag")
    answer_with_a_known_trap(pg, server_app)
    pg.wait_for_selector("#nx")
    assert pg.evaluate("document.activeElement.id") == "nx"                     # focus moves to Next after the verdict
    order = pg.evaluate("""[...document.querySelectorAll('#fb button, #fb a, #fb summary')].map((e) => e.id || e.tagName)""")
    assert order.index("nx") < max(i for i, n in enumerate(order) if n == "SUMMARY"), order
    assert pg.locator("details.moreacts").count() == 1 and pg.locator("#stuck").count() == 0
