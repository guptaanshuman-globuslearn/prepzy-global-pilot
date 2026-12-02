"""Backlog section 5 in the browser: History's "Skills and habits" tab (mastery with its range and answer count, pace,
mistake types, input habit) and the Settings panel "What Prepzy remembers" with a confirmed reset, which is offered
only while the memory_reset flag is on. Checked at phone width with no sideways scrolling."""

import pytest

from conftest import call, new_account, no_horizontal_overflow, sign_in

pytestmark = pytest.mark.e2e


def practise(live_server, acct, n=6):
    s = call(live_server, acct["token"], "POST", "/v1/practice/sessions", {"cartridge": "sat_math", "mode": "adaptive"})
    for i in range(n):
        it = call(live_server, acct["token"], "GET", f"/v1/practice/sessions/{s['session_id']}/next")["item"]
        call(live_server, acct["token"], "POST", f"/v1/practice/sessions/{s['session_id']}/answer",
             {"item_id": it["id"], "response": "zzz" if i % 2 else "A", "seconds": 30})


def test_history_shows_skills_with_their_range_and_habits(live_server, page_for):
    acct = new_account(live_server)
    practise(live_server, acct)
    page = page_for(360, 800, False)
    sign_in(page, live_server, acct, route="#memory/skills")
    page.wait_for_selector("#memsk")
    text = page.inner_text("#memsk")
    assert "likely range" in text and " answers" in text and "Pace:" in text
    assert page.locator("#memtypes").is_visible() and page.locator("#memhabit").is_visible()
    assert "score" not in page.inner_text("#memtypes").lower()
    assert no_horizontal_overflow(page)
    assert not page.errors, page.errors


def test_settings_lists_what_is_remembered_and_resets_after_a_confirm(live_server, server_app, page_for):
    acct = new_account(live_server)
    practise(live_server, acct)
    page = page_for(360, 800, False)
    sign_in(page, live_server, acct, route="#settings/memory")
    page.wait_for_selector("#memrem li")
    assert "Kept by a reset" in page.inner_text("#memrem")
    assert page.locator("#memreset").count() == 0                     # the flag is off by default
    flags = server_app.state.cms.extras["feature_flags"]
    flags.update({"memory_reset": {"on": True, "percent": 100}}, "e2e")
    try:
        flags._read_at = 0.0
        page.reload()
        page.wait_for_selector("#memreset")
        page.click("#memreset")
        page.get_by_role("dialog").wait_for()
        page.get_by_role("button", name="Cancel").click()               # nothing happens without the confirm
        assert call(live_server, acct["token"], "GET", "/v1/memory/remembered")["items"][0]["count"] >= 1
        page.click("#memreset")
        page.get_by_role("button", name="Reset memory").click()
        page.wait_for_selector("#memrem >> text=Last reset")
        rem = call(live_server, acct["token"], "GET", "/v1/memory/remembered")
        assert rem["items"][0]["count"] == 0 and rem["last_reset"]
        assert no_horizontal_overflow(page)
    finally:
        flags.update({"memory_reset": {"on": False, "percent": 0}}, "e2e")
        flags._read_at = 0.0
    assert not page.errors, page.errors
