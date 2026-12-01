"""Smoke: the app shell, the marketing home and the admin page load in a real browser without errors."""

import pytest

from conftest import no_horizontal_overflow

pytestmark = pytest.mark.e2e


@pytest.mark.parametrize("path", ["/", "/admin"])
def test_pages_load_without_console_errors(live_server, page_for, path):
    for width, dark in ((390, False), (1280, True)):
        pg = page_for(width=width, dark=dark)
        resp = pg.goto(live_server + path)
        assert resp is not None and resp.status < 400, (path, resp and resp.status)
        pg.wait_for_load_state("networkidle")
        assert no_horizontal_overflow(pg), (path, width)
        assert not pg.errors, (path, width, pg.errors)
