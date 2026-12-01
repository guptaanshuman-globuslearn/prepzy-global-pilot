"""v0.16: the added GRE data-interpretation sets recompute their keys from the stored chart data."""
from __future__ import annotations

from fractions import Fraction

from prepzy_check.content_v15 import build


def _sets():
    out: dict[str, list[dict]] = {}
    for it in build()["gre_quant"]:
        out.setdefault(it["set_id"], []).append(it)
    return out


def test_at_least_36_sets_of_three_with_a_shared_chart():
    sets = _sets()
    assert len(sets) >= 36
    for sid, qs in sets.items():
        assert len(qs) == 3 and [q["set_pos"] for q in sorted(qs, key=lambda q: q["set_pos"])] == [1, 2, 3], sid
        assert len({str(q["stimulus"]["figure"]["src"]) for q in qs}) == 1, sid
    assert sum(s.startswith("gre-quant-di-16-") for s in sets) == 12
    assert sum(s.startswith("gre-quant-di-15-") for s in sets) == 30


def test_v16_keys_recompute_from_stored_data_with_margins():
    for sid, qs in _sets().items():
        if not sid.startswith("gre-quant-di-16-"):
            continue
        spec = qs[0]["stimulus"]["figure"]["spec"]
        cats, ser = spec["categories"], spec["series"]
        q = {x["set_pos"]: x for x in qs}
        if spec["kind"] == "line":
            v = ser[0]["values"]
            d = [v[j + 1] - v[j] for j in range(5)]
            top = sorted(d, reverse=True)
            assert top[0] - top[1] >= 15 and top[0] > 0, sid
            assert q[1]["choices"][q[1]["answer"]["choice"]] == f"{cats[d.index(top[0])]} to {cats[d.index(top[0]) + 1]}"
            assert Fraction(sum(v), 6) == int(q[2]["answer"]["value"])
            pc = Fraction((v[-1] - v[0]) * 100, v[0])
            assert float(q[3]["choices"][q[3]["answer"]["choice"]].rstrip("%")) == float(pc), sid
            assert len(set(q[3]["choices"].values())) == 5
        else:
            a, b = ser[0]["values"], ser[1]["values"]
            assert abs(sum(b) - sum(a)) == int(q[1]["answer"]["value"])
            pcs = sorted(((Fraction((y - x) * 100, x), c) for x, y, c in zip(a, b, cats)), reverse=True)
            assert pcs[0][0] - pcs[1][0] >= 6, sid                      # clear winner
            assert q[2]["choices"][q[2]["answer"]["choice"]] == pcs[0][1]
            key = int(q[3]["choices"][q[3]["answer"]["choice"]].rstrip("%"))
            cat = next(c for c in cats if f"{c}'s 2024" in q[3]["question"])
            share = Fraction(b[cats.index(cat)] * 100, sum(b))
            assert key == round(share) and abs(share - Fraction(2 * key + 1, 2)) > Fraction(1, 5) \
                and abs(share - Fraction(2 * key - 1, 2)) > Fraction(1, 5), sid
            others = [int(t.rstrip("%")) for k, t in q[3]["choices"].items() if k != q[3]["answer"]["choice"]]
            assert all(abs(o - key) >= 3 for o in others), sid           # no near-duplicate option
