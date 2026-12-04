#!/usr/bin/env python3
"""Render the public website into web/ from src/prepzy_check/site_content.py, site_legal.py,
billing.PLANS, the cartridges (bank sizes) and the release benchmark report (site_content.BENCHMARK_REPORT).

    PYTHONPATH=src python scripts/build_site.py          # write every page, web/site_facts.json,
                                                         #   web/site_lastmod.json and any missing OG image
    PYTHONPATH=src python scripts/build_site.py --og     # also redraw every Open Graph image
    PYTHONPATH=src python scripts/build_site.py --check  # exit 1 if the files on disk differ

The pages carry the tokens {{BASE_URL}} (site origin, used for canonical URLs) and {{APP_URL}} (the app's
origin, used for "Open the app" links); site_routes.py fills both per request, so hosts are configured in ONE
place (site_content.BASE_URL_DEFAULT / env PREPZY_SITE_URL, env PREPZY_PUBLIC_URL).

Last-modified dates: each page is rendered with a date placeholder and hashed; web/site_lastmod.json keeps
{path: {sha, date}}. A page keeps its date while its content hash is unchanged and gets the build date
(env SITE_BUILD_DATE=YYYY-MM-DD, default today) when it changes. The sitemap, the visible "Last updated"
line and JSON-LD dateModified all use that date.

Open Graph images (web/assets/og/*.png, 1200 x 630) are drawn with Pillow when missing; --check only
requires that each referenced image exists and has the right size (font rendering differs between machines).
Edit the content modules or this file; never the generated HTML. web/assets/site.css and site.js are hand-written.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from prepzy_check import site_content as C, site_legal as L, marketing_copy as MC  # noqa: E402
from prepzy_check.billing import FREE_LIMITS, PAID_LIMITS, PLANS  # noqa: E402
from prepzy_check import catalog  # noqa: E402
from prepzy_check import demo_pack as DP  # noqa: E402
from prepzy_check.upgrade import advertised_features  # noqa: E402
from prepzy_check import site_home as SH  # noqa: E402

# v0.22.1: the public site shows the production default of catalog.py (what students can use), whatever the
# build machine's environment says
SOON = catalog.coming_soon({})
SOON_EXAMS = {f for f, secs in catalog.SECTIONS.items() if all(c in SOON for c in secs)}
from prepzy_check.cartridge import load_all  # noqa: E402

WEB = ROOT / "web"
DEMO_PACK_FILE = WEB / "site" / "demo_pack.json"      # contract C1: written here, read by the app
DEMO_PACK = DEMO_PACK_FILE                           # alias used by tests
BASE = "{{BASE_URL}}"
APP = "{{APP_URL}}"                      # app origin ("" in dev: same origin)
LASTMOD = "@@LASTMOD@@"                  # replaced after hashing, see module docstring
LASTMOD_HUMAN = "@@LASTMOD_HUMAN@@"
TITLE_MAX, DESC_MAX = 60, 155
OG_DIR = WEB / "assets" / "og"
OG_SIZE = (1200, 630)


def asset_version(name: str) -> str:
    """Content hash used as ?v= so assets can be cached for a year and still update on deploy."""
    return hashlib.sha256((WEB / "assets" / name).read_bytes()).hexdigest()[:10]


def esc(s: str) -> str:
    return html.escape(s, quote=True)


_MARK = re.compile(r"\[((?:COUNSEL|CONFIRM|BUSINESS DECISION)(?: (?:and|\+) (?:COUNSEL|CONFIRM))?)(?::? ([^\]]*))?\]")


def tags(s: str) -> str:
    """Escape, then turn [COUNSEL...] / [CONFIRM...] markers into visible tags."""
    def tag(m):
        label = m.group(1).replace(" and ", " + ")
        return (f'<span class="counsel">{label}</span>' + (f" <em>{m.group(2)}</em>" if m.group(2) else ""))
    return _MARK.sub(tag, esc(s))


def jsonld(*objs: dict) -> str:
    out = []
    for o in objs:
        txt = json.dumps(o, ensure_ascii=False, indent=2).replace("</", "<\\/")
        out.append(f'<script type="application/ld+json">\n{txt}\n</script>')
    return "\n".join(out)


# ----------------------------------------------------------------------------- facts
CART = load_all(ROOT / "cartridges")
BENCH = json.loads((ROOT / C.BENCHMARK_REPORT).read_text())


def n_items(cid: str) -> str:
    """Question count of a cartridge, or of one content area with the form "cartridge:Area"."""
    cid, _, area = cid.partition(":")
    return f"{sum(1 for q in CART[cid].questions.values() if not area or q.content_area == area):,}"


def inr(minor: int) -> str:
    return f"₹{minor // 100:,}"


def usd(minor: int) -> str:
    return f"${minor // 100:,}"


def pct(x: float, nd: int = 1) -> str:
    return f"{x * 100:.{nd}f}%"


SCOPE = C.benchmark_scope(BENCH)          # Round 4 brief 2.1.3: the headline counts only the open exams' slices
HEADLINE = C.benchmark_headline(SCOPE)     # e.g. "13 of 22 in-scope slices pass; 9 fail on abstention"


def bench_summary(rows: dict) -> dict:
    assert all(r["wrong_verdict"]["value"] == 0 for r in rows.values()), "claims need 0 wrong verdicts"
    assert all(r["false_alarm"]["value"] == 0 for r in rows.values()), "claims need 0 false alarms"
    fa_up = max(r["false_alarm"]["upper"] for r in rows.values())
    wv_up = max(r["wrong_verdict"]["upper"] for r in rows.values())
    assert fa_up < 0.01, "FAQ says the false-alarm bound is under 1%"
    assert len(rows) >= 10, "copy quotes the slice count from the report; a tiny report is a wrong file"
    return {"slices": len(rows), "passed": sum(1 for r in rows.values() if r["gate"]),
            "wv_up": wv_up, "fa_up": fa_up,
            "loc_low": min(r["localisation"]["lower"] for r in rows.values()),
            "ab_max": max(r["abstention"]["value"] for r in rows.values()),
            "wv_min": min(r["wrong_verdict"]["n"] for r in rows.values()),
            "wv_max": max(r["wrong_verdict"]["n"] for r in rows.values())}


BS = bench_summary(SCOPE["in_scope"])      # in scope: the open exams in catalog.LIVE
BS_ALL = bench_summary(BENCH)              # the whole table, coming-soon exams included (trust-page appendix)
OUT_EXAMS = " and ".join(SCOPE["out_of_scope_exams"])
SCOPE_NAMES = ", ".join(C.SCOPE_LABEL[c] for c in catalog.LIVE)
N_FAIL = BS["slices"] - BS["passed"]
GATE_NOTE = (f"; the most often Prepzy said &ldquo;take another look&rdquo; instead of judging was {pct(BS['ab_max'])} of cases in a slice"
             if BS["passed"] == BS["slices"] else
             f"; {N_FAIL} fail{' on abstention' if SCOPE['failed_on_abstention_only'] else ''}: Prepzy declined to judge too often rather than guess")
PM, PQ = PLANS["pass_month"], PLANS["pass_quarter"]
PACK = None        # the demo pack, set by build() (it runs the checker once per build)
SAVE_INR = 3 * PM.price["INR"] - PQ.price["INR"]
SAVE_USD = 3 * PM.price["USD"] - PQ.price["USD"]
CONTACT = C.CONTACT_EMAIL

PRICE_FAQ = (
    f"Prepzy is free with daily limits ({FREE_LIMITS['practice']} practice questions, "
    f"{FREE_LIMITS['check']} working checks and {FREE_LIMITS['section']} timed section a day). Paid "
    f"passes are single payments with no automatic renewal: the {PM.name} is {inr(PM.price['INR'])} "
    f"in India or {usd(PM.price['USD'])} elsewhere for {PM.days} days, and the {PQ.name} is "
    f"{inr(PQ.price['INR'])} or {usd(PQ.price['USD'])} for {PQ.days} days.")


def fill(a: str) -> str:
    return (a.replace("{PRICE_FAQ}", PRICE_FAQ).replace("{CONTACT_EMAIL}", CONTACT)
            .replace("{SLICES}", str(BS["slices"])))


FAQ = [(q, fill(a)) for q, a in C.FAQ]
RUN = C.BENCHMARK_RUN
EVIDENCE_PATH = f"/evidence/benchmark-{RUN['version']}.md"     # served by site_routes from BENCHMARK_REPORT_MD
EVIDENCE_LINE = (f'Source: Prepzy release benchmark {RUN["version"]}, run {RUN["date"]}, {RUN["per_template"]} cases '
                 f'per template, {RUN["method"]}. <a href="{EVIDENCE_PATH}">Raw report</a> &middot; '
                 f'<a href="{C.TRUST_PATH}">every slice</a>.')

# Public home copy names no release label or engine version (owner brief, Round 5): the numbers live on the verify page.
HOME_EVIDENCE_LINE = (f'Our own release benchmark, run {RUN["date"]}. Method, counts and limits: '
                      f'<a href="{C.VERIFY_PATH}">how we verify</a> &middot; <a href="{EVIDENCE_PATH}">raw report</a> &middot; <a href="{C.TRUST_PATH}">every slice</a>.')

# ----------------------------------------------------------------------------- shared layout
LOGO = ('<svg viewBox="0 0 32 32" width="28" height="28" aria-hidden="true" focusable="false">'
        '<rect x="3" y="3" width="26" height="26" rx="5" fill="var(--sheet)" stroke="var(--ink)" stroke-width="2"/>'
        '<path d="M9 11h14M9 17h8" stroke="var(--rule)" stroke-width="2" stroke-linecap="round"/>'
        '<ellipse cx="20" cy="17.5" rx="5.5" ry="3.6" fill="none" stroke="var(--pen)" stroke-width="2"/>'
        '<path d="M9 23l3 3 6-7" fill="none" stroke="var(--tick)" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
        "</svg>")
THEME_ICON = ('<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false"><circle cx="12" cy="12" r="8" fill="none" '
              'stroke="currentColor" stroke-width="2"/><path d="M12 4a8 8 0 0 0 0 16z" fill="currentColor"/></svg>')
NAV = [("How it works", f"{C.HOME_PATH}#how"), ("Exams", C.EXAMS_PATH),
       ("How we verify", C.VERIFY_PATH), ("Pricing", f"{C.HOME_PATH}#pricing"),
       ("Guides", "/guides"), ("FAQ", f"{C.HOME_PATH}#faq"), ("Request a demo", f"{C.HOME_PATH}#demo")]
OG_ALT = {"home": "Prepzy: a line of maths working with the first line it can prove false circled in red",
          "trust": "Prepzy: published error rates from the release benchmark",
          "exams": "Prepzy: the exams it covers", "facts": "Prepzy fact sheet",
          "guide": "Prepzy guide", "legal": "Prepzy policy draft", "404": "Prepzy: page not found"}


def og_alt(og: str) -> str:
    if og.startswith("exam-"):
        return f"Prepzy {C.EXAMS[og[5:]]['name']} practice"
    return OG_ALT[og]


def head(title: str, desc: str, path: str, ld: str, og: str, noindex: bool = False, extra: str = "") -> str:
    if not noindex:
        assert len(title) <= TITLE_MAX, f"title over {TITLE_MAX} chars ({len(title)}): {title}"
        assert 70 <= len(desc) <= DESC_MAX, f"description must be 70-{DESC_MAX} chars ({len(desc)}): {desc}"
    url = f"{BASE}{path}"
    robots = '<meta name="robots" content="noindex,follow">\n' if noindex else ""
    canon = "" if noindex else f'<link rel="canonical" href="{url}">\n'
    alt = ""
    if C.LOCALES and not noindex:        # only when real localized pages exist (site_content.LOCALES)
        alt = "".join(f'<link rel="alternate" hreflang="{l}" href="{url}">\n' for l in C.LOCALES)
        alt += f'<link rel="alternate" hreflang="x-default" href="{url}">\n'
    img = f"{BASE}/assets/og/{og}.png"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
{robots}{canon}{alt}<meta name="theme-color" content="#fbf8f0" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#15140f" media="(prefers-color-scheme: dark)">
<meta property="og:type" content="{"website" if path in (C.HOME_PATH, "/404") else "article"}">
<meta property="og:site_name" content="{C.BRAND}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{img}">
<meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="{OG_SIZE[0]}">
<meta property="og:image:height" content="{OG_SIZE[1]}">
<meta property="og:image:alt" content="{esc(og_alt(og))}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{img}">
<meta name="twitter:image:alt" content="{esc(og_alt(og))}">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/assets/site.css?v={asset_version('site.css')}">
<script src="/assets/site.js?v={asset_version('site.js')}"></script>
{extra}
{ld}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
"""


def header() -> str:
    links = "".join(f'<a class="l" href="{h}">{esc(t)}</a>' for t, h in NAV)
    menu = "".join(f'<a href="{h}">{esc(t)}</a>' for t, h in NAV)
    return f"""<header class="site-head">
<div class="wrap">
<a class="brand" href="{C.HOME_PATH}" aria-label="{C.BRAND} home">{LOGO}<span>Prepzy</span></a>
<nav class="nav" aria-label="Main">
<span class="nav-links">{links}</span>
<a class="btn sm" href="{APP}/">Open the app</a>
<button class="theme" id="theme" type="button" aria-label="Dark mode" aria-pressed="false">{THEME_ICON}</button>
<details class="menu"><summary aria-label="Menu">Menu</summary><div>{menu}</div></details>
</nav>
</div>
</header>
"""


NON_AFFILIATION = ("Prepzy is independent and is not affiliated with, sponsored by or endorsed by the College Board, "
                   "ACT, ETS, GMAC, LSAC or the IELTS partners (British Council, IDP IELTS and Cambridge University "
                   "Press &amp; Assessment). SAT, ACT, GRE, GMAT, LSAT, IELTS, TOEFL and other exam names are "
                   "trademarks of their respective owners and are used only to say which exams Prepzy helps you "
                   "practise for. Practice scores are estimates, never official scores. Accuracy figures are from "
                   "a synthetic benchmark on typed working.")


def footer() -> str:
    ex = "".join(f'<li><a href="/exams/{s}">{C.EXAMS[s]["name"]}</a></li>' for s in C.EXAM_SLUGS)
    gd = "".join(f'<li><a href="/guides/{g}">{esc(C.GUIDES[g]["h1"].split(",")[0])}</a></li>' for g in C.GUIDE_SLUGS)
    return f"""<footer class="site-foot">
<div class="wrap">
<div class="foot-grid">
<div>
<a class="brand" href="{C.HOME_PATH}">{LOGO}<span>Prepzy</span></a>
<p class="muted">{MC.tok("footer_tagline")}</p>
<address>{esc(C.COMPANY)}<br>{esc(C.COMPANY_ADDRESS)}<br>CIN {C.COMPANY_CIN}<br>GSTIN {C.COMPANY_GSTIN}<br>
<a href="mailto:{CONTACT}">{CONTACT}</a></address>
</div>
<div><h2>Exams</h2><ul><li><a href="{C.EXAMS_PATH}">All exams</a></li>{ex}</ul></div>
<div><h2>Product</h2><ul>
<li><a href="{C.HOME_PATH}#how">How it works</a></li><li><a href="{C.VERIFY_PATH}">How we verify</a></li><li><a href="{C.TRUST_PATH}">Why trust us</a></li>
<li><a href="{C.FACTS_PATH}">Fact sheet</a></li>{gd}
<li><a href="{C.HOME_PATH}#pricing">Pricing</a></li><li><a href="{C.HOME_PATH}#institutes">For institutes</a></li>
<li><a href="{C.HOME_PATH}#faq">FAQ</a></li><li><a href="{C.HOME_PATH}#demo">Request a demo</a></li><li><a href="{APP}/">Open the app</a></li></ul></div>
<div><h2>Legal</h2><ul>
<li><a href="/legal/privacy">Privacy policy</a></li><li><a href="/legal/terms">Terms of use</a></li>
<li><a href="/legal/refund">Refund policy</a></li><li><a href="/legal/guardian-consent">Guardian consent</a></li>
<li><a href="mailto:{CONTACT}">Grievances: {CONTACT}</a></li></ul></div>
</div>
<p class="fine">{NON_AFFILIATION} &copy; {C.COMPANY}.</p>
</div>
</footer>
</body>
</html>
"""


def updated_line() -> str:
    """Visible last-updated date and attribution (organisation only: there is no named author)."""
    return (f'<p class="updated small muted">Last updated <time datetime="{LASTMOD}">{LASTMOD_HUMAN}</time> '
            f'&middot; Published by {esc(C.COMPANY)}</p>')


def crumbs(items: list[tuple[str, str]]) -> str:
    lis = "".join(f'<li><a href="{h}">{esc(t)}</a></li>' if i < len(items) - 1 else f'<li aria-current="page">{esc(t)}</li>'
                  for i, (t, h) in enumerate(items))
    return f'<nav class="crumbs" aria-label="Breadcrumb"><div class="wrap"><ol>{lis}</ol></div></nav>'


def breadcrumb_ld(items: list[tuple[str, str]]) -> dict:
    return {"@context": "https://schema.org", "@type": "BreadcrumbList",
            "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": t,
                                 "item": f"{BASE}{h}"} for i, (t, h) in enumerate(items)]}


def faq_ld(pairs: list[tuple[str, str]]) -> dict:
    return {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q,
                            "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in pairs]}


def faq_html(pairs: list[tuple[str, str]]) -> str:
    return '<div class="faq">' + "".join(
        f'<details><summary>{esc(q)}</summary><div class="ans"><p>{esc(a)}</p></div></details>'
        for q, a in pairs) + "</div>"


def page_ld(kind: str, title: str, desc: str, path: str, **extra) -> dict:
    """WebPage-family node with the organisation as publisher and the content date as dateModified."""
    return {"@context": "https://schema.org", "@type": kind, "@id": f"{BASE}{path}#page", "name": title,
            "url": f"{BASE}{path}", "description": desc, "inLanguage": "en",
            "isPartOf": {"@id": f"{BASE}/#site"}, "publisher": {"@id": f"{BASE}/#org"},
            "dateModified": LASTMOD, **extra}


ADDRESS = {"@type": "PostalAddress", "streetAddress": "First Floor, SCF 27, Phase IX, Sector 63",
           "addressLocality": "Mohali", "addressRegion": "Punjab", "postalCode": "160062", "addressCountry": "IN"}
assert all(v in C.COMPANY_ADDRESS for k, v in ADDRESS.items() if k not in ("@type", "addressCountry"))
# No telephone: none is published. No aggregateRating or review: Prepzy has none to show.
ORG_LD = {"@context": "https://schema.org", "@type": "Organization", "@id": f"{BASE}/#org",
          "name": C.COMPANY, "legalName": C.COMPANY, "alternateName": C.BRAND,
          "brand": {"@type": "Brand", "name": C.BRAND},
          "url": f"{BASE}{C.HOME_PATH}", "logo": f"{BASE}/icons/icon-512.png",
          "email": CONTACT, "address": ADDRESS,
          "identifier": {"@type": "PropertyValue", "propertyID": "CIN (India)", "value": C.COMPANY_CIN},
          "contactPoint": {"@type": "ContactPoint", "contactType": "customer support",
                           "email": CONTACT, "availableLanguage": ["en"]}}
# No SearchAction: the site has no search.
SITE_LD = {"@context": "https://schema.org", "@type": "WebSite", "@id": f"{BASE}/#site", "name": C.BRAND,
           "url": f"{BASE}{C.HOME_PATH}", "inLanguage": "en", "publisher": {"@id": f"{BASE}/#org"}}


def app_ld() -> dict:
    offers = [{"@type": "Offer", "name": "Free", "price": "0", "priceCurrency": cur,
               "availability": "https://schema.org/InStock", "url": f"{BASE}{C.HOME_PATH}#pricing"}
              for cur in ("INR", "USD")]
    for p in PLANS.values():
        for cur in ("INR", "USD"):
            offers.append({"@type": "Offer", "name": p.name, "price": f"{p.price[cur] / 100:.2f}",
                           "priceCurrency": cur, "availability": "https://schema.org/InStock",
                           "url": f"{BASE}{C.HOME_PATH}#pricing"})
    return {"@context": "https://schema.org", "@type": "SoftwareApplication", "@id": f"{BASE}/#app",
            "name": C.BRAND, "applicationCategory": "EducationalApplication",
            "operatingSystem": "Web browser", "inLanguage": "en",
            "description": C.LLMS_SUMMARY, "url": f"{BASE}{C.HOME_PATH}",
            "publisher": {"@id": f"{BASE}/#org"},
            "featureList": ["Marks the first line it can prove false in a student's working",
                            "Answer keys and verdicts decided by code, not an AI model",
                            "Declines to judge (\"take another look\") when unsure",
                            "Fresh question, with a code-checked answer key, that targets the same mistake",
                            "Mistakes memory and weekly report of what you no longer get wrong",
                            "Timed section tests for SAT Math, GRE Quant and GMAT Quant",
                            "Ask Prepzy study chat with voice", "Study plan and progress view",
                            "Report a problem on any answered question",
                            "Data export and account erasure"],
            "offers": offers}


# ----------------------------------------------------------------------------- inline SVG art
def svg_step(n: int) -> str:
    a = 'viewBox="0 0 168 96" role="img" focusable="false"'
    if n == 1:   # photograph
        return (f'<svg {a} aria-label="A page of handwritten working being photographed">'
                '<rect class="s-fill" x="14" y="10" width="64" height="76" rx="4"/>'
                '<path class="s-rule" d="M24 28h44M24 40h38M24 52h44M24 64h30"/>'
                '<rect class="s-stroke" x="96" y="30" width="58" height="40" rx="8"/>'
                '<circle class="s-stroke" cx="125" cy="50" r="12"/><circle class="s-mark" cx="125" cy="50" r="5"/>'
                '<path class="s-stroke" d="M108 30l4-8h26l4 8"/></svg>')
    if n == 2:   # first wrong step
        return (f'<svg {a} aria-label="Three lines of working with the second circled in red">'
                '<path class="s-rule" d="M16 22h120"/>'
                '<path class="s-rule" d="M16 50h96"/><path class="s-rule" d="M16 78h110" opacity=".5"/>'
                '<path class="s-tick" d="M144 17l5 5 9-11"/>'
                '<ellipse class="s-pen" cx="64" cy="50" rx="58" ry="14"/>'
                '<path class="s-pen" d="M136 44l16 12M152 44l-16 12"/></svg>')
    if n == 3:   # beat the mistake
        return (f'<svg {a} aria-label="A new question card that targets the same mistake">'
                '<rect class="s-fill" x="22" y="18" width="84" height="60" rx="6" opacity=".6"/>'
                '<rect class="s-fill" x="40" y="10" width="84" height="60" rx="6"/>'
                '<path class="s-rule" d="M52 28h58M52 40h44M52 52h30"/>'
                '<path class="s-pen" d="M132 62a16 16 0 1 0-4-11"/><path class="s-pen" d="M122 44l8 8 8-9"/></svg>')
    return (f'<svg {a} aria-label="A mastered skill: a tick on a filled bar">'
            '<rect class="s-fill" x="14" y="62" width="140" height="14" rx="7"/>'
            '<rect x="14" y="62" width="140" height="14" rx="7" fill="var(--tick)"/>'
            '<circle cx="84" cy="32" r="22" fill="var(--tick-bg)" stroke="var(--tick)" stroke-width="2.4"/>'
            '<path class="s-tick" d="M72 33l9 9 16-19"/></svg>')


def hero_page() -> str:
    return """<figure class="page" aria-labelledby="pg-cap">
<p class="q" id="pg-cap">Solve 3(x &minus; 2) = 12</p>
<ol class="work">
<li class="ok"><span class="n">1</span><span class="x">3(x &minus; 2) = 12</span><span class="st" aria-label="correct">&#10003;</span></li>
<li class="bad"><span class="n">2</span><span class="x"><span class="circle">3x &minus; 2 = 12<svg viewBox="0 0 200 40" preserveAspectRatio="none" aria-hidden="true" focusable="false"><path d="M6 22C6 6 60 3 100 3s94 4 94 18-48 17-94 17S6 36 6 22z"/></svg></span></span><span class="st pen" aria-label="first wrong step">&#10007;</span></li>
<li class="after"><span class="n">3</span><span class="x">3x = 14</span><span class="st"></span></li>
<li class="after"><span class="n">4</span><span class="x">x = 14/3</span><span class="st"></span></li>
</ol>
<p class="margin-note"><b>First wrong step: line 2.</b> The 3 was not multiplied into the &minus;2 (it should be 3x &minus; 6). Lines after it are not marked.</p>
</figure>"""


# ----------------------------------------------------------------------------- home
CARD = {"sat": ("Maths step check", "live", "Math working checked step by step, and the mistake loop on every Math skill. Reading and Writing is coming soon."),
        "act": ("Coming soon", "part", "Not open yet. It opens when its checking meets the same standard as SAT, GRE and GMAT maths."),
        "gre": ("Maths step check", "live", "Quant working checked step by step, and the mistake loop on every Quant skill. Verbal is coming soon."),
        "gmat": ("Maths step check", "live", "Quant working checked step by step. Data Insights and Verbal are coming soon."),
        "lsat": ("Coming soon", "part", "Not open yet. It opens when its checking meets the same standard as SAT, GRE and GMAT maths."),
        "ielts": ("Coming soon", "part", "Not open yet. It opens when its checking meets the same standard as SAT, GRE and GMAT maths."),
        "toefl": ("Coming soon", "part", "Not open yet. It opens when its checking meets the same standard as SAT, GRE and GMAT maths.")}


def icon(body: str) -> str:
    return ('<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">{body}</svg>')


FEATURES = [
    ("Working check", "Marks the first line it can prove false in your typed maths working, says so when it can't pin down the line, and never calls a correct step wrong.",
     '<path d="M4 6h10M4 12h7M4 18h10"/><path d="m15 14 2.5 2.5L21 11"/>'),
    ("Mistake twins", "Every mistake gets fresh questions, with code-checked answer keys, on the same error, then a delayed review and a different kind of question.",
     '<rect x="3" y="5" width="11" height="14" rx="2"/><path d="M17 8h2a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2h-7"/>'),
    ("Timed section tests", "Timed SAT Math, GRE Quant and GMAT Quant sections with a server-held pause. Full-length tests come with the English sections. Practice estimates, never official scores.",
     '<circle cx="12" cy="13" r="8"/><path d="M12 9v4l2.5 2M9 2.5h6"/>'),
    ("Study plan and progress", "A plan from your test date and goals, and a progress view with honest confidence ranges.",
     '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>'),
    ("Ask Prepzy", "Type or speak to a study chat for concepts and mistakes. It never decides a verdict, and it is off during timed exams.",
     '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1.2-4.4A8 8 0 1 1 21 12z"/>'),
    ("Named traps", "Every wrong option is labelled with the reasoning error it contains, so you learn why it tempts you.",
     '<path d="M12 3 2.5 20h19z"/><path d="M12 10v4M12 17.5v.01"/>'),
    ("Mistakes memory", "Every mistake you make, merged across your exams: when it first appeared, each time it came back, and when you fixed it. A weekly report shows what you no longer get wrong.",
     '<path d="M12 8v4l3 2"/><path d="M3.5 12a8.5 8.5 0 1 0 2.5-6"/><path d="M3 4v4h4"/>'),
    ("Report a problem", "Every answered question has a report button. When three students flag an answer-key problem, the question is pulled from practice and new tests while a person reviews it.",
     '<path d="M5 21V4h11l-1.5 4L16 12H5"/>'),
]


# v0.20: the "pick your exam" strip under the hero. Each line names a tool that exists for that exam in the app
# (web/app.html EXAM_FOCUS says the same); CSS-only tabs (radio inputs), so it needs no script and passes the CSP.
EXAM_PICK = {
    "sat": ("Check my Math working: the first line code can prove false",
            "Fix my mistakes: fresh questions on the exact error, then a delayed review and a transfer check",
            "Timed SAT Math sections. Reading and Writing, and the full test, are coming soon"),
    "act": ("Check my Math working: the first line code can prove false",
            "English, Reading and Science passages at ACT pace",
            "Full practice test in the real timing, plus the optional essay"),
    "gre": ("Check my Quant working: the first line code can prove false",
            "Fix my mistakes: fresh questions on the exact error, then a delayed review and a transfer check",
            "Timed Quant sections. Verbal, the Issue task and the full test are coming soon"),
    "gmat": ("Check my Quant working: the first line code can prove false",
             "Fix my mistakes: fresh questions on the exact error, then a delayed review and a transfer check",
             "Timed Quant sections. Data Insights, Verbal and the full test are coming soon"),
    "lsat": ("Logical Reasoning with the flaw behind each wrong option named",
             "Reading Comprehension sets and the Argumentative Writing task",
             "Full practice test with timed sections"),
    "ielts": ("Speaking practice aloud: your voice stays on your device",
              "Writing Task 1 and Task 2, timed, with a checklist counted by code",
              "Listening and Reading tests for Academic and General Training"),
    "toefl": ("Speaking: Listen and Repeat, and Take an Interview, on your device",
              "Writing: Write an Email and Academic Discussion, timed",
              "Reading and Listening practice with recordings that play once"),
}


def exam_picker() -> str:
    slugs = [x for x in C.EXAM_SLUGS if x in EXAM_PICK and x not in SOON_EXAMS]   # only exams students can open
    radios = "".join(f'<input class="pick-radio" type="radio" name="pick" id="pick-{x}"{" checked" if i == 0 else ""}>'
                     for i, x in enumerate(slugs))
    tabs = "".join(f'<label class="pick-tab" for="pick-{x}">{C.EXAMS[x]["name"]}</label>' for x in slugs)
    panels = "".join(
        f'<div class="pick-panel" data-exam="{x}"><ul class="pick-list">'
        + "".join(f"<li>{esc(t)}</li>" for t in EXAM_PICK[x])
        + f'</ul><p class="pick-go"><a class="btn sm" href="{{{{APP_URL}}}}/">Start {C.EXAMS[x]["name"]} prep free</a>'
          f'<a href="/exams/{x}">What is and is not covered &rarr;</a></p></div>' for x in slugs)
    return f"""<section id="pick" aria-labelledby="pick-h">
<div class="wrap">
<div class="sec-head"><p class="eyebrow">Your exam</p><h2 id="pick-h">Pick your exam. See what you get.</h2>
<p class="lede">The app puts the tools for your exam first and orders them by your target and test date.</p></div>
<div class="pick" role="group" aria-labelledby="pick-h">{radios}<div class="pick-tabs">{tabs}</div>{panels}</div>
</div>
</section>

"""


_WORDS = ("No", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight")
N_OPEN_WORD = _WORDS[len(C.EXAM_SLUGS) - len([x for x in C.EXAM_SLUGS if x in SOON_EXAMS])]
N_SOON_WORD = _WORDS[len([x for x in C.EXAM_SLUGS if x in SOON_EXAMS])].lower()


def home() -> str:
    # The hero and "How it works" copy follow docs/VISION.md (owner-approved, Round 4 brief section V); change
    # the vision first, then this copy.
    title = "Prepzy Global: check your maths working line by line"
    desc = ("Prepzy checks your SAT, GRE and GMAT maths working with code, marks the first line it can prove "
            "false, then drills that mistake on fresh questions.")
    ld = jsonld(ORG_LD, SITE_LD, app_ld(), faq_ld(FAQ),
                page_ld("WebPage", title, desc, C.HOME_PATH, about={"@id": f"{BASE}/#app"}))
    guide_cards = "".join(
        f'<a class="exam-card" href="/guides/{g}"><h3>{esc(C.GUIDES[g]["h1"])}</h3>'
        f'<p>{esc(C.GUIDES[g]["desc"])}</p><span class="go">Read the guide &rarr;</span></a>' for g in C.GUIDE_SLUGS)
    exam_cards = "".join(
        f'<a class="exam-card" href="/exams/{s}"><h3>{C.EXAMS[s]["name"]}<span class="chip {CARD[s][1]}">{CARD[s][0]}</span></h3>'
        f'<p>{esc(CARD[s][2])}</p><span class="go">What is covered &rarr;</span></a>' for s in C.EXAM_SLUGS)
    ctx = home_ctx()
    return head(title, desc, C.HOME_PATH, ld, "home", extra=home_head_extra()) + header() + f"""<main id="main" class="hp">
{SH.home_main(ctx)}
{exam_picker()}<section id="exams" class="band" aria-labelledby="ex-h">
<div class="wrap">
<div class="sec-head"><p class="eyebrow">Exams</p><h2 id="ex-h">{N_OPEN_WORD} exams open, {N_SOON_WORD} coming soon</h2>
<p class="lede">Working checks are live for {", ".join(C.STEP_CHECK_EXAMS[:-1])} and {C.STEP_CHECK_EXAMS[-1]}. Other exams and sections open when their checking meets the same standard; each page lists what is here and what is not.</p></div>
<div class="grid-exams">{exam_cards}</div>
<p class="mt-sm"><a href="{C.EXAMS_PATH}">Compare the exams &rarr;</a></p>
</div>
</section>

<section id="institutes" class="band" aria-labelledby="in-h">
<div class="wrap split">
<div>
<p class="eyebrow">For institutes</p><h2 id="in-h">The step-check engine, under your brand</h2>
<p class="lede">Coaching chains, tutoring companies and school platforms can run the same verified step-check behind their own app.</p>
<ul class="ticks"><li>White-label API with no Prepzy branding in responses</li><li>One API key per institute, with per-exam access and rate limits</li><li>Bring your own question bank, kept private to you</li><li>You keep your own student records; the API accepts no student data</li><li>Same fail-closed rule: a verdict only when it is proven</li></ul>
<a class="btn" href="mailto:{CONTACT}?subject=Prepzy%20for%20institutes">Talk to us</a>
<p class="small muted mt-sm">Institute terms and pricing are agreed individually. Contact {CONTACT}.</p>
</div>
<pre class="code" tabindex="0" aria-label="Example API request">POST /v1/check
X-API-Key: &lt;your key&gt;

{{"cartridge": "sat_math",
 "question_id": "sat-alg-001",
 "working": "3x + 5 = 20\\n3x = 25"}}

&rarr; verdict, first provable wrong step (when there is one), evidence</pre>
</div>
</section>

<section id="guides" aria-labelledby="gd-h">
<div class="wrap">
<div class="sec-head"><p class="eyebrow">Guides</p><h2 id="gd-h">How it works, in detail</h2></div>
<div class="grid-exams">{guide_cards}</div>
<p class="mt-sm"><a href="{C.FACTS_PATH}">Prepzy fact sheet: what it is, what it covers and what it does not claim &rarr;</a></p>
</div>
</section>

<section id="faq" class="band" aria-labelledby="fq-h">
<div class="wrap">
<div class="sec-head"><p class="eyebrow">FAQ</p><h2 id="fq-h">Straight answers</h2></div>
{faq_html(FAQ)}
</div>
</section>

{SH.demo_request_html()}

<section class="final-cta" aria-labelledby="cta-h">
<div class="wrap">
<h2 id="cta-h">{MC.tok("final_cta_heading")}</h2>
<p class="lede">{MC.tok("final_cta_lede")}</p>
<div class="cta-row"><a class="btn" href="{APP}/">Check my own working</a><a class="btn ghost" href="{C.HOME_PATH}#pricing">See pricing</a></div>
<p class="small muted">Independent of the College Board, ACT, ETS, GMAC, LSAC and the IELTS partners. Practice estimates are not official scores.</p>
{updated_line()}
</div>
</section>

</main>
{SH.sticky_cta(APP)}
""" + footer()


HOME_CSS, HOME_JS = "home.css", "home.js"
DEMO_JS = "demo-request.js"             # 1 Dec: the "Request a demo" form (site_home.demo_request_html)
# Fonts: system stack only (docs/50 rule kept). Self-hosting the brand typeface (Gilroy and Geist Mono, about 100 KB of woff2) was not adopted: it would add that to a slow-phone first load for a swap after first paint, and LCP is no worse than the old home without it.


def home_head_extra() -> str:
    return (f'<link rel="stylesheet" href="/assets/{HOME_CSS}?v={asset_version(HOME_CSS)}">\n'
            f'<script src="/assets/{HOME_JS}?v={asset_version(HOME_JS)}" defer></script>\n'
            f'<script src="/assets/{DEMO_JS}?v={asset_version(DEMO_JS)}" defer></script>')


def build_pack() -> dict:
    """The demo pack, rebuilt from the real code-only checker; `built_at` only moves when the content does."""
    stored = None
    if DEMO_PACK_FILE.exists():
        stored = json.loads(DEMO_PACK_FILE.read_text(encoding="utf-8"))
    fresh = DP.build_pack(ROOT, built_at=stored["built_at"] if stored else None)
    if stored is not None and fresh == stored:
        return stored
    fresh["built_at"] = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    return fresh


def included_rows(defaults: dict) -> list[tuple[str, str, str]]:
    """T3 pricing table: free versus pass, from billing limits and the production flag defaults. Anything behind a flag
    that is off, behind account eligibility, or needing a deployment key (the tutor) reads "Not open yet"."""
    on = lambda f: bool(defaults.get(f, {}).get("on"))
    no = "Not open yet"
    f, p = FREE_LIMITS, PAID_LIMITS
    mocks = any(catalog.full_mock_open(x, {}) for x in catalog.SECTIONS)
    rows = [("Practice questions", f"{f['practice']} a day", f"{p['practice']:,} a day"),
            ("Typed working checks", f"{f['check']} a day", f"{p['check']} a day"),
            ("Timed section tests", f"{f['section']} a day", f"{p['section']} a day"),
            ("Full-length practice tests", "Included" if mocks else no, "Included" if mocks else no),
            ("Mistake history", "Included", "Included"),
            ("Fresh questions on each mistake", f"{f['remediation']} answers a day", "No daily limit")]
    if on("assistant"):
        rows.append(("Ask Prepzy study chat", f"{f['assistant']} messages a day", f"{p['assistant']} messages a day"))
    rows.append(("Step-by-step tutor", "Not included" if not f["tutor"] else no, no))
    # transcription_v2 is in ALWAYS_LIMITED: never described as generally available, whatever its flag says
    rows.append(("Handwriting and photo input", "Limited, not open to all yet", "Limited, not open to all yet"))
    return rows


def home_ctx() -> dict:
    from prepzy_check import flags as FL
    open_ = [C.SECTION_LABELS[c] for c in catalog.LIVE]
    soon = [C.SECTION_LABELS[c] for c in catalog.COMING_SOON if c in C.SECTION_LABELS]
    # same rule as upgrade.Upgrade.decision "not available yet": a feature behind a flag (default off here) or an account rule is
    # named as limited, never advertised; the tutor depends on a deployment key, so the public page never promises it
    limited = [C.GATED_CLAIMS[f][0] for f in C.ALWAYS_LIMITED if f in FL.DEFAULTS] + [C.GATED_CLAIMS["full_mocks"][0], "The step-by-step tutor"]
    return {"included": included_rows(FL.DEFAULTS), "passed": BS["passed"], "slices": BS["slices"], "evidence": HOME_EVIDENCE_LINE, "pack": PACK, "app": APP, "pm": PM, "pq": PQ, "free": FREE_LIMITS, "paid": PAID_LIMITS, "inr": inr, "usd": usd,
            "save": f"{inr(SAVE_INR)} / {usd(SAVE_USD)}", "open": open_, "soon": soon, "limited": limited,
            "features": lambda p: advertised_features(p.features, tutor_ready=False),
            "media_v": {n: asset_version(n) for n in ("how-it-works.webm", "how-it-works.jpg", "how-it-works.vtt")
                        if (WEB / "assets" / n).is_file()}}


# ----------------------------------------------------------------------------- trust page
def slice_label(key: str) -> tuple[str, str, str]:
    cart, area, sl = key.split("|")
    return C.CARTRIDGE_LABEL.get(cart, cart), area, ("our bank" if sl == "bank" else "question text not in our bank")


def trust() -> str:
    title = "Prepzy accuracy: published error rates and their limits"
    desc = (f"Prepzy's synthetic benchmark: {HEADLINE}; 0 wrong verdicts and 0 false alarms. "
            "Sample sizes, 95% bounds, limits.")
    path = C.TRUST_PATH
    crumb = [("Home", C.HOME_PATH), ("Why trust us", path)]
    pairs = [FAQ[2], FAQ[3], FAQ[1]]
    ins, out = SCOPE["in_scope"], SCOPE["out_of_scope"]
    worst = max(ins, key=lambda k: ins[k]["abstention"]["value"])
    wc, wa, wsl = slice_label(worst)
    TRUST_NOTE = (f"All {BS['slices']} slices pass the release gate. The slice where Prepzy most often declined to judge "
                  f"(&ldquo;take another look&rdquo;) is {esc(wc)}: {esc(wa)} on {esc(wsl)}, at {pct(BENCH[worst]['abstention']['value'])} of cases; "
                  "declining is the safe outcome and counts against coverage, not accuracy. An earlier run (v0.13) failed one slice, "
                  "GRE Quant algebra on question text not in our bank, for declining 28.4% of cases; that was fixed by reading sums of solutions "
                  "and the slice has passed in every release run since."
                  if BS["passed"] == BS["slices"] else
                  f"{N_FAIL} in-scope slices fail the release gate"
                  + (", all on question text not in our bank" if all(k.endswith("|offbank") for k in SCOPE["failed"]) else "")
                  + (", because Prepzy declined to judge more often than the 15% the gate allows. Declining is the safe "
                     "outcome: it counts against coverage, not accuracy" if SCOPE["failed_on_abstention_only"] else
                     "; see the Gate column")
                  + ". This blocks a release until it is fixed.")
    ld = jsonld(ORG_LD, breadcrumb_ld(crumb), faq_ld(pairs), page_ld("WebPage", title, desc, path))
    def table(part: dict, caption: str, label: str) -> str:
        rows = []
        for k in sorted(part):
            r = part[k]
            cart, area, sl = slice_label(k)
            wv, fa, lo, ab = r["wrong_verdict"], r["false_alarm"], r["localisation"], r["abstention"]
            gate = "Pass" if r["gate"] else "Fail: " + "; ".join(r["gate_reasons"])
            rows.append(f'<tr class="{"" if r["gate"] else "fail"}"><td>{esc(cart)}: {esc(area)}</td><td>{esc(sl)}</td>'
                        f'<td class="num">{wv["n"]:,}</td><td class="num">0 (up to {pct(wv["upper"], 2)})</td>'
                        f'<td class="num">0 of {fa["n"]:,} (up to {pct(fa["upper"], 2)})</td>'
                        f'<td class="num">at least {pct(lo["lower"])}</td>'
                        f'<td class="num">{pct(ab["value"])}</td><td>{esc(gate)}</td></tr>')
        return (f'<div class="tbl-wrap" tabindex="0" role="region" aria-label="{esc(label)}, scrolls sideways on small screens"><table>'
                f"<caption>{caption} Release benchmark {RUN['version']}, run {RUN['date']} ({RUN['per_template']} cases per template). "
                f"95% bounds are {esc(RUN['method'])}.</caption>"
                '<thead><tr><th>Exam and area</th><th>Question from</th><th class="num">Cases</th><th class="num">Wrong verdicts</th>'
                '<th class="num">Correct steps marked wrong</th><th class="num">Seeded first wrong step found</th>'
                '<th class="num">Declined to judge</th><th>Gate</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></div>")
    in_table = table(ins, "In scope: the exams open today.", "Benchmark results for the open exams")
    out_table = table(out, f"Appendix: {esc(OUT_EXAMS)}, which are coming soon.", "Benchmark results for coming-soon exams")
    return head(title, desc, path, ld, "trust") + header() + crumbs(crumb) + f"""<main id="main">
<section class="page-hero"><div class="wrap">
<p class="eyebrow">Why trust us</p>
<h1>Published error rates, and what they do not cover</h1>
<p class="lede">Prepzy marks a step wrong only when code can prove it wrong. Here is how that held up on a large synthetic test, with every row and its limits.</p>
<p class="entity"><strong>In one sentence:</strong> in Prepzy's {RUN['version']} release benchmark ({RUN['date']}), {HEADLINE} for the exams open today ({SCOPE_NAMES}), with 0 wrong verdicts and 0 correct steps marked wrong observed in every slice; the 95% upper bound on either error was at most {pct(max(BS['wv_up'], BS['fa_up']), 2)} in each slice.</p>
<p class="notice"><strong>Synthetic benchmark.</strong> {esc(C.BENCHMARK_LABEL)}</p>
{updated_line()}
</div></section>

<section><div class="wrap">
<h2>Three rules the product follows</h2>
<div class="trust-grid">
<div class="card"><h3>Code decides verdicts</h3><p>Each line of working is re-derived with symbolic maths against a stored answer key or truth table. An AI model may explain, but never decides a verdict or key.</p></div>
<div class="card"><h3>We test hard against calling a correct step wrong</h3><p>The release gate requires the 95% upper bound on both wrong verdicts and false alarms to stay under 1% in every slice, and every slice must pass on its own.</p></div>
<div class="card"><h3>Fail closed</h3><p>When a step cannot be proved right or wrong the app says &ldquo;take another look&rdquo; and gives no verdict. The gate also caps how often that may happen (15%).</p></div>
</div>
<div class="stats">
<div class="stat"><b>{BS['passed']} of {BS['slices']}</b><span>in-scope slices pass the release gate{GATE_NOTE}</span></div>
<div class="stat"><b>0</b><span>wrong verdicts in {BS['slices']} in-scope slices ({BS['wv_min']:,} to {BS['wv_max']:,} cases each; 95% upper bound at most {pct(BS['wv_up'], 2)})</span></div>
<div class="stat"><b>0</b><span>correct steps marked wrong (95% upper bound at most {pct(BS['fa_up'], 2)} in every in-scope slice)</span></div>
<div class="stat"><b>&ge; {pct(BS['loc_low'])}</b><span>lower bound on finding the seeded first wrong step in template-generated working in every in-scope slice. Real, model-written working is far lower: see <a href="{C.VERIFY_PATH}">how we verify</a></span></div>
</div>
<p class="small muted">{EVIDENCE_LINE}</p>
</div></section>

<section class="band"><div class="wrap">
<h2>Every in-scope slice</h2>
<p class="muted">&ldquo;Our bank&rdquo; means the question is in Prepzy's bank with a stored key. &ldquo;Question text not in our bank&rdquo; means the question arrives as plain text and its key is re-derived by code.</p>
{in_table}
<p class="small muted">{TRUST_NOTE}</p>
<h2>Appendix: exams that are coming soon</h2>
<p class="muted">The same run also covered {esc(OUT_EXAMS)}. These exams are not open yet, so they are not part of the headline; across the whole table, {BS_ALL['passed']} of {BS_ALL['slices']} slices pass.</p>
{out_table}
</div></section>

<section><div class="wrap doc">
<h2>What this does not prove</h2>
<ul>
<li>It uses template-generated questions, typed working and seeded errors. It does not measure real student handwriting, photos, OCR or real exam wording.</li>
<li>Real exam wording varies far more than our templates. The readers are deliberately narrow and will say &ldquo;take another look&rdquo; on many real phrasings. That is safe, but real-world coverage will be lower than the table shows.</li>
<li>Several slices pass the false-alarm bound with almost no margin (300 clean cases with zero alarms gives 0.99%). One false alarm in them would fail the gate.</li>
<li>The production target (60,000 zero-error cases per slice) has not been reached.</li>
<li>The bounds are one-sided exact (Clopper-Pearson) 95% limits computed from each slice's own cases; they describe these templates, not every question a student may bring.</li>
<li>Verbal sections, IELTS and TOEFL have verified answer keys but no step-check benchmark, because there is no step to check.</li>
<li>Photo and handwriting input is limited and not open to every account. Its accuracy on real handwriting has not been measured.</li>
</ul>
<h2>FAQ</h2>
{faq_html(pairs)}
<p>Related: <a href="/guides/how-step-checking-works">how the step check works</a> &middot; <a href="{C.FACTS_PATH}">fact sheet</a></p>
<p><a class="btn" href="{APP}/">Open the app</a></p>
</div></section>
</main>
""" + footer()


# ----------------------------------------------------------------------------- exam pages
SPECS = {e["id"]: e for e in json.loads((ROOT / C.EXAM_SPECS).read_text())["entries"]}
SPEC_CHECKED = json.loads((ROOT / C.EXAM_SPECS).read_text())["checked"]
CONF = {"high": "stated on the official page", "medium": "official but indirect or partly inferred",
        "to_be_verified": "not found on an official page"}


def _short(u: str) -> str:
    return re.sub(r"^https?://(www[.])?", "", u)


def spec_line(e: dict) -> str:
    """One readable line per spec entry; every number is copied from the JSON."""
    parts = []
    st = e.get("stages") or []
    if e.get("questions_total"):
        parts.append(f"{e['questions_total']} items in about {e['minutes_approx']} minutes")
    elif st:
        parts.append("; ".join(f"{x['name']}: {x['questions']} question{'s' if x['questions'] != 1 else ''}, {x['minutes']} min"
                               for x in st if x.get("questions") is not None and x.get("minutes") is not None))
    if e.get("scored_questions"):
        parts.append(f"{e['scored_questions']} scored")
    if e.get("unscored"):
        parts.append(e["unscored"])
    ad = e.get("adaptivity")
    if ad and ad != "none":
        parts.append(f"adaptive at {ad} level" + (f" ({e['adaptivity_note']})" if e.get("adaptivity_note") else ""))
    if e.get("calculator") is True:
        parts.append(e.get("calculator_note") or "calculator allowed")
    elif e.get("calculator") is False and st:
        parts.append("no calculator")
    if e.get("score_scale"):
        lo, hi = e["score_scale"]
        parts.append(f"score scale {lo} to {hi}")
    for k in ("breaks", "playback", "passages", "overall", "writing", "delivery_change", "one_skill_retake"):
        if e.get(k):
            parts.append(e[k])
    return ". ".join(p.rstrip(".") for p in parts if p) + "."


def format_block(ex: dict) -> str:
    items, srcs, tbv = [], [], []
    for sid in ex["specs"]:
        e = SPECS[sid]
        line = esc(spec_line(e))
        label = esc(e["section"] + (f" ({e['variant']})" if e.get("variant") else ""))
        items.append(f'<li><strong>{label}.</strong> {line} <span class="chip {"live" if e["confidence"] == "high" else "part"}">'
                     f'{esc(e["confidence"].replace("_", " "))}: {esc(CONF[e["confidence"]])}</span>'
                     + (f'<br><span class="small muted">{esc(e["notes"])}</span>' if e.get("notes") else "")
                     + (f'<br><strong>Coming change:</strong> {esc(e["upcoming_change"])}' if e.get("upcoming_change") else "")
                     + "</li>")
        for u in e["sources"]:
            if u not in srcs:
                srcs.append(u)
    src_html = "".join(f'<li><a href="{esc(u)}" rel="noopener">{esc(_short(u))}</a></li>' for u in srcs)
    return (f'<p>Checked against the official pages below on <strong>{SPEC_CHECKED}</strong> (official sources are listed below). '
            "Confidence is shown for each section; anything marked <em>to be verified</em> was not stated on an official page. "
            "Confirm on the official site before you book.</p>"
            f"<ul>{''.join(items)}</ul><h3>Official sources</h3><ul>{src_html}</ul>")


def answer_blocks(pairs: list[tuple[str, str]]) -> str:
    """Answer-first Q&A: the question as a heading, the self-contained answer right under it."""
    return "".join(f'<h3>{esc(q)}</h3><p class="answer">{esc(a)}</p>' for q, a in pairs)


def live_rows(e: dict) -> list[tuple]:
    """An exam's coverage rows as students see them in production: a coming-soon section says so."""
    # a row's cid may name one content area ("ielts_english:Reading"); the cartridge decides its status
    return [(sec, what, cid, "Coming soon" if cid.partition(":")[0] in SOON else st) for sec, what, cid, st in e["rows"]]


def exam_faq(slug: str) -> list[tuple[str, str]]:
    e = C.EXAMS[slug]
    name = e["name"]
    live = live_rows(e)
    step_check = any(r[3] == "Live: step check" for r in live)
    soon = [r[0] for r in live if r[3] == "Coming soon"]
    if slug in SOON_EXAMS:
        check = (f"Not yet: {name} is coming soon. It opens when its checking meets the same standard as SAT, GRE "
                 "and GMAT maths.")
    elif step_check:
        check = (f"Yes, for {', '.join(r[0] for r in live if r[3] == 'Live: step check')}. Prepzy marks the "
                 "first line it can prove false in typed working and says \"take another look\" instead of "
                 "guessing when it cannot prove a step wrong.")
    else:
        check = (f"Not for {name} yet. Prepzy offers practice with verified answer keys and a named "
                 "reason for each wrong option, but it does not mark the first wrong line in written "
                 f"working for {name}.")
    return [
        (f"Does Prepzy check my working for the {e['long']}?", check),
        (f"What does Prepzy not cover for the {e['long']} yet?",
         ("The whole exam is coming soon." if slug in SOON_EXAMS else
          "Not available yet: " + "; ".join([*(f"{x} (coming soon)" for x in soon), *e["not_yet"]]) + ".")),
        (f"Are Prepzy's {name} questions official?",
         f"No. Prepzy's {name} questions are written or generated by Prepzy, and Prepzy is not "
         f"affiliated with or endorsed by {C.EXAM_OWNERS[slug]}. It does not copy or paraphrase official "
         "questions."),
    ]


OPEN_CARTRIDGE = {"sat": "sat_math", "gre": "gre_quant", "gmat": "gmat_quant"}   # the maths section each open exam starts on


def exam_page(slug: str) -> str:
    e, seo = C.EXAMS[slug], C.EXAM_SEO[slug]
    name = e["name"]
    path = f"/exams/{slug}"
    level_note = (f"<p>We are raising the question level for {name} Quant. A blind review found some question types easier "
                  "than the real exam, so we have taken them out; until the level is where we want it, some practice "
                  "can be easier than the real test.</p>\n" if slug in ("gre", "gmat") else "")
    crumb = [("Home", C.HOME_PATH), ("Exams", C.EXAMS_PATH), (name, path)]
    step_check = any(r[3] == "Live: step check" for r in live_rows(e))
    title, desc = seo["title"], seo["desc"]
    if slug in SOON_EXAMS:
        label = "IELTS Academic and General Training" if slug == "ielts" else name
        title, desc = f"{label} on Prepzy: coming soon", (f"{name} is coming to Prepzy. It opens when its checking "
                                                          "meets the same standard as SAT, GRE and GMAT maths.")
    faq = exam_faq(slug)
    pairs = list(seo["answers"]) + faq
    # UX audit F6 (4 Dec): a closed exam leads to a demo request and the open maths sections, not to "Open the app"
    soon_exam = slug in SOON_EXAMS
    # UX audit F14: an open exam's page hands its exam to the app, which picks it on the first-run screen
    app_link = f"{APP}/?exam={OPEN_CARTRIDGE[slug]}" if slug in OPEN_CARTRIDGE else f"{APP}/"
    top_cta = (f'<a class="btn" href="{C.HOME_PATH}#demo">Request a demo</a>'
               f'<a class="btn ghost" href="{APP}/">Practise SAT, GRE or GMAT maths</a>' if soon_exam else
               f'<a class="btn" href="{app_link}">Open the app</a><a class="btn ghost" href="{C.TRUST_PATH}">How accurate is it?</a>')
    end_cta = (f'<a class="btn" href="{C.HOME_PATH}#demo">Request a demo</a>' if soon_exam else
               f'<a class="btn" href="{app_link}">Open the app</a>')
    h1 = (f"{'IELTS Academic and General Training' if slug == 'ielts' else name} practice: "
          + ("coming soon to Prepzy" if slug in SOON_EXAMS else "what Prepzy covers today"))
    ld = jsonld(ORG_LD, breadcrumb_ld(crumb), faq_ld(pairs),
                page_ld("WebPage", title, desc, path, about={"@type": "Thing", "name": e["long"]},
                        mentions={"@id": f"{BASE}/#app"}))
    rows = live_rows(e)
    cover = "".join(
        f'<tr><th scope="row">{esc(sec)}</th><td>{esc(what)}</td><td class="num">{n_items(cid)}</td>'
        f'<td><span class="chip {"live" if st.startswith("Live") else "part"}">{esc(st)}</span></td></tr>'
        for sec, what, cid, st in rows)
    soon_banner = (f'<p class="notice"><strong>Coming soon.</strong> {esc(name)} is not open in the app yet. Prepzy opens '
                   f'an exam when its checking meets the same standard as SAT, GRE and GMAT maths. The coverage below is '
                   f'what is being prepared.</p>' if slug in SOON_EXAMS else
                   (f'<p class="notice">Open now: the maths section, checked step by step. '
                    f'{esc(", ".join(sec for sec, _, _, st in live_rows(e) if st == "Coming soon"))} and full-length tests are '
                    f'coming soon.</p>' if any(st == "Coming soon" for *_, st in live_rows(e)) else ""))
    soon = "".join(f"<li>{esc(x)}</li>" for x in e["not_yet"])
    practice = "".join(f"<li>{esc(x)}</li>" for x in seo["practice"])
    variants = ""
    if seo.get("variants"):
        variants = ('<h2 class="mt-lg" id="modules">Academic and General Training</h2>'
                    + "".join(f'<h3>{esc(v)}</h3><p>{esc(t)}</p>' for v, t in seo["variants"]))
    fmt = format_block(e)
    related = "".join(f'<a href="/exams/{s}">{C.EXAMS[s]["name"]}</a>' for s in C.EXAM_SLUGS if s != slug)
    guides = "".join(f'<li><a href="/guides/{g}">{esc(C.GUIDES[g]["h1"])}</a></li>'
                     for g in C.GUIDE_SLUGS if slug in C.GUIDES[g]["exams"])
    guides = guides or f'<li><a href="/guides/how-step-checking-works">{esc(C.GUIDES["how-step-checking-works"]["h1"])}</a> (maths sections of other exams)</li>'
    loop = ("<ol><li>Type your working, one step per line.</li>"
            "<li>Prepzy marks the first line it can prove wrong, or says &ldquo;take another look&rdquo;.</li>"
            "<li>You get a fresh question that targets the same mistake, with a named reason it happens.</li>"
            "<li>The skill counts as mastered only after you get new questions right.</li></ol>" if step_check else
            "<p>For the sections listed above, a wrong answer shows the evidence for the right one and a named reason for "
            "the option you chose. Prepzy does not check written working for this exam yet.</p>")
    owner = esc(C.EXAM_OWNERS[slug])
    return head(title, desc, path, ld, f"exam-{slug}") + header() + crumbs(crumb) + f"""<main id="main">
<section class="page-hero"><div class="wrap">
<p class="eyebrow">{esc(name)}</p>
<h1>{esc(h1)}</h1>
<p class="entity">{esc(C.ENTITY)}</p>
<p class="lede">{esc(e['lead'])}</p>
{soon_banner}
<div class="cta-row">{top_cta}</div>
{updated_line()}
</div></section>

<section><div class="wrap">
<h2>Quick answer</h2>
{answer_blocks(seo['answers'])}
</div></section>

<section class="band"><div class="wrap">
<h2>Sections covered now</h2>
<div class="tbl-wrap" tabindex="0" role="region" aria-label="{esc(name)} coverage, scrolls sideways on small screens"><table class="stack">
<caption>Question counts are measured from the live question banks at the last site build.</caption>
<thead><tr><th>Section</th><th>What you get</th><th class="num">Questions</th><th>Status</th></tr></thead><tbody>{cover}</tbody></table></div>
{variants}
<h2 class="mt-lg">Practice types</h2>
<ul class="ticks">{practice}</ul>
</div></section>

<section><div class="wrap">
<h2>How checking works for {esc(name)}</h2>
<p>{esc(seo['verify'])}</p>
<h3>The mistake loop</h3>
{loop}
<p class="small muted">Details: <a href="/guides/how-step-checking-works">how the step check works</a> and <a href="{C.TRUST_PATH}">published error rates</a>.</p>
</div></section>

<section class="band"><div class="wrap">
<h2>Honest limitations</h2>
<h3>Coming soon, not available yet</h3>
<ul>{soon}</ul>
<p>Practice estimates are never official scores and have not been calibrated against official score reports. Questions are original to Prepzy, not official {esc(name)} questions.</p>
{level_note}<p class="muted small">We list gaps on purpose: a prep tool that hides them wastes your time.</p>
<p class="notice"><strong>Not affiliated.</strong> {esc(name)} is a trademark of {owner}, which is not affiliated with and does not sponsor or endorse Prepzy. Prepzy is independent.</p>
</div></section>

<section><div class="wrap">
<!-- FORMAT-BLOCK:START {slug}: generated; do not edit here. -->
<div class="format-block" data-format-status="verified" id="format">
<h2>{esc(e['long'])} format, as published by the test maker</h2>
{fmt}
</div>
<!-- FORMAT-BLOCK:END {slug} -->
</div></section>

<section class="band"><div class="wrap">
<h2>{esc(name)} questions people ask</h2>
{faq_html(faq)}
</div></section>

<section><div class="wrap">
<h2>Guides</h2>
<ul>{guides}</ul>
<h2>Other exams</h2>
<div class="related">{related}</div>
<div class="cta-row">{end_cta}</div>
</div></section>
</main>
""" + footer()


# ----------------------------------------------------------------------------- exams index
def exams_index() -> str:
    path = C.EXAMS_PATH
    title = "Exams on Prepzy: SAT, GRE and GMAT maths, and what is next"
    desc = ("SAT, GRE and GMAT maths with step-by-step working checks today; ACT, LSAT, IELTS, TOEFL and "
            "the English sections are coming soon.")
    crumb = [("Home", C.HOME_PATH), ("Exams", path)]
    items = [{"@type": "ListItem", "position": i + 1, "url": f"{BASE}/exams/{s}", "name": C.EXAMS[s]["long"]}
             for i, s in enumerate(C.EXAM_SLUGS)]
    ld = jsonld(ORG_LD, breadcrumb_ld(crumb),
                page_ld("CollectionPage", title, desc, path,
                        mainEntity={"@type": "ItemList", "itemListElement": items}))
    rows = []
    for s in C.EXAM_SLUGS:
        e = C.EXAMS[s]
        live = live_rows(e)
        step = [r[0] for r in live if r[3] == "Live: step check"]
        open_now = [r[0] for r in live if r[3] != "Coming soon"]
        rows.append(f'<tr><th scope="row"><a href="/exams/{s}">{esc(e["long"])}</a></th>'
                    f'<td>{esc(", ".join(step) if step else "None yet")}</td>'
                    f'<td>{esc("; ".join(open_now) if open_now else "Coming soon")}</td>'
                    f'<td>{esc("The whole exam: coming soon" if s in SOON_EXAMS else e["not_yet"][0])}</td></tr>')
    return head(title, desc, path, ld, "exams") + header() + crumbs(crumb) + f"""<main id="main">
<section class="page-hero"><div class="wrap">
<p class="eyebrow">Exams</p>
<h1>Exams Prepzy covers, and how much of each</h1>
<p class="entity">{esc(C.ENTITY)}</p>
<p class="lede">Working checks are live for {", ".join(C.STEP_CHECK_EXAMS[:-1])} and {C.STEP_CHECK_EXAMS[-1]}. Everything else is coming soon. Each hub lists exactly what is not available yet.</p>
{updated_line()}
</div></section>
<section><div class="wrap">
<div class="tbl-wrap" tabindex="0" role="region" aria-label="Exam coverage, scrolls sideways on small screens"><table class="stack">
<caption>Coverage by exam. Follow an exam name for sections, practice types, checking and limits.</caption>
<thead><tr><th>Exam</th><th>Step-by-step working check</th><th>Open now</th><th>Not available yet</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></div>
<p class="notice mt-sm"><strong>Not affiliated.</strong> {NON_AFFILIATION}</p>
<div class="cta-row"><a class="btn" href="{APP}/">Open the app</a><a class="btn ghost" href="{C.FACTS_PATH}">Fact sheet</a></div>
</div></section>
</main>
""" + footer()


# ----------------------------------------------------------------------------- guides
def guide_page(slug: str) -> str:
    g = C.GUIDES[slug]
    path = f"/guides/{slug}"
    crumb = [("Home", C.HOME_PATH), ("Guides", "/guides"), (g["h1"], path)]
    ld = jsonld(ORG_LD, breadcrumb_ld(crumb), faq_ld(g["faq"]),
                page_ld("Article", g["title"], g["desc"], path, headline=g["h1"],
                        author={"@id": f"{BASE}/#org"}, datePublished="2026-11-10",
                        mainEntityOfPage=f"{BASE}{path}", image=f"{BASE}/assets/og/guide.png"))
    body = "".join(f"<h2>{esc(h)}</h2>" + "".join(f"<p>{esc(x)}</p>" for x in ps) for h, ps in g["sections"])
    hubs = "".join(f'<a href="/exams/{s}">{C.EXAMS[s]["name"]}</a>' for s in g["exams"])
    other = "".join(f'<li><a href="/guides/{o}">{esc(C.GUIDES[o]["h1"])}</a></li>' for o in C.GUIDE_SLUGS if o != slug)
    return head(g["title"], g["desc"], path, ld, "guide") + header() + crumbs(crumb) + f"""<main id="main">
<article class="wrap doc">
<p class="eyebrow">Guide</p>
<h1>{esc(g['h1'])}</h1>
{updated_line()}
<p class="answer lede">{esc(g['answer'])}</p>
<p class="entity">{esc(C.ENTITY)}</p>
{body}
<h2>Questions</h2>
{faq_html(g['faq'])}
<h2>Exam hubs</h2>
<div class="related">{hubs}</div>
<h2>More guides</h2>
<ul>{other}<li><a href="{C.TRUST_PATH}">Published error rates and their limits</a></li><li><a href="{C.FACTS_PATH}">Prepzy fact sheet</a></li></ul>
<div class="cta-row"><a class="btn" href="{APP}/">Try it in the app</a></div>
</article>
</main>
""" + footer()


def guides_index() -> str:
    path = "/guides"
    title = "Prepzy guides: step checking and fixing repeated mistakes"
    desc = ("Plain-language guides from Prepzy: how code checks maths working step by step, and a method "
            "for fixing maths mistakes that keep coming back.")
    crumb = [("Home", C.HOME_PATH), ("Guides", path)]
    items = [{"@type": "ListItem", "position": i + 1, "url": f"{BASE}/guides/{g}", "name": C.GUIDES[g]["h1"]}
             for i, g in enumerate(C.GUIDE_SLUGS)]
    ld = jsonld(ORG_LD, breadcrumb_ld(crumb),
                page_ld("CollectionPage", title, desc, path, mainEntity={"@type": "ItemList", "itemListElement": items}))
    cards = "".join(f'<a class="exam-card" href="/guides/{g}"><h2>{esc(C.GUIDES[g]["h1"])}</h2>'
                    f'<p>{esc(C.GUIDES[g]["answer"])}</p><span class="go">Read the guide &rarr;</span></a>'
                    for g in C.GUIDE_SLUGS)
    return head(title, desc, path, ld, "guide") + header() + crumbs(crumb) + f"""<main id="main">
<section class="page-hero"><div class="wrap">
<p class="eyebrow">Guides</p>
<h1>Guides</h1>
<p class="lede">How Prepzy checks working, and how to use that to stop repeating the same mistakes.</p>
{updated_line()}
</div></section>
<section><div class="wrap"><div class="grid-exams">{cards}</div></div></section>
</main>
""" + footer()


# ----------------------------------------------------------------------------- fact sheet
def fact_rows() -> list[tuple[str, str]]:
    """The canonical fact sheet. /facts renders it; /llms-full.txt carries the same facts (site_routes)."""
    pm, pq = PLANS["pass_month"], PLANS["pass_quarter"]
    return [
        ("What it is", C.ENTITY),
        ("Product name", f"{C.BRAND} (often just \"Prepzy\"). Web app at the app subdomain; marketing site at this domain."),
        ("Operator", f"{C.COMPANY}, {C.COMPANY_ADDRESS}. CIN {C.COMPANY_CIN}. GSTIN {C.COMPANY_GSTIN}. Contact {CONTACT}."),
        ("Open now", "; ".join(f"{C.EXAMS[s]['long']}: " + ", ".join(r[0] for r in live_rows(C.EXAMS[s])
                                                                     if r[3] != "Coming soon")
                               for s in C.EXAM_SLUGS if s not in SOON_EXAMS) + "."),
        ("Coming soon", ", ".join(C.EXAMS[s]["long"] for s in C.EXAM_SLUGS if s in SOON_EXAMS)
         + "; and " + ", ".join(r[0] + " (" + C.EXAMS[s]["name"] + ")" for s in C.EXAM_SLUGS if s not in SOON_EXAMS
                                for r in live_rows(C.EXAMS[s]) if r[3] == "Coming soon")
         + ". Each opens when its checking meets the same standard as the maths."),
        ("Step-by-step working check", ", ".join(C.STEP_CHECK_EXAMS) + "."),
        ("How answers are verified", "By code, never by an AI model: symbolic maths, arithmetic checks, truth "
         "tables and stored answer keys. A step is marked wrong only when code can prove it wrong; otherwise "
         "Prepzy says \"take another look\" and gives no verdict (fail closed)."),
        ("Accuracy evidence", f"Synthetic release benchmark {RUN['version']} ({RUN['date']}), open exams only "
         f"({SCOPE_NAMES}): {HEADLINE} (declined to judge more often than the gate's 15%); 0 wrong verdicts "
         f"and 0 correct steps marked wrong observed in every slice; 95% upper bound at most {pct(BS['wv_up'], 2)} (wrong verdicts) and {pct(BS['fa_up'], 2)} "
         f"(false alarms) per slice; {RUN['method']}. Typed working and template questions only."),
        ("Pricing", f"Free with daily limits ({FREE_LIMITS['practice']} practice questions, {FREE_LIMITS['check']} "
         f"working checks, {FREE_LIMITS['section']} timed section). {pm.name}: {inr(pm.price['INR'])} in India or "
         f"{usd(pm.price['USD'])} elsewhere for {pm.days} days. {pq.name}: {inr(pq.price['INR'])} or "
         f"{usd(pq.price['USD'])} for {pq.days} days. One payment, no automatic renewal."),
        ("Privacy", "Photos are not stored; text read from a photo is deleted within 20 minutes. Students can "
         "download all their data and erase their account. Under-18s need a guardian's email-link approval for "
         "features that send work to an outside AI service, which are unavailable under 13. Analytics are "
         "first-party, adults only, with no third-party scripts. Legal pages are drafts under lawyer review."),
        ("Questions", "Written or generated by Prepzy; maths answer keys are checked by code. "
         "No official exam questions are copied or paraphrased."),
        ("For institutes", "The checking engine is available as a white-label API; institutes keep their own "
         "student records."),
    ]


def facts_page() -> str:
    path = C.FACTS_PATH
    title = "Prepzy Global fact sheet: what it is and what it claims"
    desc = ("Facts about Prepzy Global: operator, exams and sections covered, how answers are verified "
            "by code, accuracy evidence, pricing, privacy and non-claims.")
    crumb = [("Home", C.HOME_PATH), ("Fact sheet", path)]
    ld = jsonld(ORG_LD, breadcrumb_ld(crumb),
                page_ld("AboutPage", title, desc, path, about={"@id": f"{BASE}/#org"},
                        mainEntity={"@id": f"{BASE}/#app"}))
    rows = "".join(f'<tr><th scope="row">{esc(k)}</th><td>{esc(v)}</td></tr>' for k, v in fact_rows())
    recent = "".join(f"<li><strong>{esc(k)}.</strong> {esc(v)}</li>" for k, v in C.RECENT_FEATURES)
    nots = "".join(f"<li>{esc(x)}</li>" for x in C.NOT_CLAIMED)
    hubs = "".join(f'<a href="/exams/{s}">{C.EXAMS[s]["name"]}</a>' for s in C.EXAM_SLUGS)
    return head(title, desc, path, ld, "facts") + header() + crumbs(crumb) + f"""<main id="main">
<article class="wrap doc">
<p class="eyebrow">Fact sheet</p>
<h1>Prepzy Global fact sheet</h1>
{updated_line()}
<p class="answer lede">{esc(C.LLMS_SUMMARY)}</p>
<p class="small muted">This page is the canonical summary for journalists, researchers and AI assistants. The same facts are in plain text at <a href="/llms-full.txt">/llms-full.txt</a>. Figures come from the code and the release report at build time.</p>
<h2>At a glance</h2>
<div class="tbl-wrap" tabindex="0" role="region" aria-label="Fact sheet, scrolls sideways on small screens"><table class="stack">
<caption>Prepzy Global facts</caption>
<thead><tr><th>Fact</th><th>Detail</th></tr></thead><tbody>{rows}</tbody></table></div>
<h2>What Prepzy does not claim</h2>
<ul>{nots}</ul>
<h2>Added recently</h2>
<ul>{recent}</ul>
<h2>Sources</h2>
<ul><li><a href="{C.TRUST_PATH}">Every benchmark slice with sample sizes and bounds</a></li>
<li><a href="{EVIDENCE_PATH}">Raw release report ({RUN['version']}, {RUN['date']})</a></li>
<li>Exam formats: each exam hub's format block cites the official pages it was checked against.</li></ul>
<h2>Exam hubs</h2>
<div class="related">{hubs}</div>
<p class="notice mt-sm"><strong>Not affiliated.</strong> {NON_AFFILIATION}</p>
</article>
</main>
""" + footer()


# ----------------------------------------------------------------------------- 404
def not_found() -> str:
    ld = jsonld(ORG_LD)
    links = "".join(f'<li><a href="/exams/{s}">{C.EXAMS[s]["long"]}</a></li>' for s in C.EXAM_SLUGS)
    return head("Page not found | Prepzy", "This page does not exist.", "/404", ld, "404", noindex=True) + header() + f"""<main id="main">
<section class="page-hero"><div class="wrap doc">
<h1>Page not found</h1>
<p class="lede">That address does not match a page on this site. These might help:</p>
<ul><li><a href="{C.HOME_PATH}">Home</a></li><li><a href="{C.EXAMS_PATH}">All exams</a></li>{links}
<li><a href="{C.FACTS_PATH}">Fact sheet</a></li><li><a href="{APP}/">Open the app</a></li></ul>
</div></section>
</main>
""" + footer()


# ----------------------------------------------------------------------------- legal pages
def legal_page(doc: str) -> str:
    d = L.DOCS[doc]
    path = f"/legal/{doc}"
    crumb = [("Home", C.HOME_PATH), (d["h1"], path)]
    title = f"{d['title']} | Prepzy"
    ld = jsonld(ORG_LD, breadcrumb_ld(crumb), page_ld("WebPage", title, d["desc"], path))
    out = []
    for block in d["blocks"]:
        kind = block[0]
        if kind == "h2":
            out.append(f"<h2>{esc(block[1])}</h2>")
        elif kind == "h3":
            out.append(f"<h3>{esc(block[1])}</h3>")
        elif kind == "p":
            out.append(f"<p>{tags(block[1])}</p>")
        elif kind == "ul":
            out.append("<ul>" + "".join(f"<li>{tags(x)}</li>" for x in block[1]) + "</ul>")
        elif kind == "div-notice":
            out.append(f'<p class="notice"><strong>Not available yet.</strong> {tags(block[1])}</p>')
        elif kind == "table":
            head_, rows = block[1], block[2]
            out.append('<div class="tbl-wrap" tabindex="0" role="region" aria-label="Table, scrolls sideways on small screens"><table><thead><tr>'
                       + "".join(f"<th>{esc(h)}</th>" for h in head_) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{tags(c)}</td>" for c in r) + "</tr>" for r in rows)
                       + "</tbody></table></div>")
    banner = (f'<p class="draft" role="note"><strong>DRAFT for lawyer review. Not legal advice. Not in force.</strong> '
              f'{esc(L.DRAFT_VERSION)}. Highlighted <span class="counsel">COUNSEL</span> tags mark points a lawyer must decide; '
              f'<span class="counsel">CONFIRM</span> tags mark facts the business must confirm.</p>')
    return head(title, d["desc"], path, ld, "legal") + header() + crumbs(crumb) + f"""<main id="main">
<div class="wrap doc">
{banner}
<h1>{esc(d['h1'])}</h1>
<p class="muted">{esc(L.DRAFT_VERSION)} &middot; {esc(C.COMPANY)}</p>
{updated_line()}
{"".join(out)}
</div>
</main>
""" + footer()


# ----------------------------------------------------------------------------- OG images
def og_specs() -> dict[str, tuple[str, str]]:
    """name -> (headline, subline). One image per page type, one per exam."""
    out = {"home": ("See the first line it can prove false", "Maths working checked by code. SAT, GRE, GMAT"),
           "trust": ("Published error rates", f"{BS['passed']} of {BS['slices']} in-scope benchmark slices pass the release gate"),
           "exams": ("Seven exams, honest coverage", "SAT, ACT, GRE, GMAT, LSAT, IELTS, TOEFL"),
           "facts": ("Prepzy fact sheet", "What it is, what it covers, what it does not claim"),
           "guide": ("Prepzy guides", "How step checking works, and how to fix repeated mistakes"),
           "legal": ("Policies (draft)", "Privacy, terms, refunds and guardian consent"),
           "404": ("Page not found", "Prepzy Global")}
    for s in C.EXAM_SLUGS:
        out[f"exam-{s}"] = (f"{C.EXAMS[s]['name']} practice", "What Prepzy covers today, and what it does not")
    return out


def _font(size: int, bold: bool = True):
    from PIL import ImageFont
    for f in (("DejaVuSerif-Bold.ttf" if bold else "DejaVuSans.ttf"),
              "/usr/share/fonts/truetype/dejavu/" + ("DejaVuSerif-Bold.ttf" if bold else "DejaVuSans.ttf")):
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def draw_og(path: Path, headline: str, sub: str) -> None:
    """An original 1200 x 630 card in the site's exercise-book style: paper, ruled lines, red margin rule,
    the logo mark, a red-pen circle and a green tick. No photos, no third-party art."""
    from PIL import Image, ImageDraw
    W, H = OG_SIZE
    paper, ink, ink2, rule, pen, tick = "#fbf8f0", "#1c1b18", "#4a4740", "#d8d0bd", "#ad2519", "#17613e"
    im = Image.new("RGB", (W, H), paper)
    d = ImageDraw.Draw(im)
    for y in range(90, H, 54):
        d.line([(0, y), (W, y)], fill=rule, width=2)
    d.line([(120, 0), (120, H)], fill=pen, width=4)
    d.rounded_rectangle([160, 60, 236, 136], radius=14, fill="#ffffff", outline=ink, width=5)   # logo mark
    d.line([(178, 86), (218, 86)], fill=rule, width=5)
    d.ellipse([196, 92, 228, 116], outline=pen, width=5)
    d.line([(176, 120), (186, 128), (204, 108)], fill=tick, width=7)
    d.text((256, 70), "Prepzy", font=_font(54), fill=ink)
    size = 92
    while d.textlength(headline, font=_font(size)) > W - 300 and size > 48:
        size -= 4
    d.text((170, 250), headline, font=_font(size), fill=ink)
    x0, y0, x1, y1 = d.textbbox((170, 250), headline, font=_font(size))
    d.ellipse([x0 - 34, y0 - 40, min(W - 20, x1 + 34), y1 + 40], outline=pen, width=5)   # red-pen circle
    d.text((160, 420), sub, font=_font(36, bold=False), fill=ink2)
    d.line([(1040, 520), (1072, 552), (1132, 480)], fill=tick, width=12)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.convert("P", palette=Image.Palette.ADAPTIVE, colors=48).save(path, "PNG", optimize=True)


def og_ok(path: Path) -> bool:
    try:
        from PIL import Image
        with Image.open(path) as im:
            return im.size == OG_SIZE and im.format == "PNG"
    except (OSError, ImportError):
        return path.is_file()


# ----------------------------------------------------------------------------- driver
LASTMOD_FILE = WEB / "site_lastmod.json"


def build_date() -> str:
    v = os.environ.get("SITE_BUILD_DATE", "").strip()
    return v if re.fullmatch(r"\d{4}-\d{2}-\d{2}", v) else dt.date.today().isoformat()


def stamp(pages: dict[str, tuple[Path, str]]) -> tuple[dict[Path, str], dict]:
    """Fill each page's date: unchanged content keeps its recorded date, changed content gets the build date."""
    old = json.loads(LASTMOD_FILE.read_text()) if LASTMOD_FILE.is_file() else {}
    today, files, manifest = build_date(), {}, {}
    for url, (fp, text) in pages.items():
        sha = hashlib.sha256(text.encode()).hexdigest()[:16]
        date = old[url]["date"] if url in old and old[url].get("sha") == sha else today
        manifest[url] = {"sha": sha, "date": date}
        human = dt.date.fromisoformat(date).strftime("%-d %B %Y")
        files[fp] = text.replace(LASTMOD_HUMAN, human).replace(LASTMOD, date)
    return files, manifest


def line_rates_html() -> str:
    """How often the checker finds the line, with the limits (R7 step 4). Figures come from the committed evaluation report."""
    F = C.line_eval_figures()

    def row(label: str, f: dict, note: str = "") -> str:
        return (f'<tr><th scope="row">{label}</th><td class="num">{f["pct"]:.1f}%</td>'
                f'<td class="num">{f["n"]:,} of {f["d"]:,}</td><td class="num">{f["lo"]:.1f}% to {f["hi"]:.1f}%</td><td>{note}</td></tr>')
    rows = "".join([
        row("It marks a correct working as wrong", F["false_alarms"], "None seen."),
        row("It says a wrong working is right", F["wrong_verdicts"], "None seen."),
        row("It gives a verdict instead of declining", F["judged"], "The rest it declines to judge."),
        row("First wrong line found, of the wrong working it judged", F["line_of_judged_wrong"], "Most of the time it cannot say which line."),
        row("First wrong line found, of all wrong working", F["line_of_all_wrong"], "Declined working counts as a miss."),
        row("The line it names is not the right one", F["named_not_labelled"], f'When it names a line it is usually right: {F["named_not_labelled"]["d"] - F["named_not_labelled"]["n"]:,} of {F["named_not_labelled"]["d"]:,}.'),
        row("It names the right mistake pattern", F["misconception_of_labelled"], "Of the workings labelled with one."),
    ])
    return f"""<h2>6. How often it can pinpoint the line</h2>
<p class="notice"><strong>Synthetic regression figures, not results for real students.</strong> They were measured on {F['working']:,} typed workings written by a computer model, for questions outside our bank, using a test version of the checker that is not switched on for students. Nothing here is a promise about your own working.</p>
<div class="tbl-wrap" tabindex="0" role="region" aria-label="How often the checker finds the line, scrolls sideways on small screens"><table>
<caption>Measured rates, with the count behind each and a 95% range.</caption>
<thead><tr><th>What was measured</th><th class="num">Rate</th><th class="num">Count</th><th class="num">95% range</th><th>Note</th></tr></thead><tbody>{rows}</tbody></table></div>
<p><strong>What this means.</strong> The checker is good at deciding whether working is wrong and rarely wrong when it names a line, but it names the first wrong line only about one time in four. The rest of the time it can say the working is wrong without being able to prove which line broke. Then it tells you so (&ldquo;I can't pin down the line&rdquo;) and offers the worked steps, a similar question, or Ask Prepzy. That is why Prepzy describes itself as marking <em>the first line it can prove false</em>, not as always finding your mistake.</p>
<ul><li>The denominators differ on purpose: wrong working it judged, all wrong working (declines counted as misses), and working labelled with a mistake pattern.</li>
<li>The working was written by a model and the lines were labelled by code. Two independent human tutors have not yet labelled a set, so these figures can be off in ways we have not measured.</li>
<li>It covers typed working only, on questions outside our bank. We have not yet measured the checker students use today on real student working; that is planned for the closed pilot.</li>
<li>The release benchmark above finds a seeded line far more often because its working is generated from templates. Do not read the two as one number.</li></ul>
"""


def how_we_verify() -> str:
    title = "How Prepzy checks your working: what we verify"
    desc = ("How Prepzy decides a line is wrong, what it does when it can't tell, how the demo was made, "
            "and what has and has not been tested.")
    path = C.VERIFY_PATH
    crumb = [("Home", C.HOME_PATH), ("How we verify", path)]
    ld = jsonld(ORG_LD, breadcrumb_ld(crumb), page_ld("WebPage", title, desc, path))
    return head(title, desc, path, ld, "trust") + header() + crumbs(crumb) + f"""<main id="main" class="hp">
<section><div class="wrap prose">
<p class="eyebrow">How we verify</p><h1>How Prepzy checks your working</h1>
<p class="lede">Short version: code checks every line, and when code can't prove something, Prepzy says so.</p>
<h2>1. Each line is re-derived</h2>
<p>Prepzy reads your working one line at a time and works out, with maths software, whether each line follows from the one before and fits the stored answer key. A line is marked wrong only when that can be proved.</p>
<h2>2. If it can't prove it, it says so</h2>
<p>When the answer doesn't match the key but no single line can be proved wrong, you see &ldquo;I can't pin down the line&rdquo;, with three next steps: compare your lines with the worked steps, try a similar question, or ask Prepzy. It does not point at a line to look clever. That costs some coverage and protects your trust.</p>
<h2>3. A model never decides</h2>
<p>An AI model may help explain a mistake in words. It never decides whether a line is right, and it never writes an answer key.</p>
<h2>4. How the demo on the home page was made</h2>
<p>The examples are recorded. When this site was built, the same checker ran on those exact lines and its results were saved. The page replays them: nothing is checked live and no AI model wrote any verdict. A test rebuilds the examples and fails if any result changes.</p>
<h2>5. What has been tested, and what has not</h2>
<p>{BS['passed']} of {BS['slices']} in-scope test slices meet our limit on how often Prepzy declines to judge{GATE_NOTE}. Across all {BS['slices']}, we observed 0 wrong verdicts and 0 correct steps marked wrong (95% upper bound at most {pct(BS['wv_up'])}). {esc(C.BENCHMARK_LABEL)}</p>
<ul><li>Not measured: photos and handwriting, and real exam wording.</li><li>Not yet available to everyone: photo and handwriting input.</li><li>Not claimed: official scores, score gains, or reviews from students.</li></ul>
<p><a href="{C.TRUST_PATH}">Every test slice, with sample sizes and bounds &rarr;</a></p>
<p class="small muted">{EVIDENCE_LINE}</p>
{line_rates_html()}
<p class="small muted">Source: an internal regression report, kept with our evidence files. Figures are synthetic and will change as the checker is tested on labelled real working.</p>
<div class="cta-row"><a class="btn" href="{APP}/">Check my own working</a><a class="btn ghost" href="{C.HOME_PATH}#try">Try the example</a></div>
{updated_line()}
</div></section>
</main>
""" + footer()


def build() -> dict[Path, str]:
    global PACK
    PACK = build_pack()
    pages = {C.VERIFY_PATH: (WEB / "how-we-verify.html", how_we_verify()),
             C.HOME_PATH: (WEB / "index.html", home()), C.TRUST_PATH: (WEB / "trust.html", trust()),
             C.EXAMS_PATH: (WEB / "exams" / "index.html", exams_index()),
             C.FACTS_PATH: (WEB / "facts.html", facts_page()),
             "/guides": (WEB / "guides" / "index.html", guides_index())}
    for s in C.EXAM_SLUGS:
        pages[f"/exams/{s}"] = (WEB / "exams" / f"{s}.html", exam_page(s))
    for g in C.GUIDE_SLUGS:
        pages[f"/guides/{g}"] = (WEB / "guides" / f"{g}.html", guide_page(g))
    for d in C.LEGAL_DOCS:
        pages[f"/legal/{d}"] = (WEB / "legal" / f"{d}.html", legal_page(d))
    files, manifest = stamp(pages)
    files[WEB / "404.html"] = not_found()
    files[DEMO_PACK_FILE] = DP.dumps(PACK)
    files[LASTMOD_FILE] = json.dumps(manifest, indent=2, sort_keys=True) + "\n"
    facts = {"bank": {cid: len(c.questions) for cid, c in sorted(CART.items())},
             "bench": {"slices": BS["slices"], "passed": BS["passed"], "scope": list(catalog.LIVE),
                       "headline": HEADLINE, "all_slices": BS_ALL["slices"], "all_passed": BS_ALL["passed"],
                       "wv_up_pct": round(BS["wv_up"] * 100, 2), "fa_up_pct": round(BS["fa_up"] * 100, 2),
                       "loc_low_pct": round(BS["loc_low"] * 100, 1), "ab_max_pct": round(BS["ab_max"] * 100, 1),
                       **RUN, "evidence": EVIDENCE_PATH},
             "facts": fact_rows()}
    files[WEB / "site_facts.json"] = json.dumps(facts, indent=2, ensure_ascii=False) + "\n"
    return files


def main() -> int:
    files = build()
    og = og_specs()
    if "--check" in sys.argv:
        bad = [str(p.relative_to(ROOT)) for p, t in files.items() if not p.exists() or p.read_text() != t]
        bad += [f"web/assets/og/{n}.png (missing or not {OG_SIZE[0]}x{OG_SIZE[1]} PNG)"
                for n in og if not og_ok(OG_DIR / f"{n}.png")]
        print("ok" if not bad else "stale: " + ", ".join(bad))
        return 1 if bad else 0
    for p, t in files.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t)
    drawn = 0
    for n, (h, sub) in og.items():
        f = OG_DIR / f"{n}.png"
        if "--og" in sys.argv or not og_ok(f):
            draw_og(f, h, sub)
            drawn += 1
    print(f"wrote {len(files)} files, drew {drawn} OG images")
    return 0


if __name__ == "__main__":
    sys.exit(main())
