"""Freeze brief T1: the CMS preview typesets maths with the student app's own rules (one copy of mxE in each page)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _mxe(page: str) -> str:
    html = (ROOT / "web" / page).read_text(encoding="utf-8")
    i = html.index("function mxE(x){")
    j = html.index("\n}\n", i)
    return html[i:j]


def test_cms_preview_uses_the_same_maths_rules_as_the_student_app():
    assert _mxe("cms.html") == _mxe("app.html")


def test_cms_preview_escapes_before_typesetting():
    html = (ROOT / "web" / "cms.html").read_text(encoding="utf-8")
    assert "parseFromString(mxE(mxEsc(text))" in html and 'mxEl("p",{class:"note"},b.question' in html
