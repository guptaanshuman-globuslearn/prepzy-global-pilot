"""The first-run tour and the icon system: config matches the real navigation, scripts parse, a11y hooks exist."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
HTML = (ROOT / "web" / "app.html").read_text()
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node checks the scripts")


def scripts():
    return re.findall(r"<script(?![^>]*(?:\bsrc=|application/json))[^>]*>(.*?)</script>", HTML, flags=re.S)


def between(a, b):
    i = HTML.index(a)
    return HTML[i:HTML.index(b, i)]


def nav_hashes():
    nav = between("const NAV=[", "];")
    return re.findall(r'\["(#[a-z]+)","([^"]+)","([a-z]+)"\]', nav)


@needs_node
def test_page_scripts_have_no_syntax_errors(tmp_path):
    for i, body in enumerate(scripts()):
        f = tmp_path / f"s{i}.js"
        f.write_text(body)
        r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr


@needs_node
def test_tour_block_parses_on_its_own(tmp_path):
    block = between("/*TOUR:BEGIN*/", "/*TOUR:END*/")
    f = tmp_path / "tour.js"
    f.write_text(block)
    r = subprocess.run(["node", "--check", str(f)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


def test_every_tour_step_targets_something_that_exists():
    steps = between("const TOUR_STEPS=[", "];")
    navs = re.findall(r'nav:"(#[a-z]+)"', steps)
    sels = re.findall(r'sel:"([^"]+)"', steps)
    assert 6 <= len(navs) + len(sels) <= 7
    known = {h for h, _, _ in nav_hashes()}
    for h in navs:
        assert h in known, h
    assert {"#home", "#plan", "#practice", "#check", "#mocks", "#progress"} <= set(navs)
    assert sels == ["#askfab"] and 'fab.id="askfab"' in HTML
    for t in re.findall(r'title:"([^"]+)",body:"([^"]+)"', steps):
        assert len(t[0]) < 30 and len(t[1]) < 140


def test_tour_is_accessible_and_polite():
    block = between("/*TOUR:BEGIN*/", "/*TOUR:END*/")
    for needle in ['role="dialog"', 'aria-modal="true"', 'aria-live="polite"', "Skip tour", '"Escape"',
                   '"ArrowRight"', '"ArrowLeft"', '"Enter"', '"Tab"', "P.active", "tourBlocked"]:
        assert needle in block, needle
    css = between(".tour{position:fixed", "@media (max-width:760px){.tour-card")
    assert "prefers-reduced-motion:no-preference" in css  # animation only when motion is welcome


def test_tour_entry_points_and_per_account_memory():
    assert "tourAuto" not in HTML                       # never starts by itself (pilot UX review, 30 Nov 2026)
    assert "Take the tour" in HTML and "Show me around" in HTML
    assert HTML.count("data-tour") >= 3
    assert '"pz_tour_"' in HTML and "store.set(tourKey()" in HTML  # store wrapper has try/catch


def test_every_nav_item_has_an_icon_in_the_shared_map():
    icons = set(re.findall(r"^  ([a-z]+):'<", between("const ICONS={", "const ic="), flags=re.M))
    items = nav_hashes()
    assert len(items) == 15      # v0.17 adds "My mistakes memory"; v0.22.1 "Coming soon", "My learning"
    for _, label, icon in items:
        assert icon in icons, (label, icon)
    assert len({i for _, _, i in items}) == 15  # no two destinations share a glyph
    want = {"#home": "home", "#plan": "calendar", "#check": "checkbadge", "#mocks": "stopwatch", "#progress": "chart",
            "#writing": "pen", "#mastery": "target", "#notebook": "wrench", "#inbox": "bell", "#plans": "ticket"}
    got = {h: i for h, _, i in items}
    for h, i in want.items():
        assert got[h] == i
    assert "gear" in icons


def test_icon_helper_follows_the_family_rules_and_every_used_icon_exists():
    helper = between("const ic=(", "const PRIMARY_TABS")
    for needle in ['viewBox="0 0 24 24"', 'stroke-width="1.75"', 'stroke-linecap="round"',
                   'stroke-linejoin="round"', 'stroke="currentColor"', 'aria-hidden="true"']:
        assert needle in helper
    icons = set(re.findall(r"^  ([a-z]+):'<", between("const ICONS={", "const ic="), flags=re.M))
    used = set(re.findall(r'\bic\("([a-z]+)"', HTML))
    assert used <= icons, used - icons
    assert not re.search(r'<svg[^>]*fill="currentColor"[^>]*><path fill="currentColor"', HTML)  # old filled set is gone


def test_icons_never_replace_labels():
    for label in ["Check my working", "Mark for review", "Calculator", "Sign out", "Start practice simulation"]:
        assert re.search(r'\)\}' + re.escape(label) if label != "Mark for review" else "Mark for review", HTML)
    assert '<span class="lbl">${t}</span>' in HTML
