"""What students can use now, and what is coming soon (v0.22.1, the Final brief s18).

SAT, GRE and GMAT maths are the proven core: they have step checking, the mistake loop with twins, delayed review
and transfer on every skill, and tests behind each. Everything else stays in the bank and the CMS but is shown as
"coming soon" and refused by the server until its own diagnostic depth is validated:

  * whole exams: ACT, LSAT, IELTS, TOEFL;
  * the English (verbal) sections of the live exams: SAT Reading and Writing, GRE Verbal, GMAT Verbal, and the
    English writing and speaking features (essays, speaking scoring);
  * full-length SAT, GRE and GMAT mocks, because each includes an English section; section mocks of the maths
    sections stay open.

GMAT Data Insights is coming soon (owner decision D15, 17 Nov 2026) until it passes its own level gate and the
independent audit: only data sufficiency is deep today and 39% of its items are below exam level.

`PREPZY_COMING_SOON` overrides the list: a comma list of cartridge ids, or `none` to open everything (staging,
and the test suite, which exercises every exam's content).
"""

from __future__ import annotations

import os

SECTIONS = {
    "sat": ("sat_math", "sat_rw"), "act": ("act_math", "act_english", "act_science"),
    "gre": ("gre_quant", "gre_verbal"), "gmat": ("gmat_quant", "gmat_verbal", "gmat_di"),
    "lsat": ("lsat",), "ielts": ("ielts_english",), "toefl": ("toefl_english",),
}
LIVE = ("sat_math", "gre_quant", "gmat_quant")
ENGLISH = ("sat_rw", "gre_verbal", "gmat_verbal", "act_english", "lsat", "ielts_english", "toefl_english")
COMING_SOON = tuple(c for secs in SECTIONS.values() for c in secs if c not in LIVE)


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
    """A cartridge id is coming soon when listed; an exam family (or 'sat_full', 'ielts_academic') when every one
    of its sections is."""
    if not x:
        return False
    soon = coming_soon(env)
    if x in soon:
        return True
    fam = _family(x)
    if x in (fam, f"{fam}_full") or (fam in ("ielts", "toefl") and x.startswith(fam)):
        return all(c in soon for c in SECTIONS[fam])
    return False


def full_mock_open(exam: str, env: dict | None = None) -> bool:
    """A full-length mock needs every section of its exam."""
    fam = _family(exam)
    return fam is None or not any(c in coming_soon(env) for c in SECTIONS[fam])


def english_open(env: dict | None = None) -> bool:
    """Writing and speaking (essays, speaking scoring) open only when an English section is open."""
    return not all(c in coming_soon(env) for c in ENGLISH)


def view(env: dict | None = None) -> dict:
    soon = coming_soon(env)
    return {"coming_soon": sorted(soon),
            "coming_soon_exams": sorted(f for f, secs in SECTIONS.items() if all(c in soon for c in secs)),
            "full_mocks": {f: full_mock_open(f, env) for f in SECTIONS},
            "english_features": english_open(env)}
