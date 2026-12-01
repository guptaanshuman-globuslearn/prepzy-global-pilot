"""GET /v1/cms/ai/jobs lists the draft revisions each generation job created (`revisions`), so the CMS can
link a job to its drafts; `created` stays the count (docs/48 section 9). A job whose stored detail is
unreadable has an empty list (never a 500)."""
from __future__ import annotations

from test_v19_ai_config import _gen_item, _generate, _route, clean_env, world  # noqa: F401 (fixtures)


def test_jobs_list_the_revisions_each_job_created(world):
    world.factory.payload = {"items": [_gen_item(), _gen_item(5, 3), _gen_item(6, 2, valid=False)]}
    _route(world)
    out = _generate(world, count=3).json()
    assert len(out["created"]) == 2
    other = _generate(world, count=1).json()                 # a second job, whose stored detail is then damaged
    assert len(other["created"]) == 1
    with world.store.tx() as c:
        c.execute("UPDATE ai_generation_jobs SET detail_json='not json' WHERE id=?", (other["job_id"],))
    jobs = {j["id"]: j for j in world.get("/v1/cms/ai/jobs", headers=world.approver[1]).json()["jobs"]}
    job = jobs[out["job_id"]]
    assert job["revisions"] == out["created"] and job["created"] == 2 and job["rejected"] == 1
    assert jobs[other["job_id"]]["revisions"] == [] and jobs[other["job_id"]]["created"] == 1
    for rid in job["revisions"]:
        rev = world.get(f"/v1/cms/revisions/{rid}", headers=world.approver[1]).json()["revision"]
        assert rev["state"] == "draft"
