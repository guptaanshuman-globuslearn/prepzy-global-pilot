"""Round 5 Workstream A routes: the diagnostic report, the first-session win, Today's next-action card, My Learning,
upgrade prompts, the free tutor allowance and the funnel. Read models only (journey.py); every route is for a signed-in
student and none calls a model (tests/test_guardian_gates.py classifies them)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, ConfigDict

from prepzy_check.journey import Journey


class OnboardingBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stage: Literal["diag", "done"]
    legacy: bool = False


def build_journey_router(journey: Journey, student_of, cart, plan_of_student=None, profile_of=None) -> APIRouter:
    r = APIRouter()

    @r.get("/v1/journey/diagnostic")
    def diagnostic_state(cartridge: str, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        cart(cartridge)
        return journey.diagnostic_state(s, cartridge)

    @r.get("/v1/journey/diagnostic/{sid}")
    def diagnostic_report(sid: str, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        try:
            return journey.diagnostic_report(s, sid)
        except KeyError as exc:
            raise HTTPException(status_code=404, detail="unknown diagnostic") from exc

    @r.get("/v1/journey/onboarding")
    def onboarding_state(authorization: str | None = Header(default=None)) -> dict:
        return journey.onboarding(student_of(authorization))

    @r.post("/v1/journey/onboarding")
    def onboarding_set(body: OnboardingBody, authorization: str | None = Header(default=None)) -> dict:
        return journey.set_onboarding(student_of(authorization), body.stage, body.legacy)

    @r.get("/v1/journey/first-win")
    def first_win(cartridge: str, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        cart(cartridge)
        plan = None
        if plan_of_student is not None:
            try:
                plan = plan_of_student(s)
            except Exception:                    # noqa: BLE001 - the win page still works without a plan
                plan = None
        return journey.first_win(s, cartridge, plan if plan and not plan.get("needs_goal") else None)

    @r.get("/v1/journey/today")
    def today(cartridge: str, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        cart(cartridge)
        out = journey.today(s, cartridge)
        if profile_of is not None:                       # S5: skill, mastery and what is at stake for the top action
            try:
                out["primary"]["detail"] = journey.explain(s, cartridge, out["primary"], profile_of(s))
            except Exception:                            # an explanation never blocks Today
                out["primary"]["detail"] = None
        return out

    @r.get("/v1/journey/my-learning")
    def my_learning(cartridge: str, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        cart(cartridge)
        return journey.my_learning(s, cartridge)

    return r
