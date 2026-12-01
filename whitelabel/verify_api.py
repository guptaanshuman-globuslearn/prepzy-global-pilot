"""Verified Step-Check API: the white-label product.

The same engine as Prepzy Check, sold to other businesses (coaching chains, tutoring
companies, edtech apps) under their own brand. Nothing in a response names Prepzy.

Per tenant (tenants.json):
  * an API key (only its SHA-256 is stored),
  * which shared exam cartridges it may use, plus an optional private cartridge folder
    ("bring your own question bank"); private cartridges are invisible to other tenants,
  * a per-minute request limit,
  * its own doubt-solver handoff URL, or none.

    TENANTS_FILE=whitelabel/tenants.json uvicorn verify_api:app --app-dir whitelabel --port 8100

    curl -H "X-API-Key: <key>" -X POST localhost:8100/v1/check \\
         -d '{"cartridge":"sat_math","question_id":"sat-alg-001","working":"3x + 5 = 20\\n3x = 25"}'

No student identity is accepted here: tenants keep their own student records, so this API
holds no personal data. Each response carries the check's evidence (proof / take another
look), so the tenant can show the same "never accuse without proof" guarantee.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import sys
import threading
import time
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from fastapi import FastAPI, Header, HTTPException  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

from prepzy_check.cartridge import Cartridge, load_all  # noqa: E402
from prepzy_check.checker import Checker, CheckRequest  # noqa: E402
from prepzy_check.offbank import OffBankResolver  # noqa: E402
from prepzy_check.release import RELEASE_VERSION  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from cohorts import CohortBook  # noqa: E402

SHARED = Path(os.environ.get("CARTRIDGES_DIR", ROOT / "cartridges"))


@dataclass
class Tenant:
    id: str
    name: str
    key_sha256: str
    cartridges: list[str]
    private_dir: str | None = None
    per_minute: int = 120
    handoff_url: str | None = None
    calls: deque = field(default_factory=deque)


def hash_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def load_tenants(path: str | Path) -> list[Tenant]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    return [Tenant(id=t["id"], name=t["name"], key_sha256=t["key_sha256"],
                   cartridges=t.get("cartridges", []), private_dir=t.get("private_dir"),
                   per_minute=int(t.get("per_minute", 120)), handoff_url=t.get("handoff_url"))
            for t in raw["tenants"]]


class CheckBody(BaseModel):
    cartridge: str
    question_id: str | None = None
    question_text: str | None = Field(default=None, max_length=2000)
    working: str = Field(max_length=4000)
    seconds_spent: float | None = Field(default=None, ge=0, le=3600)
    cohort: str | None = Field(default=None, max_length=64,
                               description="class or batch code for teacher insights; no names")


def create_app(tenants: list[Tenant], shared_dir: Path = SHARED) -> FastAPI:
    shared = load_all(shared_dir)
    checkers: dict[str, Checker] = {}
    visible: dict[str, dict[str, Cartridge]] = {}
    for t in tenants:
        mine = {cid: shared[cid] for cid in t.cartridges if cid in shared}
        if t.private_dir:
            for cid, cart in load_all(t.private_dir).items():
                mine[f"{t.id}:{cid}"] = cart          # namespaced: never collides or leaks
        visible[t.id] = mine
        checkers[t.id] = Checker(mine, resolver=OffBankResolver())
    by_hash = {t.key_sha256: t for t in tenants}
    lock = threading.Lock()
    cohorts = CohortBook()
    app = FastAPI(title="Verified Step-Check API", version=RELEASE_VERSION)

    def tenant_for(key: str | None) -> Tenant:
        digest = hash_key(key or "")
        for known, t in by_hash.items():
            if hmac.compare_digest(known, digest):
                with lock:
                    now = time.monotonic()
                    while t.calls and now - t.calls[0] > 60:
                        t.calls.popleft()
                    if len(t.calls) >= t.per_minute:
                        raise HTTPException(status_code=429, detail="rate limit")
                    t.calls.append(now)
                return t
        raise HTTPException(status_code=401, detail="unknown API key")

    @app.get("/health")
    def health() -> dict[str, bool]:
        return {"ok": True}

    @app.get("/v1/cartridges")
    def cartridges(x_api_key: str | None = Header(default=None)) -> list[dict[str, object]]:
        t = tenant_for(x_api_key)
        return [{"id": cid, "exam": c.exam, "content_areas": list(c.content_areas),
                 "answer_formats": list(c.answer_formats), "questions": len(c.questions)}
                for cid, c in visible[t.id].items()]

    @app.post("/v1/check")
    def check(body: CheckBody, x_api_key: str | None = Header(default=None)) -> dict:
        t = tenant_for(x_api_key)
        if body.cartridge not in visible[t.id]:
            raise HTTPException(status_code=404, detail="cartridge not available to this key")
        try:
            result = checkers[t.id].check(CheckRequest(
                cartridge=body.cartridge, question_id=body.question_id,
                question_text=body.question_text, working_text=body.working,
                seconds_spent=body.seconds_spent))
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if body.cohort is not None:
            try:
                cohorts.record(t.id, body.cohort, result.question.skill, result.verdict,
                               result.misconception)
            except ValueError as exc:
                raise HTTPException(status_code=422, detail=str(exc)) from exc
        data = result.model_dump(exclude={"engine", "profile"})
        if data.get("doubt_solver"):
            data["doubt_solver"]["url"] = t.handoff_url
        return data

    @app.get("/v1/cohorts/{cohort}/insights")
    def cohort_insights(cohort: str, x_api_key: str | None = Header(default=None)) -> dict:
        """What this class gets wrong most, by misconception and stage, with a class drill."""
        t = tenant_for(x_api_key)
        report = cohorts.insights(t.id, cohort)
        if report is None:
            raise HTTPException(status_code=404, detail="no checks recorded for this cohort")
        return report

    return app


_tenants_file = os.environ.get("TENANTS_FILE")
app = create_app(load_tenants(_tenants_file)) if _tenants_file else None
