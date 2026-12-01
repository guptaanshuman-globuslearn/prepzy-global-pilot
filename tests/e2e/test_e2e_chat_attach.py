"""Ask Prepzy: 'Add my working' attaches the scratchpad text (working_text) or a confirmed transcription (id only),
shows what is attached with a Remove button, maps the server's 422 refusals to plain words, and is hidden in a timed
exam. The server-side rules are in tests/test_v24_chat_attachment.py; here the browser side, with a fake model."""
import json
import os

import pytest

from conftest import new_account, sign_in

pytestmark = pytest.mark.e2e
WORK = "3x + 5 = 20\n3x = 15"


@pytest.fixture()
def tx_on():
    old = os.environ.get("PREPZY_TRANSCRIPTION_V2")
    os.environ["PREPZY_TRANSCRIPTION_V2"] = "1"
    yield
    if old is None:
        os.environ.pop("PREPZY_TRANSCRIPTION_V2", None)
    else:
        os.environ["PREPZY_TRANSCRIPTION_V2"] = old


def _open_chat(page):
    page.click("#askfab")
    page.wait_for_selector("#askattachbtn")
    page.wait_for_load_state("networkidle")               # the status answer redraws the attach row once


def _capture(page):
    bodies = []
    page.on("request", lambda r: bodies.append(json.loads(r.post_data or "{}")) if r.url.endswith("/v1/assistant/chat") else None)
    return bodies


def test_scratchpad_text_is_attached_shown_removable_and_sent(live_server, page_for, fake_llm):
    page = page_for(width=360, height=740)
    bodies = _capture(page)
    sign_in(page, live_server, new_account(live_server), route="#home")
    _open_chat(page)
    page.click("#askattachbtn")
    assert "Write your working" in page.inner_text("#askattachmsg")           # nothing to attach yet: plain words
    page.evaluate("document.querySelector('#askwt details').open = true")
    page.fill("#askpad", WORK)
    page.click("#askattachbtn")
    assert "scratchpad text" in page.inner_text("#askattach")
    page.click("#askdetach")                                                   # remove works
    assert page.locator("#askdetach").count() == 0 and page.locator("#askattachbtn").count() == 1
    page.click("#askattachbtn")
    page.fill("#askin", "Where did I go wrong?")
    page.keyboard.press("Enter")
    page.wait_for_selector("#asklog .msg.bot:not(.live)", timeout=20000)
    assert bodies[-1]["working_text"] == WORK and "transcription" not in bodies[-1]
    assert page.locator("#askattachbtn").count() == 1                          # one message only
    assert fake_llm.calls >= 1 and WORK.split("\n")[0] in fake_llm.prompts[-1]


def test_confirmed_transcription_is_attached_by_id_only(live_server, page_for, fake_llm, tx_on):
    page = page_for(width=360, height=740)
    bodies = _capture(page)
    sign_in(page, live_server, new_account(live_server), route="#home")
    page.evaluate("sessionStorage.setItem('pz_tx', 'tx_fake1')")
    page.route("**/v1/transcriptions/tx_fake1", lambda r: r.fulfill(json={"id": "tx_fake1", "ready_to_check": True}))
    page.reload()
    page.wait_for_selector("#askfab")
    _open_chat(page)
    page.click("#askattachbtn")
    page.wait_for_selector("#askdetach")
    assert "confirmed photo working" in page.inner_text("#askattach")
    page.fill("#askin", "Is my second line right?")
    page.keyboard.press("Enter")
    page.wait_for_timeout(1500)
    assert bodies[-1].get("transcription") == "tx_fake1" and "working_text" not in bodies[-1]


def test_unconfirmed_photo_is_not_attached(live_server, page_for, fake_llm, tx_on):
    page = page_for(width=360, height=740)
    sign_in(page, live_server, new_account(live_server), route="#home")
    page.evaluate("sessionStorage.setItem('pz_tx', 'tx_fake2')")
    page.route("**/v1/transcriptions/tx_fake2", lambda r: r.fulfill(json={"id": "tx_fake2", "ready_to_check": False}))
    page.reload()
    _open_chat(page)
    page.click("#askattachbtn")
    page.wait_for_selector("#askattachmsg:has-text('Confirm every highlighted line')")
    assert "Confirm every highlighted line" in page.inner_text("#askattachmsg")
    assert page.locator("#askdetach").count() == 0


@pytest.mark.parametrize("detail,expect", [
    ("check each highlighted line of the page against your working first, then attach it", "Confirm your photo first"),
    ("photo and handwriting input is not switched on", "not switched on"),
    ("that attached page was not found", "no longer there"),
])
def test_422_refusals_are_plain(live_server, page_for, fake_llm, detail, expect):
    page = page_for(width=360, height=740)
    sign_in(page, live_server, new_account(live_server), route="#home")
    _open_chat(page)
    page.evaluate("document.querySelector('#askwt details').open = true")
    page.fill("#askpad", WORK)
    page.click("#askattachbtn")
    page.route("**/v1/assistant/chat", lambda r: r.fulfill(status=422, json={"detail": detail}))
    page.fill("#askin", "Help")
    page.keyboard.press("Enter")
    page.wait_for_selector("#asklog .err")
    text = page.inner_text("#asklog .err")
    assert expect in text and "422" not in text and "detail" not in text
    assert "scratchpad text" in page.inner_text("#askattach")                   # kept, so the student can fix it and retry


def test_no_attach_control_without_consent(live_server, page_for, fake_llm):
    page = page_for(width=360, height=740)
    acct = new_account(live_server, birth_year=2012, guardian_email="parent@example.test")
    sign_in(page, live_server, acct, route="#home")
    page.click("#askfab")
    page.wait_for_selector("#askwt details")
    page.wait_for_timeout(800)
    assert page.is_disabled("#askattachbtn") and page.is_disabled("#askphoto")  # the consent gate holds: shown, disabled
    assert page.inner_text("#askattachmsg").strip()                             # with a plain reason
