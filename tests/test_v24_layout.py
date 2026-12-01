"""Round 4 (4.0 review): no public page and no app sign-up screen scrolls sideways at 360, 390 or 430 px."""
import functools
import http.server
import threading
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
SKIP = {"app.html", "cms.html", "admin.html", "offline.html", "404.html"}


@pytest.fixture(scope="module")
def site():
    handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=str(WEB))
    handler.log_message = lambda *a, **k: None
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()


def test_no_sideways_scroll_on_phones(site):
    sync_playwright = pytest.importorskip("playwright.sync_api").sync_playwright
    pages = sorted(str(p.relative_to(WEB)) for p in [*WEB.glob("*.html"), *WEB.glob("exams/*.html"),
                                                      *WEB.glob("legal/*.html"), *WEB.glob("guides/*.html")]
                   if p.name not in SKIP)
    bad = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for width in (360, 390, 430):
            page = browser.new_page(viewport={"width": width, "height": 800})
            for path in [*pages, "app.html#auth"]:
                page.goto(f"{site}/{path}")
                page.wait_for_load_state("networkidle")
                over = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
                if over > 0:
                    bad.append((width, path, over))
            page.close()
        browser.close()
    assert not bad, bad
