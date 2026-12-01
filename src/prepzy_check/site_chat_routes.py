"""Marketing chat routes (site_chat.py): public, no account, no student data, one question in, one reply out.

  GET  /v1/site/chat/config   whether the chat is on, the contact-form consent text (the widget shows nothing when off)
  POST /v1/site/chat          a visitor question -> {answer, sources[{id, page, title}], label, handoff?}
  POST /v1/site/contact       the contact form and the optional email capture: email + message + explicit consent

Nothing here reads a cookie or a bearer token, and nothing stores the question or the answer.
"""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from prepzy_check import site_chat as SC
from prepzy_check.errors import ApiError


class ChatQ(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class ContactBody(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    message: str | None = Field(default=None, max_length=2000)
    kind: str = Field(default="question", max_length=20)
    consent: bool = False
    consent_version: str = Field(default="", max_length=40)
    source: str = Field(default="form", pattern="^(form|chat)$")
    website: str | None = Field(default=None, max_length=200)      # honeypot: a person leaves it empty


def build_router(chat: SC.SiteChat) -> APIRouter:
    r = APIRouter()

    def ip(request: Request) -> str:
        return request.client.host if request.client else "unknown"

    @r.get("/v1/site/chat/config")
    def chat_config() -> dict:
        cfg = chat.settings.get()
        return {"enabled": bool(cfg["enabled"]), "consent_text": SC.CONSENT_TEXT, "consent_version": SC.CONSENT_VERSION,
                "max_chars": SC.MAX_QUESTION_CHARS, "contact_path": SC.CONTACT_PATH}

    @r.post("/v1/site/chat")
    def site_chat(body: ChatQ, request: Request):
        out = chat.answer(body.question, ip(request))
        if out["status"] == "rate_limited":
            raise ApiError(429, "rate_limited", out["answer"], headers={"Retry-After": "60"}, scope=out.get("scope"),
                           handoff=out.get("handoff"))
        return out

    @r.post(SC.CONTACT_PATH)
    def site_contact(body: ContactBody, request: Request) -> dict:
        if body.website:                                           # a bot filled the hidden field: pretend it worked
            return {"ok": True, "message": "Thank you. A person will reply to this address. We use it only for that."}
        try:
            return chat.save_contact(email=body.email, message=body.message, kind=body.kind, consent=body.consent,
                                     consent_version=body.consent_version, source=body.source, ip=ip(request))
        except SC.SettingsError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

    return r
