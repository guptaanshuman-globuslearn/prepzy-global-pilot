"""v0.8 B2B: class insights for teachers, tenant-scoped, no identities, small counts hidden."""

from fastapi.testclient import TestClient

from whitelabel.verify_api import Tenant, create_app, hash_key

JACKET_WRONG = "20% of 40 = 8\n40 + 8 = 48\nAnswer: B"


def test_cohort_insights_are_scoped_private_and_actionable():
    a = Tenant("a", "A", hash_key("ka"), ["sat_math"])
    b = Tenant("b", "B", hash_key("kb"), ["sat_math"])
    c = TestClient(create_app([a, b]))
    body = {"cartridge": "sat_math", "question_id": "sat-psd-001", "working": JACKET_WRONG,
            "cohort": "batch-7"}
    for _ in range(2):
        c.post("/v1/check", json=body, headers={"X-API-Key": "ka"})
    r = c.get("/v1/cohorts/batch-7/insights", headers={"X-API-Key": "ka"}).json()
    assert r["checks"] == 2 and r["reteach_first"] == []            # 2 < K_MIN: suppressed
    c.post("/v1/check", json=body, headers={"X-API-Key": "ka"})
    r = c.get("/v1/cohorts/batch-7/insights", headers={"X-API-Key": "ka"}).json()
    top = r["reteach_first"][0]
    assert top["misconception"] == "pct.wrong_base" and top["class_drill"]
    # another tenant cannot see it; names are refused as cohort labels
    assert c.get("/v1/cohorts/batch-7/insights", headers={"X-API-Key": "kb"}).status_code == 404
    bad = dict(body, cohort="Priya Sharma")
    assert c.post("/v1/check", json=bad, headers={"X-API-Key": "ka"}).status_code == 422
