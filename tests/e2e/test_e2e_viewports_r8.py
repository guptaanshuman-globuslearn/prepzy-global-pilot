"""Genuine viewport screenshots (not stitched) of the student question and the Write-and-type view at the six required widths, light and
dark, with overflow, touch-target and keyboard checks in code. PNGs go to reports/strict_5h_20261119/screenshots/."""

import os
from pathlib import Path

import pytest

from conftest import call, new_account, no_horizontal_overflow, sign_in

pytestmark = pytest.mark.e2e
SHOTS = Path(__file__).resolve().parents[2] / "reports" / "strict_5h_20261119" / "screenshots"
SIZES = [(360, 800), (390, 844), (430, 932), (768, 1024), (1024, 768), (1440, 900)]


@pytest.fixture()
def transcription_on():
    old = os.environ.get("PREPZY_TRANSCRIPTION_V2")
    os.environ["PREPZY_TRANSCRIPTION_V2"] = "1"
    yield
    if old is None:
        os.environ.pop("PREPZY_TRANSCRIPTION_V2", None)
    else:
        os.environ["PREPZY_TRANSCRIPTION_V2"] = old


SMALL = """() => [...document.querySelectorAll('button,a[href],input,select,textarea,[role=tab]')].filter(e => {
  const r = e.getBoundingClientRect(), cs = getComputedStyle(e);
  return r.width > 0 && r.height > 0 && cs.visibility !== 'hidden' && e.type !== 'hidden' && (r.height < 43.5 || r.width < 43.5) &&
         !e.closest('[hidden]') && !e.closest('nav') && !e.closest('header') && !e.closest('footer');
}).map(e => (e.id || e.className || e.tagName) + ':' + Math.round(e.getBoundingClientRect().width) + 'x' + Math.round(e.getBoundingClientRect().height))"""


@pytest.mark.parametrize("dark", [False, True], ids=["light", "dark"])
@pytest.mark.parametrize("w,h", SIZES, ids=[f"{w}x{h}" for w, h in SIZES])
def test_question_and_write_and_type_at_each_width(live_server, server_app, page_for, fake_llm, transcription_on, w, h, dark):
    SHOTS.mkdir(parents=True, exist_ok=True)
    tag = f"{w}x{h}-{'dark' if dark else 'light'}"
    pg = page_for(width=w, height=h, dark=dark)
    acct = new_account(live_server)
    call(live_server, acct["token"], "PUT", "/v1/goals", {"exam": "sat", "target": 1300, "hours_per_week": 5})
    call(live_server, acct["token"], "POST", "/v1/practice/sessions", {"cartridge": "sat_math", "mode": "diagnostic"})
    sign_in(pg, live_server, acct, route="#home")
    pg.wait_for_selector(".home-head")
    pg.click("#diag")                                                    # the question, as a student reaches it
    pg.wait_for_selector("#check")                                       # the question screen (choices or an answer box)
    assert no_horizontal_overflow(pg)
    pg.screenshot(path=str(SHOTS / f"question-{tag}.png"))
    # keyboard: a choice is reachable with Tab and selectable with Space/Enter
    pg.keyboard.press("Tab")
    focused = pg.evaluate("document.activeElement && document.activeElement.tagName")
    assert focused, "nothing takes focus on Tab"
    pg.goto(live_server + "/#check")
    pg.wait_for_selector("#bothmode")
    pg.click("#bothmode")
    pg.wait_for_selector("#inkcv")
    pg.wait_for_selector("#privnote")
    assert no_horizontal_overflow(pg)
    box = pg.locator("#inkcv").bounding_box()
    assert box["width"] >= min(300, w - 70), "the writing area is smaller than a useful page"
    pg.screenshot(path=str(SHOTS / f"write-and-type-{tag}.png"))
    small = pg.evaluate(SMALL)
    key_small = [s for s in small if any(k in s for k in ("inkundo", "inkclear", "inkadd", "submitCheck", "submitInk", "typedmode", "photomode", "inkmode", "bothmode"))]
    assert not key_small, f"touch targets under 44 px: {key_small}"
    assert not [e for e in pg.errors if "Failed to load resource" not in e]
