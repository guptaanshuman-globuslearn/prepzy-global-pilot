"""Marketing-site audit in a real browser: tap targets of stand-alone links, the INR/USD toggle (timezone default,
remembered, aria-pressed, keyboard) and the honest GRE/GMAT level note."""
from __future__ import annotations

import pytest
from conftest import no_horizontal_overflow

pytestmark = pytest.mark.e2e

SHORT_LINKS = """() => [...document.querySelectorAll('.pick-go a:not(.btn), .pilot-line a, table th[scope=row] a')]
  .filter(a => a.getBoundingClientRect().width).map(a => Math.round(a.getBoundingClientRect().height))"""


@pytest.mark.parametrize("width", [360, 768, 1280])
@pytest.mark.parametrize("path", ["/home", "/exams"])
def test_stand_alone_text_links_are_44px_tall(live_server, page_for, width, path):
    pg = page_for(width=width)
    pg.goto(live_server + path)
    heights = pg.evaluate(SHORT_LINKS)
    assert heights and min(heights) >= 44, heights
    assert no_horizontal_overflow(pg) and pg.errors == []


def _state(pg):
    return pg.evaluate("[...document.querySelectorAll('.cur-btn')].map(b => b.dataset.cur + ':' + b.getAttribute('aria-pressed'))")


@pytest.mark.parametrize("tz,first,other", [("Asia/Kolkata", "in", "us"), ("America/New_York", "us", "in")])
def test_currency_toggle_defaults_by_timezone_is_keyboard_operable_and_remembered(live_server, browser, tz, first, other):
    ctx = browser.new_context(viewport={"width": 360, "height": 800}, timezone_id=tz)
    pg = ctx.new_page()
    pg.goto(live_server + "/home")
    assert f"{first}:true" in _state(pg) and f"{other}:false" in _state(pg)
    pg.focus(f".cur-btn[data-cur={other}]")
    pg.keyboard.press("Enter")
    assert f"{other}:true" in _state(pg)
    pg.reload()
    assert f"{other}:true" in _state(pg), "the choice is remembered on this device"
    shown = pg.inner_text(".plan .price")
    assert ("₹" in shown) == (other == "in") and ("$" in shown) == (other == "us")
    ctx.close()


@pytest.mark.parametrize("slug", ["gre", "gmat"])
def test_gre_gmat_pages_say_the_question_level_is_being_raised(live_server, page, slug):
    page.goto(f"{live_server}/exams/{slug}")
    assert "raising the question level" in page.inner_text("main")
