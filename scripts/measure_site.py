#!/usr/bin/env python3
"""Measure the public site in headless Chromium at a mobile viewport (docs/50).

    PYTHONPATH=src python scripts/measure_site.py [--throttle] [/home /exams/sat ...]

Serves the site router on a free local port (gzip as in production), loads each page cold with the cache
disabled and prints LCP, CLS, request count, transfer size (bytes on the wire, from CDP) and any request that
left the origin. Lab numbers from localhost, not field data. --throttle emulates a slow 4G phone through CDP
(150 ms latency, 1.6 Mbit/s down, 750 kbit/s up, 4x CPU slowdown), the same profile Lighthouse mobile simulates.
"""

from __future__ import annotations

import json
import socket
import sys
import threading
import time

import uvicorn
from fastapi import FastAPI
from playwright.sync_api import sync_playwright

from prepzy_check.site_routes import site_router

OBSERVE = """
window.__m = {lcp: 0, cls: 0};
new PerformanceObserver(l => { for (const e of l.getEntries()) window.__m.lcp = e.startTime; })
  .observe({type: 'largest-contentful-paint', buffered: true});
new PerformanceObserver(l => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__m.cls += e.value; })
  .observe({type: 'layout-shift', buffered: true});
"""


def main(paths: list[str], throttle: bool = False) -> int:
    app = FastAPI()
    app.include_router(site_router)
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)
    origin = f"http://127.0.0.1:{port}"
    out = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for path in paths:
            ctx = browser.new_context(viewport={"width": 390, "height": 844}, device_scale_factor=3,
                                      is_mobile=True, has_touch=True)
            ctx.add_init_script(OBSERVE)
            pg = ctx.new_page()
            cdp = ctx.new_cdp_session(pg)
            cdp.send("Network.enable")
            cdp.send("Network.setCacheDisabled", {"cacheDisabled": True})
            if throttle:
                cdp.send("Network.emulateNetworkConditions", {"offline": False, "latency": 150,
                                                              "downloadThroughput": 1.6e6 / 8,
                                                              "uploadThroughput": 750e3 / 8})
                cdp.send("Emulation.setCPUThrottlingRate", {"rate": 4})
            wire, urls = {}, []
            cdp.on("Network.requestWillBeSent", lambda e, urls=urls: urls.append(e["request"]["url"]))
            cdp.on("Network.loadingFinished",
                   lambda e, wire=wire: wire.__setitem__(e["requestId"], e["encodedDataLength"]))
            pg.goto(origin + path, wait_until="networkidle")
            pg.mouse.wheel(0, 20000)          # scroll the whole page so late layout shifts are counted
            pg.wait_for_timeout(800)
            m = pg.evaluate("window.__m")
            nav = pg.evaluate("(() => { const n = performance.getEntriesByType('navigation')[0];"
                              " return {ttfb: n.responseStart, dcl: n.domContentLoadedEventEnd, load: n.loadEventEnd}; })()")
            out.append({"path": path, "lcp_ms": round(m["lcp"]), "cls": round(m["cls"], 4),
                        "requests": len(urls), "transfer_bytes": int(sum(wire.values())),
                        "ttfb_ms": round(nav["ttfb"]), "dom_content_loaded_ms": round(nav["dcl"]),
                        "load_ms": round(nav["load"]),
                        "off_origin": [u for u in urls if not u.startswith(origin) and not u.startswith("data:")]})
            ctx.close()
        browser.close()
    server.should_exit = True
    print(json.dumps(out, indent=2))
    return 1 if any(r["off_origin"] for r in out) else 0


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--throttle"]
    sys.exit(main(args or ["/home", "/exams/sat"], throttle="--throttle" in sys.argv))
