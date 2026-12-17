"""The web product end to end, in a real browser: landing page -> sign up -> plan -> practice -> a wrong answer
-> the step-by-step solver -> mistakes -> mock -> settings. Run with `pytest -m e2e tests/e2e/test_web_app.py`
(set PREPZY_E2E_CHANNEL=msedge to use an installed Edge instead of Playwright's Chromium)."""

from __future__ import annotations

import re
import time

import pytest
from playwright.sync_api import expect

from conftest import call, new_account, no_horizontal_overflow, sign_in

pytestmark = pytest.mark.e2e
PW = "Correct-horse-42"


def onboarded(live_server, **kw) -> dict:
    """An account that has finished onboarding (birth year, goal, diagnostic skipped)."""
    acc = new_account(live_server, **kw)
    call(live_server, acc["token"], "POST", "/v1/me/legal", {"accept": ["terms", "privacy"]})
    call(live_server, acc["token"], "PATCH", "/v1/me", {"exam": "sat_math"})
    call(live_server, acc["token"], "PUT", "/v1/goals",
         {"exam": "sat", "target": 650, "test_date": None, "hours_per_week": 6})
    call(live_server, acc["token"], "POST", "/v1/journey/onboarding", {"stage": "done"})
    return acc


def no_errors(pg, allow=()):
    """No script errors or failed loads, except the ones a test causes on purpose (`allow`, substrings)."""
    assert [e for e in pg.errors if "favicon" not in e and not any(a in e for a in allow)] == []


def answer_wrong_until_solver_offered(pg, tries=8):
    """Answer questions in a practice session until one is marked wrong and the solver is offered."""
    solve = pg.get_by_role("link", name="Find my mistake, step by step")
    for _ in range(tries):
        choices = pg.locator(".qcard .choice")
        if choices.count():
            choices.nth(choices.count() - 1).click()
        else:
            pg.locator(".qcard input").first.fill("987654")
        pg.get_by_role("button", name="Check answer").click()
        expect(pg.locator(".feedback")).to_be_visible()
        if solve.count():
            return solve
        pg.get_by_role("button", name="Next question").click()
        expect(pg.get_by_role("button", name="Check answer")).to_be_visible()
    raise AssertionError("never got a question wrong")


# ------------------------------------------------------------------ landing page
@pytest.mark.parametrize("width", [390, 1280])
def test_landing_asks_the_question_and_leads_to_sign_up(live_server, page_for, width):
    pg = page_for(width)
    pg.goto(live_server + "/")
    expect(pg.locator("h1")).to_contain_text("Struggling with")
    expect(pg.locator("h1")).to_contain_text("maths?")
    assert no_horizontal_overflow(pg)
    if width >= 1000:
        nav = pg.get_by_role("navigation").first
        for name in ("How it works", "Exams", "Pricing"):
            expect(nav.get_by_role("link", name=name)).to_be_visible()
        expect(pg.get_by_role("link", name="Sign in").first).to_be_visible()
    pg.get_by_role("link", name=re.compile("Start learning with Prepzy")).first.click()
    expect(pg).to_have_url(re.compile(r"/signup$"))
    expect(pg.get_by_role("heading", level=1)).to_have_text("Start learning")
    no_errors(pg)


def test_landing_demo_lets_you_pick_the_wrong_line(live_server, page_for):
    pg = page_for(1280)
    pg.goto(live_server + "/#try")
    demo = pg.locator("#demo")
    demo.get_by_role("button", name=re.compile(r"^Line 2:")).click()
    expect(demo.locator(".score")).to_have_text(re.compile("You found it"))
    expect(demo).to_contain_text("Moved a term across")
    pg.get_by_role("tab", name="GMAT").click()
    expect(pg.get_by_role("tab", name="GMAT")).to_have_attribute("aria-selected", "true")
    demo.get_by_role("button", name="Just show me").click()
    expect(demo.locator(".demo-line.wrong")).to_have_count(1)
    no_errors(pg)


def test_old_email_links_still_open_the_right_page(live_server, page):
    page.goto(live_server + "/#reset/pr1.sometoken")
    expect(page).to_have_url(re.compile(r"/reset$"))                 # the token is read, then wiped from the URL
    expect(page.get_by_role("heading", level=1)).to_have_text("Choose a new password")


def test_pricing_currency_toggle(live_server, page_for):
    pg = page_for(1280)
    pg.goto(live_server + "/#pricing")
    sec = pg.locator("#pricing")
    before = sec.inner_text()
    sec.get_by_role("button").filter(has_text=re.compile("USD|INR|\\$|₹")).first.click()
    expect(sec).not_to_have_text(before)


# ------------------------------------------------------------------ sign up, sign in, guards
def test_sign_up_onboarding_and_the_first_plan(live_server, page_for):
    pg = page_for(1280)
    pg.goto(live_server + "/signup")
    expect(pg.locator(".alert")).to_be_hidden()                    # no empty error box before anything fails
    pg.fill("#name", "Asha Rao")
    pg.fill("#email", f"web{int(time.time() * 1000)}@example.test")
    pg.fill("#password", PW)
    pg.get_by_role("button", name="Create account").click()
    expect(pg.get_by_role("alert")).to_contain_text("Terms")            # the Terms box is a real, required tick
    expect(pg).to_have_url(re.compile(r"/signup$"))
    pg.check("#accept-terms")
    expect(pg.locator("#research")).not_to_be_checked()                 # research is optional and off by default
    pg.get_by_role("button", name="Create account").click()
    expect(pg).to_have_url(re.compile(r"/app/welcome$"))
    pg.get_by_role("radio", name="SAT Math").click()
    pg.get_by_role("button", name="Continue").click()
    pg.get_by_text("I haven't booked yet").click()
    pg.get_by_role("button", name="Continue").click()
    pg.select_option("#by", "2000")
    pg.get_by_role("button", name="Build my plan").click()
    expect(pg.get_by_role("heading", name=re.compile("find your gaps"))).to_be_visible()
    pg.get_by_role("button", name="Skip for now").click()
    expect(pg).to_have_url(re.compile(r"/app$"))
    expect(pg.get_by_role("heading", level=1)).to_contain_text("Asha")
    expect(pg.get_by_role("heading", name="Today")).to_be_visible()
    expect(pg.get_by_text("Confirm your email")).to_be_visible()     # instant sign-up, confirmation in the background
    no_errors(pg)


def test_sign_up_refuses_a_weak_password_and_a_taken_email(live_server, page_for):
    acc = new_account(live_server)
    pg = page_for(1280)
    pg.goto(live_server + "/signup")
    pg.fill("#name", "Asha Rao")
    pg.fill("#email", acc["email"])
    pg.fill("#password", "short")
    pg.get_by_role("button", name="Create account").click()
    expect(pg).to_have_url(re.compile(r"/signup$"))
    pg.fill("#password", PW)
    pg.check("#accept-terms")
    pg.get_by_role("button", name="Create account").click()
    expect(pg.get_by_role("alert").filter(has_text=re.compile("already an account|Sign in", re.I))).to_be_visible()
    expect(pg).to_have_url(re.compile(r"/signup$"))


def test_sign_in_wrong_password_then_right_one_returns_to_the_page_asked_for(live_server, page_for):
    acc = onboarded(live_server)
    pg = page_for(1280)
    pg.goto(live_server + "/app/mistakes")
    expect(pg).to_have_url(re.compile(r"/signin"))
    pg.fill("#email", acc["email"])
    pg.fill("#password", "wrong-password-1")
    pg.get_by_role("button", name="Sign in").click()
    expect(pg.get_by_role("alert")).to_contain_text("don't match")
    pg.fill("#password", "longpass1")
    pg.get_by_role("button", name="Sign in").click()
    expect(pg).to_have_url(re.compile(r"/app/mistakes$"))
    expect(pg.get_by_role("heading", level=1)).to_have_text("Mistake library")
    no_errors(pg, allow=("status of 401",))                         # the wrong password, on purpose


def test_a_new_tab_restores_the_session_and_sign_out_ends_it(live_server, page_for, browser):
    acc = onboarded(live_server)
    ctx = browser.new_context(viewport={"width": 1280, "height": 800})
    try:
        pg = ctx.new_page()
        sign_in(pg, live_server, acc)
        expect(pg.get_by_role("heading", level=1)).to_contain_text("Asha")
        tab = ctx.new_page()                                        # no access token in this tab's sessionStorage
        tab.goto(live_server + "/app/practice")
        expect(tab.get_by_role("button", name="Start a smart set")).to_be_visible()
        tab.goto(live_server + "/app/settings")
        tab.get_by_role("button", name="Sign out", exact=True).click()
        expect(tab).to_have_url(re.compile(r"/$"))
        tab.goto(live_server + "/app")
        expect(tab).to_have_url(re.compile(r"/signin"))
    finally:
        ctx.close()


def test_a_page_that_does_not_exist_says_so(live_server, page):
    acc = onboarded(live_server)
    sign_in(page, live_server, acc, route="/app/no-such-page")
    expect(page.get_by_text(re.compile("doesn.t exist", re.I)).first).to_be_visible()


# ------------------------------------------------------------------ the core loop
def test_wrong_answer_leads_to_the_step_by_step_solver_which_finds_the_line(live_server, page_for):
    acc = onboarded(live_server)
    pg = page_for(1280)
    sign_in(pg, live_server, acc, route="/app/practice")
    pg.get_by_role("button", name="Start a smart set").click()
    expect(pg).to_have_url(re.compile(r"/app/practice/s/"))
    answer_wrong_until_solver_offered(pg).click()
    expect(pg).to_have_url(re.compile(r"/app/solve/sat_math/"))
    expect(pg.get_by_role("heading", level=1)).to_have_text("Solve it step by step")
    pg.get_by_role("textbox", name="Your working, one step per line").fill("x = 1\nx + 1 = 3")
    pg.get_by_role("button", name="Check my steps").click()
    # the question is picked adaptively, so "x = 1" may already be wrong for it: line 1 or line 2 is marked
    expect(pg.locator(".gutter .bad")).to_have_text(re.compile(r"^\s*[12]\s*$"))
    expect(pg.get_by_text(re.compile(r"Line [12]")).first).to_be_visible()
    pg.get_by_role("button", name="Hint").click()
    expect(pg.get_by_text("Hint 1")).to_be_visible()
    pg.get_by_role("button", name="Show solution").click()
    pg.locator(".modal").get_by_role("button").last.click()
    expect(pg.get_by_role("button", name="Practise this skill")).to_be_visible()
    no_errors(pg)


def test_mistakes_page_lists_patterns_and_the_fix_loop_opens(live_server, page_for):
    acc = onboarded(live_server)
    pg = page_for(1280)
    sign_in(pg, live_server, acc, route="/app/practice")
    pg.get_by_role("button", name="Start a smart set").click()
    answer_wrong_until_solver_offered(pg)
    pg.goto(live_server + "/app/mistakes")
    expect(pg.get_by_role("heading", level=1)).to_have_text("Mistake library")
    expect(pg.get_by_role("button", name=re.compile(r"^To fix \d+"))).to_have_attribute("aria-pressed", "true")
    expect(pg.locator(".lib-card").first).to_contain_text("Found in")
    expect(pg.get_by_role("heading", name="By kind of mistake")).to_be_visible()
    text = pg.locator("main").inner_text()
    assert "null" not in text and "undefined" not in text
    pg.goto(live_server + "/app/plan")
    expect(pg.get_by_role("heading", name="What to work on, and why")).to_be_visible()
    expect(pg.locator(".focus").filter(has_text="open mistake").first).to_be_visible()
    pg.goto(live_server + "/app/mistakes")
    pg.get_by_role("link", name="Beat it").first.click()
    expect(pg).to_have_url(re.compile(r"/app/mistakes/mk_"))
    expect(pg.get_by_role("button", name="Check answer")).to_be_visible()
    no_errors(pg)


def test_mock_runs_with_a_timer_and_hands_over_to_the_next_module(live_server, page_for):
    acc = onboarded(live_server)
    pg = page_for(1280)
    sign_in(pg, live_server, acc, route="/app/mocks")
    expect(pg.locator("#extra option:checked")).to_have_text("Standard time")
    pg.get_by_role("button", name="Start the mock").click()
    pg.locator(".modal").get_by_role("button", name="Start now").click()
    expect(pg).to_have_url(re.compile(r"/app/mocks/mx_"))
    expect(pg.get_by_role("timer")).to_have_text(re.compile(r"^\d\d:\d\d$"))
    pg.get_by_role("button", name="Calculator").first.click()
    expect(pg.get_by_text("Calculator").nth(1)).to_be_visible()
    expect(pg.get_by_text(re.compile(r"0 of \d+ answered"))).to_be_visible()     # the question map
    pg.get_by_role("button", name="Flag for review").click()
    expect(pg.get_by_text("Flagged (1)")).to_be_visible()
    pg.get_by_role("button", name="Submit section").first.click()
    review = pg.locator(".review-screen")
    expect(review.get_by_role("heading", name="Before you submit")).to_be_visible()
    review.get_by_role("button", name="1", exact=True).first.click()        # jump back to a question
    expect(pg.get_by_text("Question 1", exact=True)).to_be_visible()
    pg.get_by_role("button", name="Submit section").first.click()
    pg.locator(".review-screen").get_by_role("button", name="Submit section").click()
    expect(pg.get_by_text("Section done. Take a breath.")).to_be_visible()
    expect(pg.get_by_text(re.compile(r"Next: .+section 2 of 2"))).to_be_visible()
    no_errors(pg)


@pytest.mark.parametrize("path", ["/app", "/app/ask", "/app/plan", "/app/practice", "/app/mistakes", "/app/mocks", "/app/settings"])
def test_every_app_page_fits_a_phone(live_server, page_for, path):
    acc = onboarded(live_server)
    pg = page_for(390)
    sign_in(pg, live_server, acc, route=path)
    expect(pg.get_by_role("heading", level=1).first).to_be_visible()
    assert no_horizontal_overflow(pg)
    expect(pg.locator(".tabbar")).to_be_visible()
    no_errors(pg)


# ------------------------------------------------------------------ home hub, find my mistake, study plan
def test_home_is_a_hub_with_a_door_to_every_section(live_server, page_for):
    acc = onboarded(live_server)
    pg = page_for(1280)
    sign_in(pg, live_server, acc)
    doors = pg.get_by_role("navigation", name="Sections")
    for name, path in (("Find my mistake", "/app/ask"), ("Practice", "/app/practice"), ("Mock tests", "/app/mocks"),
                       ("Mistakes", "/app/mistakes"), ("Study plan", "/app/plan")):
        expect(doors.locator(f'a[href="{path}"]').filter(has_text=name)).to_be_visible()
    expect(pg.get_by_text(re.compile(r"\d+ of \d+ questions"))).to_be_visible()      # today's dose, from the plan
    expect(pg.get_by_role("heading", name="Worth the most points")).to_be_visible()
    pg.get_by_role("textbox", name="Your question").fill("If 2x - 6 = 10, what is x?")   # stuck? straight in
    pg.get_by_role("button", name="Next: add my working").click()
    expect(pg).to_have_url(re.compile(r"/app/ask$"))
    expect(pg.get_by_role("textbox", name="Question")).to_have_value("If 2x - 6 = 10, what is x?")
    no_errors(pg)


def test_find_my_mistake_flags_the_line_and_the_student_fixes_it(live_server, page_for):
    acc = onboarded(live_server)
    pg = page_for(1280)
    sign_in(pg, live_server, acc, route="/app/ask")
    expect(pg.get_by_role("heading", level=1)).to_have_text("Find my mistake")
    pg.get_by_role("button", name="Find my mistake").click()                    # nothing to check yet: says so
    expect(pg.get_by_text("Add the question first", exact=False)).to_be_visible()
    pg.get_by_role("button", name="Try an example").click()
    expect(pg.get_by_role("textbox", name="Your working, one step per line")).to_have_value(re.compile(r"3x = 20 \+ 5"))
    pg.get_by_role("button", name="Find my mistake").click()
    expect(pg.get_by_text("Line 2 is where it goes wrong.")).to_be_visible(timeout=30000)
    expect(pg.locator(".wl li.bad .ln")).to_have_text("2")
    pg.get_by_role("button", name=re.compile("^1 Hint")).click()                # help opens one rung at a time
    expect(pg.locator(".rung.open")).to_have_count(1)
    pg.get_by_role("textbox", name="Rewrite from line 2").fill("3x = 20 - 5\nx = 5")
    pg.get_by_role("button", name="Check again").click()
    expect(pg.get_by_text("Every line holds up.")).to_be_visible(timeout=30000)
    expect(pg.get_by_text("Attempt 2")).to_be_visible()
    pg.reload()                                                                  # the work survives a refresh
    expect(pg.get_by_text("Every line holds up.")).to_be_visible()
    expect(pg.get_by_role("button", name=re.compile("Practise Linear equations"))).to_be_visible()
    pg.get_by_role("button", name="New question").click()
    expect(pg.get_by_role("button", name="Try an example")).to_be_visible()
    no_errors(pg)


def test_study_plan_sizes_the_day_from_the_test_date(live_server, page_for):
    acc = onboarded(live_server)
    call(live_server, acc["token"], "PUT", "/v1/goals",
         {"exam": "sat", "target": 700, "test_date": time.strftime("%Y-%m-%d", time.localtime(time.time() + 40 * 86400)),
          "hours_per_week": 6})
    pg = page_for(1280)
    sign_in(pg, live_server, acc, route="/app/plan")
    expect(pg.get_by_role("heading", level=1)).to_have_text("Study plan")
    expect(pg.locator("main")).to_contain_text(re.compile(r"(39|40) days"))
    expect(pg.get_by_text("questions a day", exact=False).first).to_be_visible()
    pg.get_by_label("Daily study time").fill("22:30")
    with pg.expect_download() as dl:
        pg.get_by_role("link", name="Add to calendar").click()
    ics = open(dl.value.path(), encoding="utf-8").read()
    assert "BEGIN:VCALENDAR" in ics and "T223000" in ics
    no_errors(pg)


# ------------------------------------------------------------------ Dec 2026 redesign: next up, the writing pad, the landing story
def test_home_leads_with_one_next_step(live_server, page_for):
    acc = onboarded(live_server)
    pg = page_for(1280)
    sign_in(pg, live_server, acc)
    card = pg.get_by_role("region", name="Next up")
    expect(card).to_be_visible()
    expect(card.locator(".btn-mark")).to_have_count(1)                   # exactly one thing to press
    expect(card.get_by_role("link", name="See the whole plan")).to_have_attribute("href", "/app/plan")
    no_errors(pg)


def _scribble(pg, canvas):
    box = canvas.bounding_box()
    x0, y0 = box["x"] + 40, box["y"] + 50
    for stroke in ([(0, 0), (30, 40)], [(30, 0), (0, 40)], [(60, 12), (95, 12)], [(60, 28), (95, 28)]):
        pg.mouse.move(x0 + stroke[0][0], y0 + stroke[0][1]); pg.mouse.down()
        for dx, dy in stroke[1:]:
            pg.mouse.move(x0 + dx, y0 + dy, steps=4)
        pg.mouse.up()


def test_write_it_pad_adds_a_handwritten_page_to_find_my_mistake(live_server, page_for):
    acc = onboarded(live_server)
    pg = page_for(1280)
    sign_in(pg, live_server, acc, route="/app/ask")
    pg.get_by_role("button", name="Write it").click()
    _scribble(pg, pg.locator(".pad-canvas"))
    pg.get_by_role("button", name="Undo").click()
    pg.get_by_role("button", name="Redo").click()
    pg.get_by_role("button", name="Add this page").click()
    expect(pg.locator(".thumb.written")).to_have_count(1)
    expect(pg.locator(".pad-overlay")).to_have_count(0)
    no_errors(pg)


def test_landing_page_sells_the_loop_and_shows_the_prices(live_server, page_for):
    pg = page_for(1280)
    pg.goto(live_server + "/")
    for anchor in ("#how", "#snap", "#mocks", "#library", "#try", "#exams", "#pricing", "#faq"):
        expect(pg.locator(anchor)).to_have_count(1)
    pg.locator("#pricing").scroll_into_view_if_needed()
    expect(pg.locator("#pricing").get_by_role("link", name="Start free")).to_have_attribute("href", "/signup")
    expect(pg.locator("#pricing .amt").first).to_have_text(re.compile(r"^(₹|\$)0$"))
    pg.locator("#try").scroll_into_view_if_needed()
    pg.locator(".demo-line").nth(1).click()                              # the recorded demo still answers
    expect(pg.locator(".demo-result")).to_be_visible()
    no_errors(pg)
