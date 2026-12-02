"""D45: the opt-in to keep handwritten pages 12 months, on the handwriting screen before the first upload. Never
pre-ticked; adults only; ticking it stores the choice with the text version."""

import os

import pytest

from conftest import new_account, sign_in

pytestmark = pytest.mark.e2e


@pytest.fixture()
def transcription_on():
    old = os.environ.get("PREPZY_TRANSCRIPTION_V2")
    os.environ["PREPZY_TRANSCRIPTION_V2"] = "1"
    yield
    if old is None:
        os.environ.pop("PREPZY_TRANSCRIPTION_V2", None)
    else:
        os.environ["PREPZY_TRANSCRIPTION_V2"] = old


def test_opt_in_on_the_handwriting_screen_is_unticked_and_saves_the_choice(live_server, server_app, page_for,
                                                                            fake_llm, transcription_on):
    from prepzy_check import handwriting_optin
    page = page_for(width=390, height=900)
    acct = new_account(live_server)
    sign_in(page, live_server, acct, route="#check")
    page.wait_for_selector("#inkmode")
    page.click("#inkmode")
    page.wait_for_selector("#hwkeep")
    assert page.is_checked("#hwkeep") is False                                    # never pre-ticked
    assert "Keep my handwritten pages for 12 months" in page.inner_text("#hwoptin")
    page.check("#hwkeep")
    page.wait_for_selector("#hwstate:has-text('Saved')")
    row = server_app.state.student_db.one("SELECT accepted, text_version, method FROM handwriting_image_optin "
                                          "WHERE student=? ORDER BY id DESC LIMIT 1", (acct["student_id"],))
    assert (row["accepted"], row["text_version"], row["method"]) == (1, handwriting_optin.TEXT_VERSION,
                                                                     "review_screen")
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert not [e for e in page.errors if "Failed to load resource" not in e]


def test_a_possible_minor_never_sees_the_opt_in(live_server, page_for, fake_llm, transcription_on):
    from datetime import datetime
    page = page_for(width=1280, height=900)
    acct = new_account(live_server, birth_year=datetime.now().year - 16, guardian_email="g-hw@example.test")
    sign_in(page, live_server, acct, route="#check")
    page.wait_for_selector("#checkform")
    assert page.locator("#hwoptin").count() == 0
