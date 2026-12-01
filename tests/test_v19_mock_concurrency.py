"""Mock exams: no lost update when two workers (two database connections, two Mocks instances, as with
several app containers on one database) answer the same exam at the same moment. Regression for the
in-process-only lock (external review, v0.18). Runs on SQLite (two connections to one file) and, when
PREPZY_TEST_POSTGRES_URL is set, on PostgreSQL (two connections to one schema)."""

import os
import random
import threading
import uuid
from pathlib import Path

import pytest

from prepzy_check import mocks as M
from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from prepzy_check.mocks import Mocks
from prepzy_check.practice import Practice

CARTS = load_all(Path(__file__).resolve().parents[1] / "cartridges", include_unserved=True)
CID = "sat_math"                                   # non-sequential: any question can be answered


def _two_stores(tmp_path):
    pg = (os.environ.get("PREPZY_TEST_POSTGRES_URL") or "").strip()
    if pg:
        schema = "conc_" + uuid.uuid4().hex[:10]
        return Store(url=pg, schema=schema), Store(url=pg, schema=schema)
    path = str(tmp_path / "shared.db")
    return Store(path), Store(path)


def _workers(tmp_path):
    a, b = _two_stores(tmp_path)
    return Mocks(a, CARTS, Practice(a, CARTS)), Mocks(b, CARTS, Practice(b, CARTS))


def test_two_workers_answering_one_exam_lose_nothing(tmp_path):
    m1, m2 = _workers(tmp_path)
    view = m1.create_mock("stu", CID, rng=random.Random(3))
    mid, ids = view["id"], list(view["section"]["all_ids"])
    assert view["section"]["nav"] != "sequential" and len(ids) >= 12
    for burst in range(6):                         # 6 bursts of two simultaneous answers
        q1, q2 = ids[2 * burst], ids[2 * burst + 1]
        gate = threading.Barrier(2)
        errors = []

        def go(worker, qid, gate=gate, errors=errors):
            try:
                gate.wait()
                worker.answer("stu", mid, qid, "A")
            except Exception as exc:               # pragma: no cover - reported below
                errors.append(exc)
        t = [threading.Thread(target=go, args=(m1, q1)), threading.Thread(target=go, args=(m2, q2))]
        [x.start() for x in t]
        [x.join() for x in t]
        assert not errors, errors
    answers = m2.view("stu", mid)["section"]["answers"]
    assert set(ids[:12]) <= set(answers), sorted(set(ids[:12]) - set(answers))
    assert m1.db.one("SELECT COUNT(*) AS n FROM mock_locks")["n"] == 0      # every claim released


def test_a_stale_claim_from_a_crashed_worker_is_taken_over(tmp_path, monkeypatch):
    m1, m2 = _workers(tmp_path)
    view = m1.create_mock("stu", CID, rng=random.Random(3))
    mid, qid = view["id"], view["section"]["all_ids"][0]
    with m1.db.tx() as c:                          # a worker died holding the claim, lease already over
        c.execute("INSERT INTO mock_locks(mock_id, owner, expires) VALUES (?,?,?)", (mid, "dead", 1.0))
    assert qid in m2.answer("stu", mid, qid, "A")["section"]["answers"]


def test_a_live_claim_makes_the_other_worker_wait_then_refuse(tmp_path, monkeypatch):
    import time
    m1, m2 = _workers(tmp_path)
    view = m1.create_mock("stu", CID, rng=random.Random(3))
    mid, qid = view["id"], view["section"]["all_ids"][0]
    with m1.db.tx() as c:
        c.execute("INSERT INTO mock_locks(mock_id, owner, expires) VALUES (?,?,?)",
                  (mid, "other", time.time() + 60))
    monkeypatch.setattr(M, "LOCK_WAIT_SECONDS", 0.2)
    with pytest.raises(M.MockError, match="busy"):
        m2.answer("stu", mid, qid, "A")
