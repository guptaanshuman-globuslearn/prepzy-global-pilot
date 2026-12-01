"""The recorded demo on the public home page, in a real browser (R7 steps 4 and 5): the can't-pin-down-the-line example and
the progressive reveal. The pack is the same file the app validates against; nothing is checked live."""
from __future__ import annotations

import pytest
from conftest import no_horizontal_overflow

pytestmark = pytest.mark.e2e


def open_home(pg, live_server):
    pg.goto(live_server + "/home")
    pg.wait_for_selector("#check:not([disabled])")
    return pg


def test_cannot_pin_down_the_line_example_offers_three_next_steps_and_never_circles_a_line(live_server, page):
    pg = open_home(page, live_server)
    pg.click("[data-sample-kind=cannot_prove]")
    pg.wait_for_selector("#verdict.show")
    txt = pg.inner_text("#verdict").lower()
    assert "i can't pin down the line." in txt and "doesn't match the answer key" in txt
    assert pg.evaluate("parseFloat(getComputedStyle(document.getElementById('verdict')).paddingLeft)") >= 16, "the card keeps its padding"
    assert pg.locator("#lines .ln.first_wrong").count() == 0 and pg.locator("#note.show").count() == 0
    for label in ("compare with the worked steps", "try a similar question", "ask prepzy in the app"):
        assert label in txt, label
    pg.click("#verdict >> text=Compare with the worked steps")
    pg.wait_for_selector("#nextbox:not([hidden])")
    assert "the worked steps" in pg.inner_text("#nextbox").lower() and "75" in pg.inner_text("#nextbox")
    assert pg.evaluate("document.getElementById('verdict').hidden") is True, "one stage at a time"
    pg.click("#nextbox >> text=Back to the result")
    pg.click("#verdict >> text=Try a similar question")
    pg.wait_for_selector("#twin:not([hidden])")
    pg.click("#twin >> text=Back to the result")
    pg.click("#verdict >> text=Ask Prepzy in the app")
    assert "never decides" in pg.inner_text("#nextbox").lower()
    assert pg.evaluate("document.getElementById('handoff').hidden") is True, "the save panel waits for the save button"
    assert no_horizontal_overflow(pg)
    for bad in ("checker v2", "transcription v2", "ai-powered"):
        assert bad not in pg.inner_text("body").lower()


def visible_panels(pg):
    return pg.evaluate("['verdict','twin','nextbox','handoff'].filter(id => !document.getElementById(id).hidden)")


def stage_h(pg):
    return pg.evaluate("document.getElementById('stage').getBoundingClientRect().height")


def page_h(pg):
    return pg.evaluate("document.documentElement.scrollHeight")


@pytest.mark.parametrize("width", [360, 390, 1440])
@pytest.mark.parametrize("sample", ["sat-001", "sat-004", "sat-005"])
def test_progressive_reveal_shows_one_stage_at_a_time_in_a_stable_height(live_server, page_for, width, sample):
    pg = open_home(page_for(width=width), live_server)
    pg.select_option("#sample-sel", sample)
    assert visible_panels(pg) == [] and pg.evaluate("document.getElementById('handoff').childElementCount") == 0
    assert pg.evaluate("getComputedStyle(document.getElementById('stage')).display") == "none"
    pg.click("#check")
    pg.wait_for_selector("#verdict.show")
    assert visible_panels(pg) == ["verdict"]
    assert pg.evaluate("document.getElementById('handoff').childElementCount") == 0, "no save or consent panel before the save button"
    assert "create your free account" not in pg.inner_text("#try").lower()
    pg.wait_for_timeout(150)
    h0, p0 = stage_h(pg), page_h(pg)
    heights = [h0]
    if sample != "sat-005":
        pg.click("#verdict >> text=Try a fresh question")
    else:
        pg.click("#verdict >> text=Compare with the worked steps")
    assert visible_panels(pg) in (["twin"], ["nextbox"])
    heights.append(stage_h(pg))
    pg.click("#stage >> text=Back to the result")
    assert visible_panels(pg) == ["verdict"]
    heights.append(stage_h(pg))
    pg.click("#verdict >> text=Save this as my first attempt")
    assert visible_panels(pg) == ["handoff"]
    assert "create your free account" in pg.inner_text("#handoff").lower() and "keep it on this device" in pg.inner_text("#handoff").lower()
    heights.append(stage_h(pg))
    assert max(heights) - min(heights) <= 1.5, (heights, pg.evaluate("document.getElementById('stage').style.minHeight"), pg.evaluate("innerWidth+'x'+innerHeight+' sb '+(innerWidth-document.documentElement.clientWidth)"))          # the same height at every stage
    assert abs(page_h(pg) - p0) <= 2, "the page below the card does not move between stages"
    assert no_horizontal_overflow(pg)
    pg.click("#handoff >> text=Forget it")
    assert visible_panels(pg) == ["verdict"] and pg.evaluate("sessionStorage.getItem('prepzy.demo.v1')") is None
    assert pg.evaluate("document.getElementById('handoff').childElementCount") == 0


def test_reduced_motion_shows_the_final_state_at_once(live_server, browser):
    ctx = browser.new_context(viewport={"width": 390, "height": 844}, reduced_motion="reduce")
    pg = ctx.new_page()
    open_home(pg, live_server)
    pg.click("#check")
    pg.wait_for_selector("#verdict.show", timeout=3000)       # no 500 ms per line when motion is reduced
    assert pg.locator("#lines .ln.first_wrong").count() == 1
    pg.wait_for_function("() => getComputedStyle(document.querySelector('#lines .ln.first_wrong .ring')).opacity === '1'", timeout=300)   # one frame, not 500 ms
    assert pg.evaluate("getComputedStyle(document.getElementById('verdict')).transitionDuration") in ("0s", "0.001s", "1e-05s")
    ctx.close()
