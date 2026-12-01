"""R7 step 4: claims about finding the wrong line are conditional everywhere, and the rates published on How we verify
are the ones in the committed evaluation report. A claims-versus-flags test for the "first wrong line" promise."""
from __future__ import annotations

import html
import json
import re
from pathlib import Path

from prepzy_check import flags, site_content as C

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web"
PUBLIC = [p for p in WEB.rglob("*.html") if p.name not in ("app.html", "admin.html", "cms.html", "offline.html")]
SOURCES = [ROOT / "src/prepzy_check/site_content.py", ROOT / "src/prepzy_check/site_home.py", ROOT / "scripts/build_site.py",
           WEB / "assets/home.js", WEB / "app.html", WEB / "chat_facts.json", WEB / "site_facts.json"]
REPORT = ROOT / "reports/checker_eval/v2_15_strong.md"

# sentences that promise the line is always found or the mistake is always named
UNCONDITIONAL = [r"\bfinds? the first wrong (step|line)\b", r"\bfind the first wrong step\b", r"\bnames? the mistake\b",
                 r"\bpinpoints? (the|your) (mistake|error|wrong)", r"\bexactly where (you|it) went wrong\b",
                 r"\bfirst wrong step (is )?found\b"]
CONDITIONAL = ("when it can", "can prove", "can't", "cannot", "can not", "if it", "only", "seeded", "template", "when there is")
# the student's own method (advice for a person), not a statement about what Prepzy does
METHOD_ADVICE = ("fix-repeated-math-mistakes.html",)


def _text(raw: str) -> str:
    raw = re.sub(r"<(script|style)\b.*?</\1>", " ", raw, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", raw)))


def _sentences(text: str):
    return re.split(r"(?<=[.!?])\s+", text)


def test_no_public_page_promises_the_line_is_always_found():
    bad = []
    for p in PUBLIC:
        if p.name in METHOD_ADVICE:
            continue
        for s in _sentences(_text(p.read_text(encoding="utf-8"))):
            low = s.lower()
            if any(re.search(u, low) for u in UNCONDITIONAL) and not any(c in low for c in CONDITIONAL):
                bad.append((p.relative_to(WEB).as_posix(), s[:140]))
    assert not bad, bad


def test_no_generator_app_or_demo_source_promises_the_line_is_always_found():
    bad = []
    for p in SOURCES:
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
            low = line.lower()
            if any(re.search(u, low) for u in UNCONDITIONAL) and not any(c in low for c in CONDITIONAL):
                bad.append((p.relative_to(ROOT).as_posix(), n, line.strip()[:120]))
    assert not bad, bad


def test_the_hero_and_story_use_the_conditional_wording():
    from prepzy_check import marketing_copy as MC
    home = _text(MC.apply_to_text((WEB / "index.html").read_text(encoding="utf-8"))).lower()
    # T3 moved the headline to "Stop repeating the same maths mistake"; the sentence under it keeps the conditional claim
    assert "stop repeating the same maths mistake" in home
    assert "marks the first line it can prove false" in home
    assert "i can't pin down the line" in home
    assert "when it can, it names the mistake" in home


def test_demo_and_app_say_i_cant_pin_down_the_line_and_offer_three_next_steps():
    js = (WEB / "assets/home.js").read_text(encoding="utf-8")
    assert "I can't pin down the line." in js
    for step in ("Compare with the worked steps", "Try a similar question", "Ask Prepzy in the app"):
        assert step in js
    app = (WEB / "app.html").read_text(encoding="utf-8")
    assert "I can't pin down the line" in app
    for step in ("Compare my lines with the worked steps", "Try a similar question", "Ask Prepzy about this"):
        assert step in app
    pack = json.loads((WEB / "site/demo_pack.json").read_text(encoding="utf-8"))
    cant = [s for s in pack["samples"] if s["outcome"] == "cannot_prove"]
    assert cant and all(s.get("worked") for s in cant), "every can't-pin-down sample carries the worked steps"
    assert all(s["first_wrong"] is None for s in cant)


def _figures_from_report() -> dict:
    """Independent of site_content.line_eval_figures: pick the numbers out of the report text directly."""
    rows = [ln for ln in REPORT.read_text(encoding="utf-8").splitlines() if ln.startswith("| all |")]
    fr = [tuple(map(int, m)) for m in re.findall(r"\((\d+)/(\d+); 95%", rows[0] + rows[1])]
    return {"judged": fr[0], "abstained": fr[1], "wrong": fr[2], "fa": fr[3], "named_bad": fr[4], "line_judged": fr[5],
            "line_all": fr[6], "misc": fr[7]}


def test_how_we_verify_publishes_the_measured_rates_with_their_counts():
    page = _text((WEB / "how-we-verify.html").read_text(encoding="utf-8"))
    f = _figures_from_report()
    for key in ("judged", "wrong", "fa", "named_bad", "line_judged", "line_all", "misc"):
        n, d = f[key]
        assert f"{n:,} of {d:,}" in page, (key, n, d)
    figs = C.line_eval_figures()
    for key in ("line_of_judged_wrong", "line_of_all_wrong", "misconception_of_labelled", "judged", "named_not_labelled"):
        assert f"{figs[key]['pct']:.1f}%" in page, key           # the report's own rounding
    assert "26.9%" in page and "25.7%" in page      # both denominators are stated side by side
    low = page.lower()
    for words in ("synthetic regression figures", "not results for real students", "not switched on for students",
                  "model", "typed", "outside our bank", "i can't pin down the line"):
        assert words in low, words


def test_the_published_rates_are_a_regression_measure_and_never_advertise_checker_v2():
    page = _text((WEB / "how-we-verify.html").read_text(encoding="utf-8")).lower()
    assert not flags.DEFAULTS["checker_v2"]["on"]            # the flag stays off, so the figures stay labelled synthetic
    for term in ("checker v2", "v2", "gpt-", "openai", "mathpix"):
        assert term not in page, term
    figs = C.line_eval_figures()
    assert figs["line_of_judged_wrong"]["pct"] < 80, "the published figure is far below any release gate; the claim must stay conditional"


def test_the_report_figures_the_page_reads_match_the_independent_parse():
    figs, ind = C.line_eval_figures(), _figures_from_report()
    assert (figs["line_of_judged_wrong"]["n"], figs["line_of_judged_wrong"]["d"]) == ind["line_judged"]
    assert (figs["line_of_all_wrong"]["n"], figs["line_of_all_wrong"]["d"]) == ind["line_all"]
    assert (figs["misconception_of_labelled"]["n"], figs["misconception_of_labelled"]["d"]) == ind["misc"]
    assert (figs["named_not_labelled"]["n"], figs["named_not_labelled"]["d"]) == ind["named_bad"]


def test_handwriting_note_font_is_small_self_hosted_swap_and_licensed():
    """R7 step 6: the demo's handwriting-style note uses one small self-hosted OFL font, with font-display: swap."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from prepzy_check import site_routes
    font = WEB / "assets" / "hand-note.woff2"
    assert font.stat().st_size <= 20 * 1024
    css = (WEB / "assets" / "home.css").read_text(encoding="utf-8")
    face = re.search(r"@font-face\s*{[^}]*Patrick Hand[^}]*}", css).group(0)
    assert "font-display: swap" in face and 'url("/assets/hand-note.woff2")' in face and "http" not in face
    app = FastAPI(); app.include_router(site_routes.site_router)
    c = TestClient(app)
    r = c.get("/assets/hand-note.woff2")
    assert r.status_code == 200 and r.headers["content-type"].startswith("font/woff2") and r.content[:4] == b"wOF2"
    lic = c.get("/assets/hand-note-OFL.txt")
    assert lic.status_code == 200 and "SIL Open Font License" in lic.text
