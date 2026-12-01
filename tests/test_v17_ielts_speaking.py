"""v0.17 IELTS Speaking cue cards: on-device practice, prompts only. No score, no band, no audio on the server."""
from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from prepzy_check import ielts_speaking as isp
from prepzy_check.api import create_app
from prepzy_check.db import Store

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "web" / "app.html"
SPEC = {e["id"]: e for e in json.loads((ROOT / "content/exam_specs.json").read_text())["entries"]}["ielts.speaking"]


def _page_block() -> str:
    html = APP.read_text(encoding="utf-8")
    a = html.index("/* ---------------- IELTS Speaking cue cards")
    b = html.index("\nfunction choicesHtml(", a)
    return html[a:b]


# ------------------------------------------------------------------ the content

def test_at_least_twelve_complete_sets_and_the_bank_validates():
    assert len(isp.SETS) >= 12
    assert isp.validate_sets() == []


def test_each_set_has_all_three_parts_in_the_ielts_shape():
    for s in isp.SETS:
        assert len(s["part1"]) >= 2 and all(len(g["questions"]) >= 3 for g in s["part1"])
        card = s["part2"]
        assert card["prompt"].startswith("Describe") and 3 <= len(card["bullets"]) <= 4
        assert card["explain"].startswith("and explain")                 # the closing "explain why" line
        assert 4 <= len(s["part3"]["questions"]) <= 6
        assert s["id"].startswith("ielts-speaking-set-") and s["title"].startswith("Set ")


def test_part_three_follows_on_from_the_part_two_topic():
    for s in isp.SETS:
        for q in s["part3"]["questions"]:
            assert any(w in q.casefold() for w in s["theme_words"]), (s["id"], q)
        assert not set(s["theme_words"]) & {"the", "a", "and"}


def test_part_one_questions_are_short_and_no_prompt_is_repeated_in_the_bank():
    texts = []
    for s in isp.SETS:
        for g in s["part1"]:
            for q in g["questions"]:
                assert len(q.split()) <= 14 and q.endswith("?")
                texts.append(q)
        texts += s["part3"]["questions"] + [s["part2"]["prompt"]] + s["part2"]["bullets"]
    assert len(texts) == len(set(texts))
    assert len({s["part2"]["prompt"] for s in isp.SETS}) == len(isp.SETS)


def test_the_validator_catches_a_malformed_set():
    bad = json.loads(json.dumps(isp.SETS[0]))
    bad["part2"]["bullets"] = ["only one"]
    bad["part2"]["explain"] = "Please continue."
    bad["part3"]["questions"][0] = "What is your favourite colour?"
    msgs = isp.validate_sets([bad])
    assert any("bullet" in m for m in msgs) and any("explain" in m for m in msgs) and any("not linked" in m for m in msgs)


def test_timers_match_the_verified_format():
    assert "1 minute preparation" in SPEC["task_types"]["part_2"] and "2 minutes" in SPEC["task_types"]["part_2"]
    assert isp.PREP_SECONDS == 60 and isp.SPEAKING_SECONDS == 120


def test_copy_says_there_is_no_score_and_no_band_and_never_claims_a_result():
    d = isp.public_ielts_speaking()
    assert "no score and no band" in d["label"] and "not an IELTS result" in d["label"]
    assert "never receives, uploads or stores your audio" in d["privacy"] and "does not score" in d["privacy"]
    blob = json.dumps(d).casefold()
    assert not re.search(r"band (score|of|\d)|estimate|official result|cambridge|british council|idp", blob)
    assert set(d) == {"label", "prep_seconds", "speaking_seconds", "privacy", "self_check", "sets"}


# ------------------------------------------------------------------ the route

@pytest.fixture()
def client(monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    return TestClient(create_app(serve_web=False, db=Store(":memory:")))


def test_route_is_public_returns_only_prompts_and_calls_no_model(client, monkeypatch):
    import prepzy_check.assistant as assistant
    called = []
    for name in dir(assistant):
        if name.lower().startswith(("chat", "ask", "complete", "generate")) and callable(getattr(assistant, name)):
            monkeypatch.setattr(assistant, name, lambda *a, **k: called.append(1))
    r = client.get("/v1/ielts/speaking")                              # no Authorization header
    assert r.status_code == 200 and r.json() == isp.public_ielts_speaking() and not called
    d = r.json()
    assert d["prep_seconds"] == 60 and d["speaking_seconds"] == 120 and len(d["sets"]) >= 12
    assert not {"student", "student_id", "user", "email", "token"} & set(d)    # nothing about the caller


def test_route_is_get_only_and_accepts_no_audio(client):
    assert client.post("/v1/ielts/speaking", content=b"RIFF", headers={"content-type": "audio/wav"}).status_code in (404, 405)
    assert client.get("/v1/ielts/speaking/audio").status_code in (404, 405)


# ------------------------------------------------------------------ the page

def test_ielts_students_reach_the_cue_cards_from_the_speaking_page():
    html = APP.read_text(encoding="utf-8")
    view = html[html.index("async function viewSpeaking()"):html.index("function spkOpen(")]
    assert 'S.exam==="ielts_english"' in view and "ieltsSpkPanel(ie)" in view and "ieltsSpkBind(ie)" in view
    assert '"#speaking","Speaking"' in html                         # the existing nav entry; no new route or tab


def test_the_cue_card_code_never_uploads_audio_or_sends_anything():
    code = _page_block()
    assert len(re.findall(r"\bapi\(", code)) == 1 and 'api("/v1/ielts/speaking")' in code     # prompts only
    assert not re.search(r"\bpost\(|\bput\(|fetch\(|FormData|XMLHttpRequest|sendBeacon|WebSocket|localStorage|sessionStorage|store\.", code)
    assert "createObjectURL" in code and "revokeObjectURL" in code     # the recording is a local blob, dropped on leaving
    assert "getTracks().forEach" in code                              # microphone released when done


def test_the_cue_card_code_uses_the_server_timer_lengths_and_the_no_score_copy():
    code = _page_block()
    assert "d.prep_seconds" in code and "d.speaking_seconds" in code
    assert not re.search(r"(?<!/)\b(60|120)\b\s*[,)*]", code)           # no hard-coded timer lengths (only /60 for minutes)
    assert "d.label" in code and "d.privacy" in code and "nothing is uploaded" in code
    assert not re.search(r"\bband\b", code.replace("no band", ""), re.I)


def test_the_cue_card_code_keeps_accessible_labels_keyboard_controls_and_the_page_tokens():
    code = _page_block()
    assert 'role="timer"' in code and 'role="status"' in code and 'aria-live="polite"' in code
    assert 'for="notes"' in code and 'role="group" aria-label="Cue card"' in code and "<legend>" in code
    assert "<button" in code and "tabindex" not in code and "onclick=\"" not in code and "<div class=\"btn" not in code
    assert 'style="color' not in code and 'style="background' not in code
    assert not re.search(r"animation|transition|@keyframes", code)    # nothing to switch off for reduced motion
    assert not re.search(r"#[0-9a-fA-F]{3,6}\b", code)                # colours come from the page's light/dark tokens
