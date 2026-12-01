"""A small synthetic gated bank (cartridge id sat_math) for the bank export / database tests."""
import json
from pathlib import Path

SKILLS = {"lin": {"name": "Linear", "content_area": "Algebra"}, "thin": {"name": "Thin skill", "content_area": "Algebra"}}


def _item(qid, k, skill="lin", **extra):
    ans = 3 * k + 5
    base = {"id": qid, "content_area": "Algebra", "skill": skill, "answer_format": "multiple_choice",
            "question": f"If 3x + 5 = {ans}, what is the value of x?",
            "choices": {"A": str(k + 1), "B": str(k), "C": str(k + 2), "D": str(k + 3)}, "answer": {"choice": "B"},
            "key_values": {"x": k}, "givens": [f"3*x + 5 = {ans}"],
            "solution": [f"3x + 5 = {ans}", f"x = {k}", "Answer: B"], "difficulty": "easy" if k % 2 else "medium"}
    return {**base, **extra}


def make_bank(root: Path) -> Path:
    folder = root / "sat_math"
    (folder / "generated").mkdir(parents=True)
    (folder / "retired").mkdir()
    (folder / "review").mkdir()
    manifest = {"id": "sat_math", "name": "Sample SAT Math", "exam": "SAT", "version": "test-1",
                "content_areas": ["Algebra"], "skills": SKILLS, "answer_formats": ["multiple_choice"]}
    (folder / "cartridge.json").write_text(json.dumps(manifest))
    hand = [_item(f"s-{k:03d}", k) for k in range(1, 23)]                       # 22 key-proved items in skill lin
    hand += [_item(f"t-{k}", k, "thin") for k in range(1, 4)]                  # 3 key-proved items: skill below the floor
    (folder / "questions.jsonl").write_text("\n".join(json.dumps(i) for i in hand) + "\n")
    unproved = _item("u-1", 40, givens=[], key_values={})                      # no proof: needs a person
    unproved2 = _item("u-2", 41, givens=[], key_values={})                     # no proof, never approved
    draft = _item("d-1", 42, review_status="draft")
    retired = _item("r-1", 43)
    gen = [unproved, unproved2, draft, retired]
    (folder / "generated" / "g.jsonl").write_text("\n".join(json.dumps(i) for i in gen) + "\n")
    (folder / "retired" / "level.json").write_text(json.dumps({"retired_ids": ["r-1"], "difficulty": {"s-001": "hard"}}))
    (folder / "review" / "decisions.jsonl").write_text(
        json.dumps({"id": "u-1", "decision": "approved", "reviewer": "Dr Rao", "at": "2026-11-01T00:00:00Z"}) + "\n")
    return folder
