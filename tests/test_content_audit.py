from prepzy_check.content_audit import audit_cartridge


def test_all_shipped_cartridges_have_integrity_clean(cartridges):
    for cartridge in cartridges.values():
        audit = audit_cartridge(cartridge)
        assert audit.checked == len(cartridge.questions)
        assert audit.errors == []


def test_content_audit_catches_trap_equal_to_answer(cartridges):
    from dataclasses import replace
    from prepzy_check.cartridge import Trap
    c = cartridges["sat_math"]
    q = next(iter(c.questions.values()))
    bad = replace(q, traps=(Trap(answer=next(iter(q.correct_choices)) if q.correct_choices else q.correct_value, error_type="slip", why="x", corrected_step="y"),))
    from prepzy_check.content_audit import ContentAudit, audit_question
    a = ContentAudit()
    audit_question(c, bad, a)
    assert any(i.code == "trap_equals_answer" for i in a.errors)


# Ratchet for the key-length cue (v0.14 content QA): the keyed option must not be >= 1.3x the longest
# distractor. All six banks are at zero; the ceiling may never go up.
_KEY_CUE_CEILING = {"sat_rw": 0, "gre_verbal": 0, "gmat_verbal": 0, "act_english": 0,
                    "ielts_english": 0, "toefl_english": 0}


def test_key_length_cue_does_not_grow(cartridges):
    for cid, ceiling in _KEY_CUE_CEILING.items():
        audit = audit_cartridge(cartridges[cid])
        found = [i for i in audit.warnings if i.code == "key_length_cue"]
        assert len(found) <= ceiling, (cid, len(found), [i.question_id for i in found][:5])


def test_key_length_cue_detector():
    from prepzy_check.content_audit import key_length_cue
    assert key_length_cue({"A": "short one", "B": "x" * 60, "C": "another short", "D": "tiny"}, "B")
    assert not key_length_cue({"A": "x" * 55, "B": "y" * 60, "C": "z" * 50, "D": "w" * 52}, "B")
