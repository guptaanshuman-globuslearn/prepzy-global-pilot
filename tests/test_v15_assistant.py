"""v0.15 Ask Prepzy: live chat with streaming, interruptions, consent and allowance gates."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from engine.providers.base import ModelResponse, ModelUsage
from prepzy_check import assistant as A
from prepzy_check.api import create_app
from prepzy_check.db import Store

ROOT = Path(__file__).resolve().parents[1]


class FakeLLM:
    name = "fake"

    def __init__(self):
        self.prompts = []

    def complete_text(self, *, system, prompt, max_tokens=800):
        self.prompts.append((system, prompt))
        return ModelResponse({}, ModelUsage(provider="fake"), "**Ratios** first.\n\n1. Write the parts\n2. Scale them <script>x</script>")

    def complete_json(self, **kw):
        return ModelResponse({}, ModelUsage(provider="fake"), "{}")


def _client(monkeypatch, llm=None):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "q" * 32)
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", "instant")
    store = Store(":memory:")
    return TestClient(create_app(serve_web=False, db=store, llm=llm)), store


def _signup(c, email, birth_year):
    tok = c.post("/v1/auth/signup", json={"email": email, "password": "longpass1", "country": "US",
                                          "exam": "sat_math", "birth_year": birth_year,
                                          "guardian_email": "g@x.co" if birth_year > 2010 else None}).json()["token"]
    return {"Authorization": f"Bearer {tok}"}


def _events(resp):
    out = []
    for block in resp.text.strip().split("\n\n"):
        lines = dict(line.split(": ", 1) for line in block.splitlines())
        out.append((lines["event"], json.loads(lines["data"])))
    return out


def test_ai_reply_streams_with_context_and_is_cleaned(monkeypatch):
    llm = FakeLLM()
    c, store = _client(monkeypatch, llm)
    h = _signup(c, "adult@b.co", 1995)
    c.put("/v1/goals", headers=h, json={"exam": "sat", "target": 1350, "hours_per_week": 5})
    assert c.get("/v1/assistant/status", headers=h).json()["ai"] is True
    r = c.post("/v1/assistant/chat", headers=h, json={"message": "How do I get better at ratios?", "screen": "plan"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/event-stream")
    ev = _events(r)
    assert ev[0][0] == "meta" and ev[0][1]["source"] == "ai" and ev[-1][0] == "done"
    text = "".join(d["text"] for e, d in ev if e == "delta")
    assert text.startswith("**Ratios**") and "<script>" not in text
    system, prompt = llm.prompts[0]
    assert "never state or predict an official score" in system.lower()
    assert '"exam": "SAT"' in prompt and '"screen": "plan"' in prompt
    th = ev[0][1]["thread"]
    msgs = c.get(f"/v1/assistant/threads/{th}", headers=h).json()["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant"]


def test_interrupt_keeps_only_what_was_shown_and_the_next_turn_knows(monkeypatch):
    llm = FakeLLM()
    c, store = _client(monkeypatch, llm)
    h = _signup(c, "adult2@b.co", 1990)
    th = _events(c.post("/v1/assistant/chat", headers=h, json={"message": "Explain ratios"}))[0][1]["thread"]
    assert c.post(f"/v1/assistant/threads/{th}/interrupt", headers=h, json={"shown_chars": 10}).json()["ok"]
    msgs = c.get(f"/v1/assistant/threads/{th}", headers=h).json()["messages"]
    assert msgs[-1]["content"] == "**Ratios**" and msgs[-1]["interrupted"] == 1
    c.post("/v1/assistant/chat", headers=h, json={"message": "Wait, shorter please", "thread": th})
    assert "[the student interrupted here]" in llm.prompts[-1][1]


def test_minor_without_consent_never_reaches_the_model(monkeypatch):
    llm = FakeLLM()
    c, store = _client(monkeypatch, llm)
    h = _signup(c, "kid@b.co", 2012)
    assert c.get("/v1/assistant/status", headers=h).json()["ai"] is False
    ev = _events(c.post("/v1/assistant/chat", headers=h, json={"message": "what should I do today?"}))
    assert ev[0][1]["source"] == "guide" and llm.prompts == []


def test_daily_allowance_falls_back_to_the_guide(monkeypatch):
    llm = FakeLLM()
    c, store = _client(monkeypatch, llm)
    h = _signup(c, "many@b.co", 1990)
    from prepzy_check import billing as B                      # brief 8.2: the allowance is a usage limit now
    monkeypatch.setitem(B.FREE_LIMITS, "assistant", 1)
    assert _events(c.post("/v1/assistant/chat", headers=h, json={"message": "hi"}))[0][1]["source"] == "ai"
    assert _events(c.post("/v1/assistant/chat", headers=h, json={"message": "hi again"}))[0][1]["source"] == "guide"


def test_keyless_guide_answers_from_prepzy_data_and_refuses_in_exams(monkeypatch):
    c, store = _client(monkeypatch, None)
    h = _signup(c, "nokey@b.co", 1990)
    st = c.get("/v1/assistant/status", headers=h).json()
    assert st["ai"] is False and st["ai_configured"] is False
    txt = "".join(d.get("text", "") for e, d in _events(c.post("/v1/assistant/chat", headers=h, json={"message": "What should I do today?"})))
    assert "My plan" in txt
    txt = "".join(d.get("text", "") for e, d in _events(c.post("/v1/assistant/chat", headers=h, json={"message": "tell me a joke"})))
    assert "isn't switched on" in txt
    exam = c.post("/v1/assistant/chat", headers=h, json={"message": "answer?", "screen": "exam"})
    assert exam.status_code == 409 and exam.json()["code"] == "exam_running"      # v0.19: its own code and message
    assert c.post("/v1/assistant/chat", json={"message": "hi"}).status_code == 401
    assert c.post("/v1/assistant/chat", headers=h, json={"message": "x" * 2001}).status_code == 422


def test_threads_are_private(monkeypatch):
    c, store = _client(monkeypatch, None)
    h1, h2 = _signup(c, "a1@b.co", 1990), _signup(c, "a2@b.co", 1990)
    th = _events(c.post("/v1/assistant/chat", headers=h1, json={"message": "how am I doing?"}))[0][1]["thread"]
    assert c.get(f"/v1/assistant/threads/{th}", headers=h2).json()["messages"] == []
    assert c.post(f"/v1/assistant/threads/{th}/interrupt", headers=h2, json={"shown_chars": 0}).json()["ok"] is False


def test_chunks_rebuild_the_text_exactly():
    t = "One two  three\n\n- four five six seven eight nine ten eleven"
    assert "".join(A.chunks(t, 7)) == t


def test_markdown_renderer_is_safe_and_formats(tmp_path):
    html = (ROOT / "web/app.html").read_text(encoding="utf-8")
    block = html.split("/*MD:BEGIN*/")[1].split("/*MD:END*/")[0]
    js = tmp_path / "md.js"
    js.write_text("const esc=(s)=>String(s).replace(/[&<>\"']/g,(c)=>({'&':'&amp;','<':'&lt;','>':'&gt;','\"':'&quot;',\"'\":'&#39;'}[c]));\n"
                  + block + "\nconst cases=[" + ",".join(json.dumps(x) for x in [
                      "**Bold** and *it* and `x^2`", "1. one\n2. two", "- a\n- b", "### Head", "<img src=x onerror=alert(1)>",
                      "[click](javascript:alert(1))", "```\ncode <b>\n```", "line\nbreak"]) + "];\n"
                  "console.log(JSON.stringify(cases.map(md)));", encoding="utf-8")
    out = json.loads(subprocess.run(["node", str(js)], capture_output=True, text=True, check=True).stdout)
    assert "<strong>Bold</strong>" in out[0] and "<em>it</em>" in out[0] and "<code>x^2</code>" in out[0]
    assert out[1].startswith("<ol>") and out[2].startswith("<ul>") and "<h4>" in out[3]
    assert "<img" not in out[4] and "&lt;img" in out[4]
    assert "javascript:" not in out[5] or "href" not in out[5]
    assert "<pre><code>code &lt;b&gt;</code></pre>" in out[6] and "<br>" in out[7]
