"""v0.19 SEO and GEO (docs/50): every public page is indexable with bounded titles and descriptions, one H1,
logical headings, a canonical on the site origin (never the app subdomain), honest and valid JSON-LD (no
ratings or reviews, offers equal to billing.PLANS), a sitemap that lists exactly the public pages, robots rules
that keep private paths out and let AI crawlers read the site, llms files that state the facts, no third-party
requests, a non-affiliation notice on every exam hub and no banned claims."""

import gzip
import json
import re
import xml.etree.ElementTree as ET
from html import unescape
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
PATHS = [p for p, _f, _w in S.PAGES]
HUBS = [f"/exams/{s}" for s in C.EXAM_SLUGS]
GUIDES = [f"/guides/{g}" for g in C.GUIDE_SLUGS]


@pytest.fixture(scope="module")
def client():
    app = FastAPI()
    app.include_router(S.site_router)
    return TestClient(app)


class Page(HTMLParser):
    """Collects what the SEO checks need: head tags, headings in order, JSON-LD, links, scripts, svgs."""

    def __init__(self):
        super().__init__()
        self.title, self.meta, self.links, self.ld = "", {}, [], []
        self.headings, self.hrefs, self.scripts, self.svgs, self.crumbs = [], [], [], [], []
        self._in, self._buf, self._h, self._crumb, self.main_text = None, "", None, False, ""
        self._main = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "title":
            self._in = "title"
        elif tag == "meta":
            self.meta[a.get("name") or a.get("property") or ""] = a.get("content", "")
        elif tag == "link":
            self.links.append(a)
        elif tag == "script":
            if a.get("type") == "application/ld+json":
                self._in, self._buf = "ld", ""
            else:
                self.scripts.append(a)
        elif tag == "main":
            self._main = True
        elif tag == "nav" and a.get("aria-label") == "Breadcrumb":
            self._crumb = True
        elif tag == "svg":
            self.svgs.append(a)
        elif tag == "a" and "href" in a:
            self.hrefs.append(a["href"])
        if re.fullmatch(r"h[1-6]", tag) and self._main:
            self._h = [int(tag[1]), ""]

    def handle_endtag(self, tag):
        if tag == "title" or (tag == "script" and self._in == "ld"):
            if self._in == "ld":
                self.ld.append(self._buf)
            self._in = None
        elif tag == "main":
            self._main = False
        elif tag == "nav":
            self._crumb = False
        if self._h and tag == f"h{self._h[0]}":
            self.headings.append((self._h[0], self._h[1].strip()))
            self._h = None

    def handle_data(self, d):
        if self._in == "title":
            self.title += d
        elif self._in == "ld":
            self._buf += d
        if self._h:
            self._h[1] += d
        if self._crumb and d.strip():
            self.crumbs.append(d.strip())
        if self._main:
            self.main_text += d


def page(client, path) -> tuple[Page, str]:
    r = client.get(path)
    assert r.status_code == 200, path
    p = Page()
    p.feed(r.text)
    return p, r.text


def visible(html: str) -> str:
    body = re.sub(r"<script.*?</script>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", unescape(re.sub(r"<[^>]+>", " ", body)))


def walk(o):
    yield o
    if isinstance(o, dict):
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)


# ------------------------------------------------------------------ technical SEO, every public page
@pytest.mark.parametrize("path", PATHS)
def test_public_page_head_is_complete_and_bounded(client, path):
    p, html = page(client, path)
    assert 10 <= len(p.title) <= 60, p.title
    assert 70 <= len(p.meta["description"]) <= 155, p.meta["description"]
    canon = [l["href"] for l in p.links if l.get("rel") == "canonical"]
    assert canon == [f"{BASE}{path}"], "one canonical, on the site origin, no trailing slash"
    assert "noindex" not in p.meta.get("robots", "") and "noindex" not in html.lower()
    assert [h for h in p.headings if h[0] == 1].__len__() == 1, "exactly one h1"
    assert p.meta["og:url"] == f"{BASE}{path}" and p.meta["og:title"] and p.meta["og:description"]
    img = p.meta["og:image"]
    assert img.startswith(f"{BASE}/assets/og/") and img.endswith(".png") and p.meta["og:image:alt"]
    assert p.meta["og:image:width"] == "1200" and p.meta["og:image:height"] == "630"
    assert p.meta["twitter:card"] == "summary_large_image" and p.meta["twitter:image"] == img
    assert "Last updated" in visible(html), "visible last-updated date"
    assert "app." not in "".join(l.get("href", "") for l in p.links if l.get("rel") in ("canonical", "alternate"))


def test_titles_and_descriptions_are_unique(client):
    seen_t, seen_d = set(), set()
    for path in PATHS:
        p, _ = page(client, path)
        assert p.title not in seen_t and p.meta["description"] not in seen_d, path
        seen_t.add(p.title)
        seen_d.add(p.meta["description"])


@pytest.mark.parametrize("path", PATHS)
def test_headings_never_skip_a_level(client, path):
    p, _ = page(client, path)
    levels = [lvl for lvl, _t in p.headings]
    assert levels[0] == 1, f"main starts with the h1: {p.headings[:2]}"
    for a, b in zip(levels, levels[1:]):
        assert b <= a + 1, f"{path}: h{a} followed by h{b}"


@pytest.mark.parametrize("path", PATHS)
def test_images_have_text_alternatives(client, path):
    p, html = page(client, path)
    assert "<img" not in html, "the site uses inline SVG only"
    for svg in p.svgs:
        assert svg.get("aria-hidden") == "true" or (svg.get("role") == "img" and svg.get("aria-label")), svg


@pytest.mark.parametrize("path", PATHS)
def test_breadcrumb_is_visible_and_matches_its_schema(client, path):
    p, _ = page(client, path)
    lists = [x for x in map(json.loads, p.ld) if x["@type"] == "BreadcrumbList"]
    if path == C.HOME_PATH:
        assert not lists and not p.crumbs
        return
    names = [i["name"] for i in lists[0]["itemListElement"]]
    assert p.crumbs == names, (p.crumbs, names)
    assert lists[0]["itemListElement"][-1]["item"] == f"{BASE}{path}"


@pytest.mark.parametrize("path", PATHS)
def test_no_third_party_requests_or_web_fonts(client, path):
    _, html = page(client, path)
    assert not re.search(r'<(?:script|img|iframe|source|video|audio)[^>]+src="(?:https?:)?//', html)
    assert not re.search(r'<link[^>]+href="(?:https?:)?//(?!' + re.escape("{{") + ')', html.replace(BASE, "{{")), \
        "every <link> stays on the site origin"
    for host in ("fonts.googleapis", "fonts.gstatic", "googletagmanager", "google-analytics", "cdnjs", "jsdelivr",
                 "unpkg", "typekit"):
        assert host not in html, host
    assert "@import" not in (WEB / "assets" / "site.css").read_text() and "url(http" not in (WEB / "assets" / "site.css").read_text()


def test_assets_are_versioned_cached_and_compressed(client):
    _, html = page(client, C.HOME_PATH)
    for name in (n for n in S.ASSETS if not n.endswith(".woff2")):
        m = re.search(rf'/assets/{re.escape(name)}\?v=([0-9a-f]{{10}})"', html)
        assert m, f"{name} is referenced with a content-hash version"
        r = client.get(f"/assets/{name}?v={m.group(1)}", headers={"Accept-Encoding": "gzip"})
        assert r.headers["cache-control"] == S.IMMUTABLE and r.headers["content-encoding"] == "gzip"
        assert "accept-encoding" in r.headers["vary"].lower()
    assert client.get("/assets/site.css").headers["cache-control"] == "public, max-age=3600"


def test_html_is_gzipped_only_when_accepted(client):
    r = client.get("/home", headers={"Accept-Encoding": "gzip"})
    assert r.headers["content-encoding"] == "gzip" and "<h1" in r.text
    raw = client.get("/home", headers={"Accept-Encoding": "identity"})
    assert "content-encoding" not in raw.headers and raw.headers["vary"] == "Accept-Encoding"
    _text, gz = S._rendered("index.html")
    assert gzip.decompress(gz).decode() == raw.text
    assert len(gz) < len(raw.content) / 3


@pytest.mark.parametrize("bad,good", [("/home/", "/home"), ("/trust/", "/trust"), ("/exams/", "/exams"),
                                      ("/facts/", "/facts"), ("/guides/", "/guides"), ("/exams/sat/", "/exams/sat"),
                                      ("/exams/sat.html", "/exams/sat"), ("/guides/fix-repeated-math-mistakes/",
                                                                          "/guides/fix-repeated-math-mistakes"),
                                      ("/legal/terms/", "/legal/terms"), ("/legal/terms.html", "/legal/terms")])
def test_one_url_per_page_with_permanent_redirects(client, bad, good):
    r = client.get(bad, follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == good


@pytest.mark.parametrize("path", ["/exams/mcat", "/guides/nope", "/legal/secret"])
def test_unknown_site_pages_get_the_html_404(client, path):
    r = client.get(path)
    assert r.status_code == 404 and r.headers["content-type"].startswith("text/html")
    assert 'content="noindex,follow"' in r.text and "Page not found" in r.text and 'rel="canonical"' not in r.text


def test_og_images_exist_and_serve(client):
    from PIL import Image
    names = set()
    for path in PATHS:
        p, _ = page(client, path)
        names.add(p.meta["og:image"].rsplit("/", 1)[1])
    assert {f"exam-{s}.png" for s in C.EXAM_SLUGS} <= names
    for n in names:
        with Image.open(WEB / "assets" / "og" / n) as im:
            assert im.size == (1200, 630) and im.format == "PNG"
        r = client.get(f"/assets/og/{n}")
        assert r.status_code == 200 and r.headers["content-type"] == "image/png"
    for bad in ("/assets/og/site.css", "/assets/og/missing.png", "/assets/og/..%2Fsite.css"):
        assert client.get(bad).status_code == 404, bad


# ------------------------------------------------------------------ hosts: site origin vs app subdomain
def test_ctas_go_to_the_app_subdomain_and_canonicals_stay_on_the_site(monkeypatch, client):
    monkeypatch.setenv(C.BASE_URL_ENV, "https://prepzy.example")
    monkeypatch.setenv(C.APP_URL_ENV, "https://app.prepzy.example")
    for path in (C.HOME_PATH, "/exams/sat", "/guides/how-step-checking-works"):
        p, html = page(client, path)
        assert [l["href"] for l in p.links if l.get("rel") == "canonical"] == [f"https://prepzy.example{path}"]
        app_links = [h for h in p.hrefs if h.startswith("https://app.prepzy.example")]
        ok = ("https://app.prepzy.example/", "https://app.prepzy.example/#plans",
              "https://app.prepzy.example/?exam=sat_math")   # UX audit F14: an open exam's page hands its exam over
        assert app_links and all(h in ok for h in app_links), app_links
        assert "utm_" not in html and "{{" not in html
        assert not any(h == "/" for h in p.hrefs), "no CTA falls back to the marketing origin's root"


def test_site_origin_never_becomes_the_app_subdomain(monkeypatch):
    monkeypatch.setenv(C.BASE_URL_ENV, "https://app.prepzy.example")
    assert S.base_url() == "https://prepzy.example"
    monkeypatch.setenv(C.BASE_URL_ENV, "https://prepzy.example/some/path")
    assert S.base_url() == C.BASE_URL_DEFAULT
    monkeypatch.delenv(C.APP_URL_ENV, raising=False)
    assert S.app_url() == ""


def test_robots_on_the_app_host_disallows_everything(monkeypatch, client):
    monkeypatch.setenv(C.BASE_URL_ENV, "https://prepzy.example")
    monkeypatch.setenv(C.APP_URL_ENV, "https://app.prepzy.example")
    app_robots = client.get("/robots.txt", headers={"host": "app.prepzy.example"}).text
    assert "User-agent: *\nDisallow: /\n" in app_robots and "Sitemap" not in app_robots
    site_robots = client.get("/robots.txt", headers={"host": "prepzy.example"}).text
    assert "Sitemap: https://prepzy.example/sitemap.xml" in site_robots


# ------------------------------------------------------------------ structured data
REQUIRED = {"Organization": {"name", "legalName", "url", "address", "logo"},
            "WebSite": {"name", "url", "publisher"},
            "SoftwareApplication": {"name", "applicationCategory", "operatingSystem", "offers"},
            "BreadcrumbList": {"itemListElement"},
            "FAQPage": {"mainEntity"},
            "WebPage": {"name", "url", "description", "dateModified", "publisher"},
            "CollectionPage": {"name", "url", "mainEntity", "dateModified"},
            "AboutPage": {"name", "url", "about", "dateModified"},
            "Article": {"headline", "author", "datePublished", "dateModified", "publisher", "image"}}


@pytest.mark.parametrize("path", PATHS)
def test_json_ld_parses_has_required_fields_and_no_fabricated_social_proof(client, path):
    p, html = page(client, path)
    docs = [json.loads(x) for x in p.ld]
    assert docs
    text = visible(html)
    for d in docs:
        assert d["@context"] == "https://schema.org" and d["@type"] in REQUIRED, d["@type"]
        missing = REQUIRED[d["@type"]] - set(d)
        assert not missing, f"{path} {d['@type']} lacks {missing}"
        for node in walk(d):
            if isinstance(node, dict):
                assert not {"aggregateRating", "review", "reviews", "ratingValue"} & set(node), "no ratings/reviews"
                assert node.get("@type") not in ("Review", "AggregateRating", "Person", "SearchAction", "Course")
                for k in ("url", "item", "logo", "image"):
                    if isinstance(node.get(k), str) and node[k].startswith("http"):
                        assert node[k].startswith(BASE), f"{k} off-site: {node[k]}"
        if d["@type"] == "FAQPage":
            for q in d["mainEntity"]:
                assert q["name"] in text and q["acceptedAnswer"]["text"] in text, "FAQ schema must be visible"
        if d["@type"] == "Article":
            assert d["author"] == {"@id": f"{BASE}/#org"}, "organisation authorship only: no named author exists"
    dates = {d.get("dateModified") for d in docs if d.get("dateModified")}
    assert dates <= {S.lastmods()[path]}


def test_organization_is_the_real_company_without_invented_contact_details(client):
    p, _ = page(client, C.HOME_PATH)
    org = next(d for d in map(json.loads, p.ld) if d["@type"] == "Organization")
    assert org["legalName"] == org["name"] == C.COMPANY == "GlobusLearn Services India Private Limited"
    a = org["address"]
    assert a["addressLocality"] == "Mohali" and a["postalCode"] == "160062" and a["addressCountry"] == "IN"
    assert all(str(v) in C.COMPANY_ADDRESS for k, v in a.items() if k not in ("@type", "addressCountry"))
    assert "telephone" not in json.dumps(org) and org["email"] == C.CONTACT_EMAIL


def test_software_offers_equal_billing_prices_and_site_has_no_search_action(client):
    p, _ = page(client, C.HOME_PATH)
    docs = list(map(json.loads, p.ld))
    app = next(d for d in docs if d["@type"] == "SoftwareApplication")
    got = {(o["name"], o["priceCurrency"], o["price"]) for o in app["offers"]}
    want = {(pl.name, cur, f"{pl.price[cur] / 100:.2f}") for pl in PLANS.values() for cur in ("INR", "USD")}
    want |= {("Free", "INR", "0"), ("Free", "USD", "0")}
    assert got == want
    site = next(d for d in docs if d["@type"] == "WebSite")
    assert "potentialAction" not in site, "no SearchAction: the site has no search"


# ------------------------------------------------------------------ sitemap and robots
def test_sitemap_lists_every_public_page_and_nothing_private(client):
    r = client.get("/sitemap.xml")
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls = ET.fromstring(r.text).findall("s:url", ns)
    locs = [u.find("s:loc", ns).text for u in urls]
    assert sorted(locs) == sorted(f"{BASE}{p}" for p in PATHS) and len(set(locs)) == len(locs)
    for loc in locs:
        path = loc[len(BASE):]
        assert not path.startswith(C.PRIVATE_PREFIXES) and path != "/" and "404" not in path
        assert not path.endswith("/") and not path.endswith(".html")
    dates = S.lastmods()
    for u in urls:
        lm = u.find("s:lastmod", ns).text
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", lm) and lm == dates[u.find("s:loc", ns).text[len(BASE):]]


def test_lastmod_manifest_covers_every_page_and_matches_the_visible_date(client):
    manifest = json.loads((WEB / "site_lastmod.json").read_text())
    assert set(manifest) == set(PATHS)
    for path in (C.HOME_PATH, "/exams/ielts", C.FACTS_PATH):
        _, html = page(client, path)
        assert f'<time datetime="{manifest[path]["date"]}">' in html


def test_robots_keeps_private_paths_out_and_welcomes_ai_crawlers(client):
    t = client.get("/robots.txt").text
    star = t.split("User-agent: *", 1)[1].split("\n\n", 1)[0]
    for prefix in ("/v1/", "/app", "/admin", "/cms"):
        assert f"Disallow: {prefix}\n" in star, prefix
    assert "Allow: /\n" in star and f"Sitemap: {BASE}/sitemap.xml" in t
    for bot in ("GPTBot", "ClaudeBot", "PerplexityBot", "Google-Extended"):
        assert f"User-agent: {bot}\n" in t
    ai = t.split("User-agent: GPTBot", 1)[1].split("Sitemap:")[0]
    assert "Allow: /\n" in ai and "Disallow: /v1/\n" in ai and "Disallow: /\n" not in ai


def test_ai_crawlers_can_be_switched_off_in_one_place(monkeypatch):
    monkeypatch.setattr(C, "AI_CRAWLERS_ALLOWED", False)
    t = S.robots_txt("https://prepzy.example")
    ai = t.split("User-agent: GPTBot", 1)[1]
    assert "Disallow: /\n" in ai and "Allow: /\n" not in ai.split("Sitemap:")[0]
    assert "User-agent: *\nAllow: /\n" in t, "search engines are unaffected"


# ------------------------------------------------------------------ GEO
def test_llms_txt_present_mentions_every_exam_and_links_the_facts(client):
    t = client.get("/llms.txt").text
    assert t.startswith(f"# {C.BRAND}\n\n> ")
    for s in C.EXAM_SLUGS:
        assert C.EXAMS[s]["name"] in t and f"{BASE}/exams/{s}" in t
    for path in (C.FACTS_PATH, C.TRUST_PATH, C.EXAMS_PATH, *GUIDES, "/llms-full.txt"):
        assert f"{BASE}{path}" in t
    assert "not affiliated" in t and "never official scores" in t and "Last updated: " in t


def test_llms_full_is_the_canonical_fact_sheet(client):
    t = client.get("/llms-full.txt").text
    facts = json.loads((WEB / "site_facts.json").read_text())
    for k, v in facts["facts"]:
        assert f"- {k}: {v}" in t
    scope = C.benchmark_scope()          # Round 4 (2.1.3): the fact sheet leads with the in-scope figure
    assert f"{scope['passed']} of {scope['slices']} slices" in t
    assert C.BENCHMARK_RUN["version"] in t and C.BENCHMARK_RUN["date"] in t and "Clopper-Pearson" in t
    for s in C.EXAM_SLUGS:
        assert f"### {C.EXAMS[s]['name']}" in t
        for sec, *_ in C.EXAMS[s]["rows"]:
            assert f"- {sec}:" in t
    assert "IELTS Academic" in t and "IELTS General Training" in t
    assert "Mistakes memory" in t and "pulled" in t
    for x in C.NOT_CLAIMED:
        assert x in t
    for p in PLANS.values():
        assert f"INR {p.price['INR'] // 100:,}" in t and f"USD {p.price['USD'] // 100}" in t
    assert "{" not in re.sub(r"\{[^}]*\}", "", t) or "{{" not in t


def test_facts_page_and_llms_full_say_the_same_thing(client):
    _, html = page(client, C.FACTS_PATH)
    text = visible(html)
    for k, v in json.loads((WEB / "site_facts.json").read_text())["facts"]:
        assert k in text and v in text
    for x in C.NOT_CLAIMED:
        assert x in text
    assert S.EVIDENCE and all(f"/evidence/{n}" in html for n in S.EVIDENCE)


def test_cited_statistics_link_their_source_and_date(client):
    rep_md = client.get(f"/evidence/benchmark-{C.BENCHMARK_RUN['version']}.md")
    assert rep_md.status_code == 200 and rep_md.headers["content-type"].startswith("text/markdown")
    assert rep_md.text == (ROOT / C.BENCHMARK_REPORT_MD).read_text()
    rep = json.loads((ROOT / C.BENCHMARK_REPORT).read_text())
    # round 3: the site shows the current run, failing slices included (brief M4), so the page and the report agree
    assert rep_md.text.count("| PASS |") == sum(r["gate"] for r in rep.values())
    for path in (C.HOME_PATH, C.TRUST_PATH, C.FACTS_PATH):
        _, html = page(client, path)
        assert f"/evidence/benchmark-{C.BENCHMARK_RUN['version']}.md" in html
        assert C.BENCHMARK_RUN["date"] in html and "synthetic" in html.lower()
        scope = C.benchmark_scope(rep)
        assert re.search(rf"\b{scope['passed']} of {scope['slices']} in-scope (?:benchmark )?slices", visible(html))
    assert client.get("/evidence/../../release_record.json").status_code == 404
    assert client.get("/evidence/v017.md").status_code == 404


@pytest.mark.parametrize("path", HUBS + GUIDES + [C.EXAMS_PATH])
def test_entity_definition_comes_before_the_first_section(client, path):
    _, html = page(client, path)
    main = html[html.index('<main id="main">'):]
    assert C.ENTITY in unescape(main[:main.index("<h2")])


@pytest.mark.parametrize("slug", C.EXAM_SLUGS)
def test_every_exam_hub_has_the_full_set_of_sections(client, slug):
    p, html = page(client, f"/exams/{slug}")
    heads = [t for _l, t in p.headings]
    for h in ("Quick answer", "Sections covered now", "Practice types", f"How checking works for {C.EXAMS[slug]['name']}",
              "Honest limitations", "Coming soon, not available yet"):
        assert h in heads, (slug, h, heads)
    seo = C.EXAM_SEO[slug]
    text = visible(html)
    for q, a in seo["answers"]:
        assert q in heads and a in text, "answer-first paragraph sits right under its question"
    for x in seo["practice"]:
        assert x in text
    assert seo["verify"] in text
    owner = C.EXAM_OWNERS[slug]
    assert f"{C.EXAMS[slug]['name']} is a trademark of {owner}, which is not affiliated with" in text
    assert "Open the app" in text
    assert any(h.startswith("/guides/") for h in p.hrefs), "hub links into the guides"


def test_ielts_hub_covers_academic_and_general_training(client):
    p, html = page(client, "/exams/ielts")
    heads = [t for _l, t in p.headings]
    assert "IELTS Academic" in heads and "IELTS General Training" in heads
    assert "General Training" in p.title and "Academic" in p.title


def test_guides_link_back_to_their_exam_hubs_and_hubs_link_to_guides(client):
    for g in C.GUIDE_SLUGS:
        p, _ = page(client, f"/guides/{g}")
        for s in C.GUIDES[g]["exams"]:
            assert f"/exams/{s}" in p.hrefs
            hub, _ = page(client, f"/exams/{s}")
            assert f"/guides/{g}" in hub.hrefs
    idx, _ = page(client, C.EXAMS_PATH)
    assert all(h in idx.hrefs for h in HUBS)


# ------------------------------------------------------------------ claims
BANNED = ("guaranteed", "guarantee your", "100% accurate", "99.9% accurate", "#1 ", "number one", "best-in-class",
          "official partner", "officially endorsed", "trusted by", "points higher", "boost your score",
          "score increase of", "aggregaterating", "★")
# Phrases allowed ONLY when negated close before them ("never an official score", "not affiliated with").
NEGATED = {"official score": 60, "affiliated with": 40, "endorsed by": 60, "sponsored by": 40}
NEGATION = re.compile(r"\b(?:not|never|no|without|against|isn't|aren't|nor)\b")


def _all_public_text(client) -> str:
    texts = [visible(client.get(p).text) for p in PATHS]
    texts += [client.get(x).text for x in ("/llms.txt", "/llms-full.txt")]
    return " \n".join(texts).lower()


def test_no_banned_claims_anywhere(client):
    t = _all_public_text(client)
    for b in BANNED:
        assert b not in t, b
    for phrase, window in NEGATED.items():
        for m in re.finditer(re.escape(phrase), t):
            before = t[max(0, m.start() - window):m.start()]
            assert NEGATION.search(before), f"un-negated '{phrase}': ...{t[max(0, m.start() - 80):m.end() + 40]}..."
    assert "testimonial" not in t.replace("no user ratings, reviews or testimonials", "")


def test_non_affiliation_notice_is_on_every_public_page(client):
    for path in PATHS:
        t = visible(client.get(path).text)
        assert "is not affiliated with, sponsored by or endorsed by the College Board, ACT, ETS, GMAC, LSAC" in t, path
        assert "trademarks of their respective owners" in t


def test_marketing_host_root_redirects_to_home_and_app_host_root_stays_the_app(monkeypatch, tmp_path):
    from prepzy_check.api import create_app
    from prepzy_check.skill_profile import ProfileStore
    c = TestClient(create_app(store=ProfileStore(tmp_path, b"0123456789abcdef-secret"), serve_web=True))
    assert c.get("/", follow_redirects=False).status_code == 200, "single-host setups keep the app at /"
    monkeypatch.setenv(C.BASE_URL_ENV, "https://prepzy.example")
    monkeypatch.setenv(C.APP_URL_ENV, "https://app.prepzy.example")
    r = c.get("/", headers={"host": "prepzy.example"}, follow_redirects=False)
    assert r.status_code == 301 and r.headers["location"] == "/home"
    r = c.get("/", headers={"host": "app.prepzy.example"}, follow_redirects=False)
    assert r.status_code == 200 and "location" not in r.headers
