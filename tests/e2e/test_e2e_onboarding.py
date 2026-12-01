"""First-run journey in a real browser (v0.19): sign up, exam, goal on the exam's own score scale, plan, the
"find your top 5 mistakes" diagnostic (one continuous baseline of 12 questions, a provisional first look after question 5), the first mistake and its fix drill, then free or a pass in the student's currency and the
start of checkout. Also: changing the exam in Settings carries through Today, My plan and Practice."""

import re
import time

import pytest

from conftest import call, new_account, no_horizontal_overflow, sign_in

pytestmark = pytest.mark.e2e


def sign_up(pg, live_server, *, country="US", birth_year="1998"):
    pg.goto(live_server + "/#auth")
    pg.wait_for_selector("#f")
    email = f"onb{int(time.time() * 1000)}@example.test"
    pg.fill("#name", "Asha Rao")
    pg.fill("#email", email)
    pg.fill("#pw", "longpass1")
    pg.fill("#by", birth_year)
    pg.select_option("#ct", country)
    pg.check("#tos")                                                         # round 3: Terms and Privacy box
    pg.click("#go")
    pg.wait_for_selector("input[name=fam]")                                  # a new account lands on setup, not Today
    return email


def choose_exam(pg, fam, mod=None):
    assert pg.locator("input[name=fam]").count() == 7                        # SAT ACT GRE GMAT LSAT IELTS TOEFL
    pg.check(f"input[name=fam][value={fam}]")
    if mod:
        pg.wait_for_selector("#modset:not([hidden])")
        pg.check(f"input[name=mod][value={mod}]")
    else:
        assert pg.locator("#modset").is_hidden()
    pg.click("#wnext")
    pg.wait_for_selector("#why")                                             # the first goal screen, with its "why we ask"


def answer_wrong(pg):
    """Answer the question on screen with something that cannot be right; returns the feedback text."""
    pg.wait_for_selector("#check")
    if pg.locator(".choice").count():
        pg.locator(".choice").last.click()
    for i in range(pg.locator("#main input:not([type=radio]):not([type=checkbox]):not([type=hidden])").count()):
        pg.locator("#main input:not([type=radio]):not([type=checkbox]):not([type=hidden])").nth(i).fill("-98765")
    pg.click("#check")
    pg.wait_for_selector("#nx")
    return pg.inner_text("#fb")


def run_diagnostic(pg):
    """Round 5 A1: the one diagnostic is ten questions; after the fifth the student can see what was found. Answers five
    wrong, stops there and lands on the result. Returns the fix-drill link ("#fix/<id>") of the first wrong answer that
    offered one."""
    pg.click("#wdiag")
    drill = None
    for i in range(5):
        pg.wait_for_selector("#check")
        assert f"Question {i + 1} of 12" in pg.inner_text("#main")
        fb = answer_wrong(pg)
        if "Not this time" in fb and drill is None and pg.locator("#fixnow").count() == 1:
            drill = pg.get_attribute("#fixnow", "href")
        if i < 4:
            pg.click("#nx")
    pg.wait_for_selector("#diagstop")                                        # the first insight, within 5 questions
    assert "provisional" in pg.inner_text("#fb").lower() or "so far" in pg.inner_text("#fb").lower()
    pg.click("#diagstop")
    return drill


CASES = [
    # family, IELTS test, country, bad target, its message, good target, label, section, currency sign, provider
    ("sat", None, "US", "1305", "steps of 10", "1350", "SAT", "SAT Math", "$14", "Stripe"),
    ("gre", None, "IN", "400", "between 260 and 340", "320", "GRE", "GRE Quantitative", "₹699", "Razorpay"),
    ("ielts", "general", "GB", None, None, None, "IELTS General Training", "IELTS Academic & General", "$14", "Stripe"),
]


@pytest.mark.parametrize("fam,mod,country,bad,bad_msg,good,label,section,price,provider", CASES,
                         ids=[c[0] for c in CASES])
def test_new_student_from_sign_up_to_checkout(live_server, page, payments, fam, mod, country, bad, bad_msg, good,
                                              label, section, price, provider):
    pg = page
    sign_up(pg, live_server, country=country)
    choose_exam(pg, fam, mod)
    assert f"Your {label} target score" in pg.inner_text("h1") or pg.locator("#wd").count() == 1

    # S1 (freeze brief): target, date and weekly time on ONE screen with its "why we ask"; every field is optional
    assert "why we ask" in pg.inner_text("#main").lower()
    assert pg.locator("#wd").count() == 1 and pg.locator("#wh").count() == 1
    if bad is not None:
        assert pg.get_attribute("#wt", "min") and pg.get_attribute("#wt", "max")
        pg.fill("#wt", bad)
        pg.click("#wnext")
        pg.wait_for_function("() => document.querySelector('#werr').textContent.length > 0")
        assert bad_msg in pg.inner_text("#werr")
        pg.fill("#wt", good)
    else:
        assert pg.locator("#wt").count() == 0                                # no band target: date and time only
    pg.fill("#wd", "2020-01-01")                                             # a past test date is refused in words
    pg.click("#wnext")
    pg.wait_for_function("() => /after today/.test(document.querySelector('#werr').textContent)")
    pg.evaluate("document.querySelector('#wd').value = dayPlus(70)")
    pg.click("[data-hours='10']")
    pg.click("#wnext")

    # the plan
    pg.wait_for_selector("#wdiag")
    plan = pg.inner_text("#main")
    # 70 days ahead in the browser's time zone; the server counts in UTC, so near midnight it can read 71
    assert "Your plan is ready" in plan and "10 hours" in plan and ("(70 days)" in plan or "(71 days)" in plan) \
        and "Week 1" in plan
    assert (f"Target {good}" in plan) if good else (f"{label} practice" in plan)
    assert section in plan                                                   # the baseline names its section
    assert no_horizontal_overflow(pg)

    # first practice, first mistake, fix drill
    drill = run_diagnostic(pg)
    if fam != "ielts":
        assert drill and drill.startswith("#fix/"), "a wrong maths answer must offer its fix drill"
        pg.wait_for_selector('a.btn[href="#welcome/pass"]')                  # the result carries setup on
        assert "Your baseline" in pg.inner_text("#main")
        pg.goto(live_server + "/" + drill)                                   # "Fix this mistake now"
        pg.wait_for_selector("#go")
        assert "Fix my mistakes" in pg.inner_text("#main") and "fresh question" in pg.inner_text("#main").lower()
        if pg.locator(".choice").count():
            pg.locator(".choice").first.click()
        for i in range(pg.locator("#main input:not([type=radio]):not([type=checkbox]):not([type=hidden])").count()):
            pg.locator("#main input:not([type=radio]):not([type=checkbox]):not([type=hidden])").nth(i).fill("1")
        pg.click("#go")
        pg.wait_for_selector('#fb a[href="#welcome/pass"]')                  # the drill leads on, never a dead end
        assert "That is the loop" in pg.inner_text("#fb")
        pg.click('#fb a[href="#welcome/pass"]')
    else:
        # IELTS has no generated twin questions: no button that would lead nowhere; the summary carries on, and the
        # mistake's own page offers practice on the skill instead of an empty screen
        assert not drill and pg.locator("#talk").count() == 0                # the tutor does not take IELTS either
        pg.wait_for_selector('a.btn[href="#welcome/pass"]')
        assert "Your baseline" in pg.inner_text("#main")
        mid = pg.evaluate("api('/v1/learning/mistakes?cartridge=ielts_english').then((r) => (r.mistakes || r.items || [])[0]?.id || null)")
        if mid:
            pg.goto(live_server + f"/#fix/{mid}")
            pg.wait_for_selector("#fixnone")
            assert pg.locator("#fixskill").count() == 1 and pg.locator('#fixnone a[href="#welcome/pass"]').count() == 1
        pg.goto(live_server + "/#welcome/pass")

    # free or a pass, in the student's currency
    pg.wait_for_selector("#wfree")
    passes = pg.inner_text("#main")
    cur = "INR" if country == "IN" else "USD"
    assert price in passes and f"Prices in {cur}" in passes and provider in passes
    assert "1-month prep pass" in passes and "3-month prep pass" in passes and "Keep going free" in passes
    assert no_horizontal_overflow(pg)

    # checkout starts with the right plan, currency and provider
    if provider == "Razorpay":
        pg.route("https://checkout.razorpay.com/**", lambda route: route.fulfill(
            content_type="application/javascript",
            body="window.Razorpay=function(o){window.__rzp=o;this.open=function(){window.__rzpOpen=true}}"))
        pg.click("[data-plan=pass_month]")
        pg.wait_for_function("() => window.__rzpOpen === true")
        opts = pg.evaluate("({key: __rzp.key, order_id: __rzp.order_id, amount: __rzp.amount, currency: __rzp.currency})")
        assert opts == {"key": "rzp_test_e2e", "order_id": "order_e2e123", "amount": 69900, "currency": "INR"}
        assert payments.requests[-1]["json"]["amount"] == 69900
    else:
        pg.click("[data-plan=pass_month]")
        pg.wait_for_url("**/healthz?stripe_checkout=cs_test_e2e")            # handed over to the provider's page
        sent = payments.requests[-1]["data"]
        assert sent["line_items[0][price_data][currency]"] == "usd"
        assert sent["line_items[0][price_data][unit_amount]"] == "1400"
        assert sent["success_url"].endswith("/#paid") and sent["cancel_url"].endswith("/#plans")
    assert not [e for e in pg.errors if "favicon" not in e], pg.errors


def test_without_payment_keys_onboarding_offers_no_purchase_action(live_server, page):
    # one pricing decision (/v1/upgrade/decision): when payment is unavailable no buy button is drawn at all
    acct = new_account(live_server)
    sign_in(page, live_server, acct, route="#welcome/pass")
    page.wait_for_selector("#wfree")
    assert page.locator("[data-plan]").count() == 0
    txt = page.inner_text("#main")
    assert "Payment is not open for your region yet" in txt and "Keep going free" in txt
    assert "Not available yet" in txt


def test_keep_going_free_finishes_setup_and_today_has_no_setup_card(live_server, page):
    acct = new_account(live_server)
    call(live_server, acct["token"], "PUT", "/v1/goals", {"exam": "act", "target": 30, "hours_per_week": 5})
    sign_in(page, live_server, acct, exam="act_math", tour_seen=True, route="#welcome/pass")
    page.wait_for_selector("#wfree")
    page.click("#wfree")
    page.wait_for_selector(".home-head")
    assert "Finish setting up" not in page.inner_text("#main") and "setup step" not in page.inner_text("#main")


def test_changing_the_exam_in_settings_carries_through(live_server, page):
    acct = new_account(live_server)
    call(live_server, acct["token"], "PUT", "/v1/goals", {"exam": "sat", "target": 1400, "hours_per_week": 6})
    call(live_server, acct["token"], "PATCH", "/v1/me", {"exam": "sat"})
    sign_in(page, live_server, acct, exam="sat_math", route="#settings")
    page.wait_for_selector("#exf")
    assert page.input_value("#exf") == "sat"
    page.select_option("#exf", "gre")
    assert [o.inner_text() for o in page.locator("#exs option").all()] == ["GRE Quantitative", "GRE Verbal Reasoning"]
    page.select_option("#exs", "gre_verbal")
    page.click("#ex button")
    page.wait_for_selector(".toast")
    assert "Exam saved: GRE" in page.inner_text(".toast")
    me = call(live_server, acct["token"], "GET", "/v1/me")
    goal = call(live_server, acct["token"], "GET", "/v1/goals")["goal"]
    assert me["exam"] == "gre" and goal["exam"] == "gre" and goal["target"] is None      # 1400 is not a GRE score
    page.goto(live_server + "/#home")
    page.wait_for_selector(".home-head")
    assert page.input_value("#exam") == "gre_verbal"
    page.goto(live_server + "/#plan")
    page.wait_for_selector("#gx", state="attached")                           # the goal form (folded once a goal exists)
    assert page.input_value("#gx") == "gre" and re.search(r"260 to 340", page.text_content("#gthint"))
    assert "GRE" in page.inner_text("#main")
    page.goto(live_server + "/#practice")
    page.wait_for_selector("#exam")
    assert page.input_value("#exam") == "gre_verbal"
    # IELTS General Training is remembered as its own choice
    page.goto(live_server + "/#settings")
    page.wait_for_selector("#exf")
    page.select_option("#exf", "ielts")
    page.select_option("#exm", "general")
    page.click("#ex button")
    page.wait_for_function("() => [...document.querySelectorAll('.toast')].some((t) => /IELTS General Training/.test(t.textContent))")
    assert call(live_server, acct["token"], "GET", "/v1/me")["exam"] == "ielts_general"
    assert not page.errors, page.errors
