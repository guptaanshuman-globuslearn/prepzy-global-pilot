"""Headless-Chromium check that the app and the public site run under their Content-Security-Policy.

    PYTHONPATH=src:. python scripts/check_csp_browser.py [--port 8765] [--env KEY=VALUE ...]

Starts the real server (uvicorn, throw-away SQLite), then with Playwright:
  * signs up in the app UI and renders the signed-in home and several views, with zero CSP violations;
  * proves the page can still use the microphone (voice chat) and cannot be framed;
  * proves an injected inline <script> is BLOCKED (the policy is actually enforced);
  * loads the public site pages and the service worker with zero violations.
Exit status 0 only when every check passes. Needs `pip install playwright` and a Chromium
(PLAYWRIGHT_BROWSERS_PATH); prints SKIP and exits 0 when Playwright is not available.
External requests (Google Fonts) are expected to fail in a sandbox and are ignored.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--env", action="append", default=[], help="extra KEY=VALUE for the server")
    args = ap.parse_args()
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("SKIP: playwright is not installed")
        return 0

    env = dict(os.environ, PYTHONPATH=f"{ROOT}/src:{ROOT}", PREPZY_DB=os.path.join(tempfile.mkdtemp(), "t.db"),
               PREPZY_AUTH_SECRET="a" * 40, PROFILE_SECRET="b" * 40, PROFILE_DIR=tempfile.mkdtemp(),
               PREPZY_ENV="", PREPZY_LOG_LEVEL="WARNING")
    env.update(dict(a.split("=", 1) for a in args.env))
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "prepzy_check.api:app", "--port", str(args.port),
                            "--no-proxy-headers", "--log-level", "warning"], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL)
    base = f"http://127.0.0.1:{args.port}"
    for _ in range(80):
        try:
            urllib.request.urlopen(base + "/healthz", timeout=1)
            break
        except Exception:
            time.sleep(0.5)
    problems: list[str] = []
    report: dict = {}

    def expect(ok: bool, what: str) -> None:
        report[what] = bool(ok)
        if not ok:
            problems.append(what)

    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"])
            ctx = browser.new_context(viewport={"width": 1280, "height": 800}, permissions=["microphone"])
            hook = ("window.__csp=[];document.addEventListener('securitypolicyviolation',"
                    "e=>window.__csp.push(e.violatedDirective+' '+e.blockedURI));")
            page = ctx.new_page()
            page.add_init_script(hook)
            page_errors: list[str] = []
            page.on("pageerror", lambda e: page_errors.append(str(e)))

            resp = page.goto(base + "/", wait_until="load")
            csp = resp.headers.get("content-security-policy", "")
            expect("script-src 'self' 'sha256-" in csp and "'unsafe-inline'" not in csp.split("style-src-attr")[0],
                   "app sends a hash-based script policy")
            page.wait_for_selector("#f", timeout=15000)
            page.fill("#name", "Browser Check")
            page.fill("#email", "browser.check@example.test")
            page.fill("#pw", "correct horse battery 9")
            page.fill("#by", "1998")
            page.click("#go")
            # v0.22.1: a new account starts at setup ("Which exam…"); "Set up later" goes to Today
            page.wait_for_selector("text=Which exam are you preparing for?", timeout=20000)
            page.click("text=Set up later")
            page.wait_for_selector("text=Plan:", timeout=20000)
            expect(True, "sign-up and signed-in home render under the policy")
            for route in ("#practice", "#mastery", "#settings", "#check"):
                page.goto(f"{base}/{route}")
                page.wait_for_timeout(600)
            page.goto(base + "/")
            page.wait_for_selector("text=Plan:", timeout=20000)   # Today (v0.22.1 layout)
            before = page.evaluate("window.__csp")
            expect(before == [], f"no CSP violations while using the app (saw {before})")
            expect(not page_errors, f"no uncaught page errors (saw {page_errors})")
            expect(page.evaluate("navigator.mediaDevices.getUserMedia({audio:true}).then(s=>{s.getTracks()"
                                 ".forEach(t=>t.stop());return true}).catch(()=>false)"),
                   "microphone works for the app origin (voice chat)")
            expect(page.evaluate("fetch('/v1/cartridges').then(r=>r.ok)"), "same-origin API calls allowed")
            page.evaluate("()=>{const s=document.createElement('script');s.textContent='window.__pwn=1';"
                          "document.body.appendChild(s)}")
            expect(page.evaluate("window.__pwn === 1") is False, "an injected inline script does not run")
            expect(any("script-src" in v for v in page.evaluate("window.__csp")), "...and the block is reported")
            page.set_content(f'<iframe id="x" src="{base}/"></iframe>')
            page.wait_for_timeout(800)
            frame_html = page.evaluate("(()=>{try{return document.getElementById('x').contentDocument"
                                       ".body.innerHTML.length}catch(e){return -1}})()")
            expect(frame_html in (0, -1, None), "the app refuses to be framed (frame-ancestors none)")

            site = {}
            for path in ("/home", "/trust", "/exams/sat", "/exams/gmat", "/legal/privacy"):
                pg = ctx.new_page()
                pg.add_init_script(hook)
                r = pg.goto(base + path, wait_until="load")
                site[path] = (r.status, pg.evaluate("window.__csp"))
                pg.close()
            expect(all(s == 200 and v == [] for s, v in site.values()), f"public site pages clean: {site}")
            page.goto(base + "/")
            page.wait_for_timeout(1500)
            reg = page.evaluate("navigator.serviceWorker.getRegistration().then(r=>!!r)")
            expect(reg, "service worker registers under its policy")
            browser.close()
    finally:
        srv.terminate()
        srv.wait(timeout=10)
    print(json.dumps(report, indent=1))
    print("PASS" if not problems else "FAIL: " + "; ".join(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
