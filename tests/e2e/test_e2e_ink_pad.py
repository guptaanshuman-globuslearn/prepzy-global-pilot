"""v0.22.1: write working on screen (finger, stylus or mouse), send it, and review what was read. The raw strokes
travel with the rendered page and are stored unchanged as an original (docs/54)."""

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


@pytest.mark.parametrize("width", [390, 1280])
def test_write_on_screen_sends_pages_and_raw_strokes(live_server, server_app, page_for, fake_llm, transcription_on, width):
    page = page_for(width=width, height=900)
    acct = new_account(live_server)
    sign_in(page, live_server, acct, route="#check")
    page.wait_for_selector("#inkmode")
    page.click("#inkmode")
    page.wait_for_selector("#inkcv")
    assert page.get_attribute("#inkmode", "aria-pressed") == "true"
    page.locator("#inkcv").scroll_into_view_if_needed()
    box = page.locator("#inkcv").bounding_box()
    for row in range(2):                                   # two lines of "writing"
        y = box["y"] + 60 + row * 70
        page.mouse.move(box["x"] + 40, y)
        page.mouse.down()
        for k in range(1, 12):
            page.mouse.move(box["x"] + 40 + k * 14, y + (k % 3) * 4)
        page.mouse.up()
    page.click("#inkundo")                                 # undo removes the last stroke only
    assert page.evaluate("INK.pages[0].strokes.length") == 1
    page.click("#submitCheck")
    page.wait_for_selector("#txReview")
    db = server_app.state.student_db
    row = db.one("SELECT modality FROM tx_submissions WHERE student=? ORDER BY created DESC LIMIT 1",
                 (acct["student_id"],))
    assert row["modality"] == "ink"
    kept = db.one("SELECT COUNT(*) n FROM tx_assets WHERE student=? AND media_type='application/vnd.prepzy.ink+json'",
                  (acct["student_id"],))
    assert kept["n"] == 1
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    assert not [e for e in page.errors if "Failed to load resource" not in e]


PEN_AND_PALM = """(kind) => {
  const cv = document.getElementById('inkcv'), r = cv.getBoundingClientRect();
  const fire = (type, id, pointerType, x, y, size) => cv.dispatchEvent(new PointerEvent(type, {bubbles: true,
    cancelable: true, pointerId: id, pointerType, clientX: r.left + x, clientY: r.top + y, width: size, height: size,
    pressure: 0.5, button: 0, isPrimary: id === 1}));
  const stroke = (id, type, x, y, size) => {fire('pointerdown', id, type, x, y, size);
    for (let k = 1; k < 8; k++) fire('pointermove', id, type, x + k * 12, y + (k % 2) * 3, size);};
  const before = INK.pages[INK.cur].strokes.length;
  if (kind === 'palm_then_pen') {        // the palm lands first, then the pen: the palm stroke goes away
    stroke(7, 'touch', 30, 300, 12);
    stroke(1, 'pen', 40, 80, 1); fire('pointerup', 1, 'pen', 130, 80, 1); fire('pointerup', 7, 'touch', 120, 300, 12);
  } else if (kind === 'touch_after_pen') {     // after a pen has been used, a touch never draws
    stroke(8, 'touch', 30, 400, 10); fire('pointerup', 8, 'touch', 120, 400, 10);
  } else if (kind === 'broad_contact') {       // a wide contact patch is a palm even before any pen
    stroke(9, 'touch', 30, 500, 60); fire('pointerup', 9, 'touch', 120, 500, 60);
  } else if (kind === 'finger') {              // an ordinary finger draws
    stroke(10, 'touch', 30, 200, 10); fire('pointerup', 10, 'touch', 120, 200, 10);
  }
  return [INK.pages[INK.cur].strokes.length - before, INK.pages[INK.cur].strokes.map((s) => s.device)];
}"""


def test_the_writing_pad_ignores_a_resting_palm(live_server, page_for, transcription_on):
    page = page_for(width=390, height=900)
    sign_in(page, live_server, new_account(live_server), route="#check")
    page.wait_for_selector("#inkmode")
    page.click("#inkmode")
    page.wait_for_selector("#inkcv")
    assert page.evaluate(PEN_AND_PALM, "broad_contact")[0] == 0
    assert page.evaluate(PEN_AND_PALM, "finger")[0] == 1
    added, devices = page.evaluate(PEN_AND_PALM, "palm_then_pen")
    assert added == 1 and devices[-1] == "pen"
    assert page.evaluate(PEN_AND_PALM, "touch_after_pen")[0] == 0
    assert not [e for e in page.errors if "Failed to load resource" not in e]


TOOLS = """async () => {
  const cv = document.querySelector('#inkcv'), r = cv.getBoundingClientRect();
  const fire = (type, id, pointerType, x, y) => cv.dispatchEvent(new PointerEvent(type, {bubbles: true, cancelable: true,
    pointerId: id, pointerType, clientX: r.left + x, clientY: r.top + y, width: 1, height: 1, pressure: .5, isPrimary: true}));
  const stroke = (id, kind, y) => { fire('pointerdown', id, kind, 40, y); for (let k = 1; k < 6; k++) fire('pointermove', id, kind, 40 + k * 12, y); fire('pointerup', id, kind, 110, y); };
  const n = () => JSON.parse(sessionStorage.getItem('pz_ink') || '{"pages":[{"strokes":[]}]}').pages[0].strokes.length;
  const out = {};
  stroke(21, 'mouse', 100); stroke(22, 'mouse', 200); out.drawn = n();
  document.querySelector('#inktool').click(); stroke(23, 'mouse', 100); out.erased = n();       // eraser over stroke 1
  document.querySelector('#inktool').click();
  document.querySelector('#inkundo').click(); out.undone = n();                                  // the erased stroke is back
  document.querySelector('#inkredo').click(); out.redone = n();
  document.querySelector('#inkfinger').click(); out.touchAction = cv.style.touchAction;           // finger scrolls
  stroke(24, 'touch', 300); out.afterFinger = n();                                               // a finger no longer draws
  stroke(25, 'pen', 300); out.afterPen = n();                                                    // a stylus still draws
  return out;
}"""


def test_the_pad_has_an_eraser_redo_and_a_scrolling_finger(live_server, page_for, transcription_on):
    page = page_for(width=390, height=900)
    sign_in(page, live_server, new_account(live_server), route="#check")
    page.wait_for_selector("#inkmode")
    page.click("#inkmode")
    page.wait_for_selector("#inkcv")
    got = page.evaluate(TOOLS)
    assert got == {"drawn": 2, "erased": 1, "undone": 2, "redone": 1, "touchAction": "pan-y",
                   "afterFinger": 1, "afterPen": 2}, got
    page.reload()                                                       # autosave: strokes survive a reload
    page.wait_for_selector("#inkmode")
    assert page.evaluate("JSON.parse(sessionStorage.getItem('pz_ink')).pages[0].strokes.length") == 2
    assert not [e for e in page.errors if "Failed to load resource" not in e]


EXTRAS = """async () => {
  const cv = document.querySelector('#inkcv');
  const fire = (type, id, x, y) => { const r = cv.getBoundingClientRect(); cv.dispatchEvent(new PointerEvent(type, {bubbles: true,
    cancelable: true, pointerId: id, pointerType: 'mouse', clientX: r.left + x, clientY: r.top + y, width: 1, height: 1, pressure: .5, isPrimary: true})); };
  const stroke = (id, y) => { fire('pointerdown', id, 40, y); for (let k = 1; k < 6; k++) fire('pointermove', id, 40 + k * 12, y); fire('pointerup', id, 110, y); };
  const stored = () => JSON.parse(sessionStorage.getItem('pz_ink')).pages;
  const out = {};
  stroke(31, 100); out.defaultKeys = Object.keys(stored()[0].strokes[0]).sort();
  const before = JSON.stringify(stored());
  document.querySelector('[data-ink-size="bold"]').click(); stroke(32, 200);
  out.boldSize = stored()[0].strokes[1].size;
  out.boldPressed = document.querySelector('[data-ink-size="bold"]').getAttribute('aria-pressed');
  document.querySelector('[data-ink-size="medium"]').click();
  document.querySelector('#inkzoomin').click(); document.querySelector('#inkzoomin').click();
  out.zoomLabel = document.querySelector('#inkzoomreset').textContent;
  out.zoomedWider = cv.getBoundingClientRect().width > document.querySelector('#inkscroll').clientWidth;
  out.unchangedByZoom = JSON.stringify(stored()[0].strokes[0]) === JSON.stringify(JSON.parse(before)[0].strokes[0]);
  document.querySelector('#inkscroll').scrollTo(0, 0);
  stroke(33, 100);                     // the same screen offset at 2x lands at half the page-frame coordinates
  const z = stored()[0].strokes[2].points[0], d = stored()[0].strokes[0].points[0];
  out.zoomFrame = Math.abs(z[0] * 2 - d[0]) < 2 && Math.abs(z[1] * 2 - d[1]) < 2;
  document.querySelector('#inkzoomreset').click(); out.reset = document.querySelector('#inkzoomreset').textContent;
  const pagesBefore = sessionStorage.getItem('pz_ink');
  document.querySelector('#inkpaper').click(); out.paper = document.querySelector('#inkpaper').textContent;
  out.paperDisplayOnly = sessionStorage.getItem('pz_ink') === pagesBefore;
  document.querySelector('#inkadd').click(); out.cur = INK.cur;
  out.thumbs = document.querySelectorAll('[data-ink-page] canvas').length;
  document.querySelector('[data-ink-page="0"]').click(); out.back = INK.cur;
  const rec = JSON.parse(await (await inkExport()).json.text());
  out.exportKeys = [...new Set(rec.pages[0].strokes.flatMap((s) => Object.keys(s)))].sort();
  out.exportFirst = JSON.stringify(rec.pages[0].strokes[0].points) === JSON.stringify(stored()[0].strokes[0].points);
  return out;
}"""


def test_pen_size_zoom_thumbnails_and_paper_leave_raw_strokes_alone(live_server, page_for, transcription_on):
    page = page_for(width=360, height=800)
    sign_in(page, live_server, new_account(live_server), route="#check")
    page.wait_for_selector("#inkmode")
    page.click("#inkmode")
    page.wait_for_selector("#inkcv")
    got = page.evaluate(EXTRAS)
    assert got == {"defaultKeys": ["device", "points", "tool"], "boldSize": "bold", "boldPressed": "true",
                   "zoomLabel": "200%", "zoomedWider": True, "unchangedByZoom": True, "zoomFrame": True,
                   "reset": "100%", "paper": "Paper: grid", "paperDisplayOnly": True, "cur": 1, "thumbs": 2,
                   "back": 0, "exportKeys": ["device", "points", "tool"], "exportFirst": True}, got
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
    small = page.evaluate("""[...document.querySelectorAll('#inkpad button')].filter((b) => { const r = b.getBoundingClientRect();
        return r.width && (r.width < 44 || r.height < 44); }).map((b) => b.id || b.getAttribute('aria-label'))""")
    assert small == [], small
    assert not [e for e in page.errors if "Failed to load resource" not in e]


HISTORY = """async () => {
  const cv = document.querySelector('#inkcv');
  const fire = (type, id, kind, x, y) => { const r = cv.getBoundingClientRect(); cv.dispatchEvent(new PointerEvent(type, {bubbles: true,
    cancelable: true, pointerId: id, pointerType: kind, clientX: r.left + x, clientY: r.top + y, width: 1, height: 1, pressure: .5, isPrimary: true})); };
  const stroke = (id, y) => { fire('pointerdown', id, 'mouse', 40, y); for (let k = 1; k < 6; k++) fire('pointermove', id, 'mouse', 40 + k * 12, y); fire('pointerup', id, 'mouse', 110, y); };
  const n = () => INK.pages[INK.cur].strokes.length;
  const out = {};
  stroke(41, 100); stroke(42, 200);
  document.querySelector('#inktool').click(); fire('pointerdown', 43, 'mouse', 300, 600); fire('pointerup', 43, 'mouse', 300, 600);
  document.querySelector('#inktool').click();
  document.querySelector('#inkundo').click(); out.afterEmptyEraseUndo = n();     // undoes stroke 2, not a no-op step
  document.querySelector('#inkclear').click();
  await new Promise((ok) => setTimeout(ok, 50));
  [...document.querySelectorAll('dialog button, .modal button')].find((b) => b.textContent.trim() === 'Clear page').click();
  await new Promise((ok) => setTimeout(ok, 50));
  out.cleared = n();
  document.querySelector('#inkundo').click(); out.clearUndone = n();
  inkReset(); document.querySelector('#inkundo').click(); out.afterReset = n();   // the last problem's strokes never return
  // a stylus contact cancels the page scroll; a finger does not
  const touch = (kind) => { fire('pointerdown', 50, kind, 60, 60);
    const t = new Touch({identifier: 1, target: cv, clientX: 60, clientY: 60});
    const ev = new TouchEvent('touchstart', {bubbles: true, cancelable: true, touches: [t], changedTouches: [t]});
    cv.dispatchEvent(ev); fire('pointerup', 50, kind, 60, 60); return ev.defaultPrevented; };
  out.penBlocked = touch('pen'); out.fingerAction = cv.style.touchAction; out.fingerBlocked = touch('touch');
  return out;
}"""


def test_undo_history_is_cleared_and_a_stylus_never_scrolls(live_server, page_for, transcription_on):
    page = page_for(width=390, height=900)
    sign_in(page, live_server, new_account(live_server), route="#check")
    page.wait_for_selector("#inkmode")
    page.click("#inkmode")
    page.wait_for_selector("#inkcv")
    got = page.evaluate(HISTORY)
    assert got == {"afterEmptyEraseUndo": 1, "cleared": 0, "clearUndone": 1, "afterReset": 0,
                   "penBlocked": True, "fingerAction": "pan-y", "fingerBlocked": False}, got
    assert not [e for e in page.errors if "Failed to load resource" not in e]
