"""Shared CMS test helpers (docs/48). Create staff directly in the store and get a session header."""

from __future__ import annotations

import itertools

_n = itertools.count(1)
PASSWORD = "correct-horse-battery-1"


def make_staff(client, role="writer", exams=("sat_math",), email=None):
    """(Staff, headers) for a fully signed-in staff member. Bypasses any second factor on purpose:
    tests of the sign-in flow itself use the routes."""
    auth = client.app.state.cms.auth
    staff = auth.create_staff(email or f"{role}{next(_n)}@globuslearn.test", PASSWORD, role, list(exams))
    token = auth._open_session(staff.id, stage="full")
    return staff, {"X-Staff-Token": token}
