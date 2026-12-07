"""What students can use: SAT Math, GRE Quant and GMAT Quant.

Prepzy is a maths-only web product. Each of the three exams has exactly one section here, with step checking, the
mistake loop with twins, delayed review and transfer on every skill, and tests behind each. The English sections,
the other exams (ACT, LSAT, IELTS, TOEFL) and GMAT Data Insights were removed from the code and the bank.

`PREPZY_COMING_SOON` can still mark one of the three sections as coming soon (a comma list of cartridge ids, or
`none`); by default nothing is coming soon. Full-length mocks are never open: every real exam also has an English
section, which is not offered.
"""

from __future__ import annotations

import os

SECTIONS = {"sat": ("sat_math",), "gre": ("gre_quant",), "gmat": ("gmat_quant",)}
LIVE = ("sat_math", "gre_quant", "gmat_quant")
ENGLISH: tuple[str, ...] = ()
COMING_SOON: tuple[str, ...] = tuple(c for secs in SECTIONS.values() for c in secs if c not in LIVE)


def coming_soon(env: dict | None = None) -> frozenset[str]:
    raw = (env if env is not None else os.environ).get("PREPZY_COMING_SOON")
    if raw is None:
        return frozenset(COMING_SOON)
    raw = raw.strip().lower()
    if raw in ("", "none", "0", "off"):
        return frozenset()
    return frozenset(x.strip() for x in raw.split(",") if x.strip())


def _family(x: str) -> str | None:
    head = str(x or "").lower().split("_", 1)[0]
    return head if head in SECTIONS else None


def is_coming_soon(x: str | None, env: dict | None = None) -> bool:
    """A cartridge id is coming soon when listed; an exam family (or 'sat_full') when every one of its sections is."""
    if not x:
        return False
    soon = coming_soon(env)
    if x in soon:
        return True
    fam = _family(x)
    if x in (fam, f"{fam}_full"):
        return all(c in soon for c in SECTIONS[fam])
    return False


def full_mock_open(exam: str, env: dict | None = None) -> bool:
    """A full-length mock needs every section of its exam, including the English one: never open (maths only)."""
    return False


def english_open(env: dict | None = None) -> bool:
    """Writing and speaking were removed with the English sections."""
    return False


def view(env: dict | None = None) -> dict:
    soon = coming_soon(env)
    return {"coming_soon": sorted(soon),
            "coming_soon_exams": sorted(f for f, secs in SECTIONS.items() if all(c in soon for c in secs)),
            "full_mocks": {f: full_mock_open(f, env) for f in SECTIONS},
            "english_features": english_open(env)}
