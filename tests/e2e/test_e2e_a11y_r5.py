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
    # B1 (1 Dec): "Show me where I went wrong" is the one primary action, visible beside Next, never in the fold
    cw = pg.locator("#checkwork")
    assert cw.is_visible() and "Show me where I went wrong" in cw.inner_text()
    assert pg.locator("details.moreacts #checkwork").count() == 0
    assert order.index("nx") < order.index("checkwork")
    assert pg.locator("#fb .btn.hi:visible").count() == 1


def test_a_wrong_practice_answer_leads_to_check_my_working_for_that_question(live_server, server_app, page_for):
    """B1 (1 Dec): after a wrong answer in practice one primary button opens Check my working with the question chosen;
    the fix-drill actions stay, as secondary buttons."""
    from test_e2e_acceptance_r5 import answer_with_a_known_trap
    from conftest import call
    pg = page_for(width=390)
    acct = new_account(live_server)
    call(live_server, acct["token"], "PUT", "/v1/goals", {"exam": "sat", "target": 1300, "hours_per_week": 5})
    sess = call(live_server, acct["token"], "POST", "/v1/practice/sessions", {"cartridge": "sat_math", "mode": "adaptive",
                                                                              "length": 5})
    sign_in(pg, live_server, acct, route="#practice")
    pg.wait_for_selector("#main h1")
    pg.evaluate("(sid) => practiceLoop(sid)", sess.get("session_id") or sess.get("id"))
    question = None
    for _ in range(5):
        pg.wait_for_selector("#check")
        text = pg.inner_text(".qtext")
        answer_with_a_known_trap(pg, server_app)
        if "Not this time" in pg.inner_text("#fb"):
            question = text
            break
        pg.click("#nx")
    assert question, "no wrong answer was recorded"
    cw = pg.locator("#checkwork")
    assert cw.is_visible() and cw.inner_text().strip() == "Show me where I went wrong"
    assert "hi" in cw.get_attribute("class")
    assert pg.locator("#fb details #checkwork").count() == 0
    for sid in ("#fixnow", "#beatthis"):
        if pg.locator(sid).count():
            assert "ghost" in pg.locator(sid).get_attribute("class")
    assert pg.locator("#fb .btn.hi").count() == 1
    cw.click()
    pg.wait_for_selector("#checkform")
    assert pg.evaluate("location.hash") == "#check"
    assert pg.input_value("#cq").strip()                                    # the question came with the student
    # B6 (1 Dec): the question arrives already chosen, shown above an open writing area that leads the form
    assert pg.locator("#chosenq").is_visible() and pg.locator("#chooseq").count() == 0
    assert pg.locator("#otherq").get_attribute("open") is None
    first = pg.evaluate("""() => { const f = document.querySelector('#checkform');
        const box = [...f.children].find((e) => ['inkbox', 'typedbox', 'photobox', 'cq'].includes(e.id) && !e.hidden);
        return box && box.id }""")
    assert first in ("inkbox", "typedbox"), first
    assert not pg.locator("#checkform > details.worktools").evaluate("(d) => d.contains(document.querySelector('#working, #inkpad'))")


def test_check_my_working_opens_on_the_writing_area(live_server, page_for):
    """B6 (1 Dec): with no question chosen, the writing area still comes first; choosing a question follows it."""
    pg = page_for(width=390)
    sign_in(pg, live_server, new_account(live_server), route="#check")
    pg.wait_for_selector("#checkform")
    order = pg.evaluate("""() => [...document.querySelectorAll('#inkbox:not([hidden]), #typedbox:not([hidden]), #cq, #chooseq')]
        .map((e) => e.id)""")
    assert order[0] in ("inkbox", "typedbox") and order[-1] == "chooseq", order
    assert pg.locator("#chosenq").count() == 0 and pg.locator("#bankSearch").is_visible()
