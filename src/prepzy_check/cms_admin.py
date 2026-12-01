"""CMS staff bootstrap and recovery from the command line (docs/48_CMS.md section 3).

    PYTHONPATH=src python -m prepzy_check.cms_admin create-admin --email you@globuslearn.com [--name "You"]
    PYTHONPATH=src python -m prepzy_check.cms_admin create-admin --email ops@x --password-stdin < pw.txt
    PYTHONPATH=src python -m prepzy_check.cms_admin list
    PYTHONPATH=src python -m prepzy_check.cms_admin reset-totp --email someone@globuslearn.com

Uses the configured database (DATABASE_URL, else PREPZY_DB) like `migrate`. The password is read with
getpass (asked twice) or, for automation, from the first line of stdin; it is never echoed or printed.
The admin chose the password, so it is not flagged must-change; TOTP enrolment happens at first sign-in.
`reset-totp` clears the second factor and signs the person out, for a lost phone or a rotated
PREPZY_AUTH_SECRET; they re-enrol at their next sign-in. Every command is written to cms_audit as 'cli'.
"""

from __future__ import annotations

import argparse
import getpass
import sys

from prepzy_check.cms_auth import StaffAuth, StaffAuthError, password_problem


def _read_password(from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    first = getpass.getpass("Password (12+ characters): ")
    if getpass.getpass("Repeat password: ") != first:
        raise StaffAuthError("the passwords do not match")
    return first


def main(argv: list[str] | None = None, store=None) -> int:
    p = argparse.ArgumentParser(prog="python -m prepzy_check.cms_admin", description="CMS staff accounts")
    sub = p.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("create-admin", help="create an admin account")
    c.add_argument("--email", required=True)
    c.add_argument("--name", default="")
    c.add_argument("--password-stdin", action="store_true", help="read the password from stdin")
    sub.add_parser("list", help="list staff accounts (no secrets)")
    t = sub.add_parser("reset-totp", help="clear a staff member's second factor and sign them out")
    t.add_argument("--email", required=True)
    args = p.parse_args(argv)

    if store is None:
        from prepzy_check.db import Store
        store = Store()
    auth = StaffAuth(store, set())

    try:
        if args.cmd == "create-admin":
            email = args.email.strip().lower()
            password = _read_password(args.password_stdin)
            problem = password_problem(password, email)
            if problem:
                raise StaffAuthError(problem)
            staff = auth.create_staff(email, password, "admin", ["*"], name=args.name, created_by="cli")
            print(f"created admin {staff.id} <{staff.email}>; set up the authenticator app at first sign-in")
        elif args.cmd == "list":
            for s in auth.list_staff():
                print(f"{s['id']}  {s['email']:<40} {s['role']:<9} exams={','.join(s['exams'])} "
                      f"active={int(s['active'])} totp={int(s['totp_enabled'])} "
                      f"must_change={int(s['must_change_password'])}")
        elif args.cmd == "reset-totp":
            row = store.one("SELECT id FROM staff_users WHERE email=?", (args.email.strip().lower(),))
            if not row:
                raise StaffAuthError("no staff account with that email")
            auth.reset_totp("cli", row["id"])
            print(f"second factor cleared for {row['id']}; they enrol again at the next sign-in")
    except (StaffAuthError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
