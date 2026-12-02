"""Revision routes (backlog section 6): two-minute notes, strategy cards, trap alerts, my revision sheet, flashcards.

Notes and strategy cards are the same for everyone; trap alerts, the sheet and the flashcards are the signed-in
student's own data only (the student comes from the bearer token, never from a parameter)."""
from __future__ import annotations

from fastapi import APIRouter, Header, HTTPException

from prepzy_check import revision
from prepzy_check.revision import Revision


def build_revision_router(rev: Revision, student_of, cart) -> APIRouter:
    r = APIRouter()

    def open_exam(cartridge: str):
        c = cart(cartridge)
        if cartridge not in revision.OPEN_EXAMS:
            raise HTTPException(status_code=404, detail="revision notes cover SAT Math, GRE Quant and GMAT Quant")
        return c

    @r.get("/v1/revision/notes")
    def all_notes(cartridge: str, authorization: str | None = Header(default=None)) -> dict:
        student_of(authorization)
        c = open_exam(cartridge)
        return {"cartridge": cartridge, "notes": revision.notes(cartridge, c), "review": revision.REVIEW}

    @r.get("/v1/revision/notes/{skill}")
    def one_note(skill: str, cartridge: str, authorization: str | None = Header(default=None)) -> dict:
        student_of(authorization)
        c = open_exam(cartridge)
        n = revision.note(cartridge, skill, c)
        if n is None:
            raise HTTPException(status_code=404, detail="no two-minute note for this skill yet")
        return n

    @r.get("/v1/revision/strategy")
    def strategy(cartridge: str, authorization: str | None = Header(default=None)) -> dict:
        student_of(authorization)
        open_exam(cartridge)
        return revision.strategy(cartridge)

    @r.get("/v1/revision/trap-alerts")
    def trap_alerts(cartridge: str, skill: str | None = None,
                    authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        open_exam(cartridge)
        return {"cartridge": cartridge, "alerts": rev.trap_alerts(s, cartridge, skill)}

    @r.get("/v1/revision/sheet")
    def sheet(cartridge: str, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        open_exam(cartridge)
        return rev.sheet(s, cartridge)

    @r.get("/v1/revision/flashcards")
    def flashcards(cartridge: str, authorization: str | None = Header(default=None)) -> dict:
        s = student_of(authorization)
        open_exam(cartridge)
        return rev.flashcards(s, cartridge)

    return r
