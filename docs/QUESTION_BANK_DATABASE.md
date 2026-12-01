# Question bank in a database (20 Nov 2026)

**FILES REMAIN THE SOURCE OF TRUTH.** Nothing in production reads the database until the team sets `PREPZY_BANK_SOURCE=db`. The default is `files`, and in that mode the app behaves exactly as before. The database is a copy filled from an export, so it can be rebuilt at any time and can never be ahead of the files.

## Why
The owner wants the app to be able to fetch questions from a database (PostgreSQL 16 in production, MySQL or SQLite where needed) so the bank can be kept, queried and backed up apart from the code. This change delivers the pieces, switched off.

## Layout
```
cartridges/<bank>/...          source of truth (questions.jsonl, generated/, imported/, retired/*.json, review/decisions.jsonl)
src/prepzy_check/bank_export.py  files -> package
src/prepzy_check/bank_db.py      adapter (sqlite3 / psycopg / pymysql), importer, reader
src/prepzy_check/bank_source.py  read-through source + start-up check, called by cartridge.load_cartridge
bank_export/schema_{postgres,mysql,sqlite}.sql   the tables (committed)
bank_export/<bank>/{cartridge.json,items.jsonl,decisions.jsonl} + manifest.json   generated, not committed (about 28 MB)
scripts/bank_export.py, scripts/bank_import.py
```
Tables: `bank_cartridge` (manifest, version), `bank_skill`, `bank_item` (id, cartridge, skill, difficulty, `item_json`, `serve_status`, `serve_reason`, `tier`, `retired` + `retired_reason`, `content_hash`, `version`, `source`, `updated_at`), `bank_decision` (the review decisions, whole history), `bank_meta` (`bank_hash`, `imported_at`). Index `(cartridge, skill, difficulty, serve_status)` serves "fetch by cartridge, skill and difficulty". JSON is JSONB on PostgreSQL and canonical text on MySQL and SQLite.

`bank_item` holds EVERY item, including drafts, retired and gate-withheld ones, with the reason. `serve_status` is `served` or `withheld`; `serve_reason` starts with a kind: `review_status` (not approved), `retired` (level / quarantine / blind_review), `invalid`, `gate` (serve gate: `check_failed`, `human_review_required`, or a skill under 20 verified items). An id repeated among withheld lines gets a unique `uid` (`id#file:line`).

## Export, import, switch
```
python scripts/bank_export.py --out bank_export/            # deterministic; only generated_at in manifest.json changes
python scripts/bank_import.py --db sqlite:///bank.db --dry-run
python scripts/bank_import.py --db postgresql://user:pw@host/db   # creates the tables if missing; --prune removes rows the export dropped
python scripts/bank_import.py --db mysql://user:pw@host/db        # needs: pip install pymysql
```
Import is idempotent: rows are matched by `(cartridge, uid)` and rewritten only when `content_hash` changed, so running it twice changes nothing. `--dry-run` reports inserts, updates, unchanged and stale rows and writes nothing. PostgreSQL needs the `postgres` extra (`psycopg`). The bank tables may sit in the same database as `DATABASE_URL` or in their own.

To switch (staging first):
```
PREPZY_BANK_SOURCE=db
PREPZY_BANK_DB_URL=postgresql://...
PREPZY_BANK_EXPECTED_HASH=<bank_hash from the export's manifest.json>
```
Back to files: unset `PREPZY_BANK_SOURCE` and restart. `cartridges/<bank>/` folders must still be present (the app lists banks from them and other features read diagnosis files there).

In db mode `load_cartridge` builds the same `Cartridge` and `Question` objects from the rows (tested: all 6,730 served items equal field for field to files mode). **Every item still passes the serve gate**: approvals are read from `bank_decision` with the same rule (a reviewer string naming a tool does not count), the stored `serve_status` is never trusted on its own, and retired or unapproved rows are never loaded, even if someone edits their status in the database.

Start-up check: on the first read the app compares `bank_meta.bank_hash` with `PREPZY_BANK_EXPECTED_HASH` (or `bank_export/manifest.json` if present). A different or missing hash stops start-up. `PREPZY_BANK_ALLOW_MISMATCH=1` overrides it deliberately and logs a warning. An import that leaves stale rows (without `--prune`) does not record the hash, so such a database is refused.

## How content changes flow into the database
- **CMS publishing and revisions** (`cms_content.py`) are overlays held in the application store and applied in memory on top of the files. They reach the files only through the existing export (`python -m prepzy_check.cms_content export`) and a reviewed commit. Then run `bank_export.py` and `bank_import.py`. Publishing in the CMS does not write the database directly.
- **Retirement** is the three `retired/*.json` files. Export marks those items `retired=1` with the list name; the importer updates the rows; db mode never loads them.
- **Approvals** are `review/decisions.jsonl`; they become `bank_decision` rows and decide the gate in db mode.
- **Difficulty relabels** (`retired/level.json`) are applied to `item_json.difficulty`; the original is kept in `difficulty_original`.
Release routine: change files, export, import to staging, check the new `bank_hash`, set `PREPZY_BANK_EXPECTED_HASH`, deploy.

## Backups
Back up the bank database with the rest of the database (managed PostgreSQL daily backup, tested restore). It is reproducible from the repository, so the backup is a convenience, not the only copy. Keep each release's `manifest.json` (it carries the `bank_hash`). To roll back, import the previous export with `--prune` and set the matching expected hash.

## Not done yet
Authoring in the database (the CMS still writes overlays, not rows), loading banks without the cartridge folders, a committed export, and a trial of the MySQL and PostgreSQL paths against real servers (only SQLite is exercised in tests; the SQL is portable and the schemas are provided).

## Tests
`tests/test_bank_export.py`, `tests/test_bank_db.py` (run each file on its own).
