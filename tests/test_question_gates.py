"""Question gates (backlog 3.1, 3.2, 8): an audit that reports and never changes what is served."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from prepzy_check import qc_proof as P
from prepzy_check import question_gates as Q
from prepzy_check.cartridge import Question, Trap
from prepzy_check.serve_gate import QC_CHOICES

pytestmark = pytest.mark.fast
ROOT = Path(__file__).resolve().parent.parent


def item(**kw) -> Question:
    base = dict(id="t-1", exam="GRE", content_area="Algebra", skill="linear_equations", answer_format="numeric_entry",
                question="If 3x - 7 = 20, what is the value of x?", answer={"value": "9"},
                solution=("3x - 7 = 20", "3x = 27", "x = 9", "Answer: 9"), givens=("3*x - 7 = 20",),
                key_values={"x": 9.0}, difficulty="easy")
    base.update(kw)
    return Question(**base)


def trap(answer, misconception=None, why="added 7 instead of subtracting"):
    return Trap(answer=answer, error_type="slip", why=why, corrected_step="subtract", misconception=misconception)


# ------------------------------------------------------------------ gate 1
def test_gate1_two_routes_agree_on_the_key():
    assert Q.gate1(item())[0] == Q.PASS


def test_gate1_flags_a_wrong_key_that_route_b_does_not_find():
    q = item(answer={"value": "13/3"}, key_values={"x": 13 / 3})
    assert Q.gate1(q)[0] == Q.FLAG


def test_gate1_qc_sampling_contradicts_a_wrong_letter():
    cert = P.make_certificate(["x"], {}, ["x > 0"], "x**2", "x", "values", [{"x": "2"}, {"x": "1/2"}])
    good = item(answer_format="quantitative_comparison", choices=dict(QC_CHOICES), answer={"choice": "D"},
                key_check=cert, givens=(), key_values={})
    assert Q.gate1(good)[0] == Q.PASS
    bad = item(answer_format="quantitative_comparison", choices=dict(QC_CHOICES), answer={"choice": "A"},
               key_check=cert, givens=(), key_values={})
    assert Q.gate1(bad)[0] == Q.FLAG


# ------------------------------------------------------------------ section 3.2: QC "cannot be determined"
def test_qc_d_needs_two_substitutions_with_different_outcomes():
    two = P.make_certificate(["x"], {}, ["x > 0"], "x**2", "x", "values", [{"x": "2"}, {"x": "1/2"}])
    same = P.make_certificate(["x"], {}, ["x > 0"], "x**2", "x", "values", [{"x": "2"}, {"x": "3"}])
    mk = lambda c: item(answer_format="quantitative_comparison", choices=dict(QC_CHOICES), answer={"choice": "D"},  # noqa: E731
                        key_check=c, givens=(), key_values={})
    assert Q.qc_d_check(mk(two))["ok"] is True
    assert Q.qc_d_check(mk(same))["ok"] is False
    assert P.prove(same, "D")[0] is False          # and the serve gate's prover refuses it too
    assert Q.qc_d_check(item()) is None            # not a QC item


# ------------------------------------------------------------------ gate 3
def test_gate3_lists_options_with_no_error_path():
    q = item(answer_format="multiple_choice_one", choices={"A": "9", "B": "13/3", "C": "27", "D": "4", "E": "1"},
             answer={"choice": "A"}, traps=(trap("B", "lin.both_sides_sign"), trap("C")))
    status, d = Q.gate3(q)
    assert status == Q.FLAG
    assert d["paths"]["C"] == "described"
    assert d["no_path"] == ["D", "E"]


# ------------------------------------------------------------------ gate 4
def test_gate4_flags_equivalent_options():
    q = item(answer_format="multiple_choice_one", choices={"A": "0.5", "B": "1/2", "C": "2", "D": "3", "E": "4"},
             answer={"choice": "C"}, givens=(), key_values={})
    status, d = Q.gate4(q, None)
    assert status == Q.FLAG and d["equivalent_options"] == ["A=B"]


def test_gate4_numeric_entry_lists_accepted_forms():
    q = item(question="What is x if 4x = 2?", answer={"value": "1/2"}, givens=("4*x = 2",), key_values={"x": 0.5})
    status, d = Q.gate4(q, None)
    assert status == Q.PASS
    assert d["accepted_forms"] == {"1/2": True, "0.5": True}


def test_gate4_flags_a_wrong_option_that_also_satisfies_the_givens():
    q = item(answer_format="multiple_choice_one", question="If x^2 = 9, what is x?", givens=("x**2 = 9",),
             key_values={"x": 3.0}, choices={"A": "3", "B": "-3", "C": "9", "D": "0", "E": "1"}, answer={"choice": "A"})
    status, d = Q.gate4(q, Q.solve_givens(q))
    assert status == Q.FLAG and d["also_satisfies_givens"] == ["B"]


def test_gate4_multi_select_other_subsets_are_reported_unchecked():
    q = item(answer_format="multiple_choice_multi", choices={"A": "1", "B": "2", "C": "3"}, answer={"choices": ["A", "B"]},
             givens=(), key_values={})
    assert "other_subsets_unchecked" in Q.gate4(q, None)[1]["flags"]


def test_sat_grid_in_decimal_forms_are_listed():
    q = item(id="sat-x", exam="SAT", answer_format="student_produced_response", answer={"value": "2/3"},
             givens=(), key_values={})
    forms = Q.accepted_forms(q)
    assert forms[".6666"] and forms[".6667"] and forms["2/3"]


# ------------------------------------------------------------------ gate 5
def test_gate5_same_problem_with_new_names_and_numbers_is_a_copy():
    a = "A train leaves Dover at 3 pm travelling at 60 miles per hour. Maria waits 2 hours. How far has it gone?"
    b = "A train leaves Leeds at 5 pm travelling at 45 miles per hour. Ravi waits 4 hours. How far has it gone?"
    c = "A car leaves Leeds at 5 pm travelling at 45 miles per hour. Ravi waits 4 hours. How far has it gone?"
    assert Q.skeleton(a) == Q.skeleton(b) != Q.skeleton(c)


# ------------------------------------------------------------------ gate 6
def test_gate6_counts_adult_first_attempts_only():
    from prepzy_check.db import Store
    store = Store(":memory:")
    with store.tx() as c:
        for i in range(40):
            c.execute("INSERT INTO accounts(id, email, pw_hash, birth_year) VALUES (?,?,?,?)",
                      (f"a{i}", f"a{i}@example.test", "x", 1990))
            # first attempt right, a later retry wrong: only the first counts
            c.execute("INSERT INTO attempts(student, cartridge, item_id, correct, at) VALUES (?,?,?,?,?)",
                      (f"a{i}", "gre_quant", "t-1", 1, "2026-11-01 10:00:00"))
            c.execute("INSERT INTO attempts(student, cartridge, item_id, correct, at) VALUES (?,?,?,?,?)",
                      (f"a{i}", "gre_quant", "t-1", 0, "2026-11-02 10:00:00"))
        for i in range(40):                         # minors never count
            c.execute("INSERT INTO accounts(id, email, pw_hash, birth_year) VALUES (?,?,?,?)",
                      (f"m{i}", f"m{i}@example.test", "x", 2014))
            c.execute("INSERT INTO attempts(student, cartridge, item_id, correct) VALUES (?,?,?,?)",
                      (f"m{i}", "gre_quant", "t-1", 0))
        for i in range(10):                         # under 30 adults: not measured
            c.execute("INSERT INTO attempts(student, cartridge, item_id, correct) VALUES (?,?,?,?)",
                      (f"a{i}", "gre_quant", "t-2", 1))
    obs = Q.observed_difficulty(store, "gre_quant")
    assert obs == {"t-1": {"n": 40, "correct": 40, "rate": 1.0}}
    assert Q.gate6(item(difficulty="hard"), obs)[0] == Q.FLAG
    assert Q.gate6(item(difficulty="easy"), obs)[0] == Q.PASS
    assert Q.gate6(item(id="t-2"), obs)[0] == Q.NA
    assert Q.gate6(item(), None)[0] == Q.NA


# ------------------------------------------------------------------ gate 7
def test_gate7_gmat_quant_has_no_geometry_and_gre_qc_uses_the_four_statements():
    tri = item(answer_format="multiple_choice_one", question="In triangle ABC the angle at A is 40. Find angle B.",
               choices={k: str(i) for i, k in enumerate("ABCDE")}, answer={"choice": "A"})
    assert "geometry_in_gmat_quant" in Q.gate7(tri, "gmat_quant")[1]["flags"]
    cube = item(answer_format="multiple_choice_one", question="What is the least n so that 12n is a perfect cube?",
                choices={k: str(i) for i, k in enumerate("ABCDE")}, answer={"choice": "A"})
    assert Q.gate7(cube, "gmat_quant")[0] == Q.PASS
    # 1 Dec review: an area question that never says "area of" is still geometry
    area = item(answer_format="multiple_choice_one",
                question="A square tile has side length 2^x inches. If its new area is 2^24 square inches, what is x?",
                choices={k: str(i) for i, k in enumerate("ABCDE")}, answer={"choice": "A"})
    assert "geometry_in_gmat_quant" in Q.gate7(area, "gmat_quant")[1]["flags"]
    odd = dict(QC_CHOICES, D="It depends.")
    qc = item(answer_format="quantitative_comparison", choices=odd, answer={"choice": "A"})
    assert "qc_not_the_four_fixed_statements" in Q.gate7(qc, "gre_quant")[1]["flags"]


# ------------------------------------------------------------------ gate 8
def test_gate8_reports_words_against_the_cap():
    long = item(question=" ".join(["word"] * 80), difficulty="easy")
    assert Q.gate8(long, "gre_quant") == (Q.FLAG, {"words": 80, "cap": 60})
    assert Q.gate8(item(), "gre_quant")[0] == Q.PASS


# ------------------------------------------------------------------ gate 9
def test_gate9_flags_a_worked_line_the_checker_proves_wrong():
    status, d = Q.gate9(item(solution=("3x - 7 = 20", "3x = 13", "x = 9", "Answer: 9")))
    assert status == Q.FLAG and d["wrong"][0]["line"] == 2
    assert Q.gate9(item())[0] == Q.PASS


# ------------------------------------------------------------------ gate 10
def test_gate10_versions_content_and_reports_a_stale_plain_explanation(monkeypatch):
    from prepzy_check import plain_explanations as pe
    q = item(answer_format="multiple_choice_one", choices={"A": "9", "B": "13/3", "C": "27", "D": "4", "E": "1"},
             answer={"choice": "A"}, traps=(trap("B", "lin.both_sides_sign"),))
    rows = {"t-1": {"solution": ["3x = 27", "x = 9", "Answer: 9"], "traps": {"B": "You added 7: 3x = 13."}}}
    monkeypatch.setattr(pe, "_load", lambda root: rows)
    assert Q.gate10(q, "gre_quant")[0] == Q.PASS
    rekeyed = item(answer_format="multiple_choice_one", choices=q.choices, answer={"choice": "C"},
                   solution=("3x - 7 = 20", "3x = 27", "Answer: 27"), traps=q.traps)
    status, d = Q.gate10(rekeyed, "gre_quant")
    assert status == Q.FLAG and "plain_solution_falls_back" in d["flags"]
    assert Q.content_version(q) != Q.content_version(rekeyed)


def test_gate10_flags_misconception_ids_missing_from_the_library():
    q = item(traps=(trap("13/3", "no.such.misconception"),))
    assert "misconception_not_in_library" in Q.gate10(q, "gre_quant")[1]["flags"]


# ------------------------------------------------------------------ gate 2 (paid, never run here)
class _Fake:
    def __init__(self):
        self.calls = 0

    def complete_json(self, *, system, prompt, max_tokens=2000, images=None):
        from engine.providers.base import ModelResponse
        self.calls += 1
        return ModelResponse(payload={"answer": "9", "ambiguous": False})


def test_blind_solve_refuses_above_the_cap_and_compares_by_code():
    fake = _Fake()
    out = Q.blind_solve([item()] * 10, fake, cap_usd=0.001)
    assert out["run"] is False and fake.calls == 0
    out = Q.blind_solve([item(), item(id="t-2", answer={"value": "4"})], fake, cap_usd=1.0)
    assert out["run"] is True and fake.calls == 2 and out["disagree"] == ["t-2"]


def test_cli_help_states_the_blind_solve_cost(capsys):
    with pytest.raises(SystemExit):
        Q.main(["--help"])
    assert "per item" in capsys.readouterr().out


# ------------------------------------------------------------------ the committed report
def test_committed_reports_cover_the_three_open_exams_and_change_nothing():
    for cid in Q.OPEN:
        s = Q.load_summary(cid)
        assert s is not None and s["served_items"] > 0 and s["serving_changed"] is False
        assert set(s["gates"]) == set(Q.GATES)
        assert s["gates"]["g1_independent_key"]["flag"] == 0       # no key contradicted by the second route today
    gre = Q.load_summary("gre_quant")
    qc = gre["qc_cannot_be_determined"]
    assert qc["items"] > 0 and qc["two_different_substitutions"] == qc["items"]
    assert Q.load_summary("../etc") is None
    first = json.loads((ROOT / "reports/question_gates/gre_quant.flags.ndjson").read_text().splitlines()[0])
    assert {"id", "flags", "content_version"} <= set(first)


# ------------------------------------------------------------------ CMS page (staff, read-only, audited)
@pytest.fixture()
def cms_client(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from prepzy_check.api import create_app
    from prepzy_check.db import Store
    from prepzy_check.skill_profile import ProfileStore
    monkeypatch.setenv("PREPZY_AUTH_SECRET", "x" * 32)
    return TestClient(create_app(store=ProfileStore(tmp_path, b"0123456789abcdef-secret"),
                                 serve_web=False, db=Store(":memory:")))


def test_cms_question_gates_route_is_read_only_scoped_and_audited(cms_client):
    from cms_helpers import make_staff
    _, hd = make_staff(cms_client, "writer", exams=("gre_quant",))
    d = cms_client.get("/v1/cms/question-gates?cartridge=gre_quant", headers=hd).json()
    assert d["summary"]["served_items"] > 0 and d["flagged"] == []
    d = cms_client.get("/v1/cms/question-gates?cartridge=gre_quant&gate=g10_provenance", headers=hd).json()
    assert 0 < len(d["flagged"]) <= d["max_rows"]
    assert cms_client.get("/v1/cms/question-gates?cartridge=sat_math", headers=hd).status_code == 404   # out of scope
    assert cms_client.get("/v1/cms/question-gates?cartridge=gre_quant&gate=x", headers=hd).status_code == 422
    assert cms_client.get("/v1/cms/question-gates?cartridge=gre_quant").status_code == 401
    assert cms_client.post("/v1/cms/question-gates?cartridge=gre_quant", headers=hd).status_code in (403, 405)
    store = cms_client.app.state.cms.store
    assert store.one("SELECT COUNT(*) AS n FROM cms_audit WHERE action='question_gates.view'")["n"] == 2
    html = (ROOT / "web" / "cms.html").read_text(encoding="utf-8")
    assert "PAGES.gates=" in html and '"/v1/cms/question-gates"' in html
