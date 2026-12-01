"""The v0.14 AQuA-RAT verdict file stays consistent with the review queues and the review CLI."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERDICTS = ROOT / "content" / "qa" / "aqua_verdicts_v014.jsonl"


def _rows():
    return [json.loads(x) for x in VERDICTS.read_text(encoding="utf-8").splitlines() if x.strip()]


def test_every_aqua_row_has_exactly_one_verdict():
    rows = _rows()
    for exam in ("gre_quant", "gmat_quant"):
        ids = [r["id"] for r in rows if r["exam"] == exam]
        assert len(ids) == len(set(ids)) == 500
    assert {r["matches_key"] for r in rows} <= {True, False, "unsure"}


def test_every_approved_item_agrees_with_the_independent_verdict():
    rows = _rows()
    for exam in ("gre_quant", "gmat_quant"):
        imported = ROOT / "cartridges" / exam / "imported" / "aqua_rat.jsonl"
        approved = {json.loads(x)["id"] for x in imported.read_text(encoding="utf-8").splitlines() if x.strip()}
        marked = {r["id"] for r in rows if r["exam"] == exam and r["queue_state"] == "approved"}
        # v0.14 approvals stay approved; v0.22.1's automatic review (code verification, docs/58) approved more.
        # Every served item must agree with the independent v0.14 verdict: the key is correct.
        assert marked <= approved
        verdict = {r["id"]: r for r in rows if r["exam"] == exam}
        assert all(verdict[i]["matches_key"] is True for i in approved)
        assert all(verdict[i]["confidence"] == "high" for i in marked)


def test_no_verdict_agrees_with_a_key_the_review_cli_contradicts():
    from prepzy_check.review import verify_item
    by_id = {r["id"]: r for r in _rows()}
    queue = ROOT / "cartridges" / "gre_quant" / "review" / "aqua_rat.jsonl"
    for line in queue.read_text(encoding="utf-8").splitlines():
        item = json.loads(line)
        if verify_item(item).status == "contradicted":
            v = by_id[item["id"]]
            assert v["matches_key"] is not True or v["confidence"] != "high", item["id"]
