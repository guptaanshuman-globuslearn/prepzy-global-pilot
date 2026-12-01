"""Ask Prepzy in a real browser (v0.19): progressive streaming, stopping a reply, history after a reload,
offline / provider failure / retry, the timed-section refusal, asking about one question, and the AI
allowance: how much is left, and the "AI is paused, here is the checked answer" state."""

import os
import re

import pytest

from conftest import call, new_account, sign_in

pytestmark = pytest.mark.e2e


def open_chat(pg):
    pg.wait_for_selector("#askfab:not([hidden])")
    pg.click("#askfab")
    pg.wait_for_selector("#askpanel:not([hidden])")
    pg.wait_for_function("() => document.querySelector('#asksrc').textContent !== 'Study coach'")


def send(pg, text):
    pg.fill("#askin", text)
    pg.press("#askin", "Enter")


def wait_idle(pg):
    pg.wait_for_function("() => document.querySelector('#askform').dataset.state === 'idle' && "
                         "!document.querySelector('#asklog .msg.live')", timeout=20000)


def last_bot(pg) -> str:
    return pg.locator("#asklog .msg.bot").last.inner_text()


def test_reply_streams_progressively_and_the_allowance_is_shown(live_server, page, fake_llm):
    acct = new_account(live_server)
    sign_in(page, live_server, acct)
    open_chat(page)
    assert "AI study coach" in page.inner_text("#asksrc") and "replies left today" in page.inner_text("#asksrc")
    budget = page.locator("#askbudget")
    assert budget.is_visible() and "100%" in budget.inner_text() and "this month" in budget.inner_text()
    send(page, "How do I get better at ratios?")
    page.wait_for_selector("#asklog .msg.bot.live .caret")                 # the typewriter is running
    lengths = []
    for _ in range(40):
        lengths.append(page.evaluate("document.querySelector('#asklog .msg.bot:last-child .mdtext').innerText.length"))
        if page.evaluate("document.querySelector('#askform').dataset.state") == "idle":
            break
        page.wait_for_timeout(30)
    assert len(set(lengths)) >= 3 and lengths == sorted(lengths), lengths   # grew in steps, never all at once
    wait_idle(page)
    text = last_bot(page)
    assert text.startswith("Ratios first") and "Multiply each part" in text
    assert page.locator("#asklog .msg.bot strong").first.inner_text() == "Ratios"          # markdown rendered
    assert "From Prepzy" not in text                                        # an AI reply is not labelled as the guide
    page.wait_for_function("() => +document.querySelector('#askbudget').dataset.daily < 100")    # the allowance moved
    assert re.search(r"\d+ AI replies left today", page.inner_text("#asksrc"))
    assert not page.errors, page.errors


def test_stopping_a_reply_keeps_what_was_shown_and_history_survives_a_reload(live_server, page, fake_llm):
    acct = new_account(live_server)
    sign_in(page, live_server, acct)
    open_chat(page)
    send(page, "First question")
    wait_idle(page)
    first = last_bot(page)
    fake_llm.reply = "Second answer. " + "This sentence is long enough to be cut off part way through. " * 60
    send(page, "Second question")
    page.wait_for_selector("#asklog .msg.bot.live .caret")
    page.wait_for_function("() => document.querySelector('#asklog .msg.bot.live .mdtext').innerText.length > 40")
    with page.expect_response(lambda r: "/interrupt" in r.url) as info:
        page.click("#asksend")                                              # the send button is Stop while it streams
    assert info.value.status == 200 and info.value.json()["ok"] is True
    wait_idle(page)
    stopped = last_bot(page)
    assert "You stopped this reply." in stopped and len(stopped) < len(fake_llm.reply) / 2
    page.reload()
    open_chat(page)
    page.wait_for_selector("#asklog .msg.bot")
    bots = page.locator("#asklog .msg.bot")
    assert bots.count() == 2 and page.locator("#asklog .msg.user").count() == 2
    assert bots.nth(0).inner_text().strip() == first.strip()                # the earlier answer is untouched
    assert "You stopped this reply." in bots.nth(1).inner_text()
    kept = bots.nth(1).inner_text().replace("You stopped this reply.", "").strip()
    assert kept and len(kept) < len(fake_llm.reply) / 2                     # the server kept only what was shown
    page.click("#asknew")                                                   # a new chat starts empty
    page.wait_for_selector("#asklog .askempty")
    assert not page.errors, page.errors


def test_stopping_while_thinking_does_not_cut_the_previous_answer(live_server, page, fake_llm):
    acct = new_account(live_server)
    sign_in(page, live_server, acct)
    open_chat(page)
    send(page, "First question")
    wait_idle(page)
    first = last_bot(page)
    fake_llm.delay = 1.5
    send(page, "Second question")
    page.wait_for_selector("#asklog .msg.bot.live .typing")
    page.click("#asksend")                                                  # stop before anything streamed
    wait_idle(page)
    page.wait_for_timeout(1800)                                             # let the server finish the abandoned call
    fake_llm.delay = 0
    page.reload()
    open_chat(page)
    page.wait_for_selector("#asklog .msg.bot")
    assert page.locator("#asklog .msg.bot").first.inner_text().strip() == first.strip()


def test_offline_and_provider_failure_are_explained_and_can_be_retried(live_server, page, fake_llm):
    acct = new_account(live_server)
    sign_in(page, live_server, acct)
    open_chat(page)
    page.context.set_offline(True)
    send(page, "Are you there?")
    page.wait_for_selector("#asklog [data-askretry]")
    assert "You are offline" in last_bot(page)
    assert page.locator("#asklog .msg.user").count() == 1                   # the question is kept on screen
    page.context.set_offline(False)
    page.click("#asklog [data-askretry]")
    wait_idle(page)
    assert last_bot(page).startswith("Ratios first") and page.locator("#asklog .msg.user").count() == 1
    # the model is down: the student still gets an answer, from Prepzy's own material, and is told why
    fake_llm.fail = True
    send(page, "What should I do today?")
    wait_idle(page)
    assert "not the AI coach" in last_bot(page)
    assert page.get_attribute("#asknote", "data-reason") == "error" and "could not be reached" in page.inner_text("#asknote")
    fake_llm.fail = False
    send(page, "And now?")
    wait_idle(page)
    assert last_bot(page).startswith("Ratios first") and page.locator("#asknote").is_hidden()


def test_ai_paused_and_budget_used_show_the_checked_answer_state(live_server, page, fake_llm):
    acct = new_account(live_server)
    sign_in(page, live_server, acct)
    os.environ["PREPZY_AI_DAILY_CAP_USD"] = "0"                             # a global spend cap is reached
    open_chat(page)
    assert "AI paused" in page.inner_text("#asksrc")
    assert page.get_attribute("#asknote", "data-reason") == "paused" and "checked answer" in page.inner_text("#asknote")
    assert "AI is paused" in page.inner_text("#askbudget")
    send(page, "What should I do today?")
    wait_idle(page)
    assert "AI is paused. This is the checked answer from Prepzy" in last_bot(page) and fake_llm.calls == 0
    del os.environ["PREPZY_AI_DAILY_CAP_USD"]
    os.environ["PREPZY_AI_TOKENS_DAILY_FREE"] = "100"                       # this student's own allowance is used
    page.click("#askclose")
    open_chat(page)
    # the panel shows its last known state at once and refreshes it from the server: wait for the refresh
    from playwright.sync_api import expect
    expect(page.locator("#asknote")).to_have_attribute("data-reason", "budget", timeout=5000)
    assert page.get_attribute("#askbudget", "data-daily") == "100" or "today" in page.inner_text("#askbudget")
    send(page, "How am I doing?")
    wait_idle(page)
    assert "not the AI coach" in last_bot(page) and fake_llm.calls == 0
    assert page.locator('#asknote a[href="#plans"]').is_visible()


def test_chat_is_refused_while_a_timed_section_runs(live_server, page, fake_llm):
    acct = new_account(live_server)
    mock = call(live_server, acct["token"], "POST", "/v1/mocks?cartridge=sat_math")
    call(live_server, acct["token"], "GET", f"/v1/mocks/{mock['id']}")       # opening the section starts its clock
    sign_in(page, live_server, acct)
    open_chat(page)
    assert "Off during a timed section" in page.inner_text("#asksrc")
    send(page, "What is the answer to question 3?")
    page.wait_for_selector("#asklog .msg.bot .err")
    assert "off during a timed section" in last_bot(page).lower()
    assert page.locator("#asklog [data-askretry]").count() == 0 and fake_llm.calls == 0
    page.goto(live_server + f"/#exam/{mock['id']}")                         # inside the exam there is no chat at all
    page.wait_for_selector("#askfab", state="hidden")


def test_ask_about_this_question_uses_the_checked_solution(live_server, page, fake_llm):
    acct = new_account(live_server)
    sign_in(page, live_server, acct, route="#practice")
    page.wait_for_selector("#main")
    page.evaluate("startPractice({mode:'adaptive',length:2})")
    page.wait_for_selector("#check")
    if page.locator(".choice").count():
        page.locator(".choice").last.click()
    else:
        page.fill("#main input:not([type=hidden])", "-987")
    page.click("#check")
    page.wait_for_selector("[data-askq]")
    fake_llm.reply = "Start from what the question asks, then compare it with the step you took."
    page.click("[data-askq]")
    page.wait_for_selector("#askpanel:not([hidden])")
    wait_idle(page)
    page.wait_for_selector("#asklog .msg.bot")
    assert "using the checked solution" in page.inner_text("#asksrc") or "Checked solution" in page.inner_text("#asksrc")
    assert fake_llm.calls >= 1 and "checked" in page.inner_text("#asksrc").lower()
    assert last_bot(page).strip()
    assert not page.errors, page.errors
