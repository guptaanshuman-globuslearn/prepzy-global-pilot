"""CSV roster import for an institute pilot: student_ref -> class (cohort) membership.

Privacy design (matches cohorts.py: "a batch or class code, never a student name"):
  * Membership is stored as the institute's own pseudonymous `student_ref` and a class code only.
  * `name` and `email` columns are accepted in the file (institutes export them from their own
    systems) but are IGNORED: they are never stored, never echoed, and the report names the
    ignored columns. The cohort model has no field for them, so none was added.
  * Strict validation, nothing applied unless the whole file is valid (all-or-nothing).
  * Error messages carry a row number and a reason, never the cell value (it may be a name).

CSV columns: student_ref (required), name, class, email (optional). Row 1 is the header.
`class` must be a cohort label (letters, digits, '-', '_'; 1-64). If a row has no class, the
`default_cohort` argument is used; with neither, that row is an error.

    book = RosterBook()                                   # in memory, or RosterBook("roster.json")
    report = import_roster(book, "tenant-a", csv_text, default_cohort="batch-7", dry_run=True)
"""

from __future__ import annotations

import csv
import io
import json
import os
import re
import threading
from pathlib import Path

COHORT = re.compile(r"^[A-Za-z0-9_-]{1,64}$")          # same rule as cohorts.COHORT
STUDENT_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,63}$")
MAX_ROWS = 2000
MAX_BYTES = 1_000_000
MAX_ERRORS = 100
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")      # spreadsheet formula injection
KNOWN = ("student_ref", "name", "class", "email")
IGNORED = ("name", "email")                          # never stored (see module docstring)


class RosterBook:
    """tenant -> cohort -> set of student refs. Optional JSON file; refs and class codes only."""

    def __init__(self, path: str | Path | None = None) -> None:
        self._path = Path(path) if path else None
        self._lock = threading.Lock()
        self._data: dict[str, dict[str, set[str]]] = {}
        if self._path and self._path.exists():
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            self._data = {t: {c: set(r) for c, r in cs.items()} for t, cs in raw.items()}

    def members(self, tenant: str, cohort: str) -> list[str]:
        return sorted(self._data.get(tenant, {}).get(cohort, set()))

    def cohorts(self, tenant: str) -> list[str]:
        return sorted(c for c, r in self._data.get(tenant, {}).items() if r)

    def cohort_of(self, tenant: str) -> dict[str, str]:
        return {ref: c for c, refs in self._data.get(tenant, {}).items() for ref in refs}

    def forget(self, tenant: str, student_ref: str) -> bool:
        """Remove one student from every cohort (e.g. an erasure request)."""
        with self._lock:
            hit = False
            for refs in self._data.get(tenant, {}).values():
                if student_ref in refs:
                    refs.discard(student_ref)
                    hit = True
            if hit:
                self._save()
            return hit

    def _replace(self, tenant: str, cohorts: dict[str, set[str]]) -> None:
        with self._lock:
            self._data[tenant] = {c: set(r) for c, r in cohorts.items() if r}
            self._save()

    def _save(self) -> None:
        if not self._path:
            return
        tmp = self._path.with_suffix(".tmp")
        tmp.write_text(json.dumps({t: {c: sorted(r) for c, r in cs.items()}
                                   for t, cs in self._data.items()}, sort_keys=True),
                       encoding="utf-8")
        os.replace(tmp, self._path)


def _err(errors: list[dict], row: int | None, field: str | None, message: str) -> None:
    if len(errors) < MAX_ERRORS:
        errors.append({"row": row, "field": field, "error": message})


def parse_roster(text: str, default_cohort: str | None = None) -> dict:
    """Validate a roster CSV. Returns {rows: [(ref, cohort)], errors, ignored_columns}."""
    errors: list[dict] = []
    if default_cohort is not None and not COHORT.match(default_cohort):
        _err(errors, None, "default_cohort", "must be 1-64 letters, digits, '-' or '_'")
    if len(text.encode("utf-8")) > MAX_BYTES:
        _err(errors, None, None, f"file larger than {MAX_BYTES} bytes")
        return {"rows": [], "errors": errors, "ignored_columns": []}
    text = text.lstrip("﻿")
    records = list(csv.reader(io.StringIO(text, newline="")))
    records = [r for r in records if r]                 # fully empty lines are not rows
    if not records:
        _err(errors, 1, None, "file is empty; header row with student_ref is required")
        return {"rows": [], "errors": errors, "ignored_columns": []}
    header = [h.strip().lower() for h in records[0]]
    for h in header:                                    # a header cell can carry a formula too
        if h.startswith(FORMULA_START):
            _err(errors, 1, None, "header cell starts with a formula character")
    if "student_ref" not in header:
        _err(errors, 1, "student_ref", "required column is missing")
    if len(set(header)) != len(header):
        _err(errors, 1, None, "duplicate column names")
    ignored = sorted(h for h in set(header) if h in IGNORED)
    unknown = sorted(h for h in set(header) if h and h not in KNOWN)
    if unknown:
        ignored = sorted(set(ignored) | set(unknown))
    if errors:
        return {"rows": [], "errors": errors, "ignored_columns": ignored}
    body = records[1:]
    if len(body) > MAX_ROWS:
        _err(errors, None, None, f"{len(body)} rows; the limit is {MAX_ROWS}")
        return {"rows": [], "errors": errors, "ignored_columns": ignored}
    idx = {h: i for i, h in enumerate(header)}
    seen: dict[str, int] = {}
    rows: list[tuple[str, str]] = []
    for n, rec in enumerate(body, start=2):
        if len(rec) > len(header):
            _err(errors, n, None, "more cells than header columns")
            continue
        rec = rec + [""] * (len(header) - len(rec))
        bad_cell = False
        for i, cell in enumerate(rec):                  # every cell, including ignored columns
            if cell.lstrip(" ").startswith(FORMULA_START):
                _err(errors, n, header[i] or None,
                     "value starts with =, +, -, @ (possible spreadsheet formula)")
                bad_cell = True
        ref = rec[idx["student_ref"]].strip()
        if not ref:
            _err(errors, n, "student_ref", "student_ref is blank")
            continue
        if bad_cell:
            continue
        if not STUDENT_REF.match(ref):
            _err(errors, n, "student_ref",
                 "must be 1-64 characters: letters, digits, '.', '_', ':', '-', starting with a letter or digit")
            continue
        if ref in seen:
            _err(errors, n, "student_ref", f"duplicate of row {seen[ref]}")
            continue
        seen[ref] = n
        cohort = rec[idx["class"]].strip() if "class" in idx else ""
        cohort = cohort or (default_cohort or "")
        if not cohort:
            _err(errors, n, "class", "no class on this row and no default_cohort given")
            continue
        if not COHORT.match(cohort):
            _err(errors, n, "class", "must be 1-64 letters, digits, '-' or '_'")
            continue
        rows.append((ref, cohort))
    if not body:
        _err(errors, None, None, "no data rows")
    return {"rows": rows, "errors": errors, "ignored_columns": ignored}


def import_roster(book: RosterBook, tenant: str, text: str, *, default_cohort: str | None = None,
                  mode: str = "merge", dry_run: bool = True, max_cohorts: int = 2000) -> dict:
    """Validate and (unless dry_run) apply a roster. All or nothing.

    mode "merge"   adds new students and moves existing ones to the class in the file;
                   students not in the file are left alone.
    mode "replace" the file is the whole roster for this tenant: students not in it are removed.
    Defaults to dry_run=True so a caller must opt in to writing."""
    if mode not in ("merge", "replace"):
        raise ValueError("mode must be 'merge' or 'replace'")
    parsed = parse_roster(text, default_cohort)
    report = {"ok": not parsed["errors"], "dry_run": dry_run, "mode": mode, "applied": False,
              "rows": len(parsed["rows"]), "errors": parsed["errors"],
              "ignored_columns": parsed["ignored_columns"],
              "ignored_note": ("these columns are not stored and not used: "
                               + ", ".join(parsed["ignored_columns"])) if parsed["ignored_columns"] else "",
              "changes": {"add": [], "move": [], "unchanged": [], "remove": []}}
    if parsed["errors"]:
        return report
    current = book.cohort_of(tenant)
    incoming = dict(parsed["rows"])
    ch = report["changes"]
    for ref, cohort in sorted(incoming.items()):
        if ref not in current:
            ch["add"].append({"student_ref": ref, "class": cohort})
        elif current[ref] != cohort:
            ch["move"].append({"student_ref": ref, "from": current[ref], "to": cohort})
        else:
            ch["unchanged"].append({"student_ref": ref, "class": cohort})
    if mode == "replace":
        ch["remove"] = [{"student_ref": r, "class": c} for r, c in sorted(current.items())
                        if r not in incoming]
    final = {**({} if mode == "replace" else current), **incoming}
    cohorts: dict[str, set[str]] = {}
    for ref, c in final.items():
        cohorts.setdefault(c, set()).add(ref)
    if len(cohorts) > max_cohorts:
        report["ok"] = False
        _err(report["errors"], None, "class", f"more than {max_cohorts} classes for one tenant")
        return report
    report["summary"] = {k: len(v) for k, v in ch.items()}
    if not dry_run:
        book._replace(tenant, cohorts)
        report["applied"] = True
    return report
