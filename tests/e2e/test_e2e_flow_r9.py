"""Round 9 flow fixes: one-tap skip of date and hours, a mock that resumes at the first unanswered question, a safe way
out of the section-break screen, and the email-verification sign-up walked end to end in the browser."""
import re
import time

import pytest

from conftest import new_account, sign_in

pytestmark = pytest.mark.e2e


def _answer_all_but_last(page, n):
    for _ in range(n):
        if page.query_selector("#ans"):
            page.fill("#ans", "3")
        else:
            page.click(".choice >> nth=0")
        page.click("#next")
        page.wait_for_timeout(250)


def test_mock_refresh_resumes_at_the_next_unanswered_question(live_server, page_for):
    page = page_for(width=360, height=740)
    sign_in(page, live_server, new_account(live_server), route="#mocks")
    page.click("#go")
    page.wait_for_selector("#tm")
    _answer_all_but_last(page, 3)
    page.reload()
    page.wait_for_selector("#tm")
    assert page.inner_text(".qnum") == "Question 4"


def test_break_screen_can_be_left_and_resumed(live_server, page_for):
    page = page_for(width=360, height=740)
    sign_in(page, live_server, new_account(live_server), route="#mocks")
    page.click("#go")
    page.wait_for_selector("#tm")
    for _ in range(40):
        if page.query_selector("#ans"):
            page.fill("#ans", "3")
        elif page.query_selector(".choice"):
            page.click(".choice >> nth=0")
        lab = page.inner_text("#next")
        page.click("#next")
        page.wait_for_timeout(200)
        if lab.startswith("Check") or lab.startswith("Submit"):
            break
    page.click("text=Submit section")
    page.click("#modal-root >> text=Submit section")
    page.wait_for_selector("#startnext")
    assert page.locator("main, [role=main]").count() == 1
    page.click("#breakleave")
    page.wait_for_url("**/#mocks")
    page.wait_for_selector("main h1")
    assert page.inner_text("main h1") == "Mock exams"
    page.reload()                                         # the exam is still on its break, nothing was lost or started
    page.wait_for_selector("main h1")
    assert page.inner_text("main h1") == "Mock exams"


def test_skip_date_and_hours_is_one_tap_to_the_plan(live_server, page_for):
    page = page_for(width=360, height=740)
    page.goto(live_server + "/#auth")
    page.wait_for_selector("#f")
    page.fill("#name", "Asha")
    page.fill("#email", f"skip{int(time.time() * 1000)}@example.test")
    page.fill("#pw", "longpass1")
    page.fill("#by", "1998")
    page.check("#tos")
    page.click("#go")
    page.wait_for_selector("input[name=fam]")
    page.check("input[name=fam][value=sat]")
    page.click("#wnext")
    page.wait_for_selector("#wt")                          # S1: target, date and hours on one screen
    assert page.locator("#wd").count() == 1 and page.locator("#wh").count() == 1
    assert page.inner_text("#wskipq") == "Skip and build my plan"
    page.click("#wskipq")
    page.wait_for_selector("#wdiag")                       # straight to the plan with the defaults
    assert "6 hours" in page.inner_text("main")


def test_email_verification_signup_in_the_browser(live_server, server_app, page_for, monkeypatch):
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", "verify")
    page = page_for(width=360, height=740)
    email = f"ver{int(time.time() * 1000)}@example.test"
    page.goto(live_server + "/#auth")
    page.wait_for_selector("#f")
    page.fill("#name", "Asha")
    page.fill("#email", email)
    page.fill("#pw", "longpass1")
    page.fill("#by", "1998")
    page.check("#tos")
    page.click("#go")
    page.wait_for_selector("text=/check your email/i")
    assert not page.evaluate("localStorage.getItem('pz_token')")           # not signed in until the link is opened
    sent = len([m for m in server_app.state.mailer.outbox if m.get("kind") == "verify_signup" and m.get("to") == email])
    page.click("#resend")                                                  # S1: send the link again
    page.wait_for_function("() => /Sent again/.test(document.querySelector('#resent').textContent)")
    assert len([m for m in server_app.state.mailer.outbox
                if m.get("kind") == "verify_signup" and m.get("to") == email]) == sent + 1
    mail = [m for m in server_app.state.mailer.outbox if m.get("kind") == "verify_signup" and m.get("to") == email][-1]
    link = re.search(r"#verify/([\w\-\.]+)", mail["body"]).group(1)
    other = page.context.new_page()                                        # S1: the link opens in a NEW tab
    other.goto(live_server + "/#verify/" + link)
    other.wait_for_selector("input[name=fam]", timeout=15000)              # the new tab starts setup, not Today
    page.wait_for_selector("input[name=fam]", timeout=15000)               # and the waiting tab follows it
    assert page.evaluate("localStorage.getItem('pz_token')")
    # an old or invalid link says so in words and offers a way on
    page2 = page_for(width=360, height=740)
    page2.goto(live_server + "/#verify/not-a-real-link")
    page2.wait_for_selector("main")
    page2.wait_for_timeout(1500)
    txt = page2.inner_text("main").lower()
    assert "link" in txt and "traceback" not in txt
    assert page2.locator("main a, main button").count() >= 1


def test_data_download_and_erase_in_settings(live_server, page_for):
    import json as _json
    page = page_for(width=360, height=740)
    acct = new_account(live_server)
    sign_in(page, live_server, acct, route="#settings")
    page.wait_for_load_state("networkidle")
    page.wait_for_selector("#exp")
    with page.expect_download() as dl:
        page.click("#exp")
    data = _json.loads(open(dl.value.path()).read())
    assert acct["email"] in _json.dumps(data)
    assert page.locator("#wa-h").count() == 1                      # the WhatsApp verify panel is on the page, labelled
    page.click("#erase")
    page.wait_for_selector("#delpw")
    page.fill("#delpw", "longpass1")
    page.fill("#delconf", "nope")
    page.click("#modal-root >> text=Erase everything")
    assert "ERASE MY DATA" in page.inner_text("#modal-root")       # a wrong confirmation is explained, nothing erased
    page.fill("#delconf", "ERASE MY DATA")
    page.click("#modal-root >> text=Erase everything")
    page.wait_for_url("**/#auth")
    assert not page.evaluate("localStorage.getItem('pz_token')")
    import urllib.error
    import urllib.request
    req = urllib.request.Request(live_server + "/v1/me", headers={"Authorization": "Bearer " + acct["token"]})
    with pytest.raises(urllib.error.HTTPError):
        urllib.request.urlopen(req)
