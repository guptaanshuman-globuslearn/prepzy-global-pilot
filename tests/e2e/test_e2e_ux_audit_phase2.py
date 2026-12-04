"""UX audit phase 2 (docs/UI_UX_AUDIT_2026-12-04.md): a practice set with its own address, mode switching in place,
one filled button, progress and Cancel for slow reads, plain words, labels that follow the state, the site's sticky
bar, video steps and demo form, and the admin page's landmark and triage."""
from __future__ import annotations

import pytest
from conftest import new_account, sign_in

pytestmark = pytest.mark.e2e


def _until(pg, js, tries=60):
    """The app CSP blocks wait_for_function's string eval, so poll evaluate instead."""
    for _ in range(tries):
        if pg.evaluate(js):
            return True
        pg.wait_for_timeout(100)
    return False


def test_a_practice_set_has_its_own_address_and_survives_a_reload(live_server, page_for):
    """F10"""
    pg = page_for(width=390)
    sign_in(pg, live_server, new_account(live_server), route="#practice")
    pg.wait_for_selector("main h1")
    pg.evaluate("startPractice({mode: 'adaptive', length: 3})")
    pg.wait_for_selector("h1.qh")
    assert pg.evaluate("location.hash").startswith("#practice/")
    first = pg.inner_text("h1.qh")
    pg.reload()
    pg.wait_for_selector("h1.qh")
    assert pg.inner_text("h1.qh") == first
    pg.go_back()
    assert _until(pg, "location.hash === '#practice'")


def test_a_set_that_is_not_there_falls_back_to_practice(live_server, page_for):
    """F10: an old or foreign address does not strand the student."""
    pg = page_for(width=390)
    sign_in(pg, live_server, new_account(live_server), route="#practice/no-such-set")
    assert _until(pg, "location.hash === '#practice'")
    pg.wait_for_selector("main h1")
    assert pg.inner_text("main h1") == "Practice"


def test_switching_how_you_show_working_keeps_focus_and_does_not_refetch(live_server, page_for):
    """F11"""
    pg = page_for(width=1280)
    sign_in(pg, live_server, new_account(live_server), route="#check")
    pg.wait_for_selector("#typedmode")
    calls = []
    pg.on("request", lambda r: calls.append(r.url) if r.url.endswith("/v1/me") else None)
    pg.click("#photomode")
    pg.wait_for_selector("#photobox:not([hidden])")
    assert pg.evaluate("document.activeElement && document.activeElement.id") == "photomode"
    assert calls == [], "a mode switch redraws from what was already fetched"


def test_the_practice_summary_has_one_filled_button(live_server, page_for):
    """E2"""
    pg = page_for(width=390)
    sign_in(pg, live_server, new_account(live_server), route="#practice")
    pg.wait_for_selector("main h1")
    for mistakes in ([{"name": "Sign slip"}], []):
        pg.evaluate("(m) => practiceSummary({mode: 'adaptive', correct: 3, answered: 5, mistakes: m})", mistakes)
        assert pg.locator("main .btn.hi").count() == 1
        assert pg.locator("main .btn:not(.ghost):not(.hi):not(.sm)").count() == 0


def test_a_slow_read_shows_time_passing_and_can_be_stopped(live_server, page_for):
    """E3"""
    pg = page_for(width=390)
    pg.clock.install()
    sign_in(pg, live_server, new_account(live_server), route="#check")
    pg.wait_for_selector("#checkresult", state="attached")
    pg.evaluate("window.__r = readingStatus(document.querySelector('main h1'), 'Reading your writing')")
    pg.clock.run_for(3_000)
    assert "Reading your writing." in pg.inner_text("#readstatus")
    assert pg.inner_text("#readsecs") == "3 s"
    pg.click("#readcancel")
    assert pg.evaluate("window.__r.signal.aborted")
    pg.evaluate("window.__r.stop()")
    assert pg.locator("#readstatus").count() == 0


def test_check_page_says_proven_once_and_uses_plain_words(live_server, page_for):
    """E4, E5"""
    pg = page_for(width=1280)
    sign_in(pg, live_server, new_account(live_server), route="#check")
    pg.wait_for_selector("#typedmode")
    text = pg.inner_text("main")
    assert text.count("wrong only when") <= 1
    for jargon in ("check unit", "calibrated", "transcription of handwriting"):
        assert jargon not in text.lower()


def test_state_labels_and_exam_keys_setting(live_server, page_for):
    """A16 (the name follows the label) and A8 (single-key answers can be turned off)."""
    pg = page_for(width=390)
    pg.goto(live_server + "/#signin")
    btn = pg.locator("[data-show]").first
    btn.click()
    assert btn.inner_text().strip() == "Hide" and "hide" in (btn.get_attribute("aria-label") or "").lower()
    sign_in(pg, live_server, new_account(live_server), route="#settings")
    pg.wait_for_selector("#examkeys")
    assert pg.is_checked("#examkeys")
    pg.uncheck("#examkeys")
    assert pg.evaluate("store.get('pz_examkeys')") == "off"


def test_home_video_steps_are_readable_and_the_sticky_bar_is_inert_when_away(live_server, page_for):
    """A14 and A13"""
    pg = page_for(width=390)
    pg.goto(live_server + "/home")
    pg.wait_for_selector("#hiw-video")
    pg.click("#hiw-video > summary")
    pg.click(".hiw-steps > summary")
    assert pg.locator(".hiw-steps ol li").first.is_visible()
    pg.evaluate("document.querySelector('#hero-cta').scrollIntoView()")
    assert _until(pg, "document.querySelector('#sticky-cta').inert === true")
    pg.evaluate("document.querySelector('#demo').scrollIntoView()")
    pg.wait_for_timeout(300)
    assert pg.evaluate("document.querySelector('#sticky-cta').inert")


def test_the_demo_form_marks_the_field_the_server_refused(live_server, page_for):
    """E9"""
    pg = page_for(width=1280)
    pg.goto(live_server + "/home#demo")
    pg.wait_for_selector("#demo-form")
    pg.evaluate("document.querySelector('#demo-form').noValidate = true")   # reach the server's own check
    pg.fill("#dr-name", "Asha")
    pg.fill("#dr-email", "not-an-email")
    pg.select_option("#dr-exam", index=1)
    pg.locator('#demo-form input[name="role"]').first.check()
    pg.locator('#demo-form input[name="consent"]').check()
    pg.click("#dr-send")
    assert _until(pg, "document.querySelector('#dr-email').getAttribute('aria-invalid') === 'true'")
    assert pg.evaluate("document.activeElement.id") == "dr-email"
    assert pg.get_attribute("#dr-email", "aria-describedby") == "dr-status"
    pg.fill("#dr-email", "asha.ux2@example.test")
    pg.click("#dr-send")
    assert _until(pg, "!document.querySelector('#dr-next').hidden")
    assert "asha.ux2@example.test" in pg.inner_text("#dr-status")
    assert pg.get_attribute("#dr-email", "aria-invalid") is None


def test_admin_gate_is_in_main_with_a_skip_link_and_triage_chooses_nothing(live_server, page_for):
    """A19 and E12"""
    pg = page_for(width=1280)
    pg.goto(live_server + "/admin")
    assert pg.locator("main #gate").count() == 1 and pg.locator("a#skip[href='#main']").count() == 1
    pg.fill("#tok", "e2e-admin-token-0123456789")
    pg.click("#gateform button[type=submit]")
    pg.wait_for_selector("#t-reports")
    pg.click("#t-reports")
    pg.wait_for_selector("#rstatus")
    forms = pg.locator("#p-reports form")
    if forms.count():
        assert pg.locator("#p-reports select[id$='-d']").first.input_value() == ""
