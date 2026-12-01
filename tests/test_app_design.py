"""Design-system and accessibility facts about web/app.html that are cheap to keep true."""

import re
from pathlib import Path

HTML = (Path(__file__).resolve().parents[1] / "web" / "app.html").read_text(encoding="utf-8")


def _tokens(block: str) -> dict:
    return dict(re.findall(r"--([\w-]+):\s*(#[0-9A-Fa-f]{6})\b", block))


def _blocks():
    light = re.search(r":root\{(--ink:[^}]*)\}", HTML).group(1)
    dark_auto = re.search(r':root:not\(\[data-theme="light"\]\)\{([^}]*)\}', HTML).group(1)
    dark_manual = re.search(r':root\[data-theme="dark"\]\{([^}]*)\}', HTML).group(1)
    return _tokens(light), _tokens(dark_auto), _tokens(dark_manual)


def _lum(hex_):
    r, g, b = (int(hex_[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def ratio(a, b):
    la, lb = sorted((_lum(a), _lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


# (foreground, background, minimum): text pairs need 4.5, UI borders and focus rings need 3
PAIRS = [("ink", "paper", 7), ("ink", "card", 7), ("pencil", "paper", 4.5), ("pencil", "card", 4.5),
         ("bad", "card", 4.5), ("bad", "paper", 4.5), ("ok", "card", 4.5), ("ok", "paper", 4.5),
         ("paper", "bad", 4.5), ("paper", "ink", 7), ("note-ink", "note-bg", 4.5),
         ("focus", "paper", 3), ("focus", "card", 3), ("edge", "card", 3), ("edge", "paper", 3)]


def test_light_and_dark_tokens_meet_wcag_contrast():
    light, dark_auto, dark_manual = _blocks()
    assert dark_auto == dark_manual, "the automatic and the manual dark theme must be the same palette"
    for name, pal in (("light", light), ("dark", dark_manual)):
        for fg, bg, need in PAIRS:
            got = ratio(pal[fg], pal[bg])
            assert got >= need, f"{name}: {fg} on {bg} is {got:.2f}:1, needs {need}:1"
        # dark text on the highlighter colour used by .btn.hi and the review-due chip
        assert ratio("#1C2541", pal["hi"]) >= 4.5, name


def test_both_themes_define_the_same_tokens():
    light, dark_auto, _ = _blocks()
    assert set(dark_auto) <= set(light)
    assert {"ink", "paper", "card", "pencil", "line", "edge", "ok", "bad", "hi", "focus"} <= set(dark_auto)


def test_the_page_follows_the_system_theme_and_offers_a_manual_one():
    assert "prefers-color-scheme:dark" in HTML and 'data-theme="light"' in HTML and 'data-theme="dark"' in HTML
    assert 'name="color-scheme"' in HTML and 'localStorage' in HTML and "pz_theme" in HTML


def test_accessibility_hooks_are_present():
    assert '<html lang="en">' in HTML and "width=device-width" in HTML
    assert 'class="skip"' in HTML and 'id="announcer"' in HTML and 'aria-live' in HTML
    assert ":focus-visible" in HTML and "prefers-reduced-motion" in HTML and "forced-colors" in HTML
    assert "--tap:44px" in HTML, "touch targets are at least 44px"
    assert 'role="alert"' in HTML and 'aria-modal="true"' in HTML and "aria-current" in HTML
    assert "root.inert=true" in HTML, "background content is inert while a dialog is open"
    assert "aria-pressed" in HTML and 'role="timer"' in HTML
    assert "<title>Prepzy</title>" in HTML


def test_one_modal_system_no_browser_dialogs():
    script = HTML.split("<script>", 2)[-1]
    for banned in (r"\balert\(", r"\bconfirm\(", r"\bprompt\("):
        hits = [m for m in re.finditer(banned, script) if script[max(0, m.start() - 1)] not in ".$_"]
        assert not hits, f"use modal()/confirmDialog() instead of the browser dialog {banned}"


def test_destructive_actions_ask_first_with_a_danger_button():
    assert "eraseFlow" in HTML and "ERASE MY DATA" in HTML and "confirmEnd" in HTML
    assert 'kind:"danger"' in HTML and 'danger?"danger"' in HTML
    for needle in ("Erase everything", "End exam now", "End exam and see results", "Withdraw approval",
                   "Sign out everywhere"):
        assert needle in HTML, needle


def test_narrow_phone_rules_exist():
    assert "@media (max-width:380px)" in HTML and "@media (max-width:760px)" in HTML
    assert ".tablewrap{overflow-x:auto" in HTML
