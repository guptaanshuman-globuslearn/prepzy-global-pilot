"""WhatsApp number verification in the browser (docs/WHATSAPP_VERIFICATION.md): Settings and the step after sign-in
when PREPZY_REQUIRE_PHONE_VERIFY=1. The provider is the in-process FakeProvider: nothing is sent to AiSensy.
States covered: enter, sending, code, wrong code, expired, locked, resend countdown, verified, remove, required step."""
from __future__ import annotations

import os
import time

import pytest
from audit_helpers import audit
from conftest import call, new_account, no_horizontal_overflow, sign_in

from prepzy_check import whatsapp_otp as wa

pytestmark = pytest.mark.e2e


@pytest.fixture()
def fake_wa(server_app):
    """A fake WhatsApp provider on the live server, clean limits, and the real clock restored afterwards."""
    v = server_app.state.phone_verifier
    db = server_app.state.student_db
    with db.tx() as c:
        c.execute("DELETE FROM phone_otps")
        c.execute("DELETE FROM auth_throttle")
        c.execute("UPDATE accounts SET phone_hash=NULL, phone_masked=NULL, phone_verified_at=NULL")   # the number is free
    fake = wa.FakeProvider()
    v.use_provider(fake)
    saved = v._clock
    yield fake, v
    v.use_provider(None)
    v._clock = saved
    os.environ.pop("PREPZY_REQUIRE_PHONE_VERIFY", None)


def unexpected(pg):
    """Console errors other than the browser's note of an expected 4xx answer (a wrong code is a 422)."""
    return [e for e in pg.errors if "status of 4" not in e]


def open_panel(pg, live_server, acct):
    sign_in(pg, live_server, acct, route="#settings")
    pg.wait_for_selector("#wa-body")
    return pg.locator("#wa")


def send_code(pg, number="+91 98765 43210"):
    pg.fill("#wa-phone", number)
    pg.check("#wa-consent")
    pg.click("#wa-go")
    pg.wait_for_selector("#wa-code")


def test_settings_flow_wrong_code_then_verified_then_removed(live_server, page_for, fake_wa):
    fake, v = fake_wa
    acct = new_account(live_server)
    pg = page_for(390, 844)
    panel = open_panel(pg, live_server, acct)
    assert pg.get_by_role("region", name="Verify your WhatsApp number").count() == 1
    assert pg.get_by_role("heading", name="Verify your WhatsApp number").is_visible()
    assert "Optional" in panel.inner_text()
    # the form refuses, in words, before it asks the server
    pg.click("#wa-go")
    assert "country code" in pg.inner_text("#wa-err")
    pg.fill("#wa-phone", "+91 98765 43210")
    pg.click("#wa-go")
    assert "Tick the box" in pg.inner_text("#wa-err") and not fake.outbox
    # send
    pg.check("#wa-consent")
    pg.click("#wa-go")
    pg.wait_for_selector("#wa-code")
    assert [m["phone"] for m in fake.outbox] == ["+919876543210"]
    assert "+91*******210" in pg.inner_text("#wa-sent") and "10 minutes" in pg.inner_text("#wa-sent")
    assert pg.evaluate("document.activeElement.id") == "wa-code"               # focus moves to the code field
    assert pg.get_attribute("#wa-code", "autocomplete") == "one-time-code"
    assert pg.get_attribute("#wa-code", "inputmode") == "numeric"
    # the resend button is disabled while the countdown runs, and says why
    assert pg.is_disabled("#wa-resend") and "new code in" in pg.inner_text("#wa-count")
    # a malformed code is caught in the page; a wrong one by the server, with the tries left
    pg.fill("#wa-code", "12")
    pg.click("#wa-check")
    assert "6 digits" in pg.inner_text("#wa-err") and pg.get_attribute("#wa-code", "aria-invalid") == "true"
    good = fake.last_code()
    bad = "000000" if good != "000000" else "111111"
    pg.fill("#wa-code", bad)
    pg.click("#wa-check")
    pg.wait_for_function("() => document.querySelector('#wa-err').innerText.includes('4 tries left')")
    assert "not right" in pg.inner_text("#wa-err")
    assert call(live_server, acct["token"], "GET", "/v1/me")["phone_verified"] is False
    # the right code
    pg.fill("#wa-code", good)
    pg.click("#wa-check")
    pg.wait_for_selector("#wa-ok")
    assert "Verified" in pg.inner_text("#wa-ok") and "+91*******210" in pg.inner_text("#wa-ok")
    me = call(live_server, acct["token"], "GET", "/v1/me")
    assert me["phone_verified"] is True and me["phone_masked"] == "+91*******210"
    # reloading Settings shows the verified state from the server
    pg.reload()
    pg.wait_for_selector("#wa-ok")
    # remove it again (a confirmation first)
    pg.click("#wa-remove")
    pg.get_by_role("button", name="Remove number").click()
    pg.wait_for_selector("#wa-phone")
    assert call(live_server, acct["token"], "GET", "/v1/me")["phone_verified"] is False
    assert not unexpected(pg), pg.errors


def test_countdown_then_resend_and_change_number(live_server, browser, fake_wa):
    fake, v = fake_wa
    acct = new_account(live_server)
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    pg = ctx.new_page()
    pg.clock.install()                                  # the 60 second countdown runs on a controllable clock
    open_panel(pg, live_server, acct)
    send_code(pg)
    assert pg.is_disabled("#wa-resend")
    pg.clock.run_for(30_000)
    assert "30 s" in pg.inner_text("#wa-count") or "29 s" in pg.inner_text("#wa-count")
    pg.clock.run_for(31_000)
    pg.wait_for_function("() => !document.querySelector('#wa-resend').disabled")
    assert pg.inner_text("#wa-countsr").startswith("You can ask for a new code now")
    # the server's own cooldown still applies: it refuses until its 60 seconds have passed, in words, not a crash
    pg.click("#wa-resend")
    pg.wait_for_function("() => document.querySelector('#wa-err') && document.querySelector('#wa-err').innerText.length > 0")
    assert "try again" in pg.inner_text("#wa-err").lower()
    v._clock = lambda: time.time() + 120               # the server clock moves on, as it would after a minute
    pg.click("#wa-resend")
    pg.wait_for_function("() => document.querySelector('#wa-countsr').innerText.startsWith('Code sent')")
    assert len(fake.outbox) == 2 and pg.is_disabled("#wa-resend")      # a new countdown began
    # a different number goes back to the form
    pg.click("#wa-change")
    pg.wait_for_selector("#wa-phone")
    ctx.close()


def test_expired_and_locked_states(live_server, browser, fake_wa):
    fake, v = fake_wa
    acct = new_account(live_server)
    ctx = browser.new_context(viewport={"width": 390, "height": 844})
    pg = ctx.new_page()
    pg.errors = []
    pg.on("console", lambda m: pg.errors.append(m.text) if m.type == "error" else None)
    pg.clock.install()
    open_panel(pg, live_server, acct)
    send_code(pg)
    code = fake.last_code()
    bad = "000000" if code != "000000" else "111111"
    for n in range(4):                                   # four wrong, one try left
        pg.fill("#wa-code", bad)
        pg.click("#wa-check")
        pg.wait_for_function(f"() => document.querySelector('#wa-err').innerText.includes('{4 - n} {'tries' if 4 - n != 1 else 'try'} left')")
    pg.fill("#wa-code", bad)
    pg.click("#wa-check")
    pg.wait_for_function("() => document.querySelector('#wa-err').innerText.includes('Too many wrong codes')")
    assert pg.is_disabled("#wa-check")                  # the locked code cannot be tried again
    assert pg.get_attribute("#wa-code", "aria-invalid") == "true"
    # a new code, once the minute is up (page countdown and server clock both move on)
    pg.clock.run_for(61_000)
    v._clock = lambda: time.time() + 130
    pg.click("#wa-resend")
    pg.wait_for_function("() => document.querySelector('#wa-countsr').innerText.startsWith('Code sent')")
    assert not pg.is_disabled("#wa-check")              # trying is possible again with the new code
    # expiry: ten minutes later the server refuses; the page says so and keeps the form off
    v._clock = lambda: time.time() + 130 + 601
    pg.fill("#wa-code", fake.last_code())
    pg.click("#wa-check")
    pg.wait_for_function("() => document.querySelector('#wa-err').innerText.includes('cannot be used')")
    assert "expired" in pg.inner_text("#wa-err") and pg.is_disabled("#wa-check")
    assert call(live_server, acct["token"], "GET", "/v1/me")["phone_verified"] is False
    assert not unexpected(pg), pg.errors
    ctx.close()


def test_provider_failure_is_said_in_words(live_server, page_for, fake_wa):
    fake, v = fake_wa
    fake.fail_kind = "transient"
    acct = new_account(live_server)
    pg = page_for(390, 844)
    open_panel(pg, live_server, acct)
    pg.fill("#wa-phone", "+91 98765 43210")
    pg.check("#wa-consent")
    pg.click("#wa-go")
    pg.wait_for_function("() => document.querySelector('#wa-err').innerText.includes('could not send')")
    assert pg.is_visible("#wa-go") and not pg.is_disabled("#wa-go") and not fake.outbox
    assert "AiSensy" not in pg.inner_text("#wa-err")          # no provider internals shown


@pytest.mark.parametrize("width,dark", [(360, False), (390, True)])
def test_panel_is_accessible_and_has_44px_targets(live_server, page_for, fake_wa, width, dark):
    fake, v = fake_wa
    acct = new_account(live_server)
    pg = page_for(width, 844, dark)
    open_panel(pg, live_server, acct)
    states = []
    res = audit(pg)
    states.append(res)
    pg.locator("#wa").scroll_into_view_if_needed()
    labelled = pg.evaluate("""() => ['wa-phone', 'wa-consent'].every((id) => {
        const el = document.getElementById(id); return !!(el.labels && el.labels.length) })""")
    assert labelled
    assert pg.evaluate("[...document.querySelectorAll('#wa [role=alert], #wa [role=status]')].length") >= 2
    send_code(pg)
    states.append(audit(pg))
    pg.fill("#wa-code", "000000" if fake.last_code() != "000000" else "111111")
    pg.click("#wa-check")
    pg.wait_for_function("() => document.querySelector('#wa-err').innerText.length > 0")
    states.append(audit(pg))
    for r in states:
        small = [s for s in r["small"] if s["tag"].split("#")[-1].startswith("wa-") or "wa-" in s["tag"]]
        low = [s for s in r["low"]]
        assert not small, small
        assert not low, low[:6]
    assert no_horizontal_overflow(pg)
    # keyboard: the form works with Enter in the code field
    good = fake.last_code()
    pg.fill("#wa-code", good)
    pg.press("#wa-code", "Enter")
    pg.wait_for_selector("#wa-ok")


def test_required_step_after_sign_up_and_skip_after_sign_in(live_server, page_for, fake_wa):
    fake, v = fake_wa
    os.environ["PREPZY_REQUIRE_PHONE_VERIFY"] = "1"
    pg = page_for(390, 844)
    pg.goto(live_server + "/#auth")
    pg.wait_for_selector("#f")
    pg.wait_for_load_state("networkidle")
    email = f"wareq{int(time.time() * 1000)}@example.test"
    pg.fill("#name", "Asha Rao")
    pg.fill("#email", email)
    pg.fill("#pw", "longpass1")
    pg.fill("#by", "1998")
    pg.select_option("#ct", "IN")
    pg.check("#tos")
    pg.click("#go")
    pg.wait_for_selector("#wa-body")                    # sign-up leads straight to the verification step
    assert pg.url.endswith("#phone")
    assert "Verify your WhatsApp number" in pg.inner_text("h1")
    assert "Needed for the AI features" in pg.inner_text("#wa-why")
    assert pg.input_value("#wa-phone").startswith("+91")           # country code pre-filled from the sign-up country
    assert pg.is_visible("#wa-skip")
    token = pg.evaluate("localStorage.getItem('pz_token')")
    # the server really does hold the AI features back until then
    assert call(live_server, token, "GET", "/v1/assistant/status")["consent"] == "needs_phone"
    send_code(pg)
    pg.fill("#wa-code", fake.last_code())
    pg.click("#wa-check")
    pg.wait_for_selector("#wa-ok")
    assert "The AI features are on" in pg.inner_text("#wa-ok")
    pg.click("#wa-done")
    pg.wait_for_function("() => !location.hash.startsWith('#phone')")
    assert call(live_server, token, "GET", "/v1/assistant/status")["consent"] == "allowed"
    assert not unexpected(pg), pg.errors
    # a second account signs in and skips: practice stays open, the AI features stay off
    acct2 = new_account(live_server)
    pg2 = page_for(390, 844)
    pg2.goto(live_server + "/#signin")
    pg2.wait_for_selector("#f")
    pg2.wait_for_load_state("networkidle")              # the sign-in view is drawn again once the page has settled
    pg2.fill("#email", acct2["email"])
    pg2.fill("#pw", "longpass1")
    pg2.click("#go")
    pg2.wait_for_selector("#wa-skip")
    pg2.click("#wa-skip")
    pg2.wait_for_function("() => !location.hash.startsWith('#phone')")
    assert call(live_server, acct2["token"], "GET", "/v1/assistant/status")["consent"] == "needs_phone"
    assert call(live_server, acct2["token"], "POST", "/v1/practice/sessions", {"cartridge": "sat_math", "length": 3})
