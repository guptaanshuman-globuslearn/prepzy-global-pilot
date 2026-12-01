# Helper branch inventory (18 Nov 2026, Round 5 hygiene)

Base: `feature/content-review-hardening` at `c67e8b8`. "Ahead" = commits on the helper not on the base. Nothing was merged.
Worktrees are under `/home/claude/wt/<name>`. Other non-helper branches: `main` (0 ahead, not inspected further),
`feature/math-transcription` (0 ahead, already merged).

## Already merged (0 ahead): nothing to do, branch can be deleted once the remote exists

audit, chat, checkerv2, ci, cms, engsat, flake, level, r5a, r5app, r5c, r5kit, r6, r6t, sso, and this branch (r5hyg).
All are ancestors of the base. Their worktrees are clean, except r5app (3 uncommitted files) which should be looked at before
the worktree is removed. (SESSION_STATE.md lists audit, ci, chat, cms and engsat as "not merged"; that line is out of date,
git shows them merged.)

## Not merged (ahead of base)

| Branch | Ahead / behind | Files vs base | What the WIP snapshot holds | Uncommitted | Recommendation |
|---|---|---|---|---|---|
| helper/seedsat | 11 / 89 | 12 files, +4,684 | `seed_gen_sat.py` (+tests), 520-line decisions log, `spend_seed_sat.jsonl` (US$1.82), 18 SAT Math families, CHANGELOG | 5 | Merge after review (code, tests, ledger); rebase first, it is 89 commits behind |
| helper/seedgre | 11 / 89 | 323 files, +5,618 | `seed_gen_gre.py` (920 lines), tests, drafter routing (luna medium, gpt-5.5 hard), 17+ accepted families, `cartridges/gre_quant/generated/seedgre_qc2026.jsonl` (150) and `exam2026.jsonl`, decisions and ledger (US$23.19) | 53 | Commit the 53 pending files first; then merge the code and ledger, review the 300+ generated cartridge files separately (content freeze: nothing new generated) |
| helper/seedgmat | 12 / 89 | 254 files, +3,027 | `seed_gen_gmat.py`, tests, 5 hard GMAT seed families accepted, decisions runs 1-2, ledger (US$13.08) | 6 | Merge after review; DI items stay "coming soon" (D15) |
| helper/engsgre | 7 / 29 | 13 files, +6,419 | `seed_gen_gre_verbal.py` (1,223 lines), tests, 391 hidden GRE Verbal items, 2,598 decisions, ledger (US$5.48), includes a merge of the base | 0 | Hold, not close: English-section work is frozen (brief Part 4 item 3, deferred list) and the extra spend is pending an owner decision. Keep the branch; merge only if the owner approves |
| helper/enggmat | 5 / 89 | 15 files, +7,636 | `seed_gen_gmat_verbal.py` (864 lines), tests, 388 hidden GMAT Verbal items, 3,339 decisions, ledger (US$6.89), BLUEPRINTS.md edit, 4-line `english_reading.py` change | 0 | Same as engsgre: hold pending owner decision; rebase before any merge (89 behind) |
| helper/t5 | 5 / 29 | 21 files, +2,011 / -37 | Task 5: canonical `gen.*` misconceptions (`misconception_merge.py`, family_gen dated model flags), no-transfer message and API field, provisional mastery fix, ledger property tests, `web/app.html` edit | 3 | Merge after review: it is product code with tests and no generation cost beyond US$3.43; run the full suite first |
| helper/r5b | 3 / 29 (moving) | 113 files, +1,379 / -1,601 | Round 5 B phase 2: home v2 generator, demo pack, `/how-we-verify`, claims registry, tests; regenerated marketing pages | 0 | Merge after the claims-versus-flags check; it was still being updated (base merged into it seconds before this inventory), so re-check counts when merging |

## Notes

- "Behind" of 89 on the seed and English branches means they predate the Round 4 and 5 merges; expect conflicts in
  `CHANGELOG.md`, `docs/content/BLUEPRINTS.md` and `reports/generation/` ledgers.
- Ledger files are duplicated across worktrees (identical copies), so merging must not append the same lines twice
  (see `spend_report.md`).
- Uncommitted files in seedgre, seedgmat, seedsat, t5 and r5app are not on any branch; they are lost if the worktrees are
  removed. Commit them (or copy them) before cleanup. This helper did not touch them.
- Reviewing the large generated item files was not done here (read-mostly scope).
