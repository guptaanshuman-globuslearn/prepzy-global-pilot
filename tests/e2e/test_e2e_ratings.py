"""In-app rating prompt in the browser (1 Dec owner request; ratings.py): the light end-of-session prompt can be skipped
or sent, is asked at most once a day, and the quote opt-in is offered to adults unticked."""
from __future__ import annotations

import pytest
from conftest import call, new_account, sign_in

pytestmark = pytest.mark.e2e


def _summary(live_server, acct) -> dict:
    """A finished one-question practice set through the API (the prompt sits on its summary screen)."""
    t = acct["token"]
    sid = call(live_server, t, "POST", "/v1/practice/sessions", {"cartridge": "sat_math", "mode": "adaptive",
                                                                 "length": 1})["session_id"]
    it = call(live_server, t, "GET", f"/v1/practice/sessions/{sid}/next")["item"]
    resp = sorted(it["choices"])[0] if it.get("choices") else "1"
    call(live_server, t, "POST", f"/v1/practice/sessions/{sid}/answer", {"item_id": it["id"], "response": resp})
    return call(live_server, t, "GET", f"/v1/practice/sessions/{sid}/summary")


def _open_summary(page, live_server, acct, summary):
    sign_in(page, live_server, acct, route="#practice")
    page.wait_for_selector("#main")
    page.evaluate("(s) => practiceSummary(s)", summary)


def test_end_of_session_prompt_skip_then_not_asked_again(live_server, server_app, page):
    acct = new_account(live_server)
    summary = _summary(live_server, acct)
    _open_summary(page, live_server, acct, summary)
    page.wait_for_selector("#ratebox")
    assert "How helpful was this?" in page.inner_text("#ratebox")
    assert page.locator("#ratepub").count() == 1 and not page.is_checked("#ratepub")      # opt-in, off by default
    page.click("#rateskip")
    page.wait_for_selector("#ratebox", state="detached")
    row = server_app.state.student_db.one("SELECT rating, screen FROM feedback_ratings WHERE student=?",
                                          (acct["student_id"],))
    assert row["rating"] is None and row["screen"] == "session_end"
    _open_summary(page, live_server, acct, summary)                                     # same day: not asked again
    page.wait_for_selector("#again")
    page.wait_for_timeout(800)
    assert page.locator("#ratebox").count() == 0
    assert not page.errors, page.errors


def test_end_of_session_prompt_submit(live_server, server_app, page):
    acct = new_account(live_server)
    _open_summary(page, live_server, acct, _summary(live_server, acct))
    page.wait_for_selector("#ratebox")
    page.click("#ratego")                                                               # no stars chosen yet
    page.wait_for_selector("#ratemsg p")
    page.locator('#ratebox input[name="rate"][value="4"]').check()
    page.fill("#ratecm", "The fresh question made it click.")
    assert "33 of 500" in page.inner_text("#ratecount")
    page.click("#ratego")
    page.wait_for_selector("#ratebox >> text=Thank you")
    row = server_app.state.student_db.one("SELECT rating, comment, exam FROM feedback_ratings WHERE student=?",
                                          (acct["student_id"],))
    assert (row["rating"], row["comment"], row["exam"]) == (4, "The fresh question made it click.", "sat_math")
    assert server_app.state.student_db.one("SELECT consent FROM feedback_publish_consent WHERE student=?",
                                           (acct["student_id"],)) is None             # not ticked: no consent
    assert not page.errors, page.errors


def test_no_quote_opt_in_for_a_possible_minor(live_server, page):
    acct = new_account(live_server, birth_year=2011, guardian_email="guardian@example.test")
    _open_summary(page, live_server, acct, _summary(live_server, acct))
    page.wait_for_selector("#ratebox")
    assert page.locator("#ratepub").count() == 0
