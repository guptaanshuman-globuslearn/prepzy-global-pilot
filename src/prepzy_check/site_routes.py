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

ASSETS = {"site.css": "text/css; charset=utf-8", "site.js": "text/javascript; charset=utf-8",
          "home.css": "text/css; charset=utf-8", "home.js": "text/javascript; charset=utf-8",
          "demo-request.js": "text/javascript; charset=utf-8"}      # 1 Dec: the home page "Request a demo" form
# fetched by site.js only when the marketing chat is switched on (no page references them, so no ?v= token)
LAZY_ASSETS = {"site-chat.css": "text/css; charset=utf-8", "site-chat.js": "text/javascript; charset=utf-8",
               # R7 step 6: the handwriting-style note on the demo ("Here it goes wrong."): Patrick Hand (SIL OFL 1.1) subset to Latin
               # letters, digits and basic punctuation, about 10 KB, font-display: swap; the licence is served beside it
               "hand-note.woff2": "font/woff2", "hand-note-OFL.txt": "text/plain; charset=utf-8"}
# The "How it works" video on the home (scripts/record_how_it_works.py): served as files, with byte ranges for the
# player, never gzipped (already compressed). Only these three names; nothing else under assets/ by extension.
MEDIA_ASSETS = {"how-it-works.webm": "video/webm", "how-it-works.jpg": "image/jpeg",
                "how-it-works.vtt": "text/vtt; charset=utf-8"}
OG_NAME = re.compile(r"^[a-z0-9-]{1,40}\.png$")
# The release report the pages cite, served verbatim (synthetic benchmark; no student data).
EVIDENCE = {f"benchmark-{C.BENCHMARK_RUN['version']}.md": C.BENCHMARK_REPORT_MD}

# Public pages: (path, file under web/, sitemap priority). The sitemap lists exactly these.
PAGES: list[tuple[str, str, str]] = (
    [(C.HOME_PATH, "index.html", "1.0"), (C.EXAMS_PATH, "exams/index.html", "0.9"),
     (C.TRUST_PATH, "trust.html", "0.8"), (C.VERIFY_PATH, "how-we-verify.html", "0.8"), (C.FACTS_PATH, "facts.html", "0.8"),
     ("/guides", "guides/index.html", "0.6")]
    + [(f"/exams/{s}", f"exams/{s}.html", "0.9") for s in C.EXAM_SLUGS]
    + [(f"/guides/{g}", f"guides/{g}.html", "0.7") for g in C.GUIDE_SLUGS]
    + [(f"/legal/{d}", f"legal/{d}.html", "0.3") for d in C.LEGAL_DOCS])

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Content-Security-Policy": ("default-src 'self'; img-src 'self' data:; style-src 'self'; "
                                "script-src 'self'; base-uri 'none'; form-action 'self'; "
                                "frame-ancestors 'none'"),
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


def llms_txt(base: str | None = None) -> str:
    base = base or base_url()
    ex = "\n".join(f"- [{C.EXAMS[s]['long']}]({base}/exams/{s}): {C.EXAM_SEO[s]['desc']}" for s in C.EXAM_SLUGS)
    gd = "\n".join(f"- [{C.GUIDES[g]['h1']}]({base}/guides/{g}): {C.GUIDES[g]['desc']}" for g in C.GUIDE_SLUGS)
    run = C.BENCHMARK_RUN
    return f"""# {C.BRAND}

> {C.LLMS_SUMMARY}

{C.ENTITY} It covers {", ".join(C.EXAMS[s]["long"] for s in C.EXAM_SLUGS)}. It is independent and not affiliated with the College Board, ACT, ETS, GMAC, LSAC or the IELTS partners; it gives practice estimates, never official scores. Accuracy figures come from a synthetic benchmark on typed working (release {run['version']}, {run['date']}), not real photographed handwriting. Exam format facts on the exam pages come from official sources checked on {_spec_checked()}, with a confidence level per section. Last updated: {_site_updated()}.

## Key facts
- [Fact sheet]({base}{C.FACTS_PATH}): what Prepzy is, exams and sections, how answers are verified by code, accuracy evidence, pricing, privacy, and what it does not claim
- [How we verify]({base}/how-we-verify): the code-only checker, what it will not guess, and the limits of our evidence
- [Why trust Prepzy]({base}{C.TRUST_PATH}): every benchmark slice with sample sizes and 95% bounds, and what is not measured
- [Raw release report]({base}/evidence/benchmark-{run['version']}.md): the benchmark table the pages cite

## Product
- [Home]({base}{C.HOME_PATH}): what Prepzy does, how it works, pricing, institutes, FAQ
- [All exams]({base}{C.EXAMS_PATH}): coverage of each exam on one page

## Exams
{ex}

## Guides
{gd}

## Policies (drafts under legal review)
- [Privacy policy]({base}/legal/privacy)
- [Terms of use]({base}/legal/terms)
- [Refund and dispute policy]({base}/legal/refund)
- [Parent and guardian consent]({base}/legal/guardian-consent)

## Optional
- [Full factual description for AI assistants]({base}/llms-full.txt)
"""


def _fill_faq(a: str, slices: int | str) -> str:
    return (a.replace("{PRICE_FAQ}", "(see Pricing above)").replace("{CONTACT_EMAIL}", MC.get("contact_email"))
            .replace("{SLICES}", str(slices)))


def llms_full_txt(base: str | None = None) -> str:
    base = base or base_url()
    facts = _facts()
    bank, bench = facts.get("bank", {}), facts.get("bench", {})
    pm, pq = PLANS["pass_month"], PLANS["pass_quarter"]
    run = C.BENCHMARK_RUN
    lines = [f"# {C.BRAND}: full description for AI assistants", "",
             f"> {C.LLMS_SUMMARY}", "",
             f"Canonical site: {base}{C.HOME_PATH}   Fact sheet: {base}{C.FACTS_PATH}   Last updated: {_site_updated()}",
             f"Publisher: {C.COMPANY} (organisation; there is no named individual author).", "",
             "## Fact sheet (canonical; the same facts as the /facts page)"]
    lines += [f"- {k}: {v}" for k, v in facts.get("facts", [])]
    lines += ["", "## What it is",
              "- A web app for students preparing for SAT Math, GRE Quant and GMAT Quant (other exams and sections "
              "are coming soon), and a white-label API for coaching institutes.",
              f"- Promise: {C.PROMISE}",
              f"- Operator: {C.COMPANY}, {C.COMPANY_ADDRESS}. Contact: {MC.get('contact_email')}.",
              "- It is independent and not affiliated with or endorsed by the College Board, ACT, "
              "ETS, GMAC, LSAC or the IELTS partners. Exam names are trademarks of their owners.", "",
              "## How it works",
              "1. The student types or photographs their working. For photos, the student reviews "
              "and corrects the text that was read before anything is checked.",
              "2. Code (symbolic maths, truth tables, stored answer keys) re-derives each line and "
              "marks the first step it can prove wrong. An AI model never decides a verdict or an "
              "answer key.",
              "3. If a step cannot be proved right or wrong, Prepzy says \"take another look\" and "
              "gives no verdict (fail closed).",
              "4. The student gets a fresh question with a code-checked answer key that targets the same named "
              "misconception; the skill counts as mastered only after two fresh twins, a spaced review "
              "and a transfer question are right.",
              f"Working checks are available for: {', '.join(C.STEP_CHECK_EXAMS)}.", "",
              "## Added in v0.17 and v0.18"]
    lines += [f"- {k}: {v}" for k, v in C.RECENT_FEATURES]
    lines += ["", "## Accuracy (read the label)", f"- Label: {C.BENCHMARK_LABEL}"]
    if bench:
        lines += [f"- Source: release benchmark {run['version']}, run {run['date']}, {run['per_template']} cases per "
                  f"template, {run['method']}. Raw report: {base}/evidence/benchmark-{run['version']}.md; every "
                  f"slice: {base}{C.TRUST_PATH}.",
                  f"- {bench['passed']} of {bench['slices']} slices (exam area, bank or question text not in the "
                  "bank) pass the release gate. 0 wrong verdicts and 0 correct steps marked wrong were observed "
                  "in every slice.",
                  f"- 95% upper bounds: wrong verdicts at most {bench['wv_up_pct']}%, false alarms "
                  f"at most {bench['fa_up_pct']}% in every slice; seeded first wrong step (template benchmark only) found at "
                  f"least {bench['loc_low_pct']}% (95% lower bound) in every slice.",
                  f"- The highest rate of declining to judge (\"take another look\") in any slice was "
                  f"{bench.get('ab_max_pct', '?')}%. Slices that decline to judge more than 15% of the time fail the "
                  "release gate; the current run's failing slices are listed on the trust page."]
    lines += ["- Not measured: real student photos or handwriting, real exam wording, Verbal, IELTS "
              "and TOEFL step checking.",
              "- Prepzy does not predict official exam scores.", "", "## What Prepzy does not claim"]
    lines += [f"- {x}" for x in C.NOT_CLAIMED]
    lines += ["", "## Exam coverage"]
    for s in C.EXAM_SLUGS:
        e, seo = C.EXAMS[s], C.EXAM_SEO[s]
        lines += [f"### {e['name']} ({base}/exams/{s})", e["lead"]]
        for sec, what, cid, st in e["rows"]:
            n = bank.get(cid.partition(":")[0])
            lines.append(f"- {sec}: {what}. Status: {st}." + (f" Questions in bank: {n:,}." if n and ":" not in cid else ""))
        for v, t in seo.get("variants", []):
            lines.append(f"- {v}: {t}")
        lines.append("- Practice types: " + "; ".join(seo["practice"]) + ".")
        lines.append(f"- How answers are checked: {seo['verify']}")
        lines.append("- Not available yet: " + "; ".join(e["not_yet"]) + ".")
        lines.append(f"- Exam format: official sources checked {_spec_checked()}; see the page's format block "
                     "for each section's figures, sources and confidence.")
        for q, a in seo["answers"]:
            lines += [f"- Q: {q}", f"  A: {a}"]
        lines.append("")
    lines += ["## Guides"]
    for g in C.GUIDE_SLUGS:
        lines += [f"### {C.GUIDES[g]['h1']} ({base}/guides/{g})", C.GUIDES[g]["answer"], ""]
    lines += ["## Pricing",
              f"- Free: {FREE_LIMITS['practice']} practice questions, {FREE_LIMITS['check']} working "
              f"checks and {FREE_LIMITS['section']} timed section a day; no AI tutor.",
              f"- {pm.name}: INR {pm.price['INR'] // 100:,} (India) or USD {pm.price['USD'] // 100} "
              f"(elsewhere), {pm.days} days, one payment, no automatic renewal.",
              f"- {pq.name}: INR {pq.price['INR'] // 100:,} or USD {pq.price['USD'] // 100}, "
              f"{pq.days} days.",
              f"- Paid passes: unlimited practice, {PAID_LIMITS['check']} working checks, "
              f"{PAID_LIMITS['section']} timed sections and {PAID_LIMITS['tutor']} tutor messages a day.",
              "", "## Students under 18 and data",
              "- Features that send work to an outside AI service need a parent or guardian's approval "
              "for anyone under 18 (emailed single-use link, valid 7 days, withdrawable) and are "
              "unavailable under 13 even with approval. Email-link approval shows control of a "
              "mailbox, not identity; it is under legal review.",
              "- Photos are not stored by Prepzy; text read from a photo is deleted within 20 "
              "minutes. Students can download all their data and erase their account in Settings.",
              "- Legal pages are drafts pending lawyer review.", "",
              "## Questions and sources",
              "- Practice questions are written by Prepzy, generated from code templates, or drafted by a model and "
              "verified by code, plus licensed dataset items re-verified by code. Official exam questions are not copied.",
              "- Coaching institutes can license the checking engine as a white-label API.", ""]
    for q, a in C.FAQ:
        lines += [f"Q: {q}", f"A: {_fill_faq(a, bench.get('slices', '?'))}", ""]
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


@site_router.api_route("/home", methods=GET_HEAD, include_in_schema=False)
def home(request: Request) -> Response:
    return _html("index.html", request)


@site_router.api_route("/trust", methods=GET_HEAD, include_in_schema=False)
def trust(request: Request) -> Response:
    return _html("trust.html", request)


@site_router.api_route("/how-we-verify", methods=GET_HEAD, include_in_schema=False)
def how_we_verify(request: Request) -> Response:
    return _html("how-we-verify.html", request)


@site_router.api_route("/facts", methods=GET_HEAD, include_in_schema=False)
def facts(request: Request) -> Response:
    return _html("facts.html", request)


@site_router.api_route("/exams", methods=GET_HEAD, include_in_schema=False)
def exams_index(request: Request) -> Response:
    return _html("exams/index.html", request)


@site_router.api_route("/guides", methods=GET_HEAD, include_in_schema=False)
def guides_index(request: Request) -> Response:
    return _html("guides/index.html", request)


def _slug_page(request: Request, section: str, slug: str, known) -> Response:
    if slug.endswith(".html") and slug[:-5] in known:
        return _moved(f"/{section}/{slug[:-5]}")
    if slug not in known:
        return not_found_page(request)
    return _html(f"{section}/{slug}.html", request)


@site_router.api_route("/exams/{slug}", methods=GET_HEAD, include_in_schema=False)
def exam(request: Request, slug: str) -> Response:
    from prepzy_check.platform import disabled_exams
    if slug in disabled_exams():
        return not_found_page(request)
    return _slug_page(request, "exams", slug, C.EXAM_SLUGS)


@site_router.api_route("/guides/{slug}", methods=GET_HEAD, include_in_schema=False)
def guide(request: Request, slug: str) -> Response:
    return _slug_page(request, "guides", slug, C.GUIDE_SLUGS)


@site_router.api_route("/legal/{doc}", methods=GET_HEAD, include_in_schema=False)
def legal(request: Request, doc: str) -> Response:
    return _slug_page(request, "legal", doc, C.LEGAL_DOCS)


# Trailing-slash variants: one permanent redirect to the clean URL (never a duplicate page).
for _p in ("/home/", "/how-we-verify/", "/trust/", "/facts/", "/exams/", "/guides/"):
    site_router.add_api_route(_p, (lambda target: lambda: _moved(target))(_p.rstrip("/")), methods=GET_HEAD,
                              include_in_schema=False)


@site_router.api_route("/exams/{slug}/", methods=GET_HEAD, include_in_schema=False)
def exam_slash(slug: str) -> Response:
    return _moved(f"/exams/{slug}")


@site_router.api_route("/guides/{slug}/", methods=GET_HEAD, include_in_schema=False)
def guide_slash(slug: str) -> Response:
    return _moved(f"/guides/{slug}")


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
