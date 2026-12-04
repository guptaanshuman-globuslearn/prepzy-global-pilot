"""UX audit phase 1 (docs/UI_UX_AUDIT_2026-12-04.md): dead same-address links, route aliases, the primary button,
focus and border colours, toasts that stay, the check result taking focus and leading back to the practice set, the
chosen question surviving a reload, the offline retry, the install description and the home demo by keyboard."""
from __future__ import annotations

import json
import urllib.request

import pytest
from conftest import new_account, sign_in

pytestmark = pytest.mark.e2e

RESULT = """renderCheckResult({verdict: 'incorrect', headline: 'One step does not follow.', answer_status: 'incorrect',
  first_wrong_step: {line_number: 2, basis: 'proof', reason: 'Adding 5 to both sides gives 25 only if the 5 is moved.', evidence: 'x'},
  lines: [{text: '3x + 5 = 20', status: 'ok'}, {text: '3x = 25', status: 'wrong'}, {text: 'x = 25/3', status: 'after_error'}],
  remediation: [], lines_to_confirm: [], question: null})"""

RGB = """(v) => { const e = document.createElement('i'); e.style.color = `var(${v})`; document.body.append(e);
  const c = getComputedStyle(e).color; e.remove(); return c; }"""


def test_a_link_to_the_address_already_showing_still_works(live_server, page_for):
    """F1: a practice set keeps #home, so "Back to today" and the Today tab used to do nothing."""
    pg = page_for(width=1280)
    sign_in(pg, live_server, new_account(live_server), route="#home")
    pg.wait_for_selector("main h1")
    pg.evaluate("startPractice({mode: 'adaptive', length: 2})")
    pg.wait_for_selector("h1.qh")
    assert pg.evaluate("location.hash").startswith("#practice/")   # phase 2 F10: the set now has its own address
    pg.locator('a[href="#home"]:visible').first.click()
    pg.wait_for_selector("h1.qh", state="detached")


@pytest.mark.parametrize("alias,real", [("#today", "#home"), ("#mock", "#mocks")])
def test_natural_route_names_lead_to_the_real_pages(live_server, page_for, alias, real):
    """F17"""
    pg = page_for(width=390)
    sign_in(pg, live_server, new_account(live_server), route=alias)
    pg.wait_for_selector("main h1")
    for _ in range(50):                                    # the app CSP blocks wait_for_function's string eval
        if pg.evaluate("location.hash") == real:
            break
        pg.wait_for_timeout(100)
    assert pg.evaluate("location.hash") == real
    assert "could not find that" not in pg.inner_text("main").lower()


@pytest.mark.parametrize("dark", [False, True])
def test_the_primary_button_stands_out_and_controls_have_visible_edges(live_server, page_for, dark):
    """E1 (restores B1), A1 and A2."""
    pg = page_for(width=390, dark=dark)
    sign_in(pg, live_server, new_account(live_server), route="#check")
    pg.wait_for_selector("#checkresult", state="attached")
    pg.evaluate("""() => { const d = document.createElement('div'); d.id = 'probe';
      d.innerHTML = '<button class="btn hi" id="p">Primary</button><button class="btn" id="n">Normal</button>'
        + '<button class="btn ghost" id="g">Ghost</button><input id="f">'; document.querySelector('main').append(d); }""")
    bg = pg.evaluate("[...['#p', '#n']].map((s) => getComputedStyle(document.querySelector(s)).backgroundColor)")
    assert bg[0] != bg[1], "the primary action looks different from an ordinary filled button"
    edge = pg.evaluate(RGB, "--edge")
    assert pg.evaluate("getComputedStyle(document.querySelector('#g')).borderTopColor") == edge
    assert pg.evaluate("getComputedStyle(document.querySelector('#f')).borderTopColor") == edge
    pg.focus("#f")
    ring = pg.evaluate("getComputedStyle(document.querySelector('#f')).outlineColor")
    assert ring == pg.evaluate(RGB, "--focus") and ring != pg.evaluate(RGB, "--bad"), "a focused field is not error red"


def test_error_and_action_toasts_stay_until_dismissed(live_server, page_for):
    """A7 (WCAG 2.2.1); a plain message still goes by itself."""
    pg = page_for(width=390)
    pg.clock.install()
    sign_in(pg, live_server, new_account(live_server), route="#home")
    pg.wait_for_selector("main h1")
    pg.evaluate("void toast('Saved.')")   # toast() returns close(); evaluate would call it
    pg.evaluate("void toast('That did not work.', {kind: 'error'})")   # toast() returns close(); evaluate would call it
    pg.evaluate("void toast('Undo?', {action: {label: 'Undo', fn: () => {}}})")   # toast() returns close(); evaluate would call it
    pg.clock.run_for(30_000)
    txt = pg.inner_text("#toasts")
    assert "That did not work." in txt and "Undo?" in txt and "Saved." not in txt


def test_the_result_takes_focus_and_leads_back_to_the_practice_set(live_server, page_for):
    """F2 and F5."""
    pg = page_for(width=390)
    sign_in(pg, live_server, new_account(live_server), route="#check")
    pg.wait_for_selector("#checkresult", state="attached")
    pg.evaluate("C.returnSid = 'set-1'")
    pg.evaluate(RESULT)
    assert pg.evaluate("document.activeElement === document.querySelector('#checkresult h2')")
    assert pg.locator("#backset").is_visible()
    assert "seconds end to end" not in pg.inner_text("#checkresult"), "no developer timings (E8)"
    pg.evaluate("C.returnSid = null")
    pg.evaluate(RESULT)
    assert pg.locator("#backset").count() == 0, "only a check opened from a set offers the way back"


def test_the_chosen_question_survives_a_reload(live_server, page_for):
    """F3/F4: the question link lived only in memory."""
    pg = page_for(width=390)
    sign_in(pg, live_server, new_account(live_server), route="#home")
    pg.wait_for_selector("main h1")
    pg.evaluate("openCheckForQuestion('q-ux-1', 'What is 2 + 2?', 'sat_math')")
    pg.wait_for_selector("#chosenq")
    pg.reload()
    pg.wait_for_selector("#chosenq")
    assert "2 + 2" in pg.inner_text("#chosenq")


def test_offline_retry_and_install_description_are_honest(live_server):
    """F16 (the page CSP blocks inline handlers) and F15 (advertise only what is open)."""
    with urllib.request.urlopen(live_server + "/offline.html", timeout=20) as r:
        html = r.read().decode()
    assert "onclick" not in html and '<a class="btn" href="">Try again</a>' in html
    with urllib.request.urlopen(live_server + "/manifest.webmanifest", timeout=20) as r:
        desc = json.loads(r.read())["description"]
    for closed in ("ACT", "LSAT", "IELTS", "TOEFL"):
        assert closed not in desc


def test_the_home_demo_guess_works_by_keyboard(live_server, page):
    """A4 (WCAG 2.1.1)."""
    pg = page
    pg.goto(live_server + "/home")
    pg.wait_for_selector("#check:not([disabled])")
    pg.click("#guess")
    first = pg.locator("#lines > li").nth(1)
    assert first.get_attribute("tabindex") == "0" and first.get_attribute("role") == "button"
    first.focus()
    pg.keyboard.press("Enter")
    assert first.get_attribute("aria-pressed") == "true" and "picked" in (first.get_attribute("class") or "")
