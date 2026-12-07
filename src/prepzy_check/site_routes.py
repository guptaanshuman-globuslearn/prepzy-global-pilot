"""Public website routes: marketing pages, exam hubs, guides, the fact sheet, legal drafts, SEO and GEO assets.

Served from web/ (rendered by scripts/build_site.py from site_content.py and site_legal.py):

    /home  /trust  /facts  /exams  /exams/{slug}  /guides  /guides/{slug}  /legal/{doc}   pages (clean URLs)
    /assets/{name}  /assets/og/{name}  /favicon.svg       shared assets (no external requests)
    /robots.txt  /sitemap.xml  /llms.txt  /llms-full.txt   crawlers and AI assistants
    /evidence/{name}                                       the raw release-benchmark report the pages cite

URL policy: one URL per page, no trailing slash, no ".html". "/page/" and "/exams/sat.html" answer 301 to the
clean URL. Unknown exam, guide or legal slugs answer 404 with the site's 404 page (noindex).

Hosts (docs/42): the site origin is site_content.BASE_URL_DEFAULT (assumption https://global.prepzy.ai),
overridden by PREPZY_SITE_URL; canonical URLs, Open Graph, JSON-LD, the sitemap and the llms files use it and
never the app subdomain. "Open the app" links use PREPZY_PUBLIC_URL (the app origin); unset means same origin.
Pages carry the tokens {{BASE_URL}} and {{APP_URL}}, filled per request. When a request arrives on the app
host (and that host differs from the site host), robots.txt disallows everything: the app is not for search.

Responses: HTML is gzip-compressed when the client accepts it (Vary: Accept-Encoding) and cached 5 minutes;
assets referenced with ?v=<content hash> are cached for a year (immutable). Brotli is left to the CDN/ALB.

Everything here is public, serves no student data and calls no model. Included from api.py with
`app.include_router(site_router)`; "/" stays the student app.
"""

from __future__ import annotations

import gzip
import json
import os
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit
from xml.sax.saxutils import escape as xml_escape

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, RedirectResponse, Response

from prepzy_check import marketing_copy as MC, site_content as C
from prepzy_check.billing import FREE_LIMITS, PAID_LIMITS, PLANS

WEB = Path(__file__).resolve().parents[2] / "web"
ROOT = WEB.parent
TOKEN = "{{BASE_URL}}"
APP_TOKEN = "{{APP_URL}}"

# Route patterns this router adds (tests/test_guardian_gates.py classifies them: all PUBLIC).
ROUTE_PATTERNS = ("/home", "/how-we-verify", "/trust", "/facts", "/exams", "/exams/{slug}", "/guides", "/guides/{slug}",
                  "/legal/{doc}", "/assets/{name}", "/site/demo_pack.json", "/assets/og/{name}", "/evidence/{name}",
                  "/favicon.svg", "/robots.txt", "/sitemap.xml", "/llms.txt", "/llms-full.txt",
                  "/home/", "/how-we-verify/", "/trust/", "/facts/", "/exams/", "/guides/", "/exams/{slug}/", "/guides/{slug}/",
                  "/legal/{doc}/")

# HTML files in web/ that are the student app's shell (PWA), not marketing pages: never in PAGES,
# never in the sitemap. Everything else under web/*.html must be listed in PAGES (or NOT_INDEXED).
APP_SHELL_PAGES = frozenset({"app.html", "offline.html", "admin.html", "cms.html"})   # served by api.py / web_routes.py, not site pages
NOT_INDEXED = frozenset({"404.html"})       # site pages that are never in the sitemap and carry noindex

ASSETS = {"site.css": "text/css; charset=utf-8", "site.js": "text/javascript; charset=utf-8"}   # legal pages
# fetched by site.js only when the marketing chat is switched on (no page references them, so no ?v= token)
LAZY_ASSETS = {"site-chat.css": "text/css; charset=utf-8", "site-chat.js": "text/javascript; charset=utf-8",
               # R7 step 6: the handwriting-style note on the demo ("Here it goes wrong."): Patrick Hand (SIL OFL 1.1) subset to Latin
               # letters, digits and basic punctuation, about 10 KB, font-display: swap; the licence is served beside it
               "hand-note.woff2": "font/woff2", "hand-note-OFL.txt": "text/plain; charset=utf-8"}
MEDIA_ASSETS: dict[str, str] = {}      # the old home page's video went with the old home page (Dec 2026)
OG_NAME = re.compile(r"^[a-z0-9-]{1,40}\.png$")
# The release report the pages cite, served verbatim (synthetic benchmark; no student data).
EVIDENCE = {f"benchmark-{C.BENCHMARK_RUN['version']}.md": C.BENCHMARK_REPORT_MD}

# Public pages: (path, file under web/, sitemap priority). The sitemap lists exactly these.
PAGES: list[tuple[str, str, str]] = (
    [("/", "landing.html", "1.0")]
    + [(f"/legal/{d}", f"legal/{d}.html", "0.3") for d in C.LEGAL_DOCS])

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Content-Security-Policy": ("default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
                                "font-src 'self'; connect-src 'self'; object-src 'none'; base-uri 'none'; "
                                "form-action 'self'; frame-ancestors 'none'"),
}
HTML_HEADERS = {**SECURITY_HEADERS, "Cache-Control": "public, max-age=300, stale-while-revalidate=3600", "Content-Language": "en"}
TEXT_HEADERS = {"X-Content-Type-Options": "nosniff", "Cache-Control": "public, max-age=300"}
IMMUTABLE = "public, max-age=31536000, immutable"
MIN_GZIP = 1024


def _origin(raw: str | None) -> str | None:
    raw = (raw or "").strip().rstrip("/")
    u = urlsplit(raw)
    return f"{u.scheme}://{u.netloc}" if u.scheme in ("http", "https") and u.netloc and not u.path else None


def base_url() -> str:
    """Site origin without a trailing slash. Env PREPZY_SITE_URL wins over the default. Canonical URLs never
    point at the app subdomain: an "app." host is reduced to its parent domain."""
    o = _origin(os.environ.get(C.BASE_URL_ENV)) or C.BASE_URL_DEFAULT
    scheme, _, host = o.partition("://")
    return f"{scheme}://{host[4:]}" if host.startswith("app.") and host.count(".") >= 2 else o


def app_url() -> str:
    """The app's origin for "Open the app" links, or "" (same origin) when unset or equal to the site."""
    o = _origin(os.environ.get(C.APP_URL_ENV))
    return "" if not o or o == base_url() else o


def _host(o: str) -> str:
    return urlsplit(o).netloc.lower()


def on_app_host(request: Request) -> bool:
    app = app_url()
    return bool(app) and request.headers.get("host", "").lower() == _host(app) != _host(base_url())


def is_site_host(host: str | None) -> bool:
    """True when the app has its own host and `host` (a Host header) is the marketing host. There "/" must not
    be the app shell (an indexable, uncanonicalised duplicate of the domain root): api.py sends it to /home."""
    app = app_url()
    return bool(app) and _host(app) != _host(base_url()) == (host or "").lower()


@lru_cache(maxsize=128)
def _render(file: str, mtime_ns: int, base: str, app: str, off: str = "", copy_v: int = 0) -> tuple[str, bytes]:
    text = MC.apply_to_text((WEB / file).read_text(encoding="utf-8")).replace(TOKEN, base).replace(APP_TOKEN, app)
    if off:
        # v0.21: exams an admin switched off in the CMS. site.css hides every card, tab and link to them
        # (html[data-off~="sat"] ...); the hub itself answers 404 (see exam()).
        text = text.replace('<html lang="en">', f'<html lang="en" data-off="{off}">', 1)
    return text, gzip.compress(text.encode("utf-8"), compresslevel=9, mtime=0)


def render_page(file: str) -> str:
    return _rendered(file)[0]


def _rendered(file: str) -> tuple[str, bytes]:
    p = WEB / file
    if not p.is_file():
        raise HTTPException(status_code=404, detail="page not built; run scripts/build_site.py")
    from prepzy_check.platform import disabled_exams
    return _render(file, p.stat().st_mtime_ns, base_url(), app_url(), " ".join(disabled_exams()), MC.version())


def _accepts_gzip(request: Request | None) -> bool:
    if request is None:
        return False
    return any(part.split(";")[0].strip() == "gzip" and "q=0" not in part.replace(" ", "")
               for part in request.headers.get("accept-encoding", "").split(","))


def _encoded(request: Request | None, body: bytes, gz: bytes, media: str, headers: dict, status: int = 200) -> Response:
    h = {**headers, "Vary": "Accept-Encoding"}
    if len(body) >= MIN_GZIP and _accepts_gzip(request):
        return Response(gz, status_code=status, media_type=media, headers={**h, "Content-Encoding": "gzip"})
    return Response(body, status_code=status, media_type=media, headers=h)


def _html(file: str, request: Request | None = None, status: int = 200) -> Response:
    text, gz = _rendered(file)
    return _encoded(request, text.encode("utf-8"), gz, "text/html; charset=utf-8", HTML_HEADERS, status)


def _text(body: str, media: str = "text/plain; charset=utf-8", request: Request | None = None) -> Response:
    raw = body.encode("utf-8")
    return _encoded(request, raw, gzip.compress(raw, mtime=0), media, TEXT_HEADERS)


def not_found_page(request: Request | None = None) -> Response:
    """The site's HTML 404 (noindex). Unknown slugs under /exams, /guides and /legal answer with it."""
    if not (WEB / "404.html").is_file():
        raise HTTPException(status_code=404, detail="not found")
    return _html("404.html", request, status=404)


# ----------------------------------------------------------------------------- generated assets
def robots_txt(base: str | None = None, app_host: bool = False) -> str:
    """Search engines and (by default) AI crawlers may read the marketing site; private paths never.
    Opt out of AI crawlers with site_content.AI_CRAWLERS_ALLOWED = False (or drop names from AI_CRAWLERS)."""
    if app_host:
        return ("# The student app. Marketing pages live on the site origin; nothing here is for search.\n"
                "User-agent: *\nDisallow: /\n")
    base = base or base_url()
    private = "".join(f"Disallow: {p}\n" for p in C.PRIVATE_PREFIXES)
    rule = f"Allow: /\n{private}" if C.AI_CRAWLERS_ALLOWED else "Disallow: /\n"
    note = ("# AI search and assistant crawlers: allowed on public pages (site_content.AI_CRAWLERS_ALLOWED).\n"
            if C.AI_CRAWLERS_ALLOWED else "# AI crawlers: opted out (site_content.AI_CRAWLERS_ALLOWED = False).\n")
    groups = "".join(f"User-agent: {a}\n" for a in C.AI_CRAWLERS) + rule     # one group, RFC 9309
    return (f"# {C.BRAND} public site. Private: API, app shell, admin, CMS, health and metrics.\n"
            f"User-agent: *\nAllow: /\n{private}\n{note}{groups}\nSitemap: {base}/sitemap.xml\n")


def lastmods() -> dict[str, str]:
    """path -> YYYY-MM-DD, the date each page's content last changed (written by the builder)."""
    p = WEB / "site_lastmod.json"
    try:
        return {k: v["date"] for k, v in json.loads(p.read_text()).items()}
    except (OSError, ValueError, KeyError, TypeError):
        return {}


def sitemap_xml(base: str | None = None) -> str:
    base = base or base_url()
    dates = lastmods()
    rows = []
    for path, _file, prio in PAGES:
        loc = xml_escape(f"{base}{path}")
        alts = ""
        if C.LOCALES:                    # only with real localized pages (site_content.LOCALES)
            alts = "".join(f'<xhtml:link rel="alternate" hreflang="{l}" href="{loc}"/>' for l in C.LOCALES)
            alts += f'<xhtml:link rel="alternate" hreflang="x-default" href="{loc}"/>'
        rows.append(f"<url><loc>{loc}</loc><lastmod>{dates.get(path, C.LAST_UPDATED)}</lastmod>"
                    f"<priority>{prio}</priority>{alts}</url>")
    ns = ' xmlns:xhtml="http://www.w3.org/1999/xhtml"' if C.LOCALES else ""
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"{ns}>\n' + "\n".join(rows) + "\n</urlset>\n")


def _facts() -> dict:
    p = WEB / "site_facts.json"
    return json.loads(p.read_text()) if p.is_file() else {"bank": {}, "bench": {}, "facts": []}


def _spec_checked() -> str:
    return json.loads((ROOT / C.EXAM_SPECS).read_text())["checked"]


def _site_updated() -> str:
    return max(lastmods().values(), default=C.LAST_UPDATED)


LLMS_SUMMARY = """Prepzy is a maths-prep web app for the SAT Math section, GRE Quantitative Reasoning and GMAT Quantitative
Reasoning. A student sets a goal (exam, test date, target), takes a short diagnostic, and follows a daily plan.
When an answer is wrong, the student writes their working one step per line and Prepzy marks the first line that is
provably wrong (checked by a computer-algebra engine, not guessed by a chatbot), gives hints, and names the mistake
pattern. Each pattern is then tracked until it is beaten on fresh questions: two "twin" questions, a spaced review
and a transfer question. Mocks follow each exam's real format and timing, and score estimates always come with a
range, never as an official score."""


def llms_txt(base: str | None = None) -> str:
    base = base or base_url()
    legal = "\n".join(f"- [{d.title()}]({base}/legal/{d})" for d in C.LEGAL_DOCS)
    return f"""# {C.BRAND}

> Maths prep for the SAT, GRE and GMAT that finds the exact line where your working goes wrong and drills it until it is fixed.

{LLMS_SUMMARY}

## Pages
- [Home]({base}/): what Prepzy does, a live "spot the wrong line" example, exams, pricing and FAQ
- [Create an account]({base}/signup)
- [Sign in]({base}/signin)

## Legal
{legal}

SAT, GRE and GMAT are trademarks of their owners, who do not endorse Prepzy.
"""


def llms_full_txt(base: str | None = None) -> str:
    base = base or base_url()
    lines = [llms_txt(base), "## Plans",
             "- Free: a personal study plan, 15 practice questions and 1 timed section a day, step-by-step "
             "mistake fixing and the mistakes notebook.",
             "- 1-month and 3-month prep passes: one payment, no auto-renewal; unlimited adaptive practice and mocks.",
             "", "## Students under 18 and data",
             "- Features that send work to an outside AI service need a parent or guardian's approval for anyone "
             "under 18 (an emailed single-use link) and are unavailable under 13.",
             "- Students can download all their data and erase their account in Settings.", ""]
    return "\n".join(lines)


FAVICON = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><rect x="3" y="3" width="26" '
           'height="26" rx="5" fill="#fbf8f0" stroke="#1c1b18" stroke-width="2"/><path d="M9 11h14M9 17h8" '
           'stroke="#d8d0bd" stroke-width="2" stroke-linecap="round"/><ellipse cx="20" cy="17.5" rx="5.5" '
           'ry="3.6" fill="none" stroke="#ad2519" stroke-width="2"/><path d="M9 23l3 3 6-7" fill="none" '
           'stroke="#17613e" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>')

# ----------------------------------------------------------------------------- router
site_router = APIRouter(tags=["site"])
GET_HEAD = ["GET", "HEAD"]


def _moved(path: str) -> RedirectResponse:
    return RedirectResponse(path, status_code=301, headers={"Cache-Control": "public, max-age=86400"})


# Dec 2026: the public site is one landing page at / (web/landing.html, served by api.py). The old pages move
# there for good, each to the section of the landing page that replaced it, so old links and search results land.
OLD_PAGES = {"/home": "/", "/trust": "/#why", "/how-we-verify": "/#why", "/facts": "/#why",
             "/exams": "/#exams", "/guides": "/"}
for _old, _new in OLD_PAGES.items():
    site_router.add_api_route(_old, (lambda target: lambda: _moved(target))(_new), methods=GET_HEAD,
                              include_in_schema=False)


@site_router.api_route("/exams/{slug}", methods=GET_HEAD, include_in_schema=False)
def exam(slug: str) -> Response:
    return _moved("/#exams")


@site_router.api_route("/guides/{slug}", methods=GET_HEAD, include_in_schema=False)
def guide(slug: str) -> Response:
    return _moved("/")


def _slug_page(request: Request, section: str, slug: str, known) -> Response:
    if slug.endswith(".html") and slug[:-5] in known:
        return _moved(f"/{section}/{slug[:-5]}")
    if slug not in known:
        return not_found_page(request)
    return _html(f"{section}/{slug}.html", request)


@site_router.api_route("/legal/{doc}", methods=GET_HEAD, include_in_schema=False)
def legal(request: Request, doc: str) -> Response:
    return _slug_page(request, "legal", doc, C.LEGAL_DOCS)


# Trailing-slash variants: one permanent redirect to the clean URL (never a duplicate page).
for _p in ("/home/", "/how-we-verify/", "/trust/", "/facts/", "/exams/", "/guides/"):
    site_router.add_api_route(_p, (lambda target: lambda: _moved(target))(OLD_PAGES[_p.rstrip("/")]),
                              methods=GET_HEAD, include_in_schema=False)


@site_router.api_route("/exams/{slug}/", methods=GET_HEAD, include_in_schema=False)
def exam_slash(slug: str) -> Response:
    return _moved("/#exams")


@site_router.api_route("/guides/{slug}/", methods=GET_HEAD, include_in_schema=False)
def guide_slash(slug: str) -> Response:
    return _moved("/")


@site_router.api_route("/legal/{doc}/", methods=GET_HEAD, include_in_schema=False)
def legal_slash(doc: str) -> Response:
    return _moved(f"/legal/{doc}")


@lru_cache(maxsize=32)
def _file_bytes(path: str, mtime_ns: int) -> tuple[bytes, bytes]:
    raw = Path(path).read_bytes()
    return raw, gzip.compress(raw, compresslevel=9, mtime=0)


def _static(request: Request, fp: Path, media: str, compress: bool) -> Response:
    cache = IMMUTABLE if request.query_params.get("v") else "public, max-age=3600"
    headers = {"Cache-Control": cache, "X-Content-Type-Options": "nosniff"}
    raw, gz = _file_bytes(str(fp), fp.stat().st_mtime_ns)
    if not compress:
        return Response(raw, media_type=media, headers=headers)
    return _encoded(request, raw, gz, media, headers)


@site_router.api_route("/assets/{name}", methods=GET_HEAD, include_in_schema=False)
def asset(request: Request, name: str) -> Response:
    if name in MEDIA_ASSETS:
        cache = IMMUTABLE if request.query_params.get("v") else "public, max-age=3600"
        return FileResponse(WEB / "assets" / name, media_type=MEDIA_ASSETS[name],
                            headers={"Cache-Control": cache, "X-Content-Type-Options": "nosniff"})
    media = ASSETS.get(name) or LAZY_ASSETS.get(name)
    if media is None:
        raise HTTPException(status_code=404, detail="unknown asset")
    return _static(request, WEB / "assets" / name, media, compress=True)


@site_router.api_route("/assets/og/{name}", methods=GET_HEAD, include_in_schema=False)
def og_image(request: Request, name: str) -> Response:
    fp = WEB / "assets" / "og" / name
    if not OG_NAME.match(name) or not fp.is_file():
        raise HTTPException(status_code=404, detail="unknown image")
    return _static(request, fp, "image/png", compress=False)        # PNG is already compressed


@site_router.api_route("/site/demo_pack.json", methods=GET_HEAD, include_in_schema=False)
def demo_pack_file(request: Request) -> Response:
    """The recorded demo pack (static, built with the site; the same file the demo-attempt API validates against)."""
    fp = WEB / "site" / "demo_pack.json"
    if not fp.exists():
        raise HTTPException(status_code=404, detail="demo pack not built")
    return _static(request, fp, "application/json", compress=True)


@site_router.api_route("/evidence/{name}", methods=GET_HEAD, include_in_schema=False)
def evidence(request: Request, name: str) -> Response:
    if name not in EVIDENCE or not (ROOT / EVIDENCE[name]).is_file():
        raise HTTPException(status_code=404, detail="unknown report")
    return _text((ROOT / EVIDENCE[name]).read_text(encoding="utf-8"), "text/markdown; charset=utf-8", request)


@site_router.api_route("/favicon.svg", methods=GET_HEAD, include_in_schema=False)
def favicon() -> Response:
    return Response(FAVICON, media_type="image/svg+xml", headers={"Cache-Control": "public, max-age=86400"})


@site_router.api_route("/robots.txt", methods=GET_HEAD, include_in_schema=False)
def robots(request: Request) -> Response:
    return _text(robots_txt(app_host=on_app_host(request)), request=request)


@site_router.api_route("/sitemap.xml", methods=GET_HEAD, include_in_schema=False)
def sitemap(request: Request) -> Response:
    return _text(sitemap_xml(), "application/xml; charset=utf-8", request)


@site_router.api_route("/llms.txt", methods=GET_HEAD, include_in_schema=False)
def llms(request: Request) -> Response:
    return _text(llms_txt(), "text/plain; charset=utf-8", request)


@site_router.api_route("/llms-full.txt", methods=GET_HEAD, include_in_schema=False)
def llms_full(request: Request) -> Response:
    return _text(llms_full_txt(), "text/plain; charset=utf-8", request)
