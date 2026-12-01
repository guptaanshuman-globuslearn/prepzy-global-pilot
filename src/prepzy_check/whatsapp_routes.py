"""Routes for WhatsApp phone verification (whatsapp_otp.py): send a code, check it, forget the number.

    POST   /v1/auth/phone/send    {"phone": "+91 98765 43210", "consent": true}  -> {"sent": true, "masked": ...}
    POST   /v1/auth/phone/verify  {"code": "123456"}                             -> {"verified": true, "masked": ...}
    DELETE /v1/auth/phone                                                        -> {"verified": false, ...}

All three need a signed-in student. The code is never in a reply. GET /v1/me carries `phone_verified`,
`phone_masked` and `phone_verify_required` (PREPZY_REQUIRE_PHONE_VERIFY=1).
"""

from __future__ import annotations

from typing import Callable

from fastapi import APIRouter, Header, Request
from pydantic import BaseModel, Field

from prepzy_check.errors import ApiError
from prepzy_check.whatsapp_otp import PhoneError, PhoneVerifier

SEND_BURST_PER_IP = 20          # send requests per client address per hour, counted even when refused
VERIFY_BURST_PER_IP = 40        # verify requests per client address per 15 minutes


class SendBody(BaseModel):
    phone: str = Field(min_length=1, max_length=40)
    consent: bool = False


class VerifyBody(BaseModel):
    code: str = Field(min_length=1, max_length=16)


def build_phone_router(verifier: PhoneVerifier, student_of: Callable[[str | None], str], accounts,
                       client_ip: Callable[[Request], str]) -> APIRouter:
    r = APIRouter()

    def fail(exc: PhoneError) -> ApiError:
        headers = {"Retry-After": str(exc.extra["retry_after"])} if "retry_after" in exc.extra else None
        return ApiError(exc.status, exc.code, exc.message, headers=headers, **exc.extra)

    def burst(key: str, limit: int, window: int) -> None:
        if accounts.blocked(key, limit, window):
            raise ApiError(429, "phone_rate_limited", "Too many requests from this network. Try again later.",
                           headers={"Retry-After": str(window)}, retry_after=window, reason="burst")
        accounts.record_failure(key)

    @r.post("/v1/auth/phone/send")
    def phone_send(body: SendBody, request: Request, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        ip = client_ip(request)
        burst("phone-send-ip:" + ip, SEND_BURST_PER_IP, 3600)
        try:
            return verifier.send(s, body.phone, ip=ip, consent=body.consent)
        except PhoneError as exc:
            raise fail(exc) from exc

    @r.post("/v1/auth/phone/verify")
    def phone_verify(body: VerifyBody, request: Request, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        burst("phone-verify-ip:" + client_ip(request), VERIFY_BURST_PER_IP, 900)
        try:
            return verifier.verify(s, body.code)
        except PhoneError as exc:
            raise fail(exc) from exc

    @r.delete("/v1/auth/phone")
    def phone_remove(authorization: str | None = Header(default=None)) -> dict:
        return verifier.remove(student_of(authorization))

    return r
