"""Class misconception dashboard on the cross-exam concept model (no model calls).

For a class (the student refs of one cohort) it answers, per exam-independent concept:
how many students have evidence, how well the class has mastered it (with a 95% interval),
and which misconceptions are open, mastered, and recurring (with intervals).

Privacy rules (enforced here, tested in tests/test_v17_pilot_kit.py):
  * aggregate only: no student reference, id or per-student value is ever returned;
  * a cell backed by fewer than K_MIN (5) students is replaced by {"suppressed": true};
    a misconception seen in fewer than K_MIN students is left out entirely;
  * a class with fewer than K_MIN students returns nothing but the suppression notice;
  * every rate comes with an interval (Wilson for proportions, Student-t for the class mean).

Evidence: a student counts for a concept after MIN_STUDENT_ANSWERS answers on it. Class mastery is
the mean of the students' own concept mastery (each student weighs the same, however many answers
they gave). The interval is a t-interval across students; it widens when students differ. The
class mean is a practice estimate, not an official score. Student refs must be the `student` keys
used in the learning store; mapping an institute's roster to those keys is the pilot operator's job.
"""

from __future__ import annotations

import math
from typing import Any

from prepzy_check import intelligence, misconceptions

K_MIN = 5
MIN_STUDENT_ANSWERS = 3
TOP_MISCONCEPTIONS = 5
OPEN_STATES = ("detected", "diagnosed", "practising", "reopened", "review_due")
_CHUNK = 400
# two-sided 95% Student-t critical values by degrees of freedom (df >= 30 uses 1.96)
_T95 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365, 8: 2.306, 9: 2.262,
        10: 2.228, 11: 2.201, 12: 2.179, 13: 2.160, 14: 2.145, 15: 2.131, 16: 2.120, 17: 2.110,
        18: 2.101, 19: 2.093, 20: 2.086, 21: 2.080, 22: 2.074, 23: 2.069, 24: 2.064, 25: 2.060,
        26: 2.056, 27: 2.052, 28: 2.048, 29: 2.045}
SUPPRESSED = {"suppressed": True}


def _mean_interval(values: list[float]) -> tuple[float, float, float]:
    n = len(values)
    mean = sum(values) / n
    var = sum((v - mean) ** 2 for v in values) / (n - 1)
    t = _T95.get(n - 1, 1.96)
    half = t * math.sqrt(var / n)
    return mean, max(0.0, mean - half), min(1.0, mean + half)


def _count(students: set, denom: int) -> dict[str, Any]:
    """A student count with its share of the concept's students and the share's Wilson interval."""
    n = len(students)
    if n < K_MIN:
        return dict(SUPPRESSED)
    lo, hi = intelligence.wilson(n, denom)
    return {"students": n, "rate": round(n / denom, 3), "of": denom,
            "interval": [round(lo, 3), round(hi, 3)]}


def class_dashboard(db, cartridges: dict, student_refs: list[str], cohort: str | None = None
                    ) -> dict[str, Any]:
    refs = sorted(set(student_refs))
    out: dict[str, Any] = {"cohort": cohort, "k_min": K_MIN,
                           "privacy": f"aggregate only; any figure from fewer than {K_MIN} students is "
                                      "suppressed; no student identifiers are returned",
                           "method": "class mastery = mean of each student's concept mastery with a "
                                     "95% t-interval across students; shares carry 95% Wilson intervals; "
                                     "practice estimates, not official scores"}
    if len(refs) < K_MIN:
        out.update(suppressed=True, concepts=[],
                   reason=f"fewer than {K_MIN} students in this class")
        return out
    model = intelligence.ConceptModel(db, cartridges)
    concept_of = model._concept_fn()        # the same grouping as the mastery numbers: approved mappings only
    mastery: dict[str, dict[str, float]] = {}            # concept -> {student: mastery}
    names: dict[str, str] = {}
    for s in refs:
        for c, v in model.concepts(s).items():
            if v["answers"] >= MIN_STUDENT_ANSWERS:
                mastery.setdefault(c, {})[s] = v["mastery"]
                names[c] = v["name"]
    # mistakes: concept -> misconception -> aggregates (student sets are local, never returned)
    agg: dict[str, dict[str, dict[str, Any]]] = {}
    for i in range(0, len(refs), _CHUNK):
        part = refs[i:i + _CHUNK]
        rows = db.all("SELECT student, cartridge, skill, misconception, state, reopened, mastered_at "
                      "FROM mistakes WHERE misconception IS NOT NULL AND student IN (%s)"
                      % ",".join("?" * len(part)), tuple(part))
        for r in rows:
            c = concept_of(r["cartridge"], r["skill"])
            if r["student"] not in mastery.get(c, {}):
                continue                                  # only students with evidence on the concept
            a = agg.setdefault(c, {}).setdefault(r["misconception"], {
                "ever": set(), "open": set(), "mastered": set(), "reopened_students": set(),
                "reopened": 0, "mastered_rows": 0})
            a["ever"].add(r["student"])
            if r["state"] in OPEN_STATES:
                a["open"].add(r["student"])
            if r["mastered_at"]:
                a["mastered"].add(r["student"])
                a["mastered_rows"] += 1
            if r["reopened"]:
                a["reopened"] += int(r["reopened"])
                a["reopened_students"].add(r["student"])
    concepts = []
    for c, per_student in mastery.items():
        n = len(per_student)
        if n < K_MIN:
            concepts.append({"concept": c, "name": names[c], "students_with_evidence": dict(SUPPRESSED),
                             "class_mastery": dict(SUPPRESSED), "misconceptions": [], "suppressed": True})
            continue
        mean, lo, hi = _mean_interval(list(per_student.values()))
        mis, hidden = [], False
        for mid, a in sorted(agg.get(c, {}).items(), key=lambda kv: (-len(kv[1]["open"]), kv[0])):
            if len(a["ever"]) < K_MIN:
                hidden = True
                continue
            m = misconceptions.get(mid)
            ever_rows = a["mastered_rows"] + a["reopened"]
            recurrence: dict[str, Any] = dict(SUPPRESSED)
            if len(a["reopened_students"]) >= K_MIN and ever_rows:
                rlo, rhi = intelligence.wilson(a["reopened"], ever_rows)
                recurrence = {"count": a["reopened"], "rate": round(a["reopened"] / ever_rows, 3),
                              "of": ever_rows, "interval": [round(rlo, 3), round(rhi, 3)]}
            mis.append({"misconception": mid, "name": m.name if m else mid,
                        "stage": m.stage if m else None,
                        "students_ever": _count(a["ever"], n),
                        "open_now": _count(a["open"], n),
                        "mastered": _count(a["mastered"], n),
                        "recurrence": recurrence})
        concepts.append({"concept": c, "name": names[c],
                         "students_with_evidence": {"students": n},
                         "class_mastery": {"mean": round(mean, 3), "interval": [round(lo, 3), round(hi, 3)]},
                         "misconceptions": mis[:TOP_MISCONCEPTIONS],
                         "other_misconceptions_suppressed": hidden or len(mis) > TOP_MISCONCEPTIONS,
                         "suppressed": False})
    concepts.sort(key=lambda x: (x["suppressed"], x["class_mastery"].get("mean", 2), x["concept"]))
    out.update(suppressed=False, concepts=concepts)
    return out
