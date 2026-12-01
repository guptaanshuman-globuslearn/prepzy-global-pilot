"""Class-level insights for teachers: "what should I reteach tomorrow?"

A tenant tags each check with a cohort label it chooses (a batch or class code, never a
student name). Only counts are kept: checks, correct/incorrect per skill, and misconceptions.
No working, no question text, no student identity. Any misconception seen fewer than
K_MIN times is suppressed from the report, so a small class cannot single out one student.
"""

from __future__ import annotations

import re
import threading
from collections import Counter, defaultdict
from dataclasses import dataclass, field

from prepzy_check import misconceptions

COHORT = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
K_MIN = 3
MAX_COHORTS_PER_TENANT = 2000


@dataclass
class CohortStats:
    checks: int = 0
    by_skill: dict[str, Counter] = field(default_factory=lambda: defaultdict(Counter))
    misconceptions: Counter = field(default_factory=Counter)
    stages: Counter = field(default_factory=Counter)


class CohortBook:
    def __init__(self) -> None:
        self._data: dict[str, dict[str, CohortStats]] = defaultdict(dict)
        self._lock = threading.Lock()

    def record(self, tenant: str, cohort: str, skill: str | None, verdict: str,
               misconception: str | None) -> None:
        if not COHORT.match(cohort):
            raise ValueError("cohort must be 1-64 letters, digits, '-' or '_' (no names)")
        with self._lock:
            book = self._data[tenant]
            if cohort not in book and len(book) >= MAX_COHORTS_PER_TENANT:
                raise ValueError("too many cohorts for this tenant")
            stats = book.setdefault(cohort, CohortStats())
            stats.checks += 1
            if skill and verdict in ("correct", "incorrect"):
                stats.by_skill[skill][verdict] += 1
            if misconception:
                stats.misconceptions[misconception] += 1
                m = misconceptions.get(misconception)
                if m is not None:
                    stats.stages[m.stage] += 1

    def insights(self, tenant: str, cohort: str) -> dict[str, object] | None:
        stats = self._data.get(tenant, {}).get(cohort)
        if stats is None:
            return None
        skills = []
        for skill, c in stats.by_skill.items():
            n = c["correct"] + c["incorrect"]
            skills.append({"skill": skill, "checks": n,
                           "accuracy": round(c["correct"] / n, 3) if n else None})
        skills.sort(key=lambda s: (s["accuracy"] if s["accuracy"] is not None else 1, s["skill"]))
        reteach = []
        for m_id, n in stats.misconceptions.most_common():
            if n < K_MIN:
                continue
            m = misconceptions.get(m_id)
            reteach.append({"misconception": m_id, "name": m.name if m else m_id,
                            "stage": m.stage if m else None, "times": n,
                            "share_of_checks": round(n / stats.checks, 3),
                            "class_drill": list(m.drill) if m else []})
        return {"cohort": cohort, "checks": stats.checks, "weakest_skills": skills[:5],
                "reteach_first": reteach[:5],
                "mistakes_by_stage": {k: v for k, v in stats.stages.items() if v >= K_MIN},
                "privacy": f"misconceptions seen fewer than {K_MIN} times are not shown"}
