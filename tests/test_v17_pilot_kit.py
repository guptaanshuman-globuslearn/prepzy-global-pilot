"""v0.17 institute pilot kit: roster import validation and the private class misconception dashboard."""

import json
from pathlib import Path

from prepzy_check.cartridge import load_all
from prepzy_check.db import Store
from whitelabel.class_dashboard import K_MIN, class_dashboard
from whitelabel.roster import MAX_ROWS, RosterBook, import_roster, parse_roster

CARTS = load_all(Path(__file__).resolve().parents[1] / "cartridges", include_unserved=True)
SKILL = next(iter(CARTS["sat_math"].skills))
MID = "pct.wrong_base"


def _errs(text, **kw):
    r = parse_roster(text, **kw)
    return [(e["row"], e["field"]) for e in r["errors"]]


# ------------------------------------------------------------------ roster
def test_valid_roster_and_ignored_columns_reported():
    csv_text = "student_ref,name,class,email\ns1,Asha Rao,batch-1,a@x.com\ns2,,batch-1,\ns3,,batch-2,\n"
    r = import_roster(RosterBook(), "t", csv_text)
    assert r["ok"] and r["rows"] == 3
    assert r["ignored_columns"] == ["email", "name"]
    assert "Asha" not in json.dumps(r) and "a@x.com" not in json.dumps(r)


def test_missing_header_blank_duplicate_and_bad_class_have_row_numbers():
    assert _errs("name\nx\n") == [(1, "student_ref")]
    assert (3, "student_ref") in _errs("student_ref,class\ns1,a\n,a\n", default_cohort=None)
    errs = parse_roster("student_ref,class\ns1,a\ns2,a\ns1,a\n")["errors"]
    assert errs == [{"row": 4, "field": "student_ref", "error": "duplicate of row 2"}]
    assert _errs("student_ref,class\ns1,Priya Sharma\n") == [(2, "class")]
    assert _errs("student_ref\ns1\n") == [(2, "class")]                    # no class, no default
    assert _errs("student_ref\ns1\n", default_cohort="b1") == []


def test_formula_injection_rejected_in_any_column_including_ignored():
    for bad in ("=1+1", "+cmd", "-2", "@SUM(A1)"):
        assert (2, "student_ref") in _errs(f"student_ref,class\n{bad},a\n")
        assert (2, "name") in _errs(f"student_ref,name,class\ns1,{bad},a\n")


def test_row_limit_and_ragged_rows():
    ok = "student_ref,class\n" + "".join(f"s{i},a\n" for i in range(MAX_ROWS))
    assert parse_roster(ok)["errors"] == []
    too_many = ok + "extra,a\n"
    e = parse_roster(too_many)["errors"]
    assert len(e) == 1 and "limit" in e[0]["error"]
    assert _errs("student_ref,class\ns1,a,zzz\n") == [(2, None)]


def test_dry_run_changes_nothing_and_apply_is_all_or_nothing(tmp_path):
    book = RosterBook(tmp_path / "r.json")
    csv1 = "student_ref,class\ns1,a\ns2,a\n"
    d = import_roster(book, "t", csv1, dry_run=True)
    assert d["summary"]["add"] == 2 and not d["applied"] and book.members("t", "a") == []
    import_roster(book, "t", csv1, dry_run=False)
    assert book.members("t", "a") == ["s1", "s2"]
    # invalid file applies nothing
    bad = import_roster(book, "t", "student_ref,class\ns3,a\n=x,a\n", dry_run=False)
    assert not bad["ok"] and not bad["applied"] and book.members("t", "a") == ["s1", "s2"]
    # merge moves; replace removes; tenants isolated
    m = import_roster(book, "t", "student_ref,class\ns1,b\ns9,b\n", dry_run=True)
    assert m["summary"] == {"add": 1, "move": 1, "unchanged": 0, "remove": 0}
    rp = import_roster(book, "t", "student_ref,class\ns1,a\n", mode="replace", dry_run=False)
    assert rp["summary"]["remove"] == 1 and book.members("t", "a") == ["s1"]
    assert book.members("other", "a") == []
    # persisted file holds refs and class codes only
    assert set(json.loads((tmp_path / "r.json").read_text())["t"]) == {"a"}
    assert RosterBook(tmp_path / "r.json").members("t", "a") == ["s1"]
    assert book.forget("t", "s1") and book.members("t", "a") == []


# ------------------------------------------------------------------ dashboard
def _run(db, sql, args=()):
    with db.tx() as c:
        c.execute(sql, args)


def _seed(db, n_students, *, open_=0, mastered=0, reopened=0, answers=4, prefix="stu"):
    refs = []
    for i in range(n_students):
        s = f"{prefix}{i:02d}"
        refs.append(s)
        for j in range(answers):
            _run(db, "INSERT INTO attempts(student, cartridge, item_id, skill, correct, at) "
                   "VALUES (?,?,?,?,?,datetime('now'))",
                   (s, "sat_math", f"q{j}", SKILL, 1 if (i + j) % 2 else 0))
        state = "practising" if i < open_ else "mastered" if i < open_ + mastered else None
        if state:
            _run(db, "INSERT INTO mistakes(id, student, cartridge, skill, misconception, evidence, state, "
                   "reopened, first_seen, last_seen, mastered_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (f"mk_{s}", s, "sat_math", SKILL, MID, "confirmed", state,
                    1 if i < reopened else 0, "2026-01-01", "2026-01-02",
                    "2026-01-02" if state == "mastered" else None))
    return refs


def test_dashboard_has_intervals_and_no_identifiers():
    db = Store(":memory:")
    refs = _seed(db, 12, open_=6, mastered=5, reopened=5, prefix="secretname")
    d = class_dashboard(db, CARTS, refs, "batch-1")
    text = json.dumps(d)
    assert "secretname" not in text and "mk_" not in text and "student_ref" not in text
    c = d["concepts"][0]
    assert c["students_with_evidence"] == {"students": 12}
    lo, hi = c["class_mastery"]["interval"]
    assert 0 <= lo <= c["class_mastery"]["mean"] <= hi <= 1
    m = c["misconceptions"][0]
    assert m["misconception"] == MID and m["stage"]
    for key in ("students_ever", "open_now", "mastered"):
        cell = m[key]
        assert "suppressed" not in cell and len(cell["interval"]) == 2 and cell["of"] == 12
    assert m["open_now"]["students"] == 6 and m["mastered"]["students"] == 5
    assert m["recurrence"]["count"] == 5 and len(m["recurrence"]["interval"]) == 2


def test_small_cells_are_suppressed_not_numbered():
    db = Store(":memory:")
    refs = _seed(db, 12, open_=3, mastered=6, reopened=2)       # open=3 (<5), reopened by 2 students
    m = class_dashboard(db, CARTS, refs)["concepts"][0]["misconceptions"][0]
    assert m["open_now"] == {"suppressed": True}
    assert m["recurrence"] == {"suppressed": True}
    assert m["mastered"]["students"] == 6 and m["students_ever"]["students"] == 9


def test_rare_misconception_left_out_and_small_class_fully_suppressed():
    db = Store(":memory:")
    refs = _seed(db, 12, open_=4)                                # only 4 students have it
    d = class_dashboard(db, CARTS, refs)
    assert d["concepts"][0]["misconceptions"] == []
    assert d["concepts"][0]["other_misconceptions_suppressed"] is True
    small = _seed(Store(":memory:"), K_MIN - 1)
    s = class_dashboard(db, CARTS, small)
    assert s["suppressed"] is True and s["concepts"] == []


def test_concept_with_few_students_with_evidence_is_suppressed():
    db = Store(":memory:")
    refs = _seed(db, 8, answers=4)
    for s in refs[:5]:                                           # 5 students have only 1 answer
        _run(db, "DELETE FROM attempts WHERE student=? AND item_id!='q0'", (s,))
    c = class_dashboard(db, CARTS, refs)["concepts"][0]
    assert c["suppressed"] is True
    assert c["students_with_evidence"] == {"suppressed": True}
    assert c["class_mastery"] == {"suppressed": True}


def test_dashboard_makes_no_model_calls_and_ignores_other_students():
    db = Store(":memory:")
    refs = _seed(db, 6, prefix="mine")
    _seed(db, 6, open_=6, prefix="other")                        # not on the roster
    c = class_dashboard(db, CARTS, refs)["concepts"][0]
    assert c["students_with_evidence"] == {"students": 6} and c["misconceptions"] == []
