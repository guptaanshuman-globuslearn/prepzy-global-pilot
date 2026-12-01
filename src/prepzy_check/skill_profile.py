"""Skill profile: mastery per skill (Bayesian Knowledge Tracing) plus a mistake notebook.

Only evidence the checker can stand behind moves mastery:
  correct verdict                         -> observation "correct", full weight
  incorrect, step proven or known trap    -> observation "wrong", full weight
  incorrect, "take another look"          -> observation "wrong", half weight
  held for review / no answer             -> no update
The mistake notebook counts misconceptions (misconceptions.py) per student, so practice can
target "takes percent of the wrong base", not just "percentages".

Storage is keyed by an HMAC of the student id, never the raw id, and every read or write needs
a token issued by the host product (an HMAC of the student id, see issue_token). One student cannot read another's
profile without that student's token; tests/test_v2_profile.py checks this.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import threading
from datetime import datetime, timezone
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from prepzy_check.result import CheckResult


@dataclass(frozen=True)
class BKTParams:
    p_init: float = 0.25
    p_learn: float = 0.12
    p_slip: float = 0.10
    p_guess: float = 0.20     # SAT/GRE multiple choice gives a real guess rate


@dataclass
class SkillState:
    mastery: float
    observations: int = 0
    last_verdict: str | None = None


@dataclass
class Profile:
    student_key: str
    skills: dict[str, SkillState] = field(default_factory=dict)
    misconceptions: dict[str, int] = field(default_factory=dict)
    history: list[dict[str, Any]] = field(default_factory=list)   # last 200 checks, no text

    def summary(self, skill_names: dict[str, str] | None = None) -> dict[str, Any]:
        names = skill_names or {}
        weakest = sorted(self.skills.items(), key=lambda kv: kv[1].mastery)[:3]
        top_mistakes = sorted(self.misconceptions.items(), key=lambda kv: -kv[1])[:3]
        from prepzy_check.misconceptions import get
        stages: dict[str, int] = {}
        for m_id, count in self.misconceptions.items():
            m = get(m_id)
            if m is not None:
                stages[m.stage] = stages.get(m.stage, 0) + count
        return {"skills": {k: round(v.mastery, 3) for k, v in self.skills.items()},
                "practise_next": [names.get(k, k) for k, _ in weakest],
                "recurring_mistakes": [m for m, _ in top_mistakes],
                "mistakes_by_stage": stages}


def update(state: SkillState, correct: bool, weight: float, p: BKTParams) -> SkillState:
    m = state.mastery
    if correct:
        post = m * (1 - p.p_slip) / (m * (1 - p.p_slip) + (1 - m) * p.p_guess)
    else:
        post = m * p.p_slip / (m * p.p_slip + (1 - m) * (1 - p.p_guess))
    post = m + weight * (post - m)
    post = post + (1 - post) * p.p_learn
    return SkillState(min(max(post, 0.0), 1.0), state.observations + 1,
                      "correct" if correct else "incorrect")


def observe(profile: Profile, result: CheckResult, p: BKTParams = BKTParams()) -> bool:
    """Apply one check. Returns whether mastery changed."""
    skill = result.question.skill
    if skill is None or result.verdict not in ("correct", "incorrect"):
        return False
    if result.verdict == "correct":
        correct, weight = True, 1.0
    else:
        step = result.first_wrong_step
        correct = False
        weight = 1.0 if step is None or step.basis in ("proof", "known_trap") else 0.5
    state = profile.skills.get(skill, SkillState(p.p_init))
    profile.skills[skill] = update(state, correct, weight, p)
    if result.misconception:
        profile.misconceptions[result.misconception] = \
            profile.misconceptions.get(result.misconception, 0) + 1
    profile.history = (profile.history + [{
        "check_id": result.check_id, "question_id": result.question.question_id, "skill": skill, "verdict": result.verdict,
        "basis": result.first_wrong_step.basis if result.first_wrong_step else None,
        "misconception": result.misconception,
        "observed_at": datetime.now(timezone.utc).isoformat()}])[-200:]
    return True


def observe_skill(profile: Profile, skill: str, *, correct: bool, confidence: float = 1.0,
                  error_type: str | None = None, p: BKTParams = BKTParams()) -> SkillState:
    """An attempt scored outside the checker (English sections, partner apps). `confidence`
    scales the update the same way "take another look" halves it for maths checks."""
    if not 0.0 <= confidence <= 1.0:
        raise ValueError("confidence must be between 0 and 1")
    state = profile.skills.get(skill, SkillState(p.p_init))
    profile.skills[skill] = update(state, correct, confidence, p)
    profile.history = (profile.history + [{
        "check_id": None, "question_id": None, "skill": skill,
        "verdict": "correct" if correct else "incorrect", "basis": "external",
        "misconception": error_type,
        "observed_at": datetime.now(timezone.utc).isoformat()}])[-200:]
    return profile.skills[skill]


class AccessDenied(PermissionError):
    pass


class ProfileStore:
    """JSON files under one folder; swap for your database. Keys are HMACs, not student ids."""

    def __init__(self, folder: str | Path, secret: bytes) -> None:
        if len(secret) < 16:
            raise ValueError("profile secret must be at least 16 bytes")
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)
        self._secret = secret
        self._lock = threading.Lock()

    # tokens: the host product signs in the student and hands the client this token
    def issue_token(self, student_id: str) -> str:
        return hmac.new(self._secret, f"token|{student_id}".encode(), hashlib.sha256).hexdigest()

    def _key(self, student_id: str) -> str:
        return hmac.new(self._secret, f"key|{student_id}".encode(), hashlib.sha256).hexdigest()

    def _authorise(self, student_id: str, token: str) -> str:
        if not hmac.compare_digest(self.issue_token(student_id), token or ""):
            raise AccessDenied("token does not match this student")
        return self._key(student_id)

    def load(self, student_id: str, token: str) -> Profile:
        key = self._authorise(student_id, token)
        path = self.folder / f"{key}.json"
        if not path.exists():
            return Profile(key)
        raw = json.loads(path.read_text(encoding="utf-8"))
        return Profile(key, {k: SkillState(**v) for k, v in raw["skills"].items()},
                       raw.get("misconceptions", {}), raw.get("history", []))

    def save(self, student_id: str, token: str, profile: Profile) -> None:
        key = self._authorise(student_id, token)
        if key != profile.student_key:
            raise AccessDenied("profile belongs to another student")
        with self._lock:
            (self.folder / f"{key}.json").write_text(json.dumps({
                "skills": {k: asdict(v) for k, v in profile.skills.items()},
                "misconceptions": profile.misconceptions, "history": profile.history}),
                encoding="utf-8")

    def erase(self, student_id: str, token: str) -> None:
        """Right to erasure (minors / GDPR / DPDP)."""
        key = self._authorise(student_id, token)
        (self.folder / f"{key}.json").unlink(missing_ok=True)


class DbProfileStore(ProfileStore):
    """The same profiles in the `skill_profiles` table (migration 0003) instead of JSON files.

    Same interface, same keys and tokens (HMACs of the student id under the profile secret), same
    authorisation rules; only the storage differs. Erasure deletes the row. Use this on containers and
    managed Postgres (see docs/42): files on a container disk are lost at redeploy and cannot be shared."""

    def __init__(self, db, secret: bytes) -> None:
        if len(secret) < 16:
            raise ValueError("profile secret must be at least 16 bytes")
        self.db = db
        self.folder = None
        self._secret = secret
        self._lock = threading.Lock()

    def load(self, student_id: str, token: str) -> Profile:
        key = self._authorise(student_id, token)
        row = self.db.one("SELECT data FROM skill_profiles WHERE key=?", (key,))
        if row is None:
            return Profile(key)
        raw = json.loads(row["data"])
        return Profile(key, {k: SkillState(**v) for k, v in raw["skills"].items()},
                       raw.get("misconceptions", {}), raw.get("history", []))

    def save(self, student_id: str, token: str, profile: Profile) -> None:
        key = self._authorise(student_id, token)
        if key != profile.student_key:
            raise AccessDenied("profile belongs to another student")
        data = json.dumps({"skills": {k: asdict(v) for k, v in profile.skills.items()},
                           "misconceptions": profile.misconceptions, "history": profile.history})
        with self.db.tx() as c:
            c.execute("INSERT INTO skill_profiles(key, data) VALUES (?,?) ON CONFLICT(key) DO UPDATE "
                      "SET data=excluded.data, updated=datetime('now')", (key, data))

    def erase(self, student_id: str, token: str) -> None:
        key = self._authorise(student_id, token)
        with self.db.tx() as c:
            c.execute("DELETE FROM skill_profiles WHERE key=?", (key,))
