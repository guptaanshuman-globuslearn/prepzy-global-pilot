"""Check my working when the AI budget is used up (v0.19): a photo cannot be read, and the app says so with a way
forward instead of a generic error; typed working on a bank question is still checked, by code alone."""

import io
import os

import pytest

from conftest import new_account, sign_in

pytestmark = pytest.mark.e2e


def _png() -> bytes:
    from PIL import Image
    b = io.BytesIO()
    Image.new("RGB", (300, 200), "white").save(b, "PNG")
    return b.getvalue()


def test_photo_check_paused_leads_to_typed_working_checked_by_code(live_server, page, fake_llm):
    acct = new_account(live_server)
    os.environ["PREPZY_AI_TOKENS_DAILY_FREE"] = "10"                        # this student's AI allowance is used up
    sign_in(page, live_server, acct, route="#check")
    page.wait_for_selector("#checkform")
    page.fill("#bankSearch", "3x + 5 = 20")
    page.click("#searchBank")
    page.wait_for_selector("[data-bank-q]")
    page.locator("[data-bank-q]").first.click()                              # a question from the bank
    page.wait_for_selector("text=Linked to a bank question")
    page.click("#photomode")
    page.wait_for_selector("#photos:visible")
    page.set_input_files("#photos", {"name": "work.png", "mimeType": "image/png", "buffer": _png()})
    page.click("#submitCheck")
    page.wait_for_selector("#aipaused")
    panel = page.inner_text("#aipaused")
    assert "AI reading is paused" in panel and "Today's AI allowance for your account is used up" in panel
    assert "no check was used" in panel and "typed working is checked by code" in panel
    assert page.inner_text("#checkerr").strip() == ""                        # not the generic error line
    assert "3 of 3" in page.inner_text("#main")                              # the check unit came back
    page.click("#aptyped")
    page.wait_for_selector("#working:visible")
    assert "Linked to a bank question" in page.inner_text("#main")           # the question is kept
    page.fill("#working", "3x = 15\nx = 6\nAnswer: 6")
    page.click("#submitCheck")
    page.wait_for_selector("#checkresult .panel")
    result = page.inner_text("#checkresult")
    assert "incorrect" in result.lower() and "line 2" in result.lower()      # the key and the proofs still decide
    assert fake_llm.calls == 0                                               # fail closed: the model was never called
    assert not [e for e in page.errors if "503" not in e], page.errors


def test_typed_check_off_the_bank_says_ai_is_paused(live_server, page, fake_llm):
    acct = new_account(live_server)
    os.environ["PREPZY_AI_DAILY_CAP_USD"] = "0"                             # a global spend cap
    sign_in(page, live_server, acct, route="#check")
    page.wait_for_selector("#checkform")
    page.fill("#cq", "A farmer has chickens and cows with 30 heads and 74 legs in a barn near the old river. "
                     "How many cows are in the barn?")
    page.fill("#working", "c + k = 30\n2c + 4k = 74\nk = 7")
    page.click("#submitCheck")
    page.wait_for_selector("#aipausednote")
    note = page.inner_text("#aipausednote")
    assert "AI reading is paused, so this check used code only" in note and "Choose the question from the bank" in note
    assert fake_llm.calls == 0
    assert not page.errors, page.errors
