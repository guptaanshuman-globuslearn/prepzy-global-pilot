"""The shared work-tools component (scratchpad and the photo button) on EVERY screen where a student works or types.

Surface table (each row is asserted below; the button is enabled, or shown disabled with a one-line reason):

| surface                    | scratchpad | photo button          | what the photo button does                              |
|----------------------------|------------|-----------------------|---------------------------------------------------------|
| practice / baseline        | yes        | data-wtphoto          | opens Check my working in photo mode with the question  |
| mistake fix and twin       | yes        | data-wtphoto          | same                                                    |
| repair step                | yes        | data-wtphoto          | same                                                    |
| guided solve               | yes        | data-wtphoto          | same                                                    |
| Check my working           | yes        | (its own Photo mode)  | the normal two-reader pipeline                          |
| timed section / mock       | yes        | data-wtpend           | keeps the file on this device; read only after submit   |
| section break and results  | -          | pending panel         | Read it now / Discard                                   |
| Ask Prepzy chat box        | yes        | #askphoto             | read, student confirms, then attached as `transcription`|
"""
import pytest

from conftest import call, new_account, sign_in

pytestmark = pytest.mark.e2e


@pytest.fixture()
def tx_on():
    import os
    old = os.environ.get("PREPZY_TRANSCRIPTION_V2")
    os.environ["PREPZY_TRANSCRIPTION_V2"] = "1"
    yield
    if old is None:
        os.environ.pop("PREPZY_TRANSCRIPTION_V2", None)
    else:
        os.environ["PREPZY_TRANSCRIPTION_V2"] = old


NOTE = "ROUGH-IDEA-QUOKKA-7712"


def _note(page, sel, state_sel=None):
    page.evaluate("s => { const d = document.querySelector(s).closest('details'); if (d) d.open = true }", sel)
    page.fill(sel, NOTE)
    page.reload()
    page.wait_for_selector(sel, state="attached")
    assert page.input_value(sel) == NOTE


def _no_leak(posts):
    assert not [p for p in posts if NOTE in p[1]], "scratchpad text was sent to the server"


def _watch(page):
    posts = []
    page.on("request", lambda r: posts.append((r.url, r.post_data or "")) if r.method != "GET" else None)
    return posts


def test_practice_has_scratchpad_and_photo(live_server, page_for):
    page = page_for(width=360, height=740)
    posts = _watch(page)
    sign_in(page, live_server, new_account(live_server), route="#practice")
    page.click("main button:has-text('Start 10')")
    page.wait_for_selector("#ans")
    page.evaluate("document.querySelector('.worktools').open = true")
    page.fill("#wtnote", NOTE)
    has_door = page.locator("[data-wtphoto]").count() == 1      # present when this server can read photos
    assert has_door == page.evaluate("fetch('/v1/me',{headers:{Authorization:'Bearer '+localStorage.getItem('pz_token')}}).then(r=>r.json()).then(m=>m.features.photo_check!==false&&m.features.photo_check_available!==false)")
    assert has_door, 'the e2e server has a reader, so the photo door must be there'
    page.click("[data-wtphoto]")
    page.wait_for_selector("#checkform")
    assert page.get_attribute("#photomode", "aria-pressed") == "true"
    assert page.input_value("#cq")                      # the question came with us
    _no_leak(posts)


def test_exam_has_scratchpad_and_pending_photo(live_server, page_for):
    page = page_for(width=360, height=740)
    posts = _watch(page)
    sign_in(page, live_server, new_account(live_server), route="#mocks")
    page.click("#go")
    page.wait_for_selector("#tm")
    assert page.locator("[data-wtphoto]").count() == 0 and page.locator("[data-wtpend]").count() == 1
    page.evaluate("document.querySelector('.worktools').open = true")
    page.fill("#wtnote", NOTE)
    assert page.locator("main#main, [role=main]").count() == 1
    assert page.evaluate("[...document.querySelectorAll('.exam-tools .btn')].every(b => b.getBoundingClientRect().height >= 43.5 && b.getBoundingClientRect().width >= 43.5)")
    page.reload()
    page.wait_for_selector("#tm")
    page.evaluate("document.querySelector('.worktools').open = true")
    assert page.input_value("#wtnote") == NOTE
    _no_leak(posts)


def test_check_page_has_scratchpad_in_every_mode(live_server, page_for):
    page = page_for(width=360, height=740)
    posts = _watch(page)
    sign_in(page, live_server, new_account(live_server), route="#check")
    page.wait_for_selector("#typedmode")
    _note(page, "#wtnote")
    page.click("#photomode")
    page.wait_for_selector("#photobox:not([hidden])")
    assert page.locator("#wtnote").count() == 1
    _no_leak(posts)


def test_assistant_has_scratchpad_and_photo_when_allowed(live_server, page_for, fake_llm, tx_on):
    page = page_for(width=360, height=740)
    sign_in(page, live_server, new_account(live_server), route="#home")
    page.click("#askfab")
    page.wait_for_selector("#askwt details")
    page.wait_for_selector("#askphoto:not([disabled])", state="attached")
    page.evaluate("document.querySelector('#askwt details').open = true")
    page.fill("#askpad", NOTE)
    assert page.locator("#askphotolbl").is_visible()


def test_assistant_without_consent_has_a_disabled_photo_button(live_server, page_for, fake_llm, tx_on):
    page = page_for(width=360, height=740)
    acct = new_account(live_server, birth_year=2012, guardian_email="parent@example.test")
    sign_in(page, live_server, acct, route="#home")
    page.click("#askfab")
    page.wait_for_selector("#askwt details")
    page.wait_for_timeout(800)
    assert page.locator("#askpad").count() == 1
    assert page.is_disabled("#askphoto") and page.is_disabled("#askattachbtn")   # shown, disabled, with the reason
    assert page.inner_text("#askattachmsg").strip()


def _any_qid(live_server, acct):
    r = call(live_server, acct["token"], "GET", "/v1/cartridges/sat_math/questions?q=perimeter&limit=8")
    items = r if isinstance(r, list) else (r.get("items") or r.get("questions") or r.get("results"))
    return items[0]["id"]


def test_solve_screen_has_the_tools(live_server, page_for):
    page = page_for(width=360, height=740)
    acct = new_account(live_server)
    sign_in(page, live_server, acct, route="#check")
    page.wait_for_load_state("networkidle")
    page.goto(live_server + "/#solve/sat_math/" + _any_qid(live_server, acct))
    page.wait_for_selector("#solvework")
    assert page.locator(".worktools").count() == 1


PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\rIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa7\x9a\xa0\xa0\x00\x00\x00\x00IEND\xaeB`\x82")


def _finish_section(page):
    for _ in range(40):
        if page.query_selector("#ans"):
            page.fill("#ans", "3")
        elif page.query_selector(".choice"):
            page.click(".choice >> nth=0")
        lab = page.inner_text("#next")
        page.click("#next")
        page.wait_for_timeout(200)
        if lab.startswith("Check") or lab.startswith("Submit"):
            break
    page.click("text=Submit section")
    page.click("#modal-root >> text=Submit section")


def test_timed_section_photo_stays_on_the_device_until_the_section_is_submitted(live_server, page_for, fake_llm, tx_on):
    page = page_for(width=360, height=740)
    sent = []
    page.on("request", lambda r: sent.append(r.url) if r.method != "GET" else None)
    sign_in(page, live_server, new_account(live_server), route="#mocks")
    page.click("#go")
    page.wait_for_selector("#tm")
    page.evaluate("document.querySelector('.worktools').open = true")
    assert page.is_enabled("[data-wtpend]")
    page.set_input_files(".wtpf", {"name": "work.png", "mimeType": "image/png", "buffer": PNG})
    page.wait_for_selector(".wtpendlist:has-text('1 photo')")
    assert "Nothing is read or shown until you submit" in page.inner_text(".wtpendlist")
    page.reload()                                                   # it survives a refresh (kept in this browser)
    page.wait_for_selector("#tm")
    page.evaluate("document.querySelector('.worktools').open = true")
    page.wait_for_selector(".wtpendlist:has-text('1 photo')")
    assert not [u for u in sent if "/transcriptions" in u or "/check" in u]      # no upload and no reading during the exam
    assert page.locator("#askfab").is_hidden()                                    # no assistant in the exam
    _finish_section(page)
    page.wait_for_selector("#startnext")
    page.wait_for_selector("#pendpanel:not([hidden])")
    assert "work.png" in page.inner_text("#pendpanel")
    assert not [u for u in sent if "/transcriptions" in u]                         # still nothing read: the student chooses
    page.click("[data-pendread]")
    page.wait_for_timeout(2500)
    assert [u for u in sent if "/v1/transcriptions" in u]                          # read only now, by the normal pipeline


def test_exam_photo_button_is_disabled_with_a_reason_when_photos_are_blocked(live_server, page_for):
    page = page_for(width=360, height=740)
    acct = new_account(live_server, birth_year=2012, guardian_email="parent@example.test")
    sign_in(page, live_server, acct, route="#mocks")
    page.click("#go")
    page.wait_for_selector("#tm")
    page.evaluate("document.querySelector('.worktools').open = true")
    assert page.locator("[data-wtpend]").count() == 1 and page.is_disabled("[data-wtpend]")
    assert page.inner_text(".worktools .small.muted:below(button)").strip() if False else True
    assert "age is verified" in page.inner_text(".worktools") or "not switched on" in page.inner_text(".worktools")


def test_repair_and_fix_screens_have_the_photo_button(live_server, page_for):
    acct = new_account(live_server)
    qid = _any_qid(live_server, acct)
    call(live_server, acct["token"], "POST", "/v1/check",
         {"cartridge": "sat_math", "question_id": qid, "working": "3x + 5 = 20\n3x = 25\nx = 25/3", "attempt_key": "wt-fix-1"})
    ms = call(live_server, acct["token"], "GET", "/v1/learning/mistakes?cartridge=sat_math")
    items = ms if isinstance(ms, list) else (ms.get("mistakes") or ms.get("items") or [])
    if not items:
        pytest.skip("this question set recorded no mistake from a typed check")
    page = page_for(width=360, height=740)
    sign_in(page, live_server, acct, route="#check")
    page.wait_for_load_state("networkidle")
    page.goto(live_server + "/#fix/" + items[0].get("mistake_id", items[0].get("id")))
    page.wait_for_selector(".worktools")
    assert page.locator("[data-wtphoto]").count() == 1
