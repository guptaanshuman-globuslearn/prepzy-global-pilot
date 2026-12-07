"""v0.15 launch hardening: enumeration-proof sign-up with email verification, and the Mathpix reader."""
from __future__ import annotations

import io
import json

import httpx
import pytest
from fastapi.testclient import TestClient
from PIL import Image

from prepzy_check.api import create_app
from prepzy_check.db import Store
from prepzy_check import retention


def _client(monkeypatch, mode):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "z" * 32)
    monkeypatch.setenv("PREPZY_SIGNUP_MODE", mode)
    store = Store(":memory:")
    app = create_app(serve_web=False, db=store)
    return TestClient(app), app, store


def _outbox(app):
    return app.state.mailer.outbox


SIGN = {"email": "new@b.co", "password": "longpass1", "country": "IN", "exam": "gre_quant"}


def test_verify_mode_reply_is_identical_for_new_and_registered_addresses(monkeypatch):
    c, app, store = _client(monkeypatch, "verify")
    first = c.post("/v1/auth/signup", json=SIGN)
    assert first.status_code == 202 and "token" not in first.json()
    assert store.one("SELECT COUNT(*) n FROM accounts")["n"] == 0          # nothing created yet
    box = _outbox(app)
    link = box[-1]["body"].split("#verify/")[1].split()[0]
    done = c.post("/v1/auth/verify-email", json={"token": link})
    assert done.status_code == 200 and done.json()["email_verified"] and done.json()["token"]
    h = {"Authorization": f"Bearer {done.json()['token']}"}
    assert c.get("/v1/me", headers=h).json()["email_verified"] is True
    again = c.post("/v1/auth/signup", json={**SIGN, "password": "otherpass9"})
    assert again.status_code == 202 and again.json() == first.json()          # no enumeration
    assert "already have one" in box[-1]["body"] and "#verify/" not in box[-1]["body"]
    assert c.post("/v1/auth/verify-email", json={"token": link}).status_code == 410   # single use
    # the original password still works; the second attempt changed nothing
    assert c.post("/v1/auth/signin", json={"email": SIGN["email"], "password": "longpass1"}).status_code == 200


def test_pending_signup_stores_no_plain_password_and_is_purged(monkeypatch):
    c, app, store = _client(monkeypatch, "verify")
    c.post("/v1/auth/signup", json=SIGN)
    row = store.one("SELECT payload, token_hash FROM email_verifications")
    assert "longpass1" not in row["payload"] and len(row["token_hash"]) == 64
    with store.tx() as conn:
        conn.execute("UPDATE email_verifications SET expires=0")
    assert retention.purge_expired(store)["email_verifications"] == 1


def test_bad_or_expired_links_are_refused(monkeypatch):
    c, app, store = _client(monkeypatch, "verify")
    assert c.post("/v1/auth/verify-email", json={"token": "x" * 40}).status_code == 410
    c.post("/v1/auth/signup", json=SIGN)
    link = _outbox(app)[-1]["body"].split("#verify/")[1].split()[0]
    with store.tx() as conn:
        conn.execute("UPDATE email_verifications SET expires=1")
    assert c.post("/v1/auth/verify-email", json={"token": link}).status_code == 410


def test_instant_mode_can_verify_from_inside_the_app(monkeypatch):
    c, app, store = _client(monkeypatch, "instant")
    tok = c.post("/v1/auth/signup", json=SIGN).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    assert c.get("/v1/me", headers=h).json()["email_verified"] is False
    assert c.post("/v1/auth/verify-email/resend", headers=h).json()["sent"] is True
    link = _outbox(app)[-1]["body"].split("#verify/")[1].split()[0]
    assert c.post("/v1/auth/verify-email", json={"token": link}).json() == {"email_verified": True}
    assert c.get("/v1/me", headers=h).json()["email_verified"] is True
    assert c.post("/v1/auth/verify-email/resend", headers=h).json() == {"sent": False, "email_verified": True}


def test_signup_is_instant_unless_verify_mode_is_switched_on():
    """Dec 2026 product decision: sign-up is instant everywhere and the confirmation link is emailed in the
    background; PREPZY_SIGNUP_MODE=verify brings back the email-first sign-up."""
    from prepzy_check.verification import mode
    assert mode({"PREPZY_ENV": "production"}) == "instant"
    assert mode({}) == "instant"
    assert mode({"PREPZY_ENV": "production", "PREPZY_SIGNUP_MODE": "verify"}) == "verify"


def _jpeg() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (400, 300), "white").save(out, format="JPEG")
    return out.getvalue()


def test_mathpix_reader_turns_line_data_into_checkable_steps():
    from engine.domain.models import ParsedWorking
    from engine.providers.base import ImageInput
    from prepzy_check.plugins import MathpixReader
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["headers"] = dict(request.headers)
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"line_data": [
            {"type": "math", "text": r"4x-2x=9-7", "confidence": 0.98, "included": True},
            {"type": "math", "text": r"2x=2", "confidence": 0.61, "included": True},
            {"type": "diagram", "text": "", "included": True},
            {"type": "text", "text": r"\text{Answer: } A", "confidence": 0.9, "included": True}]})

    r = MathpixReader("id1", "key1", transport=httpx.MockTransport(handler))
    working, usage = r.read([ImageInput(data=_jpeg(), media_type="image/jpeg")], "Solve 4x + 7 = 2x + 9")
    assert isinstance(working, ParsedWorking)
    # "Answer: A" is prose: v0.15 read it as the variable A; it now stays unchecked (sympy None) for the student to confirm
    assert [s.sympy for s in working.steps] == ["4x-2x=9-7", "2x=2", None]
    assert working.steps[1].read_confidence == pytest.approx(0.61)
    assert seen["headers"]["app_id"] == "id1" and seen["body"]["metadata"] == {"improve_mathpix": False}
    assert seen["body"]["src"].startswith("data:image/jpeg;base64,")
    assert usage.calls[0].provider == "mathpix"


def test_mathpix_errors_fail_closed():
    from engine.providers.base import ImageInput, ProviderError, UnreadableInputError
    from prepzy_check.plugins import MathpixReader
    img = [ImageInput(data=_jpeg(), media_type="image/jpeg")]
    down = MathpixReader("a", "b", transport=httpx.MockTransport(lambda r: httpx.Response(503)))
    with pytest.raises(ProviderError):
        down.read(img)
    empty = MathpixReader("a", "b", transport=httpx.MockTransport(lambda r: httpx.Response(200, json={"line_data": []})))
    with pytest.raises(UnreadableInputError):
        empty.read(img)
    assert MathpixReader.from_env({}) is None
    with pytest.raises(ValueError):
        MathpixReader("", "")


def test_writing_workspace_covers_every_essay_exam_and_never_scores(monkeypatch):
    from prepzy_check import writing
    assert {p["exam"] for p in writing.PROMPTS} == {"GRE", "ACT", "LSAT", "IELTS", "TOEFL iBT"}
    c, app, store = _client(monkeypatch, "instant")
    tok = c.post("/v1/auth/signup", json=SIGN).json()["token"]
    h = {"Authorization": f"Bearer {tok}"}
    prompts = c.get("/v1/writing/prompts").json()
    assert any(p.get("figure", {}).get("src", "").startswith("data:image/svg+xml") for p in prompts)
    e = c.post("/v1/writing/essays", params={"prompt_id": "ielts-task2-01"}, headers=h).json()
    text = ("Some argue university should be free for every student.\n\nOthers say students should pay part of the cost. "
            "I agree that cost matters.\n\nIn my view free study widens access.")
    out = c.put(f"/v1/writing/essays/{e['id']}", headers=h, json={"text": text, "seconds": 600, "submit": True}).json()
    checks = {x["check"]: x for x in out["checklist"]["checks"]}
    assert checks["length"]["ok"] is False and "at least 250" in checks["length"]["detail"]
    assert checks["engages the prompt"]["ok"] is True and checks["timing"]["ok"] is True
    assert "score" not in out and "band" not in json.dumps(out["checklist"]).replace("bands stay", "")
    assert c.put(f"/v1/writing/essays/{e['id']}", headers=h, json={"text": "x"}).status_code == 409
    other = c.post("/v1/auth/signup", json={**SIGN, "email": "o@b.co"}).json()["token"]
    assert c.get(f"/v1/writing/essays/{e['id']}", headers={"Authorization": f"Bearer {other}"}).status_code == 404
    assert c.post("/v1/writing/essays", params={"prompt_id": "nope"}, headers=h).status_code == 404
