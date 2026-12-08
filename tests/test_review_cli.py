"""v0.13 review CLI for AQuA-RAT: code re-verifies, humans need an explicit flag, never serves review/."""

import hashlib
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from prepzy_check import review as rv
from prepzy_check import tools
from prepzy_check.cartridge import load_all
from prepzy_check.practice import grade

ROOT = Path(__file__).resolve().parents[1]
VERIFIED = "gre-quant-aqua-00457"          # What is 60% of 30% of 1400 grams? -> 252 (C)
VERIFIED_PCT = "gre-quant-aqua-00296"      # 120 reduced to 96 -> 20% (C)
WRONG_KEY = "gre-quant-aqua-00400"         # Find 25/12*5 -> 10.4167, but keyed 0.4167
HUMAN_ONLY = "gre-quant-aqua-00239"        # no solver: a pennies word problem
ROW0 = "gre-quant-aqua-00000"              # rationale is self-consistent but solves the wrong problem


@pytest.fixture()
def work(tmp_path):
    dst = tmp_path / "cartridges"
    (dst / "gre_quant").mkdir(parents=True)
    src = ROOT / "cartridges" / "gre_quant"
    shutil.copy(src / "cartridge.json", dst / "gre_quant" / "cartridge.json")
    shutil.copy(src / "questions.jsonl", dst / "gre_quant" / "questions.jsonl")
    (dst / "gre_quant" / "review").mkdir()
    queue = rows(src / "review" / "aqua_rat.jsonl")
    # v0.14: items already approved for real (code-verified) live in imported/; put them back as drafts
    # so each test still starts from the full 500-row queue the CLI was designed against
    done = src / "imported" / "aqua_rat.jsonl"
    # v0.22.1: the app's auto-review approved or rejected more of them; put the rejected ones back as drafts too
    gone = src / "review" / "rejected.jsonl"
    for r in (rows(gone) if gone.exists() else []):
        queue.append({k: v for k, v in r.items() if k != "rejection"} | {"review_status": "draft"})
    for r in (rows(done) if done.exists() else []):
        prov = {k: v for k, v in r["provenance"].items()
                if k not in {"verified_by", "reviewer", "reviewed_at", "verification", "translation"}}
        queue.append({"id": r["id"], "question": r["question"], "choices": r["choices"], "answer": r["answer"],
                      "review_status": "draft", "provenance": prov})
    queue.sort(key=lambda r: r["id"])
    (dst / "gre_quant" / "review" / "aqua_rat.jsonl").write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in queue), encoding="utf-8")
    return dst


def cli(work, *argv):
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = tools.main(["review", "--exam", "gre_quant", "--cartridges", str(work),
                           "--reviewer", "tester", *argv])
    return code, buf.getvalue()


def snapshot(work):
    return {str(p.relative_to(work)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(work.rglob("*")) if p.is_file()}


def rows(path):
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]


def item(work, item_id):
    return next(r for r in rows(work / "gre_quant/review/aqua_rat.jsonl") if r["id"] == item_id)


# ---------------------------------------------------------------- verification by code
def test_code_verifies_only_what_it_solves_and_never_trusts_the_rationale(work):
    ok = rv.verify_item(item(work, VERIFIED))
    assert ok.status == "verified" and ok.computed == "252" and ok.skill == "fractions_percents"
    assert rv.verify_item(item(work, VERIFIED_PCT)).status == "verified"
    bad = rv.verify_item(item(work, WRONG_KEY))
    assert bad.status == "contradicted" and bad.computed == "10.4167"
    assert rv.verify_item(item(work, HUMAN_ONLY)).status == "unverifiable"
    # the rationale of row 0 is arithmetically self-consistent yet answers the wrong question;
    # because verification ignores rationales, code must not call it verified
    assert rv.verify_item(item(work, ROW0)).status == "unverifiable"
    # change the key on a solvable row: now contradicted
    t = item(work, VERIFIED)
    t["answer"] = {"choice": "A"}
    assert rv.verify_item(t).status == "contradicted"
    # a key that matches while another option has the same value is ambiguous, not verified
    t = item(work, VERIFIED)
    t["choices"]["A"] = "252"
    assert rv.verify_item(t).status == "unverifiable"


def test_queue_coverage_is_reported_honestly(work):
    counts = {}
    for r in rv.ReviewQueue(work, "gre_quant").listing():
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    assert counts["verified"] >= 6 and counts["contradicted"] >= 1
    assert counts["unverifiable"] > 400                   # most crowd items need a human
    assert sum(counts.values()) == 500


def test_option_values_and_solvers_are_strict():
    assert rv.option_value("Rs.4,270") == (4270, 0)
    assert rv.option_value("50.05%") == (rv.Fraction(1001, 20), 2)
    assert rv.option_value("A)59") == (59, 0)
    for text in ("12000,20000", "4 1/3 km/h", "None of these", "-5 and 3", "2: π", "9 2 0 0"):
        assert rv.option_value(text) is None
    mk = lambda q, key, choices: {"question": q, "answer": {"choice": key},   # noqa: E731
                                  "choices": dict(zip("ABCDE", choices))}
    assert rv.verify_item(mk("What is 20% of 50?", "A", ["10", "20", "30", "40", "50"])).status \
        == "verified"
    assert rv.verify_item(mk("Find 2 + 2 * 3", "B", ["10", "8", "12", "7", "9"])).status == "verified"
    assert rv.verify_item(mk("What is 7 / 0 ?", "A", ["1", "2", "3", "4", "5"])).status \
        == "unverifiable"                                   # division by zero never solves
    assert rv.verify_item(mk("What is __import__('os') ?", "A", ["1", "2", "3", "4", "5"])).status \
        == "unverifiable"


# ---------------------------------------------------------------- approve
def test_approving_a_code_verified_item_moves_it_and_records_the_decision(work):
    before = len(load_all(work, include_unserved=True)["gre_quant"].questions)
    assert VERIFIED not in load_all(work, include_unserved=True)["gre_quant"].questions     # review/ is never served
    code, out = cli(work, "--approve", VERIFIED)
    assert code == 0 and "verified by code" in out
    imported = rows(work / "gre_quant/imported/aqua_rat.jsonl")
    assert [r["id"] for r in imported] == [VERIFIED]
    r = imported[0]
    assert r["review_status"] == "approved" and r["skill"] == "fractions_percents"
    assert r["provenance"]["verified_by"] == "code" and r["provenance"]["reviewer"] == "tester"
    assert r["provenance"]["reviewed_at"].endswith("Z") and "human_verified" not in r["provenance"]
    assert r["answer"] == {"choice": "C"} and r["solution"][-1] == "Answer: C"
    assert r["difficulty"] in ("easy", "medium", "hard")            # relevelled like imports
    assert VERIFIED not in {x["id"] for x in rows(work / "gre_quant/review/aqua_rat.jsonl")}
    log = rows(work / "gre_quant/review/decisions.jsonl")
    assert len(log) == 1 and log[0]["decision"] == "approved" and log[0]["method"] == "code"
    served = load_all(work, include_unserved=True)["gre_quant"]
    assert len(served.questions) == before + 1
    q = served.questions[VERIFIED]
    assert grade(q, "C").correct and not grade(q, "A").correct


def test_only_approved_items_are_ever_served(work):
    cli(work, "--approve", VERIFIED)
    cli(work, "--reject", WRONG_KEY, "--reason", "the key is wrong")
    served = set(load_all(work, include_unserved=True)["gre_quant"].questions)
    assert VERIFIED in served
    assert not any("-aqua-" in i for i in served if i != VERIFIED)
    # a hand-edited approved row left in review/ is still not served: the loader ignores review/
    planted = item(work, HUMAN_ONLY)
    planted["review_status"] = "approved"
    with open(work / "gre_quant/review/aqua_rat.jsonl", "a") as f:
        f.write(json.dumps(planted) + "\n")
    assert HUMAN_ONLY not in load_all(work, include_unserved=True)["gre_quant"].questions


def test_unverifiable_item_needs_the_human_flag_and_is_tagged(work):
    snap = snapshot(work)
    code, out = cli(work, "--approve", HUMAN_ONLY, "--skill", "word_problems_arithmetic")
    assert code == 1 and "--human-verified" in out and snapshot(work) == snap
    code, out = cli(work, "--approve", HUMAN_ONLY, "--human-verified")        # no skill given
    assert code == 1 and "skill" in out and snapshot(work) == snap
    code, out = cli(work, "--approve", HUMAN_ONLY, "--human-verified", "--skill", "no_such_skill")
    assert code == 1 and snapshot(work) == snap
    code, out = cli(work, "--approve", HUMAN_ONLY, "--human-verified",
                    "--skill", "word_problems_arithmetic")
    assert code == 0 and "verified by human" in out
    r = rows(work / "gre_quant/imported/aqua_rat.jsonl")[0]
    assert r["provenance"]["verified_by"] == "human" and r["provenance"]["human_verified"] is True
    assert r["provenance"]["verification"]["status"] == "unverifiable"
    assert rows(work / "gre_quant/review/decisions.jsonl")[0]["method"] == "human"
    assert HUMAN_ONLY in load_all(work, include_unserved=True)["gre_quant"].questions


def test_a_human_flag_cannot_override_a_contradiction_by_code(work):
    snap = snapshot(work)
    for extra in ([], ["--human-verified"], ["--human-verified", "--skill", "fractions_percents"]):
        code, out = cli(work, "--approve", WRONG_KEY, *extra)
        assert code == 1 and "REFUSED" in out and "10.4167" in out
    assert snapshot(work) == snap


def test_approval_fails_closed_on_duplicates_unknown_ids_and_no_reviewer(work, monkeypatch):
    # duplicate of a question that is already served
    served = next(iter(load_all(work, include_unserved=True)["gre_quant"].questions.values()))
    q = item(work, VERIFIED)
    q["id"], q["question"] = "gre-quant-aqua-dup", served.question
    # make it verifiable so the duplicate check is what refuses it
    q["question"] = served.question
    path = work / "gre_quant/review/aqua_rat.jsonl"
    with open(path, "a") as f:
        f.write(json.dumps(q) + "\n")
    code, out = cli(work, "--approve", "gre-quant-aqua-dup", "--human-verified", "--skill",
                    "word_problems_arithmetic")
    assert code == 1 and "identical question" in out
    assert cli(work, "--approve", "gre-quant-aqua-99999")[0] == 1
    monkeypatch.delenv("PREPZY_REVIEWER", raising=False)
    monkeypatch.setattr(rv.getpass, "getuser", lambda: (_ for _ in ()).throw(OSError("no user")))
    code = tools.main(["review", "--exam", "gre_quant", "--cartridges", str(work),
                       "--approve", VERIFIED])
    assert code == 1 and not (work / "gre_quant/imported").exists()


# ---------------------------------------------------------------- reject
def test_reject_needs_a_reason_and_keeps_the_item_out_of_service(work):
    snap = snapshot(work)
    assert cli(work, "--reject", WRONG_KEY)[0] == 1 and snapshot(work) == snap
    assert cli(work, "--reject", WRONG_KEY, "--reason", "  ")[0] == 1
    code, out = cli(work, "--reject", WRONG_KEY, "--reason", "keyed 0.4167, true value 10.4167")
    assert code == 0
    rej = rows(work / "gre_quant/review/rejected.jsonl")
    assert rej[0]["id"] == WRONG_KEY and rej[0]["review_status"] == "rejected"
    assert rej[0]["rejection"]["reviewer"] == "tester" and rej[0]["rejection"]["at"].endswith("Z")
    log = rows(work / "gre_quant/review/decisions.jsonl")
    assert log[0]["decision"] == "rejected" and "10.4167" in log[0]["reason"]
    assert WRONG_KEY not in {r["id"] for r in rows(work / "gre_quant/review/aqua_rat.jsonl")}
    assert WRONG_KEY not in load_all(work, include_unserved=True)["gre_quant"].questions
    # decisions are never flipped
    assert cli(work, "--approve", WRONG_KEY, "--human-verified", "--skill", "averages")[0] == 1
    cli(work, "--approve", VERIFIED)
    assert cli(work, "--reject", VERIFIED, "--reason", "changed my mind")[0] == 1


# ---------------------------------------------------------------- idempotence
def test_repeating_a_decision_changes_nothing(work):
    cli(work, "--approve", VERIFIED)
    cli(work, "--reject", WRONG_KEY, "--reason", "wrong key")
    snap = snapshot(work)
    for argv in (["--approve", VERIFIED], ["--reject", WRONG_KEY, "--reason", "wrong key"]):
        code, out = cli(work, *argv)
        assert code == 0 and "no change" in out
    assert snapshot(work) == snap


def test_an_interrupted_approval_completes_without_duplicates(work):
    queued_copy = item(work, VERIFIED)
    cli(work, "--approve", VERIFIED)
    # simulate a crash after the import but before the queue clean-up and the log
    path = work / "gre_quant/review/aqua_rat.jsonl"
    with open(path, "a") as f:
        f.write(json.dumps(queued_copy) + "\n")
    (work / "gre_quant/review/decisions.jsonl").unlink()
    code, out = cli(work, "--approve", VERIFIED)
    assert code == 0 and "clean-up completed" in out
    assert [r["id"] for r in rows(work / "gre_quant/imported/aqua_rat.jsonl")] == [VERIFIED]
    assert VERIFIED not in {r["id"] for r in rows(path)}
    assert len(rows(work / "gre_quant/review/decisions.jsonl")) == 1


# ---------------------------------------------------------------- list and wiring
def test_list_shows_code_verdicts_and_counts_and_changes_nothing(work):
    snap = snapshot(work)
    code, out = cli(work, "--list")
    assert code == 0 and snapshot(work) == snap
    assert f"{VERIFIED}  [CODE-VERIFIED]" in out
    assert f"{WRONG_KEY}  [KEY CONTRADICTED BY CODE]" in out
    assert "500 pending" in out and "0 approved, 0 rejected" in out
    code, out = cli(work)                                   # no action means list
    assert code == 0 and "500 pending" in out


def test_conflicting_actions_and_unknown_exam_are_refused(work):
    assert cli(work, "--approve", VERIFIED, "--reject", WRONG_KEY, "--reason", "x")[0] == 1
    assert cli(work, "--list", "--approve", VERIFIED)[0] == 1
    assert tools.main(["review", "--cartridges", str(work), "--list"]) == 1
    assert tools.main(["review", "--exam", "nope", "--cartridges", str(work), "--list"]) == 1


def test_the_real_queue_is_untouched_by_these_tests():
    # v0.14: some items were approved (code-verified); v0.22.1: the app's auto-review decided more. Every one of
    # the 500 rows is pending, approved by code, or rejected by code, and the log matches the files.
    rows_ = rows(ROOT / "cartridges/gre_quant/review/aqua_rat.jsonl")
    done = rows(ROOT / "cartridges/gre_quant/imported/aqua_rat.jsonl")
    gone_path = ROOT / "cartridges/gre_quant/review/rejected.jsonl"
    gone = rows(gone_path) if gone_path.exists() else []
    assert len(rows_) + len(done) + len(gone) == 500
    assert all(r["review_status"] == "draft" for r in rows_)
    assert all(r["provenance"]["verified_by"] == "code" for r in done)
    assert not any(r["provenance"].get("human_verified") for r in done)
    log = rows(ROOT / "cartridges/gre_quant/review/decisions.jsonl")
    latest = {d["id"]: d["decision"] for d in log}          # the last decision per item (append-only log)
    assert {i for i, d in latest.items() if d == "approved"} == {r["id"] for r in done}
    assert {i for i, d in latest.items() if d == "rejected"} == {r["id"] for r in gone}
    # withdrawn by a re-audit under newer gates: back in the queue as drafts, never served
    assert {i for i, d in latest.items() if d == "withdrawn"} <= {r["id"] for r in rows_}


def test_module_entry_point_works_end_to_end(work):
    env = {"PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin", "PREPZY_REVIEWER": "ci"}
    cmd = [sys.executable, "-m", "prepzy_check.tools", "review", "--exam", "gre_quant",
           "--cartridges", str(work)]
    r = subprocess.run([*cmd, "--approve", VERIFIED_PCT, "--skill", "percent_change"],
                       capture_output=True, text=True, env=env, cwd=ROOT)
    assert r.returncode == 0 and "approved" in r.stdout, r.stderr
    assert rows(work / "gre_quant/imported/aqua_rat.jsonl")[0]["provenance"]["reviewer"] == "ci"
    assert VERIFIED_PCT in load_all(work, include_unserved=True)["gre_quant"].questions
