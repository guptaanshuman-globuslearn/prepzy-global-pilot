"""Security headers and trusted-proxy handling, as pure ASGI middleware.

Headers on every response (never overwriting one a route already set, so the public site keeps its own
stricter policy from site_routes.py):

  X-Content-Type-Options: nosniff        Referrer-Policy: strict-origin-when-cross-origin
  X-Frame-Options: DENY                  (legacy twin of CSP frame-ancestors)
  Permissions-Policy: microphone=(self) ...   voice chat and speaking practice need the microphone, for this
                                         origin only; location, USB and ad-topics are off
  Strict-Transport-Security              production only (PREPZY_ENV=production)
  Content-Security-Policy                by what is served:
      the app shell  (/, /offline.html)  hashes of the page's own inline <script>/<style> blocks, computed
                                         from the file (so editing the page can never silently break or
                                         loosen the policy), plus the two third parties the page uses (Google
                                         Fonts, Razorpay checkout). Inline style="" attributes are allowed
                                         (style-src-attr) because the UI sets them from templates; script
                                         attributes are not: there are no inline event handlers and no
                                         'unsafe-inline' or 'unsafe-eval' for scripts.
      JSON/API responses                 default-src 'none'; frame-ancestors 'none'
      sw.js                              script-src 'self'; connect-src 'self'
      SVG documents                      default-src 'none'; style-src 'unsafe-inline'; sandbox

Client address for rate limits (PREPZY_TRUSTED_PROXIES): the socket peer is used unless it is one of the
configured proxies, in which case X-Forwarded-For is read from the right, skipping proxies, and the first
other address is the client. Anything else in X-Forwarded-For is client-controlled and ignored.
"""

from __future__ import annotations

import base64
import hashlib
import ipaddress
import re
from pathlib import Path

Network = ipaddress.IPv4Network | ipaddress.IPv6Network


# ------------------------------------------------------------------------------ trusted proxies
def parse_proxies(raw: str | None) -> list[Network]:
    """'10.0.0.0/16, 172.31.5.9' -> networks. '' or 'none' -> []. Wildcards are refused on purpose."""
    raw = (raw or "").strip()
    if not raw or raw.lower() == "none":
        return []
    nets: list[Network] = []
    for part in raw.split(","):
        part = part.strip()
        if not part:
            continue
        if part == "*" or part.lower() == "all":
            raise ValueError("PREPZY_TRUSTED_PROXIES must list addresses or CIDRs; '*' would let any client "
                             "choose its own IP and defeat the rate limits")
        try:
            nets.append(ipaddress.ip_network(part, strict=False))
        except ValueError:
            raise ValueError(f"not an IP address or CIDR: {part!r}") from None
    return nets


def _ip(value: str):
    try:
        return ipaddress.ip_address(value.strip().strip("[]"))
    except ValueError:
        return None


def client_ip(peer: str | None, forwarded_for: str | None, proxies: list[Network]) -> str:
    """The address to rate-limit on. See the module docstring for the rule."""
    peer_ip = _ip(peer or "")
    if peer_ip is None or not proxies or not any(peer_ip in n for n in proxies):
        return peer or "unknown"
    if not forwarded_for:
        return peer or "unknown"
    chain = [p for p in (x.strip() for x in forwarded_for.split(",")) if p]
    for candidate in reversed(chain):
        ip = _ip(candidate)
        if ip is None:
            return peer or "unknown"             # garbage in the chain: do not guess
        if not any(ip in n for n in proxies):
            return str(ip)
    return str(_ip(chain[0])) if chain and _ip(chain[0]) else (peer or "unknown")


class ClientIPMiddleware:
    """Rewrites scope['client'] (and scheme) from a trusted proxy's forwarded headers."""

    def __init__(self, app, proxies: list[Network]) -> None:
        self.app, self.proxies = app, proxies

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket") and self.proxies:
            peer = scope["client"][0] if scope.get("client") else None
            peer_ip = _ip(peer or "")
            if peer_ip is not None and any(peer_ip in n for n in self.proxies):
                headers = {k: v for k, v in scope["headers"] if k in (b"x-forwarded-for", b"x-forwarded-proto")}
                xff = headers.get(b"x-forwarded-for", b"").decode("latin-1")
                ip = client_ip(peer, xff, self.proxies)
                scope = dict(scope)
                scope["client"] = (ip, scope["client"][1])
                proto = headers.get(b"x-forwarded-proto", b"").decode("latin-1").split(",")[0].strip().lower()
                if proto in ("http", "https"):
                    scope["scheme"] = proto
        await self.app(scope, receive, send)


# ------------------------------------------------------------------------------ CSP
# The web font is self-hosted (web/fonts, served by web_routes.py): no font CDN in the CSP, so no student IP
# leaves for a third party when the app renders and the font works offline.
RAZORPAY = ("https://checkout.razorpay.com", "https://api.razorpay.com")
RAZORPAY_BEACON = "https://lumberjack.razorpay.com"

_SCRIPT = re.compile(r"<script(?P<attrs>[^>]*)>(?P<body>.*?)</script\s*>", re.I | re.S)
_STYLE = re.compile(r"<style(?P<attrs>[^>]*)>(?P<body>.*?)</style\s*>", re.I | re.S)
_EXECUTABLE_TYPES = {"", "text/javascript", "application/javascript", "module"}


def _hash(body: str) -> str:
    return "'sha256-" + base64.b64encode(hashlib.sha256(body.encode("utf-8")).digest()).decode() + "'"


def inline_hashes(html: str) -> tuple[list[str], list[str]]:
    """CSP hashes of the executable inline <script> blocks and of the <style> blocks in `html`.
    JSON data blocks (type="application/json") are not executed, so they need no hash."""
    scripts = []
    for m in _SCRIPT.finditer(html):
        attrs = m.group("attrs")
        if re.search(r"\bsrc\s*=", attrs, re.I):
            continue
        t = re.search(r"\btype\s*=\s*[\"']?([^\"'\s>]+)", attrs, re.I)
        if (t.group(1).lower() if t else "") in _EXECUTABLE_TYPES:
            scripts.append(_hash(m.group("body")))
    styles = [_hash(m.group("body")) for m in _STYLE.finditer(html)]
    return scripts, styles


def app_csp(html: str, report_uri: str | None = None) -> str:
    scripts, styles = inline_hashes(html)
    parts = [
        "default-src 'self'",
        "script-src 'self' " + " ".join(scripts + [RAZORPAY[0]]),
        "style-src-elem 'self' " + " ".join(styles),
        "style-src-attr 'unsafe-inline'",
        "font-src 'self'",
        "img-src 'self' data: blob:",
        "media-src 'self' blob:",
        f"connect-src 'self' {RAZORPAY[1]} {RAZORPAY_BEACON}",
        f"frame-src {RAZORPAY[0]} {RAZORPAY[1]}",
        "worker-src 'self'",
        "manifest-src 'self'",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ]
    if report_uri:
        parts.append(f"report-uri {report_uri}")
    return "; ".join(parts)


API_CSP = "default-src 'none'; frame-ancestors 'none'"
SITE_CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; font-src 'self'; "
            "connect-src 'self'; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")
WORKER_CSP = "script-src 'self'; connect-src 'self'"
SVG_CSP = "default-src 'none'; style-src 'unsafe-inline'; sandbox"
PERMISSIONS_POLICY = ("microphone=(self), camera=(self), geolocation=(), usb=(), serial=(), "
                      "interest-cohort=(), browsing-topics=()")


class SecurityHeadersMiddleware:
    def __init__(self, app, *, production: bool = False, shell_pages: dict[str, Path] | None = None,
                 hsts_max_age: int = 31_536_000, hsts_preload: bool = False, report_only: bool = False) -> None:
        self.app, self.production = app, production
        self.shell_pages = shell_pages or {}
        self.hsts = f"max-age={hsts_max_age}; includeSubDomains" + ("; preload" if hsts_preload else "")
        self.csp_header = ("content-security-policy-report-only" if report_only else "content-security-policy")
        self._cache: dict[tuple[str, int], str] = {}

    def _shell_csp(self, path: str) -> str | None:
        file = self.shell_pages.get(path)
        if file is None or not file.is_file():
            return None
        key = (str(file), file.stat().st_mtime_ns)
        if key not in self._cache:
            self._cache.clear()
            self._cache[key] = app_csp(file.read_text(encoding="utf-8"))
        return self._cache[key]

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope["path"]

        async def wrapped(message):
            if message["type"] == "http.response.start":
                have = {k.lower() for k, _ in message.get("headers", [])}
                headers = list(message.get("headers", []))
                ctype = next((v.decode("latin-1").split(";")[0].strip().lower()
                              for k, v in headers if k.lower() == b"content-type"), "")

                def add(name: str, value: str) -> None:
                    if name.lower().encode() not in have:
                        headers.append((name.lower().encode(), value.encode("latin-1")))

                add("X-Content-Type-Options", "nosniff")
                add("Referrer-Policy", "strict-origin-when-cross-origin")
                add("X-Frame-Options", "DENY")
                add("Permissions-Policy", PERMISSIONS_POLICY)
                if self.production:
                    add("Strict-Transport-Security", self.hsts)
                if self.csp_header.encode() not in have and b"content-security-policy" not in have:
                    csp = None
                    if ctype == "text/html":
                        csp = self._shell_csp(path) or SITE_CSP
                    elif ctype in ("application/json", "application/problem+json") or ctype.endswith("+json"):
                        csp = API_CSP
                    elif ctype == "image/svg+xml":
                        csp = SVG_CSP
                    elif path == "/sw.js":
                        csp = WORKER_CSP
                    if csp:
                        add(self.csp_header, csp)
                message = {**message, "headers": headers}
            await send(message)

        await self.app(scope, receive, wrapped)


# ------------------------------------------------------------------------------ wiring
def install_headers(app, env=None, web_dir: Path | None = None) -> None:
    import os
    env = env if env is not None else os.environ
    shell = {"/offline.html": web_dir / "offline.html"} if web_dir else {}      # the app shell sets its own CSP (web_routes.APP_CSP)
    app.add_middleware(
        SecurityHeadersMiddleware, production=env.get("PREPZY_ENV") == "production", shell_pages=shell,
        hsts_max_age=int(env.get("PREPZY_HSTS_MAX_AGE") or 31_536_000),
        hsts_preload=(env.get("PREPZY_HSTS_PRELOAD") or "").strip() in {"1", "true", "yes"},
        report_only=(env.get("PREPZY_CSP_REPORT_ONLY") or "").strip() in {"1", "true", "yes"})


def install_client_ip(app, env=None) -> None:
    import os
    env = env if env is not None else os.environ
    app.add_middleware(ClientIPMiddleware, proxies=parse_proxies(env.get("PREPZY_TRUSTED_PROXIES")))
