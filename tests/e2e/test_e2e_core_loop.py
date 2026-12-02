"""Round 1 in the browser (phone width): coming-soon gating, the repair step and pattern language.

The suite runs with every exam open (tests/conftest.py); this file switches to the production default for its own
duration, so the student sees only SAT, GRE and GMAT maths, plus a Coming soon page."""
from __future__ import annotations

import os

import pytest
from conftest import call, new_account, no_horizontal_overflow, sign_in

pytestmark = pytest.mark.e2e


@pytest.fixture()
def default_catalog():
    saved = os.environ.pop("PREPZY_COMING_SOON", None)
    yield
    if saved is not None:
        os.environ["PREPZY_COMING_SOON"] = saved


def _shot(page, name):
    folder = os.environ.get("PREPZY_E2E_SHOTS")
    if folder:
        page.screenshot(path=os.path.join(folder, name + ".png"), full_page=True)


def test_only_the_maths_core_is_offered_and_the_rest_is_coming_soon(page, live_server, default_catalog):
    acct = new_account(live_server)
    sign_in(page, live_server, acct, route="#soon")
    page.wait_for_selector("h1:has-text('Coming soon')")
    page.reload()                                         # the app re-reads /v1/platform and caches it
    page.wait_for_selector("h2:has-text('Exams on the way')")
    text = page.inner_text("#main")
    _shot(page, "coming_soon")
    assert "LSAT" in text and "SAT Reading & Writing" in text and "GRE Quantitative" in text
    hrefs = page.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))")
    assert "#soon" in hrefs and "#writing" not in hrefs and "#speaking" not in hrefs
    page.goto(live_server + "/#home")
    page.wait_for_selector("#main h1")
    home = page.eval_on_selector_all("a[href]", "els => els.map(e => e.getAttribute('href'))")
    assert "#writing" not in home and "Reading and Writing" not in page.inner_text("#main")
    page.goto(live_server + "/#practice")
    page.wait_for_selector("#exam")
    options = page.eval_on_selector_all("#exam option", "els => els.map(e => e.value)")
    assert options and set(options) <= {"sat_math", "gre_quant", "gmat_quant", "gmat_di"}
    assert no_horizontal_overflow(page)


def test_a_proven_wrong_line_is_repaired_then_a_fresh_question_follows(page, live_server):
    acct = new_account(live_server)
    r = call(live_server, acct["token"], "POST", "/v1/check",
             {"cartridge": "sat_math", "question_id": "sat-psd-001", "working": "0.8P = 40\nP = 40*0.8\nP = 32\nAnswer: A"})
    assert r["verdict"] == "incorrect" and r["first_wrong_step"]["basis"] == "proof"
    mid = call(live_server, acct["token"], "GET", "/v1/learning/mistakes?cartridge=sat_math")["mistakes"][0]["id"]
    sign_in(page, live_server, acct, route=f"#fix/{mid}")
    page.wait_for_selector("#repair")
    _shot(page, "repair_before")
    assert "P = 40*0.8" in page.inner_text("#repair") and "0.8P = 40" in page.inner_text("#repair")
    page.fill("#rpw", "P = 40 - 8\nAnswer: A")
    page.click("#rpgo")
    page.wait_for_selector("#rpfb:has-text('Not yet')")
    page.fill("#rpw", "P = 40/0.8\nP = 50\nAnswer: C")
    page.click("#rpgo")
    page.wait_for_selector("#rpfb:has-text('Fixed')")
    _shot(page, "repair_fixed")
    page.click("#rpnext")
    page.wait_for_selector(".qtext")                       # the fresh question for the same pattern
    assert no_horizontal_overflow(page)
    page.goto(live_server + "/#notebook")
    page.wait_for_selector("text=Seen once so far")
    _shot(page, "fix_my_mistakes")


def test_the_phone_tab_bar_leads_with_checking_and_fixing(page_for, live_server):
    """dev(6) review, UX 1: the differentiators are one tap away on a phone; plan and mocks move to More."""
    pg = page_for(width=390)
    sign_in(pg, live_server, new_account(live_server))
    pg.wait_for_selector(".rail a.prim", state="attached")
    tabs = pg.locator(".rail a.prim")
    assert [tabs.nth(i).get_attribute("href") for i in range(tabs.count())] == ["#home", "#practice", "#check",
                                                                                "#notebook"]
    shown = pg.evaluate("""() => [...document.querySelectorAll('.rail a.prim .lbl')].map(l =>
        l.dataset.short || l.textContent.trim())""")
    assert shown[1:] == ["Practice", "Check", "Mistakes"]                  # S3: Today, Practice, Mistakes, Me + Check
    assert pg.locator(".rail a.prim.act").get_attribute("href") == "#check"
    assert pg.locator(".morebtn").is_visible() and no_horizontal_overflow(pg)
    assert pg.inner_text(".morebtn").strip() == "Me"
    pg.locator(".morebtn").click()
    assert pg.locator('#moresheet a[href="#plan"]').is_visible() and pg.locator('#moresheet a[href="#mocks"]').is_visible()
    _shot(pg, "phone_tabs")
    pg.goto(live_server + "/#mistakes")                                      # new name, old route underneath
    pg.wait_for_selector("nav.mtabs")
    assert pg.evaluate("location.hash") == "#notebook"
    assert pg.locator('nav.mtabs a[aria-current="page"]').get_attribute("href") == "#notebook"
    pg.click('nav.mtabs a[href="#memory"]')
    pg.wait_for_selector('nav.mtabs a[aria-current="page"][href="#memory"]')
    pg.goto(live_server + "/#me")
    pg.wait_for_selector('#main a[href="#settings"]')
    assert pg.locator('#main a[href="#plan"]').count() == 1


def test_solve_it_step_by_step_on_a_phone(page_for, live_server):
    """The guided solve: code judges each step, hints escalate on request, the solution appears only at the end."""
    pg = page_for(width=390)
    sign_in(pg, live_server, new_account(live_server), route="#solve/sat_math/sat-psd-001")
    pg.wait_for_selector("#solvework")
    pg.fill("#solvework", "0.8P = 40\nP = 40*0.8")
    pg.click("#solvecheck")
    pg.wait_for_selector('[data-turn="wrong"]')
    assert "Line 2" in pg.locator('[data-turn="wrong"]').last.inner_text()
    pg.fill("#solvework", "0.8P = 40\n")
    pg.click("#solvehint")
    pg.wait_for_selector('[data-turn="hint1"]')
    assert pg.input_value("#solvework").startswith("0.8P = 40")          # a hint keeps what was typed
    assert not pg.get_by_role("heading", name="Worked solution").count()
    pg.fill("#solvework", "0.8P = 40\nP = 50")
    pg.click("#solvecheck")
    pg.wait_for_selector('[data-turn="solved"]')
    assert pg.get_by_role("heading", name="Worked solution").is_visible() and "1 hint" in pg.locator("main").inner_text()
    assert no_horizontal_overflow(pg)
    _shot(pg, "solve_step_by_step")
    assert not [e for e in pg.errors if "Failed to load resource" not in e]


def test_my_learning_shows_what_is_being_fixed_and_what_is_still_uncertain(page_for, live_server):
    pg = page_for(width=390)
    acct = new_account(live_server)
    call(live_server, acct["token"], "POST", "/v1/check",
         {"cartridge": "sat_math", "question_id": "sat-psd-001", "working": "0.8P = 40\nP = 40*0.8\nP = 32\nAnswer: A"})
    sign_in(pg, live_server, acct, route="#learning")
    pg.wait_for_selector("#allhist, .pcard")
    if pg.locator("#allhist").count():                      # a phone opens on the top three; the history is one tap away
        pg.click("#allhist")
    pg.wait_for_selector("text=What am I struggling with?")
    main = pg.locator("main").inner_text()
    assert "Not enough answers yet" in main or "Not enough evidence yet" in main      # no estimate without evidence
    assert pg.locator('main a[href^="#fix/"]').count() >= 1
    assert no_horizontal_overflow(pg)
    _shot(pg, "my_learning")
    assert not [e for e in pg.errors if "Failed to load resource" not in e]


def test_the_exam_picker_names_only_what_is_open(page, live_server, default_catalog):
    """Release checklist B2 (1 Dec): the cards read "SAT Math", "GRE Quant", "GMAT Quant", never the full exam blurb."""
    acct = new_account(live_server)
    sign_in(page, live_server, acct, route="#soon")
    page.wait_for_selector("h2:has-text('Exams on the way')")
    page.goto(live_server + "/#welcome")
    page.wait_for_selector("input[name=fam]")
    cards = page.eval_on_selector_all("label.rcard:has(input[name=fam]) b", "els => els.map(e => e.textContent.trim())")
    assert cards == ["SAT Math", "GRE Quant", "GMAT Quant"]
    text = page.inner_text("#wf fieldset:first-of-type")
    for word in ("Reading", "Verbal", "Data Insights", "Digital SAT", "GMAT Focus"):
        assert word not in text


def test_gmat_never_offers_data_insights_or_verbal_while_coming_soon(page, live_server, default_catalog):
    """Release checklist B3 (1 Dec): the GMAT toolkit on Today, the Practice section picker and the Settings section
    picker show only GMAT Quant; Data Insights and Verbal appear only on Coming soon, with no working link."""
    acct = new_account(live_server)
    call(live_server, acct["token"], "PATCH", "/v1/me", {"exam": "gmat"})
    call(live_server, acct["token"], "PUT", "/v1/goals", {"exam": "gmat", "target": 655, "hours_per_week": 6})
    sign_in(page, live_server, acct, exam="gmat_di", route="#soon")        # a stale section from an older build
    page.wait_for_selector("h2:has-text('Sections on the way')")
    assert "GMAT Data Insights" in page.inner_text("#main")
    assert not page.locator('#main a[data-sec="gmat_di"], #main a[data-sec="gmat_verbal"]').count()
    page.goto(live_server + "/#home")
    page.wait_for_selector("#main h1")
    page.wait_for_load_state("networkidle")
    assert not page.locator('a.fcard[data-sec="gmat_di"], a.fcard[data-sec="gmat_verbal"]').count()
    cards = page.eval_on_selector_all("a.fcard b", "els => els.map(e => e.textContent.trim())")
    assert "Data Insights" not in cards and "Verbal" not in cards
    assert page.evaluate("localStorage.getItem('pz_exam')") != "gmat_di"
    page.goto(live_server + "/#practice")
    page.wait_for_selector("#exam")
    options = page.eval_on_selector_all("#exam option", "els => els.map(e => e.value)")
    assert "gmat_di" not in options and "gmat_verbal" not in options and "gmat_quant" in options
    page.goto(live_server + "/#settings")
    page.wait_for_selector("#exs option", state="attached")
    assert page.input_value("#exf") == "gmat"
    assert page.eval_on_selector_all("#exs option", "els => els.map(e => e.value)") == ["gmat_quant"]
    assert page.inner_text("#exf option[value=gmat]").strip() == "GMAT Quant"
