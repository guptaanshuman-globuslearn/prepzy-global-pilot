"""The /cms page itself (web/cms.html, docs/48 section 7): how it is served and what its source may contain.

The page holds no data; everything it shows comes from /v1/cms/* with the staff session. Browser behaviour is
covered by tests/e2e/test_cms_ui.py (run with `-m e2e`).
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check.skill_profile import ProfileStore

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    return TestClient(create_app(store=ProfileStore(tmp_path, b"0123456789abcdef-secret"),
                                 serve_web=True, db=Store(":memory:")))


def test_cms_page_is_no_index_no_store_no_referrer_with_a_strict_csp(client):
    r = client.get("/cms")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert r.headers["cache-control"] == "no-store"
    assert r.headers["x-robots-tag"] == "noindex, nofollow, noarchive"
    assert r.headers["referrer-policy"] == "no-referrer"
    csp = r.headers["content-security-policy"]
    for part in ("default-src 'none'", "connect-src 'self'", "frame-ancestors 'none'", "base-uri 'none'",
                 "form-action 'none'", "object-src 'none'", "font-src 'none'", "style-src-attr 'none'"):
        assert part in csp, part
    assert "unsafe-inline" not in csp and "unsafe-eval" not in csp and "*" not in csp
    assert "https:" not in csp and "http:" not in csp                  # nothing third-party
    from prepzy_check.security import inline_hashes
    scripts, styles = inline_hashes(r.text)
    assert len(scripts) == 1 and len(styles) == 1                       # one inline script, one style block
    assert all(h in csp for h in scripts + styles)
    assert "set-cookie" not in r.headers                                # the page itself sets nothing


def test_cms_page_source_keeps_to_the_csp_and_holds_no_secrets():
    html = (WEB / "cms.html").read_text(encoding="utf-8")
    assert '<meta name="robots" content="noindex' in html
    assert '<meta name="referrer" content="no-referrer">' in html
    assert not re.search(r"""(src|href|action)=["'](https?:)?//""", html)   # no external scripts, styles, fonts
    assert "@import" not in html and "url(" not in html
    assert not re.search(r"<[a-z][^>]*\son[a-z]+=", html) and 'style="' not in html   # no inline handlers/styles
    # server text is never parsed as HTML (report notes are student text), and no dynamic code
    for banned in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function"):
        assert banned not in html, banned
    # the staff session lives in an HttpOnly cookie: the page keeps no token or content in web storage
    for banned in ("localStorage", "sessionStorage", "indexedDB", "document.cookie", "X-Staff-Token"):
        assert banned not in html, banned
    assert "serviceWorker" not in html                                  # the CMS never registers a worker
    assert 'credentials:"same-origin"' in html and '"X-CMS"' in html    # cookie + CSRF header on changes
    assert "prefers-color-scheme:dark" in html and "prefers-reduced-motion:reduce" in html
    assert ":focus-visible" in html and '<html lang="en">' in html


def test_cms_page_is_not_a_site_page_or_in_the_sitemap(client):
    from prepzy_check import site_routes
    assert "cms.html" in site_routes.APP_SHELL_PAGES
    sm = client.get("/sitemap.xml")
    assert sm.status_code != 200 or "/cms" not in sm.text
    robots = client.get("/robots.txt")
    assert robots.status_code != 200 or "Allow: /cms" not in robots.text


def test_cms_json_routes_need_a_staff_session(client):
    assert client.get("/v1/cms/me").status_code == 401
    assert client.get("/v1/cms/dashboard").status_code == 401


def test_student_service_worker_source_never_lists_the_cms():
    sw = (WEB / "sw.js").read_text(encoding="utf-8")
    shell = re.search(r"const SHELL = \[(.*?)\];", sw, re.S).group(1)
    assert "/cms" not in shell and "cms" not in sw.lower().replace("/* prepzy", "")


SW_PROBE = r"""
const fs = require("fs"), vm = require("vm");
const origin = "https://prepzy.test", stores = new Map(), handlers = {};
const mk = (status, headers) => ({status, type: "basic", headers: {get: (k) => headers[k] || null},
                                  clone() { return mk(status, headers); }});
const caches = {
  async open(n) { if (!stores.has(n)) stores.set(n, new Map()); const m = stores.get(n);
    return {put: async (k, r) => { m.set(typeof k === "string" ? k : new URL(k.url).pathname, r); },
            match: async (k) => m.get(typeof k === "string" ? k : new URL(k.url).pathname)}; },
  async keys() { return [...stores.keys()]; }, async delete(n) { return stores.delete(n); }};
const self = {location: {origin}, clients: {claim: async () => {}}, skipWaiting: async () => {},
              addEventListener: (t, f) => { handlers[t] = f; }};
let online = true;
// worst case: even if /cms were served cacheable, the worker must not keep it
const fetch = async () => { if (!online) throw new Error("offline"); return mk(200, {"Cache-Control": "public, max-age=600"}); };
vm.runInNewContext(fs.readFileSync(process.argv[1], "utf8"),
  {self, caches, URL, fetch, console, Promise, Response: function (b, o) { return mk(o.status, {}); }});
const run = async (type, ev) => { const waits = []; let handled = false;
  handlers[type]({...ev, waitUntil: (p) => waits.push(p), respondWith: (p) => { handled = true; waits.push(p); }});
  const out = await Promise.all(waits); await new Promise((r) => setTimeout(r, 5)); return {handled, out}; };
const req = (path, mode) => ({url: origin + path, method: "GET", mode, headers: {get: () => null}});
(async () => {
  await run("install", {});
  for (const m of ["navigate", "cors", "no-cors"]) await run("fetch", {request: req("/cms", m)});
  await run("fetch", {request: req("/cms?x=1", "navigate")});
  const keys = [...stores.values()].flatMap((m) => [...m.keys()]);
  online = false;
  const off = await run("fetch", {request: req("/cms", "navigate")});
  console.log(JSON.stringify({keys, offlineHandled: off.handled}));
})();
"""


@pytest.mark.skipif(shutil.which("node") is None, reason="node is needed to run the service-worker sandbox")
def test_student_service_worker_never_stores_the_cms_page():
    r = subprocess.run(["node", "-e", SW_PROBE, str(WEB / "sw.js")], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    seen = json.loads(r.stdout.strip().splitlines()[-1])
    assert seen["keys"], "the probe installed the shell"
    assert not [k for k in seen["keys"] if "cms" in k], seen["keys"]
