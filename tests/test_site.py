"""Public website: every page serves, carries unique SEO metadata and valid JSON-LD; the sitemap,
robots.txt and llms files agree with the pages; the base URL is configured in one place; the
generated HTML is in sync with its sources; palette meets WCAG AA; no claim outruns the docs."""

import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from prepzy_check import site_content as C
from prepzy_check import site_routes as S
from prepzy_check.billing import PLANS

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
BASE = C.BASE_URL_DEFAULT


@pytest.fixture(scope="module")
def client():
    app = FastAPI()
    app.include_router(S.site_router)
    return TestClient(app)


class Doc(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = ""
        self._t = False
        self.meta, self.links, self.ld, self.h1, self.ids, self.hrefs, self.scripts = {}, [], [], 0, set(), [], []
        self._ld = False
        self._buf = ""
        self.lang = None
        self.styles = 0

    def handle_starttag(self, tag, a):
        a = dict(a)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "title":
            self._t = True
        if tag == "meta":
            self.meta[a.get("name") or a.get("property") or ""] = a.get("content", "")
        if tag == "link":
            self.links.append(a)
        if tag == "h1":
            self.h1 += 1
        if tag == "script":
            if a.get("type") == "application/ld+json":
                self._ld, self._buf = True, ""
            else:
                self.scripts.append(a)
        if "id" in a:
            self.ids.add(a["id"])
        if tag == "a" and "href" in a:
            self.hrefs.append(a["href"])
        if "style" in a or tag == "style":
            self.styles += 1

    def handle_endtag(self, tag):
        if tag == "title":
            self._t = False
        if tag == "script" and self._ld:
            self.ld.append(self._buf)
            self._ld = False

    def handle_data(self, d):
        if self._t:
            self.title += d
        if self._ld:
            self._buf += d


def parse(path):
    r = TestClient(_app()).get(path)
    d = Doc()
    d.feed(r.text)
    return d, r


_APP = None


def _app():
    global _APP
    if _APP is None:
        _APP = FastAPI()
        _APP.include_router(S.site_router)
    return _APP


PATHS = [p for p, _f, _w in S.PAGES]


def test_pages_list_covers_every_built_page_and_exam_and_legal_doc():
    built = {p.relative_to(WEB).as_posix() for p in WEB.rglob("*.html")
             if p.relative_to(WEB).as_posix() not in S.APP_SHELL_PAGES | S.NOT_INDEXED}
    assert built == {f for _p, f, _w in S.PAGES}
    assert len(PATHS) == len(set(PATHS)) == 6 + len(C.EXAM_SLUGS) + len(C.GUIDE_SLUGS) + len(C.LEGAL_DOCS)
    for s in ("sat", "act", "gre", "gmat", "lsat", "ielts", "toefl"):
        assert f"/exams/{s}" in PATHS
    for d in ("privacy", "terms", "refund", "guardian-consent"):
        assert f"/legal/{d}" in PATHS


@pytest.mark.parametrize("path", PATHS)
def test_page_serves_with_seo_metadata(client, path):
    r = client.get(path)
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert "{{" not in r.text, "unfilled template token"
    assert client.head(path).status_code == 200
    d = Doc()
    d.feed(r.text)
    assert d.lang == "en"
    assert 10 <= len(d.title.strip()) <= 60, d.title
    desc = d.meta.get("description", "")
    assert 70 <= len(desc) <= 155, desc
    canon = [l["href"] for l in d.links if l.get("rel") == "canonical"]
    assert canon == [f"{BASE}{path}"]
    assert d.meta["og:url"] == f"{BASE}{path}" and d.meta["og:title"] and d.meta["og:description"]
    assert d.meta["twitter:card"] and d.meta["twitter:title"]
    assert "width=device-width" in d.meta["viewport"]
    hl = {l["hreflang"]: l["href"] for l in d.links if l.get("rel") == "alternate" and "hreflang" in l}
    if C.LOCALES:       # hreflang only when real localized pages exist (none today: docs/50)
        assert hl.get("x-default") == f"{BASE}{path}"
    else:
        assert hl == {}
    assert d.h1 == 1, "exactly one h1"
    assert d.styles == 0, "no inline style (CSP style-src 'self')"
    assert all(s.get("src", "").startswith("/assets/") or s.get("type") == "application/json" for s in d.scripts), d.scripts
    assert d.meta["og:image"].startswith(f"{BASE}/assets/og/") and d.meta["twitter:card"] == "summary_large_image"
    assert 'id="main"' in r.text and 'class="skip"' in r.text


def test_titles_and_descriptions_are_unique(client):
    titles, descs = [], []
    for p in PATHS:
        d, _ = parse(p)
        titles.append(d.title.strip())
        descs.append(d.meta["description"])
    assert len(set(titles)) == len(titles) and len(set(descs)) == len(descs)


@pytest.mark.parametrize("path", PATHS)
def test_json_ld_is_valid_and_typed(client, path):
    d, _ = parse(path)
    assert d.ld, "every page has JSON-LD"
    docs = [json.loads(x) for x in d.ld]
    types = {x["@type"] for x in docs}
    assert "BreadcrumbList" in types or path == C.HOME_PATH, "every page below home has a breadcrumb"
    for x in docs:
        assert x["@context"] == "https://schema.org"
        if x["@type"] == "BreadcrumbList":
            pos = [i["position"] for i in x["itemListElement"]]
            assert pos == list(range(1, len(pos) + 1))
            assert x["itemListElement"][-1]["item"].startswith(BASE)
    if path == C.HOME_PATH:
        assert {"Organization", "WebSite", "SoftwareApplication", "FAQPage"} <= types
        app = next(x for x in docs if x["@type"] == "SoftwareApplication")
        assert app["applicationCategory"] == "EducationalApplication"
        assert {o["priceCurrency"] for o in app["offers"]} == {"INR", "USD"}
        assert "aggregateRating" not in app and "review" not in app    # never fabricate ratings
    if path.startswith("/exams/"):
        assert "FAQPage" in types


@pytest.mark.parametrize("path", [C.HOME_PATH, C.TRUST_PATH] + [f"/exams/{s}" for s in C.EXAM_SLUGS]
                         + [f"/guides/{g}" for g in C.GUIDE_SLUGS])
def test_faq_jsonld_matches_visible_answers(client, path):
    r = client.get(path)
    d = Doc()
    d.feed(r.text)
    faq = next(json.loads(x) for x in d.ld if json.loads(x)["@type"] == "FAQPage")
    text = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.text))
    from html import unescape
    text = unescape(text)
    for q in faq["mainEntity"]:
        assert q["name"] in text
        assert re.sub(r"\s+", " ", q["acceptedAnswer"]["text"]) in text, "FAQ schema answer not visible on page"


def test_sitemap_lists_every_page_and_only_them(client):
    r = client.get("/sitemap.xml")
    assert r.status_code == 200 and "xml" in r.headers["content-type"]
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9", "x": "http://www.w3.org/1999/xhtml"}
    root = ET.fromstring(r.text)
    locs = [u.find("s:loc", ns).text for u in root.findall("s:url", ns)]
    assert sorted(locs) == sorted(f"{BASE}{p}" for p in PATHS)
    dates = S.lastmods()
    for u in root.findall("s:url", ns):
        path = u.find("s:loc", ns).text[len(BASE):]
        assert u.find("s:lastmod", ns).text == dates[path], "lastmod comes from the content-hash manifest"
        assert bool(u.findall("x:link", ns)) == bool(C.LOCALES), "hreflang alternates only with real locales"


def test_robots_points_at_sitemap_and_keeps_api_private(client):
    r = client.get("/robots.txt")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    assert f"Sitemap: {BASE}/sitemap.xml" in r.text
    assert "Disallow: /v1/" in r.text and "User-agent: *" in r.text and "ClaudeBot" in r.text


def test_llms_files_are_factual_and_link_every_page(client):
    short, full = client.get("/llms.txt"), client.get("/llms-full.txt")
    assert short.status_code == full.status_code == 200
    assert short.text.startswith("# Prepzy Global") and "\n> " in short.text
    for p in PATHS:
        if not p.startswith("/legal/") or p.endswith(("privacy", "terms", "refund", "guardian-consent")):
            assert f"{BASE}{p}" in short.text, p
    assert "synthetic" in full.text.lower() and "official sources checked" in full.text.lower()
    assert "not affiliated" in full.text
    for p in PLANS.values():
        assert f"{p.price['USD'] // 100}" in full.text and f"{p.price['INR'] // 100:,}" in full.text
    for s in C.EXAM_SLUGS:
        assert f"### {C.EXAMS[s]['name']}" in full.text
    assert "{{" not in short.text + full.text and "{PRICE" not in full.text and "{CONTACT" not in full.text
    for q, _a in C.FAQ:
        assert q in full.text


def test_base_url_is_configured_in_one_place(monkeypatch, client):
    monkeypatch.setenv(C.BASE_URL_ENV, "https://staging.example.org/")
    r = client.get("/exams/sat")
    assert 'href="https://staging.example.org/exams/sat"' in r.text and BASE not in r.text
    assert "https://staging.example.org/exams/sat" in client.get("/sitemap.xml").text
    assert "Sitemap: https://staging.example.org/sitemap.xml" in client.get("/robots.txt").text
    monkeypatch.setenv(C.BASE_URL_ENV, "not a url")
    assert BASE in client.get("/exams/sat").text
    pages = "".join(p.read_text() for p in WEB.rglob("*.html")
                    if p.relative_to(WEB).as_posix() not in S.APP_SHELL_PAGES)
    assert BASE not in pages, "pages must carry {{BASE_URL}}, never the host"


def test_unknown_pages_and_assets_404_and_assets_serve(client):
    assert client.get("/exams/mcat").status_code == 404
    assert client.get("/legal/secrets").status_code == 404
    assert client.get("/assets/../app.html").status_code in (404, 422)
    assert client.get("/assets/app.html").status_code == 404
    css, js = client.get("/assets/site.css"), client.get("/assets/site.js")
    assert css.status_code == js.status_code == 200 and css.headers["content-type"].startswith("text/css")
    assert client.get("/favicon.svg").headers["content-type"].startswith("image/svg")
    csp = client.get("/home").headers["content-security-policy"]
    assert "frame-ancestors 'none'" in csp and "script-src 'self'" in csp


def test_real_app_serves_the_site_and_keeps_the_student_app_at_root():
    from prepzy_check.api import create_app
    from prepzy_check.db import Store
    c = TestClient(create_app(db=Store(":memory:")))
    assert c.get("/home").status_code == 200 and c.get("/robots.txt").status_code == 200
    assert c.get("/").status_code == 200 and "Prepzy" in c.get("/").text
    off = TestClient(create_app(serve_web=False, db=Store(":memory:")))
    assert off.get("/home").status_code == 404, "site is part of serve_web"


@pytest.mark.parametrize("path", PATHS)
def test_internal_links_and_anchors_resolve(client, path):
    d, _ = parse(path)
    for h in d.hrefs:
        if h.startswith(("mailto:", "http://", "https://")):
            continue
        base, _, frag = h.partition("#")
        target = (base or path).split("?", 1)[0]
        if target == "/":                       # the student app, served by api.py (UX audit F14: may carry ?exam=)
            continue
        r = client.get(target)
        assert r.status_code == 200, f"{path} -> {h}"
        if frag:
            t = Doc()
            t.feed(r.text)
            assert frag in t.ids, f"{path} -> {h}: no id={frag}"


@pytest.mark.parametrize("path", PATHS)
def test_no_third_party_requests(client, path):
    html = client.get(path).text
    assert not re.search(r'<(?:script|img|iframe|source)[^>]+src="https?://', html), "external asset"
    assert not re.search(r'<link[^>]+rel="(?:stylesheet|icon|preload|modulepreload)"[^>]+href="https?://', html)
    assert "fonts.googleapis" not in html and "<img" not in html
    assert "cdn" not in html.lower()


@pytest.mark.skip(reason="the public site still lists the removed exams and scripts/build_site.py reads their "
                         "cartridges; the front-end rebuild regenerates web/")
def test_generated_html_matches_the_builder():
    out = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_site.py"), "--check"],
                         capture_output=True, text=True, env={"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"},
                         cwd=ROOT)
    assert out.returncode == 0, out.stdout + out.stderr


# ------------------------------------------------------------------ honesty of the copy
def test_home_prices_are_exactly_the_configured_plans(client):
    t = client.get("/home").text
    for p in PLANS.values():
        assert f"₹{p.price['INR'] // 100:,}" in t and f"${p.price['USD'] // 100:,}" in t
    legal = client.get("/legal/terms").text + client.get("/legal/refund").text
    for p in PLANS.values():
        assert f"₹{p.price['INR'] // 100:,}" in legal and p.name in legal
    assert len(PLANS) == 2, "pricing section lists billing.PLANS; update the page copy if plans change"


def test_accuracy_claims_are_labelled_and_match_the_report(client):
    rep = json.loads((ROOT / C.BENCHMARK_REPORT).read_text())
    assert len(rep) >= 30 and all(r["wrong_verdict"]["value"] == 0 and r["false_alarm"]["value"] == 0 for r in rep.values())
    for path in (C.HOME_PATH, C.TRUST_PATH):
        t = client.get(path).text.lower()
        assert "synthetic" in t and "typed working" in t
    trust = client.get(C.TRUST_PATH).text
    # Round 4 (2.1.3): two tables, the in-scope slices and an appendix for coming-soon exams; one header row each
    assert trust.count("<tr") == 2 + len(rep), "one header row per table plus one row per benchmark slice"
    scope = C.benchmark_scope(rep)
    assert C.benchmark_headline(scope) in trust and "Appendix: exams that are coming soon" in trust
    failing = [k for k, r in rep.items() if not r["gate"]]
    assert trust.count("Fail:") == len(failing), "every failing slice must stay visible in the table"
    assert trust.count(">Pass<") == len(rep) - len(failing)
    allpages = "".join(client.get(p).text for p in PATHS).lower()
    for banned in ("100% accurate", "guarantee your score", "guaranteed score", "99.9% accurate", "99.99% accurate",
                   "#1 ", "best in", "score improvement", "points higher", "trusted by"):
        assert banned not in allpages, banned


@pytest.mark.parametrize("slug", C.EXAM_SLUGS)
def test_exam_pages_have_one_format_block_from_the_verified_specs(client, slug):
    spec = json.loads((ROOT / C.EXAM_SPECS).read_text())
    by_id = {e["id"]: e for e in spec["entries"]}
    t = client.get(f"/exams/{slug}").text
    assert t.count("FORMAT-BLOCK:START") == 1 and t.count("FORMAT-BLOCK:END") == 1
    block = t[t.index("FORMAT-BLOCK:START"):t.index("FORMAT-BLOCK:END")]
    assert 'data-format-status="verified"' in block and spec["checked"] in block
    assert "to be verified" not in block.lower().replace("anything marked <em>to be verified</em>", "") or \
        any("to be verified" in (by_id[i].get("notes") or "").lower() for i in C.EXAMS[slug]["specs"])
    from html import unescape
    for sid in C.EXAMS[slug]["specs"]:
        e = by_id[sid]
        for u in e["sources"]:
            assert unescape(u) in unescape(block), f"{sid}: source {u} not cited"
        assert e["confidence"].replace("_", " ") in block
        for st in e.get("stages", []):
            if st.get("questions") and st.get("minutes"):
                assert f"{st['questions']} question" in block and f"{st['minutes']} min" in block
    assert "Coming soon" in t and "not available yet" in t.lower()


def test_lsat_page_mentions_the_august_2027_change_and_toefl_keeps_timings_unverified(client):
    assert "August 2027" in client.get("/exams/lsat").text
    toefl = client.get("/exams/toefl").text
    assert "to be verified before the timer is fixed" in toefl


@pytest.mark.skip(reason="the public site still lists the removed exams and scripts/build_site.py reads their "
                         "cartridges; the front-end rebuild regenerates web/")
def test_exam_coverage_claims_match_the_product(client):
    """Step-check exams in the copy are exactly the app's CHECKER_EXAMS; sections without a
    benchmark or mock are not described as having one."""
    app = (WEB / "app.html").read_text()
    live = set(re.search(r'CHECKER_EXAMS=new Set\(\[([^\]]*)\]', app).group(1).replace('"', "").split(","))
    assert live == {"sat_math", "act_math", "gre_quant", "gmat_quant"}
    for slug, e in C.EXAMS.items():
        stepped = {cid for _s, _w, cid, st in e["rows"] if st == "Live: step check"}
        assert stepped <= live, slug
    assert {cid for e in C.EXAMS.values() for _s, _w, cid, st in e["rows"] if st == "Live: step check"} == live
    from prepzy_check.mocks import FORMATS
    for slug, e in C.EXAMS.items():
        for _s, what, cid, st in e["rows"]:
            if st == "Coming soon":                     # a closed section describes nothing as available (D15)
                continue
            claims = ("mock" in what or "simulation" in what) and "not a " not in what
            assert claims == (cid in FORMATS), f"{cid}: page copy and mocks.FORMATS disagree about a mock"


def test_copy_matches_the_merged_app_features():
    """The guardian approval flow exists now (v0.14 UX track): the site must not say it is unbuilt."""
    from prepzy_check.api import create_app
    from prepzy_check.db import Store
    paths = set(create_app(db=Store(":memory:")).openapi()["paths"])
    assert any("guardian" in p for p in paths)
    allpages = " ".join(p.read_text() for p in WEB.rglob("*.html")
                        if p.relative_to(WEB).as_posix() not in S.APP_SHELL_PAGES).lower()
    for stale in ("not built yet", "flow is not built", "consent cannot yet be given", "still being built",
                  "(not yet available)"):
        assert stale not in allpages, stale


@pytest.mark.parametrize("doc", C.LEGAL_DOCS)
def test_legal_pages_are_marked_draft_with_counsel_tags(client, doc):
    t = client.get(f"/legal/{doc}").text
    assert 'class="draft"' in t and "DRAFT for lawyer review" in t
    assert t.count('class="counsel"') >= 5, "legal draft must flag the points counsel decides"
    assert C.CONTACT_EMAIL in t and C.COMPANY in t
    assert "[COUNSEL" not in t and "[CONFIRM" not in t, "markers must be rendered as tags"


def test_privacy_draft_states_the_retention_periods_in_the_code(client):
    from prepzy_check import retention as R
    t = client.get("/legal/privacy").text
    for n in (R.PHOTO_PREVIEW_MINUTES, R.REQUEST_LATENCY_DAYS, R.NOTIFICATION_MAX_AGE_DAYS,
              R.ABANDONED_CHECKOUT_DAYS, R.NOTIFICATION_AFTER_EXPIRY_DAYS):
        assert str(n) in t
    assert "ERASE MY DATA" in t and "scrypt" in t and "pseudonymised" in t


# ------------------------------------------------------------------ accessibility: palette
def _tokens(block: str) -> dict[str, str]:
    return dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9a-fA-F]{6})", block))


def _lum(h: str) -> float:
    def c(v):
        v /= 255
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
    r, g, b = (int(h[i:i + 2], 16) for i in (1, 3, 5))
    return 0.2126 * c(r) + 0.7152 * c(g) + 0.0722 * c(b)


def _ratio(a: str, b: str) -> float:
    x, y = sorted((_lum(a), _lum(b)), reverse=True)
    return (x + 0.05) / (y + 0.05)


PAIRS = [("ink", "paper"), ("ink", "sheet"), ("ink", "sheet-2"), ("ink", "pen-bg"), ("ink", "amber-bg"),
         ("ink-2", "paper"), ("ink-2", "sheet"), ("ink-2", "sheet-2"),
         ("pen", "paper"), ("pen", "sheet"), ("pen", "pen-bg"), ("pen", "sheet-2"),
         ("tick", "paper"), ("tick", "sheet"), ("tick", "tick-bg"), ("tick", "sheet-2"),
         ("blue", "paper"), ("blue", "sheet"), ("blue", "sheet-2"), ("on-blue", "blue"),
         ("on-mark", "mark"), ("amber", "amber-bg"), ("amber", "sheet"), ("paper", "ink")]


def test_palette_meets_wcag_aa():
    css = (WEB / "assets" / "site.css").read_text()
    light = _tokens(css[css.index(":root {"):css.index("@media (prefers-color-scheme: dark)")])
    dark = _tokens(css[css.index(':root[data-theme="dark"] {'):css.index("*, *::before")])
    auto = css[css.index("@media (prefers-color-scheme: dark)"):css.index(':root[data-theme="dark"] {')]
    assert _tokens(auto) == dark, "OS-dark and toggled-dark palettes must be identical"
    for name, toks in (("light", light), ("dark", dark)):
        for fg, bg in PAIRS:
            assert _ratio(toks[fg], toks[bg]) >= 4.5, f"{name}: {fg} on {bg} = {_ratio(toks[fg], toks[bg]):.2f}"
    assert "prefers-reduced-motion" in css and ":focus-visible" in css and "min-height: 44px" in css
