"""Regression: one scripted student journey gives the same answers on SQLite and on PostgreSQL.

The Postgres path runs the same SQLite-flavoured SQL through sqlcompat.py. Per-query unit tests exist
(tests/test_sqlcompat.py, tests/test_postgres.py) and the whole suite can run on Postgres; this test
compares the two engines side by side on one journey, so a translation that returns a different value
(an integer that became a float, a NULL ordering, a date cut-off, a boolean) shows up as a diff of the
API answers instead of a passing test on each engine. Ids and timestamps are normalised away.

Skipped unless PREPZY_TEST_POSTGRES_URL is set (CI job `postgres`).
"""

import json
import os
import re
import uuid

import pytest
from reg_helpers import make_client, practice_serve

from prepzy_check.db import Store

pytestmark = [pytest.mark.regression,
              pytest.mark.skipif(not os.environ.get("PREPZY_TEST_POSTGRES_URL"),
                                 reason="set PREPZY_TEST_POSTGRES_URL to compare SQLite and Postgres")]

CART = "sat_math"
SCRIPT = [("sat-alg-001", "C"), ("sat-alg-001", "B"), ("sat-psd-001", "A"), ("sat-alg-002", "B"),
          ("sat-adv-001", "A"), ("sat-geo-001", "D")]

_TS = re.compile(r"\d{4}-\d{2}-\d{2}[ T]\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?")
_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_TOKEN = re.compile(r"(?<![A-Za-z0-9_-])(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Za-z])[A-Za-z0-9_-]{12,}(?![A-Za-z0-9_-])")
VOLATILE_KEYS = {"seconds", "duration_ms", "elapsed", "token", "refresh_token", "expires_in", "expires",
                 "time_left", "attempt_id", "check_id", "created", "updated", "last_used", "last_seen",
                 "issued", "issued_at", "expires_at"}
ID_KEYS = {"id", "session_id", "session", "sid", "thread", "thread_id", "ref", "token_hash", "family"}
ITEM_PREFIXES = ("sat-", "gre-", "act-", "lsat-", "gmat-", "ielts-", "toefl-")


def normalise(obj, student: str):
    if isinstance(obj, dict):
        return {k: ("<v>" if k in VOLATILE_KEYS else
                    "<id>" if k in ID_KEYS and isinstance(v, str) and not v.startswith(ITEM_PREFIXES) else
                    normalise(v, student)) for k, v in sorted(obj.items())}
    if isinstance(obj, list):
        return [normalise(v, student) for v in obj]
    if isinstance(obj, float):
        return round(obj, 6)
    if isinstance(obj, str):
        s = obj.replace(student, "<student>")
        s = _TS.sub("<ts>", s)
        s = _DATE.sub("<date>", s)
        s = _TOKEN.sub(lambda m: m.group(0) if m.group(0).startswith(ITEM_PREFIXES) else "<id>", s)
        return s
    return obj


def run_journey(client) -> dict:
    out: dict = {}
    r = client.post("/v1/auth/signup", json={"email": "parity@example.test", "password": "longpass1",
                                             "country": "US", "exam": CART, "birth_year": 1995})
    assert r.status_code == 200, r.text
    student, h = r.json()["student_id"], {"Authorization": "Bearer " + r.json()["token"]}
    out["checks"] = [client.post("/v1/check", headers=h, json={
        "cartridge": CART, "question_id": "sat-psd-001", "working": w}).json()
        for w in ("20% of 40 = 8\n40 + 8 = 48\nAnswer: B", "0.2 * 40 = 8\n40 - 8 = 32\nAnswer: A")]
    answers = []
    for item_id, response in SCRIPT:
        sid, served = practice_serve(client, h, CART, item_id)
        a = client.post(f"/v1/practice/sessions/{sid}/answer", headers=h,
                        json={"item_id": item_id, "response": response, "seconds": 30})
        assert a.status_code == 200, a.text
        answers.append({"served": served["id"], "answer": a.json(),
                        "summary": client.get(f"/v1/practice/sessions/{sid}/summary", headers=h).json()})
    out["answers"] = answers
    out["mistakes"] = client.get("/v1/learning/mistakes", params={"cartridge": CART}, headers=h).json()
    for path, params in (("/v1/mastery", {"cartridge": CART}), ("/v1/dashboard", {"cartridge": CART}),
                         ("/v1/progress", {"cartridge": CART}), ("/v1/memory", {}), ("/v1/billing/entitlement", {}),
                         ("/v1/notifications", {"cartridge": CART}), ("/v1/me", {})):
        r = client.get(path, params=params, headers=h)
        out[path] = {"status": r.status_code, "body": r.json() if r.status_code == 200 else None}
    export = json.loads(client.get("/v1/me/export", headers=h).text)
    # every stored row of the student, on both engines (row order is not part of the contract)
    out = normalise(out, student)
    out["export"] = {t: sorted((normalise(r, student) for r in rows), key=lambda r: json.dumps(r, sort_keys=True))
                     for t, rows in export["tables"].items()}
    return out


def _diff(a, b, path="$"):
    if type(a) is not type(b):
        return [f"{path}: {type(a).__name__} {a!r:.80} != {type(b).__name__} {b!r:.80}"]
    if isinstance(a, dict):
        out = []
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{path}.{k}: only on {'sqlite' if k in a else 'postgres'}")
            else:
                out += _diff(a[k], b[k], f"{path}.{k}")
        return out
    if isinstance(a, list):
        if len(a) != len(b):
            return [f"{path}: length {len(a)} != {len(b)}"]
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in _diff(x, y, f"{path}[{i}]")]
    return [] if a == b else [f"{path}: {a!r:.80} != {b!r:.80}"]


def test_scripted_journey_is_identical_on_sqlite_and_postgres(tmp_path, monkeypatch):
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    lite = Store(str(tmp_path / "parity.db"))
    pg = Store(url=os.environ["PREPZY_TEST_POSTGRES_URL"], schema=f"parity_{uuid.uuid4().hex[:12]}")
    assert lite.dialect == "sqlite" and pg.dialect == "postgres"
    try:
        a = run_journey(make_client(tmp_path, lite, name="lite"))
        b = run_journey(make_client(tmp_path, pg, name="pg"))
    finally:
        from prepzy_check.db import _pg_shutdown
        pg._b._finalizer.detach()
        _pg_shutdown(pg._b.conn, pg._b.schema, pg._b.url)
    assert a["answers"][0]["answer"]["correct"] is False and a["answers"][1]["answer"]["correct"] is True
    assert [p for p in ("/v1/mastery", "/v1/dashboard", "/v1/memory", "/v1/billing/entitlement", "/v1/me")
            if a[p]["status"] != 200] == []
    assert a["mistakes"]["mistakes"] and len(a["export"]["attempts"]) >= len(SCRIPT)
    problems = _diff(a, b)
    assert not problems, "\n".join(problems[:40])
