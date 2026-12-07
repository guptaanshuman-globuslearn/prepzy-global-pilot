"""Security headers, the CSP for the app's inline code, and trusted-proxy client addresses (security.py)."""

import base64
import hashlib
import re
from html.parser import HTMLParser
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import HTMLResponse, JSONResponse, PlainTextResponse
from starlette.routing import Route

from prepzy_check import security as S
from prepzy_check.api import create_app
from prepzy_check.skill_profile import ProfileStore

WEB = Path(__file__).resolve().parent.parent / "web"


# ------------------------------------------------------------------------------------ client address
@pytest.mark.parametrize("peer,xff,proxies,expected", [
    ("203.0.113.5", "1.2.3.4", "10.0.0.0/8", "203.0.113.5"),            # peer is not a proxy: header ignored
    ("10.0.0.7", "198.51.100.9", "10.0.0.0/8", "198.51.100.9"),         # proxy forwards a client
    ("10.0.0.7", "1.1.1.1, 198.51.100.9", "10.0.0.0/8", "198.51.100.9"),  # leftmost is client-supplied: ignored
    ("10.0.0.7", "198.51.100.9, 10.0.0.3", "10.0.0.0/8", "198.51.100.9"),  # two proxies in a row
    ("10.0.0.7", "2001:db8::5", "10.0.0.0/8", "2001:db8::5"),
    ("10.0.0.7", "[2001:db8::5]", "10.0.0.0/8", "2001:db8::5"),
    ("10.0.0.7", "not-an-ip", "10.0.0.0/8", "10.0.0.7"),                # garbage: do not guess
    ("10.0.0.7", "", "10.0.0.0/8", "10.0.0.7"),
    ("10.0.0.7", None, "10.0.0.0/8", "10.0.0.7"),
    ("10.0.0.7", "198.51.100.9", "none", "10.0.0.7"),                   # nobody trusted
    ("10.0.0.7", "198.51.100.9", "", "10.0.0.7"),
    ("172.16.0.9", "198.51.100.9", "10.0.0.0/8, 172.16.0.9", "198.51.100.9"),
    ("10.0.0.7", "10.0.0.1, 10.0.0.2", "10.0.0.0/8", "10.0.0.1"),       # all hops are proxies: leftmost
])
def test_client_ip_rule(peer, xff, proxies, expected):
    assert S.client_ip(peer, xff, S.parse_proxies(proxies)) == expected


def test_wildcard_and_garbage_proxy_settings_are_refused():
    for bad in ("*", "all", "10.0.0.0/8, *", "proxy.internal", "10.0.0.0/99"):
        with pytest.raises(ValueError):
            S.parse_proxies(bad)
    assert S.parse_proxies(None) == [] and S.parse_proxies("none") == []


def _echo_app(proxies):
    async def who(request: Request):
        return JSONResponse({"ip": request.client.host, "scheme": request.url.scheme})
    app = Starlette(routes=[Route("/who", who)])
    app.add_middleware(S.ClientIPMiddleware, proxies=S.parse_proxies(proxies))
    return app


def test_middleware_rewrites_client_only_for_a_trusted_peer():
    trusted = TestClient(_echo_app("10.0.0.0/8"), client=("10.9.9.9", 1111))
    r = trusted.get("/who", headers={"X-Forwarded-For": "6.6.6.6, 198.51.100.9", "X-Forwarded-Proto": "https"})
    assert r.json() == {"ip": "198.51.100.9", "scheme": "https"}
    stranger = TestClient(_echo_app("10.0.0.0/8"), client=("203.0.113.77", 1111))
    r = stranger.get("/who", headers={"X-Forwarded-For": "198.51.100.9", "X-Forwarded-Proto": "https"})
    assert r.json()["ip"] == "203.0.113.77" and r.json()["scheme"] == "http"


def test_rate_limits_see_the_real_client_behind_the_load_balancer(monkeypatch, tmp_path):
    """20 sign-ups per IP per hour. Behind a trusted proxy each real client has its own allowance; a client
    that is not behind a trusted proxy cannot dodge the limit by inventing X-Forwarded-For."""
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "s" * 40)
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", "instant")

    def signups(app, peer, forwarded):
        c = TestClient(app, client=(peer, 5000))
        codes = []
        for i in range(23):
            headers = {"X-Forwarded-For": forwarded(i)}
            r = c.post("/v1/auth/signup", headers=headers,
                       json={"email": f"user{i}@example.test", "password": "long-enough-pass-1", "exam": "sat"})
            codes.append(r.status_code)
        return codes

    monkeypatch.setenv("PREPZY_TRUSTED_PROXIES", "10.0.0.0/8")
    behind = create_app(serve_web=False, store=ProfileStore(tmp_path / "a", b"profile-secret-for-security-1"))
    assert 429 not in signups(behind, "10.1.1.1", lambda i: f"198.51.100.{i + 1}")          # 23 different clients
    assert 429 in signups(behind, "10.1.1.1", lambda i: "198.51.100.200")                   # one client, 23 sign-ups
    monkeypatch.delenv("PREPZY_TRUSTED_PROXIES")
    open_ = create_app(serve_web=False, store=ProfileStore(tmp_path / "b", b"profile-secret-for-security-2"))
    assert 429 in signups(open_, "203.0.113.50", lambda i: f"198.51.100.{i + 1}")           # spoofing does not help


# ------------------------------------------------------------------------------------ headers
def _plain_app(production=False, **kw):
    async def page(request):
        return HTMLResponse("<p>x</p>")
    async def data(request):
        return JSONResponse({"a": 1})
    async def text(request):
        return PlainTextResponse("t")
    async def own(request):
        return HTMLResponse("<p>own</p>", headers={"Content-Security-Policy": "default-src 'none'"})
    app = Starlette(routes=[Route("/page", page), Route("/data", data), Route("/text", text), Route("/own", own)])
    app.add_middleware(S.SecurityHeadersMiddleware, production=production, **kw)
    return TestClient(app)


def test_baseline_headers_everywhere():
    c = _plain_app()
    for path in ("/page", "/data", "/text", "/missing"):
        h = c.get(path).headers
        assert h["x-content-type-options"] == "nosniff"
        assert h["referrer-policy"] == "strict-origin-when-cross-origin"
        assert h["x-frame-options"] == "DENY"
        assert "strict-transport-security" not in h                # development: no HSTS


def test_hsts_in_production_only_and_preload_is_opt_in():
    assert "strict-transport-security" not in _plain_app(False).get("/data").headers
    h = _plain_app(True).get("/data").headers["strict-transport-security"]
    assert h == "max-age=31536000; includeSubDomains"
    assert _plain_app(True, hsts_preload=True, hsts_max_age=600).get("/data").headers[
        "strict-transport-security"] == "max-age=600; includeSubDomains; preload"


def test_permissions_policy_microphone_is_self_only():
    pp = _plain_app().get("/data").headers["permissions-policy"]
    directives = dict(d.strip().split("=", 1) for d in pp.split(","))
    assert directives["microphone"] == "(self)"                    # voice chat and speaking practice
    assert directives["geolocation"] == "()" and directives["usb"] == "()"
    assert "*" not in pp


def test_csp_by_content_type_and_routes_keep_their_own():
    c = _plain_app()
    assert c.get("/data").headers["content-security-policy"] == "default-src 'none'; frame-ancestors 'none'"
    assert "script-src 'self'" in c.get("/page").headers["content-security-policy"]
    assert "frame-ancestors 'none'" in c.get("/page").headers["content-security-policy"]
    assert "content-security-policy" not in c.get("/text").headers
    assert c.get("/own").headers["content-security-policy"] == "default-src 'none'"        # never overwritten


def test_report_only_mode_uses_the_report_only_header():
    h = _plain_app(report_only=True).get("/data").headers
    assert "content-security-policy-report-only" in h and "content-security-policy" not in h


# ------------------------------------------------------------------------------------ the app's CSP
class _Inline(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.scripts, self.styles, self._in, self._attrs = [], [], None, {}
        self.event_attrs = []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        self.event_attrs += [(tag, k) for k in d if k.startswith("on")]
        if tag in ("script", "style"):
            self._in, self._attrs, self._buf = tag, d, []

    def handle_data(self, data):
        if self._in:
            self._buf.append(data)

    def handle_endtag(self, tag):
        if tag == self._in:
            body = "".join(self._buf)
            if tag == "script" and "src" not in self._attrs and self._attrs.get("type", "") in ("", "module", "text/javascript"):
                self.scripts.append(body)
            if tag == "style":
                self.styles.append(body)
            self._in = None


def _sha(body):
    return "'sha256-" + base64.b64encode(hashlib.sha256(body.encode()).digest()).decode() + "'"


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    import os
    os.environ.setdefault("PREPZY_AUTH_SECRET", "s" * 40)
    app = create_app(store=ProfileStore(tmp_path_factory.mktemp("p"), b"profile-secret-for-security-3"))
    return TestClient(app)


@pytest.mark.parametrize("page,path", [("app.html", "/app"), ("app.html", "/signin"), ("landing.html", "/")])
def test_pages_carry_no_inline_code_and_a_strict_csp(client, page, path):
    """The app shell and the landing page load only same-origin files, so their policy needs no hashes and
    no 'unsafe-inline' for scripts or style elements."""
    r = client.get(path)
    assert r.status_code == 200
    csp = r.headers["content-security-policy"]
    parsed = _Inline()
    parsed.feed((WEB / page).read_text(encoding="utf-8"))
    assert parsed.scripts == [] and parsed.styles == [] and parsed.event_attrs == []
    script_src = [d for d in csp.split("; ") if d.startswith("script-src ")][0]
    assert "'unsafe-inline'" not in script_src and "'unsafe-eval'" not in csp
    for must in ("frame-ancestors 'none'", "object-src 'none'", "default-src 'self'"):
        assert must in csp


def test_app_html_has_no_inline_event_handlers_or_eval():
    """The CSP forbids inline handlers; this pins the property so a future edit cannot quietly depend on them."""
    html = (WEB / "app.html").read_text(encoding="utf-8")
    parsed = _Inline()
    parsed.feed(html)
    assert parsed.event_attrs == []
    assert not re.search(r"<[a-zA-Z][^>]*\son[a-z]{3,}\s*=", html)      # also inside the JS template strings
    assert "javascript:" not in html and "eval(" not in html and "new Function(" not in html
    assert "document.write" not in html


def test_editing_the_page_changes_the_policy_instead_of_breaking_it(tmp_path):
    page = tmp_path / "app.html"
    page.write_text("<html><script>var a=1</script><style>p{}</style></html>")
    mw = S.SecurityHeadersMiddleware(None, shell_pages={"/": page})
    first = mw._shell_csp("/")
    page.write_text("<html><script>var a=2</script><style>p{}</style></html>")
    import os
    os.utime(page, (page.stat().st_atime + 5, page.stat().st_mtime + 5))
    second = mw._shell_csp("/")
    assert first != second and _sha("var a=2") in second and _sha("var a=1") not in second


def test_json_islands_need_no_hash():
    scripts, styles = S.inline_hashes('<script type="application/json" id="d">{"a":1}</script>'
                                      '<script src="/x.js"></script><script>go()</script><style>a{}</style>')
    assert scripts == [_sha("go()")] and styles == [_sha("a{}")]


def test_public_site_keeps_its_own_stricter_policy(client):
    from prepzy_check.site_routes import SECURITY_HEADERS
    r = client.get("/home")
    assert r.headers["content-security-policy"] == SECURITY_HEADERS["Content-Security-Policy"]
    assert r.headers["permissions-policy"].startswith("microphone=(self)")


def test_api_service_worker_and_svg_responses(client):
    api = client.get("/v1/cartridges")
    assert api.headers["content-security-policy"] == S.API_CSP and api.headers["x-frame-options"] == "DENY"
    assert client.get("/v1/nope").headers["content-security-policy"] == S.API_CSP      # error bodies too
    assert client.get("/sw.js").headers["content-security-policy"] == S.WORKER_CSP
    svg = client.get("/icons/icon.svg")
    assert svg.headers["content-security-policy"] == S.SVG_CSP
    assert "strict-transport-security" not in client.get("/").headers                    # not production here


def test_hsts_is_sent_by_the_real_app_in_production(monkeypatch, tmp_path):
    monkeypatch.setenv("PREPZY_ENV", "production")
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "s" * 40)
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", "instant")
    app = create_app(serve_web=False, store=ProfileStore(tmp_path / "p", b"profile-secret-for-security-4"))
    assert TestClient(app).get("/health").headers["strict-transport-security"].startswith("max-age=31536000")
