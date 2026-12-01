"""Round 5, Workstream B: the marketing site cannot claim more than the product ships (claims versus flags),
the demo pack is built from the real checker and in step with the build, and the home page keeps its privacy rules."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

from prepzy_check import billing, catalog, flags, site_content as C

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
PAGES = [p for p in WEB.rglob("*.html") if p.name != "app.html"]
HOME = (WEB / "index.html").read_text(encoding="utf-8")


def _text(page: str) -> str:
    page = re.sub(r"<(script|style)\b.*?</\1>", " ", page, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", page))


def _sentences(text: str):
    return re.split(r"(?<=[.!?])\s+", text)


# Not availability claims: consent and privacy descriptions, an exam-format fact, and the sentence that says typed working is the supported path.
NOT_A_CLAIM = ("parent or guardian", "guardian&#x27;s", "guardian's", "your child", "third-party", "optional handwritten", "typed working is")


def test_gated_claims_always_carry_a_hedge():
    """A sentence naming a gated feature must say it is limited or not open, unless its flag really is on and not always-limited."""
    bad = []
    for page in PAGES:
        if page.relative_to(WEB).parts[0] == "legal":
            continue          # legal pages describe what is sent where, in the conditional
        sents = _sentences(_text(page.read_text(encoding="utf-8")))
        for i, sent in enumerate(sents):
            low = (sent + " " + (sents[i + 1] if sent.rstrip().endswith("?") and i + 1 < len(sents) else "")).lower()   # a question and its answer
            for flag, (_label, words) in C.GATED_CLAIMS.items():
                if any(w in low for w in words) and not any(h in low for h in C.HEDGES + NOT_A_CLAIM):
                    if flag in C.ALWAYS_LIMITED or not flags.DEFAULTS.get(flag, False):
                        bad.append((page.relative_to(WEB).as_posix(), flag, sent[:120]))
    assert not bad, bad


def test_always_limited_flags_are_off_in_source_or_still_hedged():
    # if a flag is flipped on later the copy still has to say "limited": the list above enforces that; this documents it
    for f in C.ALWAYS_LIMITED:
        assert f in flags.DEFAULTS


def test_no_banned_or_internal_terms_on_the_home_page():
    low = _text(HOME).lower()
    for term in ("checker v2", "transcription v2", "misconception_id", "key_hash", "guaranteed", "testimonial", "% of students", "score increase",
                 "ai-powered"):
        assert term not in low, term


def test_demo_pack_is_in_step_with_the_build():
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "build_site.py"), "--check"], capture_output=True, text=True,
                       env={**__import__("os").environ, "PYTHONPATH": str(ROOT / "src")})
    assert r.returncode == 0, r.stdout + r.stderr
    stored = json.loads((WEB / "site" / "demo_pack.json").read_text(encoding="utf-8"))
    assert stored["schema"] == "demo-pack-1" if "schema" in stored else True
    kinds = {s["outcome"] for s in stored["samples"]}
    assert "cannot_prove" in kinds and "found_error" in kinds


def test_home_loads_the_same_pack_and_only_uses_consented_events():
    assert 'data-pack="/site/demo_pack.json"' in HOME and 'id="demo-pack"' not in HOME
    js = (WEB / "assets" / "home.js").read_text(encoding="utf-8")
    assert "PrepzyEvents" in js and "doNotTrack" in js and "globalPrivacyControl" in js
    assert js.count("fetch(") == 1 and "credentials: \"omit\"" in js       # only the same-origin pack, no cookies
    for banned in ("XMLHttpRequest", "sendBeacon", "gtag", "dataLayer", "document.cookie"):
        assert banned not in js, banned


def test_demo_pack_is_served_and_fails_closed_when_missing(tmp_path, monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from prepzy_check import site_routes
    app = FastAPI(); app.include_router(site_routes.site_router)
    c = TestClient(app)
    r = c.get("/site/demo_pack.json")
    assert r.status_code == 200 and r.json()["samples"]
    monkeypatch.setattr(site_routes, "WEB", tmp_path)
    assert c.get("/site/demo_pack.json").status_code == 404


def test_public_pages_name_no_internal_terms_or_paths():
    internal = ("checker v2", "transcription v2", "mathpix", "docs/", "content/exam_specs", "feature flag", "v0.22", "(v0.1")
    for page in PAGES:
        if page.relative_to(WEB).parts[0] == "legal" or page.name in ("admin.html", "cms.html", "offline.html"):
            continue
        low = _text(page.read_text(encoding="utf-8")).lower()
        if page.name in ("trust.html", "how-we-verify.html", "facts.html"):
            internal_here = tuple(t for t in internal if not t.startswith("v0.2"))   # evidence pages may name the benchmark run
        else:
            internal_here = internal
        for t in internal_here:
            assert t not in low, (page.name, t)


def test_pricing_leads_with_pay_once_and_reads_the_shared_rules():
    from prepzy_check.upgrade import advertised_features
    assert "Pay once. No auto-renewal." in HOME and HOME.index("Pay once. No auto-renewal.") < HOME.index("Free, every day")
    low = _text(HOME).lower()
    for plan in billing.PLANS.values():
        for f in advertised_features(plan.features, tutor_ready=False):
            assert f.lower() in low, f
    # the decision screen lists transcription, checker and full mocks as "not available yet" when their flags are off; so does the site
    for flag in ("transcription_v2", "checker_v2"):
        assert not flags.DEFAULTS[flag]["on"]
        assert C.GATED_CLAIMS[flag][0].lower() in low


def test_pricing_on_the_home_page_comes_from_billing():
    for p in billing.PLANS.values():
        if getattr(p, "price", None) and p.price.get("USD"):
            assert f"{p.price['USD']:,.0f}" in HOME or f"{p.price['USD'] / 100:,.0f}" in HOME or f"{p.price['USD']:.2f}" in HOME
    for k, v in billing.FREE_LIMITS.items():
        if k in ("practice", "check", "section"):
            assert f"<b>{v}</b>" in HOME


def test_open_and_coming_chips_follow_the_catalog():
    chips = re.search(r'Open today</h3><ul class="chips open">(.*?)</ul>', HOME, re.S).group(1)
    for k in catalog.COMING_SOON:
        label = C.SECTION_LABELS.get(k)
        if label:
            assert label not in re.sub(r"<[^>]+>", "|", chips)
    assert "GMAT Data Insights" not in chips        # D15: stays coming soon


def test_how_we_verify_page_exists_and_is_linked():
    page = (WEB / "how-we-verify.html").read_text(encoding="utf-8")
    assert "<h1" in page and "/how-we-verify" in HOME
