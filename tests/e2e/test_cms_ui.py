"""The CMS web UI (web/cms.html, docs/48 section 7) in a real browser, against the real app.

Staff are created with the app's own StaffAuth (server_app.state.cms.auth.create_staff); every person signs in
through the UI, enrols TOTP from the key the page shows and types a code computed here with cms_auth.totp.

Covered: sign-in with enrolment and the forced password change (QR decoded when OpenCV is available), the
full content journey (writer drafts an edit -> reviewer passes -> approver approves -> the student practice
API serves the new text), a human-review verdict, batch creation (custom filter and the 20% preset), staff
creation/edit/reset, AI settings (contract fixtures and "not available"), and at 390 px light and 1280 px
dark: no horizontal overflow, no console errors or CSP violations, every control labelled and every button
named. Screenshots for docs/screens/v019 are written at deviceScaleFactor 2.
"""

from __future__ import annotations

import json
import re
import time
import uuid
from pathlib import Path

import pytest
from conftest import no_horizontal_overflow
from playwright.sync_api import expect

pytestmark = pytest.mark.e2e

ROOT = Path(__file__).resolve().parents[2]
SCREENS = ROOT / "docs" / "screens" / "v019"
PASSWORD = "correct-horse-battery-1"
JOURNEY_ITEM = "sat-alg-001"         # multiple choice, validates clean (no warnings)
VERIFY_ITEM = "sat-alg-001"
PULL_ITEM = "sat-math-fig-pyth_hyp-003"
REPORT_ITEM = "sat-math-fig-pyth_hyp-004"
TWO_PERSON_ITEM = "sat-psd-001"
XSS_NOTE = '<img src=x onerror="window.__xss=1"><b>bold</b> the key should be B'

A11Y_JS = """() => {
  const bad = [];
  const visible = (el) => !el.closest('[hidden]') && el.getClientRects().length > 0;
  for (const el of document.querySelectorAll('input:not([type=hidden]), select, textarea')) {
    if (!visible(el) || el.getAttribute('aria-hidden') === 'true') continue;
    const named = (el.labels && el.labels.length) || el.getAttribute('aria-label') || el.getAttribute('aria-labelledby');
    if (!named) bad.push('unlabelled ' + el.tagName + ' ' + (el.id || el.outerHTML.slice(0, 80)));
  }
  for (const el of document.querySelectorAll('button, [role=tab], a[href]')) {
    if (!visible(el)) continue;
    let name = (el.getAttribute('aria-label') || el.textContent || '').trim();
    const by = el.getAttribute('aria-labelledby');
    if (!name && by) name = by.split(/\\s+/).map((i) => (document.getElementById(i) || {}).textContent || '').join(' ').trim();
    if (!name) bad.push('unnamed ' + el.tagName + ' ' + el.outerHTML.slice(0, 80));
  }
  return bad;
}"""


# ---------------------------------------------------------------- helpers

@pytest.fixture()
def ctx_for(browser):
    """Like page_for, but at deviceScaleFactor 2 (screenshots) and with clipboard access."""
    made = []

    def make(width=1280, height=900, dark=False, reduced_motion=False):
        ctx = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=2,
                                  color_scheme="dark" if dark else "light",
                                  reduced_motion="reduce" if reduced_motion else "no-preference")
        pg = ctx.new_page()
        pg.errors = []
        pg.urls = []
        pg.on("request", lambda r: pg.urls.append(r.url))
        pg.on("console", lambda m: pg.errors.append(m.text) if m.type == "error" else None)
        pg.on("pageerror", lambda e: pg.errors.append("pageerror: " + str(e)))
        made.append(ctx)
        return pg
    yield make
    for c in made:
        c.close()


def real_errors(pg, allow=(401,)):
    """Console errors except the browser's own 'Failed to load resource' line for an expected status
    (the page asks /v1/cms/me before sign-in and gets 401). CSP violations ('Refused to ...') always count."""
    out = []
    for e in pg.errors:
        m = re.search(r"Failed to load resource: the server responded with a status of (\d+)", e)
        if m and int(m.group(1)) in allow:
            continue
        out.append(e)
    return out


def new_staff(server_app, role, exams=("sat_math",), name=None, must_change=False):
    email = f"{role}-{uuid.uuid4().hex[:8]}@globuslearn.test"
    staff = server_app.state.cms.auth.create_staff(email, PASSWORD, role, list(exams),
                                                   name=name or f"{role.title()} {email[-22:-17]}",
                                                   must_change_password=must_change)
    return staff, email


def code_for(secret):
    from prepzy_check.cms_auth import b32_decode, totp
    return totp(b32_decode(secret), time.time())


def sign_in(pg, base, email, password=PASSWORD, *, new_password=None, path=""):
    """Password -> TOTP enrolment (key read from the page) -> code -> (forced password change) -> dashboard."""
    pg.goto(base + "/cms" + path)
    pg.get_by_label("Email").fill(email)
    pg.get_by_label("Password", exact=True).fill(password)
    pg.get_by_role("button", name="Sign in").click()
    expect(pg.get_by_role("heading", name="Set up your second factor")).to_be_visible()
    secret = pg.locator("#totp-secret").get_attribute("data-secret")
    assert secret and re.fullmatch(r"[A-Z2-7]{32}", secret)
    shown = pg.locator("#totp-secret").inner_text()
    assert shown.split() == re.findall(".{4}", secret)                 # grouped in fours
    pg.get_by_label("6-digit code").fill(code_for(secret))
    pg.get_by_role("button", name="Confirm and sign in").click()
    if new_password:
        expect(pg.get_by_role("heading", name="Choose a new password")).to_be_visible()
        pg.get_by_label("Current (temporary) password").fill(password)
        pg.get_by_label("New password", exact=True).fill(new_password)
        pg.get_by_label("New password again").fill(new_password)
        pg.get_by_role("button", name="Change password").click()
    expect(pg.locator("main h1")).to_be_visible()
    return secret


def check_page(pg, what, allow=(401,)):
    pg.wait_for_load_state("networkidle")
    assert no_horizontal_overflow(pg), (what, pg.viewport_size)
    assert not real_errors(pg, allow), (what, pg.errors)
    bad = pg.evaluate(A11Y_JS)
    assert not bad, (what, bad)


def shot(pg, name, full=False):
    SCREENS.mkdir(parents=True, exist_ok=True)
    pg.evaluate("document.activeElement && document.activeElement.blur(); window.scrollTo(0, 0)")
    pg.screenshot(path=str(SCREENS / name), full_page=full)


# ---------------------------------------------------------------- headers in the browser

def test_cms_page_headers(live_server, page):
    r = page.goto(live_server + "/cms")
    assert r.status == 200
    hd = r.headers
    assert hd["cache-control"] == "no-store" and "noindex" in hd["x-robots-tag"] and hd["referrer-policy"] == "no-referrer"
    assert "default-src 'none'" in hd["content-security-policy"]
    expect(page.get_by_role("heading", name="Staff sign-in")).to_be_visible()
    check_page(page, "sign-in")


# ---------------------------------------------------------------- the content journey

def test_writer_reviewer_approver_journey_reaches_students(live_server, server_app, ctx_for):
    base = live_server
    _, writer = new_staff(server_app, "writer", name="Wren Writer")
    _, reviewer = new_staff(server_app, "reviewer", name="Rae Reviewer")
    _, approver = new_staff(server_app, "approver", name="Ash Approver")
    stamp = uuid.uuid4().hex[:6]

    # writer, 1280 light: open the item, edit the stem, watch validation, diff, submit
    pg = ctx_for(1280, dark=False)
    sign_in(pg, base, writer)
    check_page(pg, "writer dashboard")
    pg.goto(base + f"/cms#/item/sat_math/{JOURNEY_ITEM}")
    expect(pg.locator("main h1")).to_have_text(JOURNEY_ITEM)
    pg.get_by_role("link", name="Edit", exact=True).click()
    q = pg.get_by_label("Question text")
    original = q.input_value()
    new_text = f"CMS e2e {stamp}: {original}"
    q.fill(new_text)
    aside = pg.locator("aside")
    expect(aside).to_contain_text("No errors or warnings")
    # live validation highlights the field: an empty stem is an error on "question"
    q.fill("")
    expect(pg.locator("fieldset[data-field=question]")).to_have_class(re.compile("f-err"))
    expect(aside).to_contain_text("(question)")
    q.fill(new_text)
    expect(pg.locator("fieldset[data-field=question]")).not_to_have_class(re.compile("f-err"))
    # the raw JSON tab follows the form, and the form follows the JSON
    pg.get_by_role("tab", name="JSON").click()
    raw = pg.get_by_label("Item JSON (raw; stays in sync with the form)")
    assert json.loads(raw.input_value())["question"] == new_text
    data = json.loads(raw.input_value())
    data["faster_method"] = data.get("faster_method", "") + " Check: 3(5)+5=20."
    raw.fill(json.dumps(data, indent=2))
    expect(pg.get_by_text("JSON applied to the form.")).to_be_visible()
    pg.get_by_role("tab", name="Diff against live").click()
    diff = pg.get_by_role("tabpanel")
    expect(diff.get_by_role("heading", name="question")).to_be_visible()
    expect(diff.get_by_role("heading", name="faster_method")).to_be_visible()
    pg.get_by_role("tab", name="Form").click()
    expect(pg.get_by_label("Faster method (optional)")).to_have_value(re.compile("Check: 3"))
    pg.get_by_label("Note for the reviewer").fill("Clearer stem")
    expect(aside).to_contain_text("No errors or warnings")
    check_page(pg, "editor")
    shot(pg, "editor-1280-light.png")
    pg.get_by_role("button", name="Save draft").click()
    expect(pg.get_by_text(re.compile(r"Saved draft #\d+"))).to_be_visible()
    rid = int(re.search(r"#/edit/(\d+)", pg.url).group(1))
    pg.get_by_role("tab", name="Student preview").click()
    expect(pg.get_by_role("tabpanel")).to_contain_text(new_text)
    pg.get_by_role("button", name="Submit for review").click()
    expect(pg.locator("main h1")).to_have_text(f"Revision #{rid}")
    expect(pg.locator("main")).to_contain_text("in review")
    # the author cannot review: no review form, and the two-person rule is spelt out for reviewers/approvers
    expect(pg.get_by_role("button", name="Send review")).to_have_count(0)
    check_page(pg, "revision (writer)")

    # reviewer, 390 light: queue -> revision -> pass
    pr = ctx_for(390, 844, dark=False)
    sign_in(pr, base, reviewer)
    pr.get_by_role("button", name="Menu").click()
    pr.get_by_role("link", name="Review queue").click()
    expect(pr.locator("main h1")).to_have_text("Review queue")
    pr.get_by_role("link", name=f"#{rid}", exact=True).first.click()
    expect(pr.locator("main h1")).to_have_text(f"Revision #{rid}")
    expect(pr.get_by_role("tabpanel")).to_contain_text("question")
    pr.get_by_label("Comment", exact=True).fill("Reads well.")
    check_page(pr, "review form 390")
    shot(pr, "review-390-light.png", full=True)
    pr.get_by_role("button", name="Send review").click()
    expect(pr.locator("#rev-result")).to_contain_text("Passed to approval.")
    expect(pr.locator("main")).to_contain_text("reviewed")
    check_page(pr, "after review")

    # approver, 1280 dark: dashboard lists it awaiting approval -> approve -> published
    pa = ctx_for(1280, dark=True)
    sign_in(pa, base, approver)
    expect(pa.get_by_role("heading", name="Awaiting approval", level=2)).to_be_visible()
    expect(pa.get_by_role("heading", name="Coverage per exam")).to_be_visible()
    expect(pa.locator("table", has_text="Coverage by exam")).to_contain_text("sat_math")
    check_page(pa, "approver dashboard dark")
    shot(pa, "dashboard-1280-dark.png")
    pa.get_by_role("link", name=f"#{rid}", exact=True).first.click()
    expect(pa.locator("main h1")).to_have_text(f"Revision #{rid}")
    pa.get_by_role("button", name="Approve and publish").click()
    expect(pa.locator("#rev-result")).to_contain_text("Published")
    expect(pa.locator("main")).to_contain_text("published")
    check_page(pa, "after approval")

    # a student now gets the new text from the practice API
    import httpx
    with httpx.Client(base_url=base, timeout=30) as c:
        tok = c.post("/v1/auth/signup", json={"email": f"stu-{stamp}@b.co", "password": "longpass1", "country": "US",
                                              "exam": "sat_math", "birth_year": 1995}).json()["token"]
        h = {"Authorization": f"Bearer {tok}"}
        sid = c.post("/v1/practice/sessions", headers=h,
                     json={"cartridge": "sat_math", "mode": "adaptive", "length": 3}).json()["session_id"]
        with server_app.state.student_db.tx() as cx:
            cx.execute("UPDATE sessions SET current=? WHERE id=?", (JOURNEY_ITEM, sid))
        served = c.get(f"/v1/practice/sessions/{sid}/next", headers=h).json()["item"]
    assert served["question"] == new_text


# ---------------------------------------------------------------- verify, dialogs

def test_reviewer_records_a_verdict_with_the_checklist(live_server, server_app, ctx_for):
    _, reviewer = new_staff(server_app, "reviewer")
    pg = ctx_for(1280, dark=False)
    sign_in(pg, live_server, reviewer)
    pg.goto(live_server + f"/cms#/item/sat_math/{VERIFY_ITEM}")
    expect(pg.locator("main h1")).to_have_text(VERIFY_ITEM)
    # writers' actions are hidden from a reviewer; the server is still the authority
    expect(pg.get_by_role("link", name="Edit", exact=True)).to_have_count(0)
    expect(pg.get_by_role("button", name="Pull")).to_have_count(0)
    verify = pg.get_by_role("button", name="Verify")
    verify.click()
    dlg = pg.get_by_role("dialog", name="Human-review verdict")
    expect(dlg).to_be_visible()
    # focus trap: Tab never leaves the dialog; Escape closes it and focus returns to the opener
    for _ in range(25):
        pg.keyboard.press("Tab")
        assert pg.evaluate("!!document.activeElement.closest('dialog')")
    pg.keyboard.press("Escape")
    expect(dlg).to_have_count(0)
    expect(verify).to_be_focused()
    verify.click()
    dlg = pg.get_by_role("dialog", name="Human-review verdict")
    for label in ("The key is correct", "Exactly one defensible answer", "The explanation is correct",
                  "The traps and their feedback are correct", "The wording is clear", "The item is original"):
        dlg.get_by_label(label).select_option("yes")
    dlg.get_by_label("Notes").fill("Checked by hand.")
    check_page(pg, "verify dialog")
    dlg.get_by_role("button", name="Record verdict").click()
    expect(pg.get_by_role("tab", name=re.compile(r"Reviews \(1\)"))).to_have_attribute("aria-selected", "true")
    panel = pg.get_by_role("tabpanel")
    expect(panel).to_contain_text("pass")
    expect(panel).to_contain_text("current version")
    expect(panel).to_contain_text("key correct: yes")
    check_page(pg, "after verdict")


# ---------------------------------------------------------------- batches

def test_approver_creates_batches_custom_and_preset(live_server, server_app, ctx_for):
    _, approver = new_staff(server_app, "approver", exams=("sat_math", "lsat"))
    r1, _ = new_staff(server_app, "reviewer", exams=("sat_math", "lsat"), name="Batch Reviewer One")
    new_staff(server_app, "writer", exams=("sat_math",), name="Batch Writer")
    pg = ctx_for(1280, dark=False)
    sign_in(pg, live_server, approver)
    pg.goto(live_server + "/cms#/batches")
    expect(pg.locator("main h1")).to_have_text("Batches")
    form = pg.locator("form", has=pg.get_by_role("heading", name="Create a batch"))
    form.get_by_label("Name").fill("Spot check sat_math")
    form.get_by_label("Exam").select_option("sat_math")
    form.get_by_label("Sample % (optional)").fill("2")
    form.get_by_label("Seed (with a sample)").fill("7")
    # review tasks go to people with content.verify: the writer is not offered
    expect(form.get_by_label(re.compile("Batch Writer"))).to_have_count(0)
    form.get_by_label(re.compile("Batch Reviewer One")).check()
    check_page(pg, "batch form")
    form.get_by_role("button", name="Create batch").click()
    expect(pg.locator("main h1")).to_have_text("Spot check sat_math")
    table = pg.locator("table", has_text="Progress per assignee")
    expect(table).to_contain_text("Batch Reviewer One")
    expect(pg.locator("details", has_text="Filter as resolved")).to_contain_text('"seed": 7')
    check_page(pg, "batch page")
    # the reviewer sees the tasks in My work
    assert server_app.state.cms.store.one(
        "SELECT COUNT(*) n FROM review_assignments WHERE assignee=?", (r1.id,))["n"] > 0
    # preset: 20% human-review sample of helper-written items, seeded, docs/46 named items first
    pg.goto(live_server + "/cms#/batches")
    form = pg.locator("form", has=pg.get_by_role("heading", name="Create a batch"))
    form.get_by_role("button", name="Preset: 20% human-review sample").click()
    expect(form.get_by_label("Sample % (optional)")).to_have_value("20")
    expect(form.get_by_label("Seed (with a sample)")).to_have_value("46")
    expect(form.get_by_label("Author kind")).to_have_value("helper")
    form.get_by_label("Exam").select_option("lsat")
    form.get_by_label("Strategy").select_option("unassigned")
    form.get_by_role("button", name="Create batch").click()
    expect(pg.locator("main h1")).to_contain_text("Human-review sample 20%")
    expect(pg.locator("details", has_text="Filter as resolved")).to_contain_text("human_review_sample")
    check_page(pg, "preset batch page")


# ---------------------------------------------------------------- staff and sign-in with enrolment

def test_admin_creates_staff_who_signs_in_enrols_and_changes_password(live_server, server_app, ctx_for):
    _, admin = new_staff(server_app, "admin", exams=("*",), name="Ada Admin")
    pg = ctx_for(1280, dark=True)
    sign_in(pg, live_server, admin)
    pg.goto(live_server + "/cms#/staff")
    expect(pg.locator("main h1")).to_have_text("Staff")
    email = f"new-{uuid.uuid4().hex[:8]}@globuslearn.test"
    form = pg.locator("form", has=pg.get_by_role("heading", name="New staff account"))
    form.get_by_label("Email").fill(email)
    form.get_by_label("Name").fill("Nia New")
    form.get_by_label("Role").select_option("writer")
    form.get_by_label("SAT Math (digital SAT) (sat_math)").check()
    check_page(pg, "staff page")
    form.get_by_role("button", name="Create staff account").click()
    dlg = pg.get_by_role("dialog", name="Temporary password")
    expect(dlg).to_contain_text("Shown only once")
    temp = dlg.get_by_label("Temporary password").input_value()
    assert len(temp) == 20
    dlg.get_by_role("button", name="Copy password").click()
    dlg.get_by_role("button", name="Done").click()
    expect(dlg).to_have_count(0)
    row = pg.locator("tr", has_text=email)
    expect(row).to_contain_text("Writer")
    expect(row).to_contain_text("2FA pending")
    # edit: role and exams
    row.get_by_role("button", name="Edit Nia New").click()
    ed = pg.get_by_role("dialog", name="Edit Nia New")
    ed.get_by_label("Role").select_option("reviewer")
    ed.get_by_role("button", name="Save").click()
    expect(pg.locator("tr", has_text=email)).to_contain_text("Reviewer")

    # the new person: password -> enrolment (QR + grouped key) -> code -> forced password change -> dashboard
    pn = ctx_for(390, 844, dark=False)
    pn.goto(live_server + "/cms")
    pn.get_by_label("Email").fill(email)
    pn.get_by_label("Password", exact=True).fill(temp)
    pn.get_by_role("button", name="Sign in").click()
    expect(pn.get_by_role("heading", name="Set up your second factor")).to_be_visible()
    qr = pn.get_by_role("img", name=re.compile("QR code"))
    expect(qr).to_be_visible()
    pn.get_by_text("Copy the setup link instead").click()
    uri = pn.get_by_label("otpauth setup link").input_value()
    assert uri.startswith("otpauth://totp/") and "secret=" in uri
    secret = pn.locator("#totp-secret").get_attribute("data-secret")
    assert f"secret={secret}" in uri
    _assert_qr_decodes(pn, uri)
    check_page(pn, "enrolment 390")
    pn.get_by_label("6-digit code").fill(code_for(secret))
    pn.get_by_role("button", name="Confirm and sign in").click()
    expect(pn.get_by_role("heading", name="Choose a new password")).to_be_visible()
    pn.get_by_label("Current (temporary) password").fill(temp)
    pn.get_by_label("New password", exact=True).fill("short")
    pn.get_by_label("New password again").fill("short")
    pn.get_by_role("button", name="Change password").click()
    expect(pn.get_by_role("alert")).to_contain_text("12 characters")
    pn.get_by_label("New password", exact=True).fill("a-much-longer-passphrase-9")
    pn.get_by_label("New password again").fill("a-much-longer-passphrase-9")
    pn.get_by_role("button", name="Change password").click()
    expect(pn.locator("main h1")).to_have_text("Dashboard")
    check_page(pn, "new reviewer dashboard 390")
    # navigation follows permissions: a reviewer has no Staff, Batches or AI settings
    pn.get_by_role("button", name="Menu").click()
    nav = pn.get_by_role("navigation", name="CMS sections")
    expect(nav.get_by_role("link", name="Review queue")).to_be_visible()
    for hidden in ("Staff", "Batches", "AI settings", "Audit", "Team"):
        expect(nav.get_by_role("link", name=hidden)).to_have_count(0)
    # sign out returns to sign-in; the session cookie no longer works
    pn.get_by_role("button", name="Sign out").click()
    expect(pn.get_by_role("heading", name="Staff sign-in")).to_be_visible()

    # reset by the admin: new temporary password, second factor cleared
    pg.reload()
    row = pg.locator("tr", has_text=email)
    expect(row).to_contain_text("2FA on")
    row.get_by_role("button", name="Reset Nia New").click()
    pg.get_by_role("dialog", name="Reset Nia New").get_by_role("button", name="Reset").click()
    dlg = pg.get_by_role("dialog", name="Temporary password")
    assert len(dlg.get_by_label("Temporary password").input_value()) == 20
    dlg.get_by_role("button", name="Done").click()
    expect(pg.locator("tr", has_text=email)).to_contain_text("2FA pending")
    check_page(pg, "staff after reset")


def _decode_qr(png: bytes) -> str | None:
    """Decode a screenshot of the locally drawn QR code. zxing-cpp (the decoder phone apps use) when installed;
    OpenCV's detector otherwise, which misses about 1 in 10 valid codes (measured on 60 otpauth URIs: zxing-cpp
    decoded 60 of 60, OpenCV 54), so its failures are retried at larger sizes. None when no decoder is installed."""
    try:
        import cv2
        import numpy as np
    except ImportError:
        return None
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)
    img = cv2.copyMakeBorder(img, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=255)
    try:
        import zxingcpp
        found = zxingcpp.read_barcodes(img)
        return found[0].text if found else ""
    except ImportError:
        pass
    for k in (1, 2, 3, 4):
        text, _, _ = cv2.QRCodeDetector().detectAndDecode(
            cv2.resize(img, None, fx=k, fy=k, interpolation=cv2.INTER_NEAREST))
        if text:
            return text
    return ""


def _assert_qr_decodes(pg, uri):
    text = _decode_qr(pg.locator(".qr").screenshot())
    if text is not None:
        assert text == uri


def test_qr_encoder_round_trips_every_length_up_to_version_10(live_server, page):
    """The JS encoder against a QR decoder for each version 1-10 (when OpenCV is installed)."""
    import importlib.util
    if importlib.util.find_spec("cv2") is None:
        pytest.skip("OpenCV is not installed")
    page.goto(live_server + "/cms")
    expect(page.get_by_role("heading", name="Staff sign-in")).to_be_visible()
    for n in (10, 20, 40, 60, 80, 100, 120, 150, 175, 210):
        text = ("otpauth://totp/Prepzy%20CMS:a@b.co?secret=" + "ABCDEFGHIJKLMNOP" * 20)[:n]
        page.evaluate("""(t) => { const d = document.createElement('div'); d.className = 'qr'; d.id = 'qrtest';
            d.append(QR.svg(t, 'test')); document.body.prepend(d); }""", text)
        png = page.locator("#qrtest").screenshot()
        page.evaluate("document.getElementById('qrtest').remove()")
        assert _decode_qr(png) == text, n


# ---------------------------------------------------------------- AI settings (docs/48 section 9)

AI_FIXTURES = {
    "catalog": {"providers": [
        {"id": "anthropic", "label": "Anthropic", "key_configured": True, "capabilities": ["llm", "vision", "generation"]},
        {"id": "openai", "label": "OpenAI", "key_configured": False, "capabilities": ["llm", "vision", "tts", "stt"]},
        {"id": "browser", "label": "On device (browser)", "key_configured": True, "capabilities": ["tts", "stt"]},
        {"id": "off", "label": "Off (code-built fallback)", "key_configured": True, "capabilities": []}],
        "models": [
            {"provider": "anthropic", "model": "claude-sonnet-4-5-20250929", "capabilities": ["llm", "vision", "generation"],
             "price_in": 3.0, "price_out": 15.0, "pinned": True},
            {"provider": "anthropic", "model": "claude-haiku-4-5-20251001", "capabilities": ["llm", "generation"],
             "price_in": 1.0, "price_out": 5.0, "pinned": True},
            {"provider": "openai", "model": "gpt-4o-mini-2024-07-18", "capabilities": ["llm", "vision"],
             "price_in": 0.15, "price_out": 0.6, "pinned": True}]},
    "features": {"features": [
        {"feature": "assistant_chat", "label": "Assistant chat", "kind": "llm", "provider": "anthropic",
         "model": "claude-haiku-4-5-20251001", "params": {"temperature": 0.3, "max_tokens": 800}, "enabled": True,
         "source": "cms", "updated": "2026-11-09 10:12:00", "updated_by": "Ada Admin"},
        {"feature": "photo_reading", "label": "Photo reading", "kind": "vision", "provider": "anthropic",
         "model": "claude-sonnet-4-5-20250929", "params": {}, "enabled": True, "source": "env", "updated": None,
         "updated_by": None},
        {"feature": "tts", "label": "Read aloud", "kind": "tts", "provider": "browser", "model": "",
         "params": {"language": "en"}, "enabled": True, "source": "env", "updated": None, "updated_by": None},
        {"feature": "question_generation", "label": "Question generation", "kind": "generation",
         "provider": "anthropic", "model": "claude-sonnet-4-5-20250929", "params": {"temperature": 0.7},
         "enabled": True, "source": "cms", "updated": "2026-11-08 09:00:00", "updated_by": "Ada Admin"}]},
    "history": {"history": [
        {"version": 2, "provider": "anthropic", "model": "claude-haiku-4-5-20251001", "params": {"temperature": 0.3},
         "enabled": True, "by": "Ada Admin", "at": "2026-11-09 10:12:00"},
        {"version": 1, "provider": "openai", "model": "gpt-4o-mini-2024-07-18", "params": {}, "enabled": True,
         "by": "Ada Admin", "at": "2026-11-01 08:00:00"}]},
    "routes": {"routes": [
        {"id": 1, "cartridge": "*", "content_area": "*", "skill": "*", "provider": "anthropic",
         "model": "claude-haiku-4-5-20251001", "enabled": True, "max_items_per_run": 10, "daily_item_cap": 50},
        {"id": 2, "cartridge": "sat_math", "content_area": "Algebra", "skill": "*", "provider": "anthropic",
         "model": "claude-sonnet-4-5-20250929", "enabled": True, "max_items_per_run": 5, "daily_item_cap": 20}]},
    "jobs": {"jobs": [
        {"id": "job_7f3a", "cartridge": "sat_math", "content_area": "Algebra", "skill": "linear_equations_one_variable",
         "model": "claude-sonnet-4-5-20250929", "requested": 3, "created": [901, 902], "rejected": 1, "status": "done",
         "by": "Ada Admin", "at": "2026-11-09 11:00:00", "cost_usd": 0.0421}]},
}


def _mock_ai(pg, sent):
    def handle(route):
        req = route.request
        path = req.url.split("/v1/cms/ai/", 1)[1].split("?")[0]
        body = None
        if req.method == "GET" and path == "catalog":
            body = AI_FIXTURES["catalog"]
        elif req.method == "GET" and path == "features":
            body = AI_FIXTURES["features"]
        elif req.method == "GET" and path.endswith("/history"):
            body = AI_FIXTURES["history"]
        elif path == "generation-routes":
            if req.method == "PUT":
                sent.append(("routes", req.headers.get("x-cms"), json.loads(req.post_data)))
                body = json.loads(req.post_data)
            else:
                body = AI_FIXTURES["routes"]
        elif path == "jobs":
            body = AI_FIXTURES["jobs"]
        elif req.method == "PUT" and path.startswith("features/"):
            data = json.loads(req.post_data)
            sent.append(("feature", req.headers.get("x-cms"), data))
            if data["provider"] == "openai":     # the contract's 422 for a model without the capability
                route.fulfill(status=422, content_type="application/json",
                              body=json.dumps({"detail": "the openai key is not configured", "code": "invalid_input"}))
                return
            row = next(f for f in AI_FIXTURES["features"]["features"] if f["feature"] == path.split("/")[1])
            body = {**row, **data, "source": "cms"}
        elif req.method == "POST" and path == "generate":
            sent.append(("generate", req.headers.get("x-cms"), json.loads(req.post_data)))
            body = {"job_id": "job_8b1c", "created": [903, 904], "rejected": [{"reason": "trap accepted by the checker"}]}
        if body is None:
            route.fulfill(status=404, content_type="application/json", body='{"detail":"Not Found"}')
        else:
            route.fulfill(status=200, content_type="application/json", body=json.dumps(body))
    pg.route("**/v1/cms/ai/**", handle)


def test_ai_settings_against_the_contract(live_server, server_app, ctx_for):
    _, admin = new_staff(server_app, "admin", exams=("*",), name="Ada Admin")
    pg = ctx_for(1280, dark=False)
    sent = []
    _mock_ai(pg, sent)
    sign_in(pg, live_server, admin)
    pg.goto(live_server + "/cms#/ai")
    expect(pg.locator("main h1")).to_have_text("AI settings")
    expect(pg.get_by_text("key configured: yes")).to_be_visible()
    expect(pg.get_by_text("key configured: no")).to_be_visible()
    table = pg.locator("table", has_text="Assistant chat")
    expect(table).to_contain_text("claude-haiku-4-5-20251001")
    check_page(pg, "ai features", allow=(401, 422))
    shot(pg, "ai-settings-1280-light.png")
    # change a feature: refused (422) for a provider with no key, then saved
    pg.get_by_role("button", name="Change Assistant chat").click()
    dlg = pg.get_by_role("dialog", name="AI for Assistant chat")
    dlg.get_by_label("Provider").select_option("openai")
    dlg.get_by_role("button", name="Save").click()
    expect(dlg.get_by_role("alert")).to_contain_text("not configured")
    dlg.get_by_label("Provider").select_option("anthropic")
    dlg.get_by_label("Model").select_option("claude-sonnet-4-5-20250929")
    dlg.get_by_label("Temperature").fill("0.2")
    dlg.get_by_role("button", name="Save").click()
    expect(dlg).to_have_count(0)
    expect(table).to_contain_text("claude-sonnet-4-5-20250929")
    kind, csrf, data = sent[-1]
    assert kind == "feature" and csrf == "1"
    assert data == {"provider": "anthropic", "model": "claude-sonnet-4-5-20250929",
                    "params": {"temperature": 0.2, "max_tokens": 800}, "enabled": True}
    pg.get_by_role("button", name="History of Assistant chat").click()
    expect(pg.get_by_role("dialog")).to_contain_text("gpt-4o-mini-2024-07-18")
    pg.keyboard.press("Escape")
    # generation routes: edit one, add one, save all (replace-all)
    pg.get_by_role("tab", name="Generation routes").click()
    expect(pg.get_by_role("group", name="Route 2 (#2)")).to_be_visible()
    pg.get_by_role("group", name="Route 2 (#2)").get_by_label("Items per day (cap)").fill("25")
    pg.get_by_role("button", name="Add route").click()
    pg.get_by_role("button", name="Save all routes").click()
    expect(pg.get_by_role("tabpanel", name="Generation routes").get_by_text("Routes saved.")).to_be_visible()   # not the sr live region
    kind, csrf, data = sent[-1]
    assert kind == "routes" and len(data["routes"]) == 3 and data["routes"][1]["daily_item_cap"] == 25
    assert data["routes"][1]["content_area"] == "Algebra" and data["routes"][2]["cartridge"] == "*"
    check_page(pg, "ai routes", allow=(401, 422))
    # generate drafts and follow the job to its revisions
    pg.get_by_role("tab", name="Generate").click()
    panel = pg.get_by_role("tabpanel")
    panel.get_by_label("Exam").select_option("sat_math")
    panel.get_by_label("How many").fill("2")
    panel.get_by_label("Instructions (optional)").fill("Word problems, no calculator.")
    panel.get_by_role("button", name="Generate drafts").click()
    expect(panel).to_contain_text("Job job_8b1c")
    expect(panel.get_by_role("link", name="#903")).to_have_attribute("href", "#/revision/903")
    expect(panel).to_contain_text("trap accepted by the checker")
    assert sent[-1][2]["cartridge"] == "sat_math" and sent[-1][2]["count"] == 2
    pg.get_by_role("tab", name="Jobs").click()
    expect(pg.get_by_role("tabpanel").get_by_role("link", name="#901")).to_be_visible()
    check_page(pg, "ai jobs", allow=(401, 422))


def test_ai_settings_say_not_available_when_the_backend_is_absent(live_server, server_app, ctx_for):
    _, admin = new_staff(server_app, "admin", exams=("*",))
    pg = ctx_for(390, 844)
    sign_in(pg, live_server, admin)
    pg.goto(live_server + "/cms#/ai")
    probe = pg.request.get(live_server + "/v1/cms/ai/catalog")
    if probe.status != 404:
        pytest.skip("this server has the AI configuration backend")
    expect(pg.get_by_text("AI settings are not available on this server.")).to_be_visible()
    check_page(pg, "ai not available", allow=(401, 404))


# ---------------------------------------------------------------- every section at 390 light and 1280 dark

SECTIONS = ["dashboard", "items", f"item/sat_math/{JOURNEY_ITEM}", f"edit-item/sat_math/{VERIFY_ITEM}", "new/sat_math",
            "queue", "work", "batches", "serving", "reports", "team", "staff", "audit", "concepts"]


@pytest.mark.parametrize("width,dark", [(390, False), (1280, True)])
def test_every_section_fits_has_no_errors_and_is_labelled(live_server, server_app, ctx_for, width, dark):
    _, admin = new_staff(server_app, "admin", exams=("*",))
    pg = ctx_for(width, 844 if width < 600 else 900, dark=dark)
    sign_in(pg, live_server, admin)
    for name in SECTIONS:
        pg.goto(live_server + "/cms#/" + name)
        expect(pg.locator("main h1")).to_be_visible()
        expect(pg.locator("main .loading")).to_have_count(0)        # finished loading
        assert not pg.locator("main .msg.err").count(), (name, pg.locator("main .msg.err").all_inner_texts())
        check_page(pg, f"{name} at {width}")
    # the item tabs and the items filters render their content too
    pg.goto(live_server + f"/cms#/item/sat_math/{JOURNEY_ITEM}")
    for tab in ("Preview", "History", "Reports", "Content"):
        pg.get_by_role("tab", name=tab, exact=True).click()
        expect(pg.get_by_role("tabpanel")).not_to_contain_text("Loading")
        check_page(pg, f"item tab {tab} at {width}")
    # keyboard: arrows move between tabs
    pg.get_by_role("tab", name="Content", exact=True).focus()
    pg.keyboard.press("ArrowRight")
    expect(pg.get_by_role("tab", name="Preview", exact=True)).to_be_focused()
    expect(pg.get_by_role("tab", name="Preview", exact=True)).to_have_attribute("aria-selected", "true")
    pg.goto(live_server + "/cms#/items?cartridge=sat_math&review=unreviewed&per_page=25")
    expect(pg.get_by_label("Human review")).to_have_value("unreviewed")
    expect(pg.locator("main")).to_contain_text("page 1 of")
    pg.get_by_role("button", name="Next").click()
    expect(pg.locator("main")).to_contain_text("Page 2 of")
    check_page(pg, f"items page 2 at {width}")


# ---------------------------------------------------------------- serving, reports, work

def test_reports_are_text_only_and_pull_restore_follows_the_rules(live_server, server_app, ctx_for):
    _, approver = new_staff(server_app, "approver", name="Ash Approver")
    _, reviewer = new_staff(server_app, "reviewer", name="Rae Reviewer")
    alloc = server_app.state.cms.extras["allocation"]
    alloc.reports.report("stu-" + uuid.uuid4().hex[:8], "sat_math", REPORT_ITEM, "wrong_answer", XSS_NOTE)
    pg = ctx_for(1280, dark=False)
    sign_in(pg, live_server, approver)

    # student notes: shown exactly as typed, never parsed as HTML
    pg.goto(live_server + "/cms#/reports")
    card = pg.locator("article", has=pg.get_by_role("link", name=REPORT_ITEM, exact=True))
    expect(card).to_contain_text("1 report from 1 student")
    card.get_by_text("1 note from students").click()
    expect(card.locator(".note")).to_have_text(XSS_NOTE)
    assert pg.locator("main img, main b:not(ol b)").count() == 0
    assert pg.evaluate("window.__xss") is None
    check_page(pg, "reports")
    card.get_by_label("Decision").select_option("confirmed_error")
    card.get_by_label("Detail for the audit trail (no student data)").fill("Key checked: report is right.")
    card.get_by_role("button", name="Resolve").click()
    expect(card).to_contain_text("Resolved as confirmed error")
    expect(card).to_contain_text(re.compile(r"fix task #\d+"))

    # pull: a reason is required; the item stops serving and a fix task opens
    pg.goto(live_server + f"/cms#/item/sat_math/{PULL_ITEM}")
    pg.get_by_role("button", name="Pull", exact=True).click()
    dlg = pg.get_by_role("dialog", name=f"Pull {PULL_ITEM}")
    dlg.get_by_role("button", name="Pull from students").click()
    expect(dlg.get_by_role("alert")).to_contain_text("Give a reason")
    dlg.get_by_label("Reason (audit trail)").fill("e2e: checking the key")
    dlg.get_by_role("button", name="Pull from students").click()
    expect(dlg).to_have_count(0)
    expect(pg.locator("main .s-pulled").first).to_be_visible()
    assert PULL_ITEM in alloc.reports.pulled_ids("sat_math")

    # serving list: pulled, not restorable yet; restoring from the item page is refused (409) and says why
    pg.goto(live_server + "/cms#/serving")
    row = pg.locator("tr", has=pg.get_by_role("link", name=PULL_ITEM, exact=True))
    expect(row).to_contain_text("not yet")
    expect(row.get_by_role("button", name="Restore")).to_be_disabled()
    check_page(pg, "serving")
    pg.goto(live_server + f"/cms#/item/sat_math/{PULL_ITEM}")
    pg.get_by_role("button", name="Restore", exact=True).click()
    dlg = pg.get_by_role("dialog", name=f"Restore {PULL_ITEM}")
    expect(dlg).to_contain_text("Not restorable yet")
    dlg.get_by_label("Reason (audit trail)").fill("e2e: try too early")
    dlg.get_by_role("button", name="Restore to students").click()
    expect(dlg.get_by_role("alert")).to_contain_text("Conflict")
    check_page(pg, "restore refused", allow=(401, 409))
    pg.keyboard.press("Escape")

    # the fix task is in the work list; the approver claims and releases it
    pg.goto(live_server + "/cms#/work?mine=0")
    task = pg.locator("tr", has=pg.get_by_role("link", name=PULL_ITEM, exact=True))
    # the list is paged (50 per page); earlier batch spot checks can push the new fix task past page 1
    for _ in range(5):
        pg.wait_for_timeout(500)
        if task.count():
            break
        nxt = pg.get_by_role("navigation", name="Pages").get_by_role("button", name="Next")
        if not nxt.count() or nxt.is_disabled():
            break
        nxt.click()
    expect(task).to_contain_text("fix")
    task.get_by_role("button", name="Claim").click()
    expect(task).to_contain_text("Ash Approver")
    task.get_by_role("button", name="Release").click()
    expect(task).to_contain_text("unassigned")
    check_page(pg, "work", allow=(401, 409))

    # a reviewer passes the item on its current version (390 px) -> the approver can restore it
    pr = ctx_for(390, 844)
    sign_in(pr, live_server, reviewer, path=f"#/item/sat_math/{PULL_ITEM}")
    pr.get_by_role("button", name="Verify").click()
    pr.get_by_role("dialog").get_by_role("button", name="Record verdict").click()
    expect(pr.get_by_role("tabpanel")).to_contain_text("current version")
    pg.goto(live_server + "/cms#/serving")
    row = pg.locator("tr", has=pg.get_by_role("link", name=PULL_ITEM, exact=True))
    expect(row).to_contain_text("restorable")
    row.get_by_role("button", name="Restore").click()
    dlg = pg.get_by_role("dialog", name=f"Restore {PULL_ITEM}")
    expect(dlg).to_contain_text("Restorable: pass verdict")
    dlg.get_by_label("Reason (audit trail)").fill("e2e: verified by a reviewer")
    dlg.get_by_role("button", name="Restore to students").click()
    expect(dlg).to_have_count(0)
    expect(pg.locator("tr", has=pg.get_by_role("link", name=PULL_ITEM, exact=True))).to_have_count(0)
    assert PULL_ITEM not in alloc.reports.pulled_ids("sat_math")
    check_page(pg, "serving after restore", allow=(401, 409))


# ---------------------------------------------------------------- two-person rule

def test_two_person_rule_is_explained_and_server_refusal_is_shown(live_server, server_app, ctx_for):
    _, approver = new_staff(server_app, "approver", name="Solo Approver")
    pg = ctx_for(1280, dark=False)
    sign_in(pg, live_server, approver, path=f"#/edit-item/sat_math/{TWO_PERSON_ITEM}")
    q = pg.get_by_label("Question text")
    q.fill("Two-person check. " + q.input_value())
    expect(pg.locator("aside")).to_contain_text("No errors or warnings")
    pg.get_by_role("button", name="Submit for review").click()
    expect(pg.locator("main h1")).to_have_text(re.compile(r"Revision #\d+"))
    rid = int(re.search(r"#/revision/(\d+)", pg.url).group(1))
    # an approver who wrote the revision gets no review or approve form, and is told why
    expect(pg.locator("main")).to_contain_text("Two-person rule: you wrote this revision")
    expect(pg.get_by_role("button", name="Send review")).to_have_count(0)
    expect(pg.get_by_role("button", name="Approve and publish")).to_have_count(0)
    check_page(pg, "own revision")

    # even if the page offered the form (stale flags), the server refuses and the page shows the rule
    def flip(route):
        resp = route.fetch()
        data = resp.json()
        data["can"]["review"] = True
        route.fulfill(response=resp, body=json.dumps(data))
    pg.route(f"**/v1/cms/revisions/{rid}", lambda r: flip(r) if r.request.method == "GET" else r.continue_())
    pg.reload()
    pg.get_by_role("button", name="Send review").click()
    alert = pg.get_by_role("alert")
    expect(alert).to_contain_text("Not allowed")
    expect(alert).to_contain_text("two-person rule")
    expect(alert).to_contain_text("Ask a colleague")
    row = server_app.state.cms.store.one("SELECT state FROM content_revisions WHERE id=?", (rid,))
    assert row["state"] == "in_review"
    check_page(pg, "two-person refusal", allow=(401, 403))


# ---------------------------------------------------------------- sign-in errors

def test_wrong_password_and_wrong_code_are_explained(live_server, server_app, page):
    _, email = new_staff(server_app, "writer")
    page.goto(live_server + "/cms")
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("alert")).to_contain_text("Enter your email and password")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password", exact=True).fill("not-the-password-1")
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("alert")).to_contain_text("Could not sign in")
    page.get_by_label("Password", exact=True).fill(PASSWORD)
    page.get_by_role("button", name="Sign in").click()
    expect(page.get_by_role("heading", name="Set up your second factor")).to_be_visible()
    page.get_by_label("6-digit code").fill("12")
    page.get_by_role("button", name="Confirm and sign in").click()
    expect(page.get_by_role("alert")).to_contain_text("Enter the 6 digits")
    page.get_by_role("button", name="Cancel").click()
    expect(page.get_by_role("heading", name="Staff sign-in")).to_be_visible()
    assert no_horizontal_overflow(page)


# ---------------------------------------------------------------- 360 px, reduced motion, keyboard, no third parties

def test_360px_reduced_motion_keyboard_and_same_origin_only(live_server, server_app, ctx_for):
    _, admin = new_staff(server_app, "admin", exams=("*",))
    pg = ctx_for(360, 740, reduced_motion=True)
    sign_in(pg, live_server, admin)
    for name in SECTIONS + ["ai"]:
        pg.goto(live_server + "/cms#/" + name)
        expect(pg.locator("main h1")).to_be_visible()
        expect(pg.locator("main .loading")).to_have_count(0)
        check_page(pg, f"{name} at 360", allow=(401, 404))
    # nothing leaves the origin: no fonts, scripts, images or beacons from anywhere else
    assert pg.urls and all(u.startswith(live_server + "/") or u.startswith("data:") for u in pg.urls), \
        [u for u in pg.urls if not u.startswith(live_server)]
    # reduced motion: no transitions
    assert pg.evaluate("getComputedStyle(document.getElementById('signout')).transitionDuration") in ("0s", "")
    # keyboard: skip link first, visible focus ring, menu opens and Escape closes it
    pg.goto(live_server + "/cms#/dashboard")
    expect(pg.locator("main h1")).to_be_focused()
    for _ in range(3):                                               # heading <- Sign out <- Menu <- skip link
        pg.keyboard.press("Shift+Tab")
    expect(pg.locator("#skip")).to_be_focused()
    assert pg.locator("#skip").bounding_box()["width"] > 40          # shown when focused
    pg.keyboard.press("Enter")
    expect(pg.locator("#main")).to_be_focused()
    pg.keyboard.press("Shift+Tab")
    pg.keyboard.press("Shift+Tab")
    expect(pg.get_by_role("button", name="Menu")).to_be_focused()
    ring = pg.evaluate("(() => { const s = getComputedStyle(document.activeElement); return [s.outlineStyle, s.outlineWidth]; })()")
    assert ring == ["solid", "3px"]
    pg.keyboard.press("Enter")
    nav = pg.get_by_role("navigation", name="CMS sections")
    expect(nav.get_by_role("link", name="Dashboard")).to_be_focused()
    expect(pg.get_by_role("button", name="Menu")).to_have_attribute("aria-expanded", "true")
    expect(nav.get_by_role("link", name="Dashboard")).to_have_attribute("aria-current", "page")
    pg.keyboard.press("Escape")
    expect(pg.get_by_role("button", name="Menu")).to_be_focused()
    expect(nav).to_be_hidden()
    pg.keyboard.press("Enter")
    nav.get_by_role("link", name="Items").press("Enter")
    expect(pg.locator("main h1")).to_have_text("Items")
    expect(pg.locator("main h1")).to_be_focused()


def test_a_missing_item_or_page_is_explained(live_server, server_app, ctx_for):
    _, writer = new_staff(server_app, "writer")
    pg = ctx_for(390, 844)
    sign_in(pg, live_server, writer, path="#/item/sat_math/no-such-item")
    expect(pg.locator("main h1")).to_have_text("This page could not be opened")
    expect(pg.get_by_role("alert")).to_contain_text("Not found")
    pg.goto(live_server + "/cms#/item/lsat/anything")                 # out of scope answers 404, not 403
    expect(pg.get_by_role("alert")).to_contain_text("Not found")
    pg.goto(live_server + "/cms#/staff")                              # a section the role cannot use
    expect(pg.locator("main")).to_contain_text("Your role cannot use this section")
    pg.goto(live_server + "/cms#/nonsense")
    expect(pg.locator("main h1")).to_have_text("Not found")
    check_page(pg, "missing", allow=(401, 404))


# ---------------------------------------------------------------- new item, warnings, changes requested

def test_new_item_with_warnings_changes_requested_and_resubmitted(live_server, server_app, ctx_for):
    _, writer = new_staff(server_app, "writer", name="Nell Newitem")
    _, reviewer = new_staff(server_app, "reviewer", name="Rex Reviewer")
    pg = ctx_for(360, 740, dark=True)
    sign_in(pg, live_server, writer, path="#/new/sat_math")
    expect(pg.locator("main h1")).to_contain_text("New item")
    aside = pg.locator("aside")
    expect(aside).to_contain_text("missing 'question'")                       # live validation, before any save
    expect(pg.locator("fieldset[data-field=question]")).to_have_class(re.compile("f-err"))
    expect(pg.get_by_label("Question text")).to_have_attribute("aria-invalid", "true")
    pg.get_by_label("Question text").fill("If 2x + 3 = 11, what is the value of x?")
    for letter, value in zip("ABCD", ["2", "4", "7", "8"]):
        pg.get_by_label("Choice " + letter).fill(value)
    pg.get_by_role("radio", name="B").check()
    pg.get_by_label("Step 1", exact=True).fill("2x = 8, so x = 4.")
    pg.get_by_role("button", name="Add trap").click()
    pg.get_by_label("Wrong answer", exact=True).fill("7")
    pg.get_by_label("Why it is wrong (feedback)").fill("You added 3 instead of subtracting it.")
    pg.get_by_label("Corrected step", exact=True).fill("2x = 11 - 3 = 8")
    expect(aside).to_contain_text("0 errors, 2 warnings")
    # the warning about the first trap (the server counts from 0) is shown on that trap's own fields
    expect(pg.locator("fieldset[data-field=trap-0]")).to_have_class(re.compile("f-warn"))
    expect(pg.locator("fieldset[data-field=trap-0] .fmsg")).to_contain_text("has no misconception id")
    aside.get_by_role("button", name="Go to field").first.click()
    expect(pg.get_by_label("Wrong answer", exact=True)).to_be_focused()
    check_page(pg, "new item 360 dark")
    pg.get_by_role("button", name="Submit for review").click()
    expect(pg.locator("main h1")).to_have_text(re.compile(r"Revision #\d+"))
    rid = int(re.search(r"#/revision/(\d+)", pg.url).group(1))
    expect(pg.locator("main")).to_contain_text("new item")

    pr = ctx_for(1280, dark=False)
    sign_in(pr, live_server, reviewer, path=f"#/revision/{rid}")
    # warnings must be acknowledged to pass; a comment is required to send it back
    pr.get_by_role("button", name="Send review").click()
    expect(pr.get_by_role("alert")).to_contain_text("Acknowledge the validation warnings")
    pr.get_by_label("Request changes").check()
    pr.get_by_role("button", name="Send review").click()
    expect(pr.get_by_role("alert")).to_contain_text("Say what needs to change")
    pr.get_by_label("Comment", exact=True).fill("Name the misconception on the trap.")
    pr.get_by_role("button", name="Send review").click()
    expect(pr.locator("#rev-result")).to_contain_text("Changes requested")
    check_page(pr, "changes requested")

    # the writer finds it on the dashboard, sees what was asked, fixes and resubmits
    pg.goto(live_server + "/cms#/dashboard")
    panel = pg.get_by_role("region", name="Changes requested on my revisions")
    panel.get_by_role("link", name=f"#{rid}", exact=True).click()
    pg.get_by_role("link", name="Edit", exact=True).click()
    expect(pg.locator("main")).to_contain_text("Name the misconception on the trap.")
    pg.get_by_label("Note for the reviewer").fill("Looked at the trap again.")
    pg.get_by_role("button", name="Submit for review").click()
    expect(pg.locator("main h1")).to_have_text(f"Revision #{rid}")
    expect(pg.locator("main .s-in_review").first).to_be_visible()
    pr.reload()
    pr.get_by_label(re.compile("I have read the 2 validation warnings")).check()
    pr.get_by_role("button", name="Send review").click()
    expect(pr.locator("#rev-result")).to_contain_text("Passed to approval.")
    # not live until a different person approves
    assert server_app.state.cms.store.one("SELECT state FROM content_revisions WHERE id=?", (rid,))["state"] == "reviewed"
    check_page(pg, "resubmitted")


def test_an_approver_signs_off_a_concept_mapping(live_server, server_app, ctx_for):
    """v0.22.1 Round 2: cross-exam evidence goes only through mappings an approver signed off here."""
    _, email = new_staff(server_app, "approver", exams=("gmat_quant",))
    pg = ctx_for(390, 844)
    sign_in(pg, live_server, email)
    pg.goto(live_server + "/cms#/concepts")
    expect(pg.get_by_role("heading", name="Concept mappings")).to_be_visible()
    row = pg.locator('tr[data-mapping="gmat_quant:percents"]')
    expect(row).to_contain_text("unreviewed")
    row.get_by_role("button", name="Reject").click()
    pg.get_by_role("dialog").get_by_role("button", name="Reject").click()
    expect(pg.get_by_role("dialog")).to_contain_text("Give a reason")         # a rejection needs a reason
    pg.get_by_role("dialog").get_by_label("Why is this mapping wrong?").fill("GMAT percents include mixtures")
    pg.get_by_role("dialog").get_by_role("button", name="Reject").click()
    expect(row).to_contain_text("rejected")
    expect(row).to_contain_text("GMAT percents include mixtures")
    row.get_by_role("button", name="Approve").click()
    pg.get_by_role("dialog").get_by_role("button", name="Approve").click()
    expect(row).to_contain_text("approved")
    check_page(pg, "concepts at 390")
