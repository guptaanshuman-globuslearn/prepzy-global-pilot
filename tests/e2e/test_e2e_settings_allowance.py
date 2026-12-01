"""Settings shows the AI allowance (v0.19): what is left today and this month with the reset times, the
"AI is paused" state, and one line on what happens when it runs out (Prepzy gives the checked answer
without AI). It is the same `budget` block of GET /v1/assistant/status, and the same rendering, as the
Ask Prepzy panel. Checked at 360 and 1280 px, light and dark."""

import os
import re

import pytest

from conftest import call, new_account, no_horizontal_overflow, sign_in

pytestmark = pytest.mark.e2e


def open_settings(pg, live_server, acct):
    sign_in(pg, live_server, acct, route="#settings")
    pg.wait_for_load_state("networkidle")                 # the first /v1/platform answer may redraw the screen once
    pg.wait_for_selector("#aiallow")
    return pg.locator("#aiallow")


def fits(pg, panel):
    assert no_horizontal_overflow(pg), pg.viewport_size
    box, width = panel.bounding_box(), pg.viewport_size["width"]
    assert box["x"] >= 0 and box["x"] + box["width"] <= width + 1, (box, width)
    assert panel.evaluate("(el) => el.scrollWidth <= el.clientWidth + 1")


@pytest.mark.parametrize("width,dark", [(360, False), (1280, True)])
def test_settings_shows_what_is_left_and_when_it_resets(live_server, page_for, fake_llm, width, dark):
    acct = new_account(live_server)
    status = call(live_server, acct["token"], "GET", "/v1/assistant/status")
    budget = status["budget"]
    assert status["ai_configured"] and budget["daily_remaining"] == budget["daily_tokens"] and not budget["paused"]
    page = page_for(width, 800, dark)
    panel = open_settings(page, live_server, acct)
    # a named region with a heading, so a screen reader can find it; no information is in a tooltip or a bar only
    assert page.get_by_role("region", name="AI allowance").count() == 1
    assert panel.get_by_role("heading", name="AI allowance").is_visible()
    assert panel.get_attribute("data-state") == "ok"
    line = page.locator("#setbudget")
    assert line.get_attribute("data-daily") == "100" and line.get_attribute("data-monthly") == "100"
    assert line.get_attribute("data-paused") == "false"
    text = re.sub(r"\s+", " ", line.inner_text())
    assert "AI allowance left:" in text and "100% today" in text and "100% this month" in text
    assert line.locator(".bar").count() == 2 and line.locator(".bar[aria-hidden=true]").count() == 2
    resets = page.inner_text("#setbudget-resets")
    assert re.search(r"Today's allowance resets at \d{1,2}[:.]\d{2}.* your time \(midnight UTC\)\.", resets), resets
    month_day = page.evaluate("(v) => new Date(v).toLocaleDateString([], {day: 'numeric', month: 'long', year: 'numeric'})",
                              budget["monthly_resets_at"])
    assert f"This month's resets on {month_day}." in resets
    assert "Prepzy gives the checked answer without AI" in page.inner_text("#setbudget-out")
    assert page.locator("#setbudget-paused").count() == 0
    fits(page, panel)

    # the Ask Prepzy panel shows the same numbers (one rendering for both)
    page.wait_for_selector("#askfab:not([hidden])")
    page.click("#askfab")
    page.wait_for_selector("#askbudget:not([hidden])")
    assert page.get_attribute("#askbudget", "data-daily") == page.get_attribute("#setbudget", "data-daily")
    assert page.get_attribute("#askbudget", "data-monthly") == page.get_attribute("#setbudget", "data-monthly")
    page.click("#askclose")
    assert not page.errors, page.errors


def test_settings_follows_the_allowance_as_it_is_used(live_server, page, fake_llm):
    acct = new_account(live_server)
    sign_in(page, live_server, acct)
    page.wait_for_selector("#askfab:not([hidden])")
    page.click("#askfab")
    page.wait_for_selector("#askpanel:not([hidden])")
    page.fill("#askin", "How do I get faster at ratios?")
    page.press("#askin", "Enter")
    page.wait_for_function("() => +document.querySelector('#askbudget').dataset.daily < 100")
    left = call(live_server, acct["token"], "GET", "/v1/assistant/status")["budget"]
    assert 0 < left["daily_remaining"] < left["daily_tokens"]
    page.wait_for_function("() => document.querySelector('#askform').dataset.state === 'idle'", timeout=20000)
    page.click("#askclose")
    page.goto(live_server + "/#settings")
    page.wait_for_selector("#setbudget")
    daily = int(page.get_attribute("#setbudget", "data-daily"))
    assert daily == left["daily_remaining"] * 100 // left["daily_tokens"] and daily < 100
    assert f"{daily}% today" in re.sub(r"\s+", " ", page.inner_text("#setbudget"))
    # today's allowance used up: 0% today with a low bar, and the line says when it comes back
    os.environ["PREPZY_AI_TOKENS_DAILY_FREE"] = "100"
    page.reload()
    page.wait_for_selector("#setbudget")
    assert page.get_attribute("#setbudget", "data-daily") == "0"
    text = re.sub(r"\s+", " ", page.inner_text("#setbudget"))
    assert "0% today" in text and "Today's resets at midnight UTC." in text
    assert page.locator("#setbudget .bar.low").count() == 1
    assert "Prepzy gives the checked answer without AI" in page.inner_text("#setbudget-out")
    assert no_horizontal_overflow(page) and not page.errors, page.errors


@pytest.mark.parametrize("width,dark", [(360, True), (1280, False)])
def test_settings_says_when_ai_is_paused(live_server, page_for, fake_llm, width, dark):
    acct = new_account(live_server)
    os.environ["PREPZY_AI_DAILY_CAP_USD"] = "0"                # a global spend cap is reached: AI paused for all
    assert call(live_server, acct["token"], "GET", "/v1/assistant/status")["budget"]["paused"] is True
    page = page_for(width, 800, dark)
    panel = open_settings(page, live_server, acct)
    assert panel.get_attribute("data-state") == "paused"
    line = page.locator("#setbudget")
    assert line.get_attribute("data-paused") == "true"
    text = re.sub(r"\s+", " ", line.inner_text())
    assert "AI is paused for everyone for a while." in text
    assert "Your allowance is kept: 100% of today's and 100% of this month's." in text
    note = page.locator("#setbudget-paused")
    assert note.get_attribute("role") == "status"
    assert "Prepzy gives the checked answer without AI" in note.inner_text()
    assert "resets at" in page.inner_text("#setbudget-resets")
    assert "When the allowance runs out, Prepzy gives the checked answer without AI" in page.inner_text("#setbudget-out")
    fits(page, panel)
    # the text is readable in this theme: it is not the same colour as the panel behind it
    fg, bg = page.evaluate("""() => { const p = document.querySelector('#setbudget b'), s = document.querySelector('#aiallow');
        return [getComputedStyle(p).color, getComputedStyle(s).backgroundColor]; }""")
    assert fg != bg
    # the rest of Settings is still there and usable from the keyboard
    page.focus("#mkt")
    assert page.evaluate("document.activeElement.id") == "mkt"
    assert not page.errors, page.errors
    del os.environ["PREPZY_AI_DAILY_CAP_USD"]
    page.reload()
    page.wait_for_selector("#aiallow[data-state=ok]")
    assert page.locator("#setbudget-paused").count() == 0
