"""CMS roles, permissions and exam scope (docs/48_CMS.md). Pure code, no I/O.

Four roles, each a superset of the one before in what it may SEE, but not in what it may DO to its
own work: the two-person rule means nobody reviews or approves a revision they authored, whatever
their role (admins included).

    writer    drafts and edits items, submits them for review, fixes what is sent back
    reviewer  validates submitted revisions (comment, request changes, pass to approval), records
              human-review verdicts on live items, reads student reports
    approver  "exam lead": approves and publishes revisions, pulls and restores items, triages
              reports, creates and assigns work batches, for the exams in their scope
    admin     everything, all exams: staff accounts, roles, scopes, audit log

Exam scope: writers, reviewers and approvers carry a list of cartridge ids (or "*" for all);
admins always have "*". Every content action names a cartridge and is checked against the scope.
"""

from __future__ import annotations

from dataclasses import dataclass

ROLES = ("writer", "reviewer", "approver", "admin")
# Brief 8.1 role table, approved by the owner on 16 Nov 2026 (decision D6). "approver" is the Content lead and
# "admin" the Owner (their stored names are kept so existing accounts and audit entries stay valid); the new roles
# below add the marketing, support, analytics and automation duties. Content lead, Reviewer and Writer are
# exam-scoped. Generation and verification are two different automation identities (two-person rule).
NEW_ROLES = ("owner", "content_lead", "marketing_editor", "support", "analyst", "automation_generate",
             "automation_verify")
ALIASES = {"approver": "content_lead", "admin": "owner"}
ALL_EXAM_ROLES = frozenset({"admin", "owner", "marketing_editor", "support", "analyst"})
ROLES = ROLES + NEW_ROLES
_OWNER = {"admin", "owner"}
_LEAD = {"approver", "content_lead"}

PERMISSIONS: dict[str, frozenset[str]] = {
    # content
    "content.view": frozenset(ROLES),
    "content.draft": frozenset({"writer", "approver", "admin"} | {"owner", "content_lead", "automation_generate"}),      # create/edit own draft, submit
    "content.review": frozenset({"reviewer", "approver", "admin"} | {"owner", "content_lead", "automation_verify"}),   # comment, request changes, pass on
    "content.approve": frozenset({"approver", "admin"} | {"owner", "content_lead"}),              # approve + publish, reject
    "content.verify": frozenset({"reviewer", "approver", "admin"} | {"owner", "content_lead", "automation_verify"}),   # item_reviews verdict on live item
    "concepts.review": frozenset({"approver", "admin"} | {"owner", "content_lead"}),             # sign off a cross-exam concept mapping
    # serving ("allocation" to students)
    "serving.pull": frozenset({"approver", "admin"} | {"owner", "content_lead"}),
    "serving.restore": frozenset({"approver", "admin"} | {"owner", "content_lead"}),
    # student reports
    "reports.view": frozenset({"reviewer", "approver", "admin"} | {"owner", "content_lead", "support"}),
    "reports.resolve": frozenset({"approver", "admin"} | {"owner", "content_lead"}),
    # work allocation to staff
    "work.view_own": frozenset(ROLES),
    "work.manage": frozenset({"approver", "admin"} | {"owner", "content_lead"}),                  # batches, assign, reassign
    # people and oversight
    "staff.manage": frozenset({"admin"} | {"owner"}),
    "audit.view": frozenset({"approver", "admin"} | {"owner", "content_lead"}),                   # approvers: their exams only
    "dashboard.team": frozenset({"approver", "admin"} | {"owner", "content_lead"}),
    # AI configuration (docs/48 section 9)
    "ai.view": frozenset({"approver", "admin"} | {"owner", "content_lead", "analyst"}),                      # see models, routes, spend
    "ai.configure": frozenset({"admin"} | {"owner"}),                             # choose provider/model per feature
    # brief 8.1/8.2 control plane
    "limits.manage": frozenset(_OWNER | _LEAD),                      # usage limits (Owner or Content lead)
    "flags.manage": frozenset(_OWNER),                               # feature flags and kill switches
    "marketing.edit": frozenset(_OWNER | {"marketing_editor"}),      # site copy, FAQs, announcements
    "support.lookup": frozenset(_OWNER | {"support"}),               # student lookup; every view is logged
    "ratings.approve": frozenset(_OWNER),                            # approve a consented student comment for the site
    "consent.record": frozenset(_OWNER),                             # record a guardian's signed paper consent (pilot)
    "handwriting.export": frozenset(_OWNER),                         # D45: ZIP of opted-in handwritten pages (audited)
    "analytics.read": frozenset(_OWNER | _LEAD | {"analyst"}),       # de-identified dashboards and exports
    "ai.generate": frozenset({"approver", "admin"} | {"owner", "content_lead", "automation_generate"}),                  # run question generation into drafts
    # Round 4 session 4.6: control room, settings registry, two-person change requests
    "control.view": frozenset(_OWNER | _LEAD | {"analyst"}),         # the control room (read only)
    "settings.view": frozenset(_OWNER | _LEAD | {"analyst"}),        # the settings registry (cms_settings.py), read
    "changes.request": frozenset(_OWNER | _LEAD | {"automation_generate", "automation_verify"}),  # propose retire/restore
    "changes.decide": frozenset(_OWNER | _LEAD),                     # approve or reject: humans only, never automation
}
AUTOMATION = frozenset({"automation_generate", "automation_verify"})
LEGACY = {"owner": "admin", "content_lead": "approver"}   # the stored names the older dashboards were written for


def legacy_role(role: str) -> str:
    """owner -> admin and content_lead -> approver (same people, older stored names); other roles unchanged."""
    return LEGACY.get(role, role)


def is_automation(role: str) -> bool:
    return role in AUTOMATION


class PermissionDenied(Exception):
    """The staff member's role or exam scope does not allow this action."""


@dataclass(frozen=True)
class Staff:
    id: str
    email: str
    name: str
    role: str
    exams: tuple[str, ...]            # cartridge ids, or ("*",)

    @property
    def all_exams(self) -> bool:
        return self.role in ALL_EXAM_ROLES or "*" in self.exams

    def can(self, permission: str, cartridge: str | None = None) -> bool:
        roles = PERMISSIONS.get(permission)
        if roles is None or self.role not in roles:
            return False
        if cartridge is None or self.all_exams:
            return True
        return cartridge in self.exams

    def require(self, permission: str, cartridge: str | None = None) -> None:
        if permission not in PERMISSIONS:
            raise PermissionDenied(f"unknown permission {permission}")
        if not self.can(permission, cartridge):
            where = f" for {cartridge}" if cartridge else ""
            raise PermissionDenied(f"your role ({self.role}) cannot {permission}{where}")

    def scope(self, cartridges: list[str]) -> list[str]:
        """The cartridges this person can see, in the given order."""
        return list(cartridges) if self.all_exams else [c for c in cartridges if c in self.exams]

    def public(self) -> dict:
        return {"id": self.id, "email": self.email, "name": self.name, "role": self.role,
                "exams": list(self.exams),
                "permissions": sorted(p for p, roles in PERMISSIONS.items() if self.role in roles)}


def two_person_ok(actor: str, author: str) -> bool:
    """Nobody reviews or approves their own revision."""
    return bool(actor) and actor != author


def may_decide_change(decider: Staff, requester_id: str) -> str | None:
    """None when `decider` may approve a change someone else requested; else the reason. Two-person rule for
    retire/restore/publish: a different identity, a human (automation never approves, so an automation identity
    cannot approve its own or another automation's request), holding changes.decide."""
    if is_automation(decider.role):
        return "automation identities cannot approve changes"
    if not decider.can("changes.decide"):
        return f"your role ({decider.role}) cannot approve changes"
    if not two_person_ok(decider.id, requester_id):
        return "two-person rule: you cannot approve a change you requested"
    return None


def validate_role(role: str, exams: list[str], known_cartridges: set[str]) -> tuple[str, tuple[str, ...]]:
    if role not in ROLES:
        raise ValueError(f"role must be one of {', '.join(ROLES)}")
    if role in ALL_EXAM_ROLES:
        return role, ("*",)
    clean = tuple(dict.fromkeys(e.strip() for e in exams if e and e.strip()))
    if not clean:
        raise ValueError("an exam-scoped role needs at least one exam (cartridge id) or '*'")
    unknown = [e for e in clean if e != "*" and e not in known_cartridges]
    if unknown:
        raise ValueError(f"unknown cartridge(s): {', '.join(unknown)}")
    return role, (("*",) if "*" in clean else clean)
