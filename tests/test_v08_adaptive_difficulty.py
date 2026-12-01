"""v0.8: difficulty exists, so adaptive selection is no longer blind."""

from collections import Counter

from prepzy_check.adaptive import recommend
from prepzy_check.difficulty import assign_levels, measured, prior_score
from prepzy_check.skill_profile import Profile, SkillState


def test_every_item_has_a_difficulty_and_big_skills_have_all_three(cartridges):
    for cart in cartridges.values():
        by_skill: dict[str, Counter] = {}
        for q in cart.questions.values():
            assert q.difficulty in ("easy", "medium", "hard"), q.id
            by_skill.setdefault(q.skill, Counter())[q.difficulty] += 1
        for skill, counts in by_skill.items():
            if sum(counts.values()) >= 30:
                assert set(counts) == {"easy", "medium", "hard"}, (cart.id, skill)


def test_adaptive_serves_easy_to_struggling_and_hard_to_strong(cartridges):
    sat = cartridges["sat_math"]
    weak = Profile("k", {"percentages": SkillState(0.1)})
    strong = Profile("k", {"percentages": SkillState(0.9)})
    easy = [r.question.difficulty for r in recommend(sat, weak, limit=5, skill="percentages")]
    hard = [r.question.difficulty for r in recommend(sat, strong, limit=5, skill="percentages")]
    assert easy.count("easy") >= 4 and hard.count("hard") >= 4


def test_tertiles_and_measured_smoothing():
    items = [{"id": str(i), "skill": "s", "solution": ["x"] * i} for i in range(9)]
    assign_levels(items)
    assert [i["difficulty"] for i in items] == ["easy"] * 3 + ["medium"] * 3 + ["hard"] * 3
    item = {"solution": ["a = 1"]}
    assert prior_score(item) >= 0
    assert measured(item, 2, 0) == measured(item, 0, 0)        # 2 attempts cannot swing it
    assert measured(item, 400, 80) == "hard"


def test_relevel_spreads_merged_and_imported_items_across_all_levels(tmp_path):
    """v0.12 regression: items merged by `tools generate` or `import-dataset` kept the level
    they were born with, leaving whole skills without hard items."""
    import json
    from prepzy_check.tools import _relevel
    folder = tmp_path / "cart"
    (folder / "generated").mkdir(parents=True)
    (folder / "imported").mkdir()
    def item(i, steps):
        return {"id": f"q{i}", "skill": "s", "difficulty": "easy",
                "solution": [f"{n} + 1 = {n + 1}" for n in range(steps)]}
    (folder / "generated" / "seed7.jsonl").write_text(
        "".join(json.dumps(item(i, 1 + i % 5)) + "\n" for i in range(12)))
    (folder / "imported" / "x.jsonl").write_text(
        "".join(json.dumps(item(100 + i, 1 + i % 4)) + "\n" for i in range(9)))
    _relevel(folder)
    levels = [json.loads(line)["difficulty"]
              for p in (folder / "generated" / "seed7.jsonl", folder / "imported" / "x.jsonl")
              for line in p.read_text().splitlines()]
    assert set(levels) == {"easy", "medium", "hard"}
