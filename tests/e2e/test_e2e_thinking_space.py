"""Write and type together (Thinking Space): private thoughts never leave the device or enter a check, each check button sends only
its own source, and nothing is sent while typing or drawing."""

import json
import os

import pytest

from conftest import new_account, sign_in

pytestmark = pytest.mark.e2e
SECRET = "PRIVATE-DOUBT-ZEBRA-9341"


@pytest.fixture()
def transcription_on():
    old = os.environ.get("PREPZY_TRANSCRIPTION_V2")
    os.environ["PREPZY_TRANSCRIPTION_V2"] = "1"
    yield
    if old is None:
        os.environ.pop("PREPZY_TRANSCRIPTION_V2", None)
    else:
        os.environ["PREPZY_TRANSCRIPTION_V2"] = old


def _draw(page):
    box = page.locator("#inkcv").bounding_box()
    page.mouse.move(box["x"] + 40, box["y"] + 60)
    page.mouse.down()
    for k in range(1, 10):
        page.mouse.move(box["x"] + 40 + k * 14, box["y"] + 60 + (k % 3) * 4)
    page.mouse.up()


@pytest.mark.parametrize("width", [390, 1024, 1440])
def test_both_view_keeps_private_thoughts_off_the_wire(live_server, server_app, page_for, fake_llm, transcription_on, width):
    page = page_for(width=width, height=900)
    sent = []
    page.on("request", lambda r: sent.append((r.method, r.url, r.post_data or "")) if r.method != "GET" else None)
    acct = new_account(live_server)
    sign_in(page, live_server, acct, route="#check")
    page.wait_for_selector("#bothmode")
    page.click("#bothmode")
    page.wait_for_selector("#inkcv")
    page.wait_for_selector("#working")
    page.wait_for_selector("#privnote")
    before = len(sent)
    page.fill("#privnote", SECRET)
    page.fill("#working", "3x + 5 = 20\n3x = 15\nx = 5")
    page.locator("#inkcv").scroll_into_view_if_needed()
    _draw(page)
    assert len(sent) == before, "typing or drawing made a network request"
    assert page.inner_text("#privstate").startswith("Saved on this device")
    # switching views keeps everything
    page.click("#typedmode")
    page.click("#bothmode")
    page.wait_for_selector("#privnote")
    assert page.input_value("#privnote") == SECRET
    assert page.input_value("#working").startswith("3x + 5 = 20")
    assert page.evaluate("INK.pages[0].strokes.length") == 1
    # a private note is stored under this account and question only
    keys = page.evaluate("Object.keys(sessionStorage).filter(k=>k.startsWith('pz_priv_'))")
    assert len(keys) == 1 and acct["student_id"] in keys[0]
    # check the typed working: only the typed lines travel
    page.click("#submitCheck")
    page.wait_for_selector("#checkresult *", timeout=15000)
    posts = [p for p in sent if "/v1/check" in p[1] or "/v1/transcriptions" in p[1]]
    assert posts and all(SECRET not in p[2] for p in posts)
    assert not any("/v1/transcriptions" in p[1] for p in posts), "the typed check must not upload the handwriting"
    assert all(SECRET not in json.dumps(p) for p in sent)
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")


def test_handwriting_button_sends_only_the_ink(live_server, server_app, page_for, fake_llm, transcription_on):
    page = page_for(width=1280, height=900)
    sent = []
    page.on("request", lambda r: sent.append((r.method, r.url, r.post_data or "")) if r.method != "GET" else None)
    acct = new_account(live_server)
    sign_in(page, live_server, acct, route="#check")
    page.wait_for_selector("#bothmode")
    page.click("#bothmode")
    page.wait_for_selector("#inkcv")
    page.fill("#privnote", SECRET)
    page.fill("#working", "TYPED-ONLY-LINE x = 5")
    page.locator("#inkcv").scroll_into_view_if_needed()
    _draw(page)
    page.click("#submitInk")
    page.wait_for_selector("#txReview", timeout=20000)
    uploads = [p for p in sent if "/v1/transcriptions" in p[1]]
    assert uploads
    assert not any("/v1/check" in p[1] for p in sent), "the handwriting button must not check the typed lines"
    assert all(SECRET not in p[2] and "TYPED-ONLY-LINE" not in p[2] for p in sent)
