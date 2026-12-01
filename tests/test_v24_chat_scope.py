"""Round 4 brief 2.1.5: Ask Prepzy's prompt and its deterministic guide name only the exams the app has open.

The exam list comes from the same table the app uses (catalog.py LIVE / coming soon, PREPZY_COMING_SOON) minus the
exam families an admin switched off (platform.py). Coming-soon exams are never named in the prompt, and the guide
redirects questions about them to the open exams."""
import re

import pytest

from prepzy_check import assistant as A
from prepzy_check import catalog

DEFAULT = {}                                       # no PREPZY_COMING_SOON: the shipped catalog
NAMES_OF = {c: A.SECTION_NAMES[c] for secs in catalog.SECTIONS.values() for c in secs}


def _prompt(env, disabled=()):
    return A.system_prompt(A.exam_scope(env=env, disabled=disabled))


def _named(text, cid):
    name = NAMES_OF[cid]
    if cid in ("sat_math", "gre_quant", "gmat_quant"):
        return name in text
    # a whole-exam name (LSAT, IELTS, TOEFL, ACT) or a coming-soon section must not appear at all
    word = {"act_math": "ACT", "act_english": "ACT", "act_science": "ACT"}.get(cid, name)
    return re.search(rf"\b{re.escape(word)}\b", text) is not None


def test_every_section_has_a_display_name():
    assert set(NAMES_OF) == {c for secs in catalog.SECTIONS.values() for c in secs}


@pytest.mark.parametrize("env", [DEFAULT, {"PREPZY_COMING_SOON": "gmat_di,sat_rw,act_math,act_english,act_science,"
                                                                  "gre_verbal,gmat_verbal,lsat,ielts_english,"
                                                                  "toefl_english"}])
def test_prompt_names_only_open_exams(env):
    scope = A.exam_scope(env=env, disabled=())
    text = A.system_prompt(scope)
    soon = catalog.coming_soon(env)
    for cid in NAMES_OF:
        if cid in soon:
            assert not _named(text, cid), cid
        else:
            assert NAMES_OF[cid] in text, cid
    for word in ("ACT", "LSAT", "IELTS", "TOEFL", "Verbal", "Reading and Writing"):
        assert word not in text
    assert "SAT, ACT, GRE" not in text


def test_prompt_follows_the_catalog_for_data_insights():
    # D15: Data Insights is named only while catalog lists it as open
    assert ("GMAT Data Insights" in _prompt(DEFAULT)) == ("gmat_di" in catalog.LIVE)
    assert "Data Insights" not in _prompt({"PREPZY_COMING_SOON": "gmat_di"})


def test_prompt_drops_an_exam_switched_off_on_the_platform():
    text = _prompt(DEFAULT, disabled=("gre",))
    assert "GRE" not in text and "SAT Math" in text


def test_opening_everything_names_every_exam():
    text = _prompt({"PREPZY_COMING_SOON": "none"})
    for name in ("SAT Math", "ACT Math", "LSAT", "IELTS", "TOEFL", "GRE Verbal Reasoning"):
        assert name in text


def test_reply_uses_the_live_scope(tmp_path, monkeypatch):
    from prepzy_check.db import Store

    seen = {}

    class LLM:
        def complete_text(self, *, system, prompt, max_tokens):
            seen["system"] = system
            return type("R", (), {"raw_text": "Sure."})()

    monkeypatch.setenv("PREPZY_COMING_SOON", ",".join(catalog.COMING_SOON))
    a = A.Assistant(Store(str(tmp_path / "p.db")), {}, llm=LLM())
    a.reply("s1", None, "hello", screen="home", use_ai=True)
    assert "LSAT" not in seen["system"] and "SAT Math" in seen["system"]


def _guide(msg, env=DEFAULT, disabled=()):
    a = A.Assistant.__new__(A.Assistant)
    return a.guide(msg, {}, ai_configured=True, ai_allowed=True, scope=A.exam_scope(env=env, disabled=disabled))


@pytest.mark.parametrize("msg,name", [
    ("Can you help me with IELTS reading?", "IELTS"),
    ("how is the toefl scored", "TOEFL"),
    ("I want to prepare for the LSAT", "LSAT"),
    ("I'm taking the ACT next month", "ACT"),
    ("tips for act math", "ACT Math"),
    ("give me SAT reading and writing practice", "SAT Reading and Writing"),
    ("gre verbal vocab please", "GRE Verbal Reasoning"),
    ("gmat verbal critical reasoning", "GMAT Verbal Reasoning"),
])
def test_guide_redirects_coming_soon_exams(msg, name):
    text = _guide(msg)
    assert "coming soon" in text and name in text
    assert "SAT Math" in text                         # it points to what is open


def test_guide_redirects_data_insights_when_catalog_closes_it():
    text = _guide("how does gmat data insights work", env={"PREPZY_COMING_SOON": "gmat_di"})
    assert "coming soon" in text and "GMAT Data Insights" in text


def test_guide_says_switched_off_exam_is_not_offered():
    text = _guide("gre quant help", disabled=("gre",))
    assert "not offered" in text and "GRE" in text.split("\n\n")[0]
    assert "GRE" not in text.split("\n\n")[1]


@pytest.mark.parametrize("msg", ["What should I do today?", "How do I act on my weak areas?", "sat math tips",
                                 "how do mocks work", "react to my progress"])
def test_guide_does_not_refuse_open_exams_or_the_word_act(msg):
    assert "coming soon" not in _guide(msg)


def test_guide_feature_answers_name_only_open_exams():
    for msg in ("how do mocks work", "how does check my working work"):
        text = _guide(msg)
        for word in ("ACT", "LSAT", "IELTS", "TOEFL"):
            assert not re.search(rf"\b{word}\b", text), (msg, word)
    assert "coming soon" in _guide("how does the essay writing work")
    assert "coming soon" not in _guide("how does the essay writing work", env={"PREPZY_COMING_SOON": "none"})
