# Prepzy Global: architecture and developer notes (20 Nov 2026)

Read this first. It explains what the product is, how it is put together, where to find things, and which rules must never be broken. Everything is taken from the repository on this date; where something is unproven it says so.

## 1. What the product is

Prepzy Global is maths prep for the SAT (Math), GRE (Quant) and GMAT (Quant). A student writes or types their working on a question; Prepzy finds the **first provably wrong step** and names the mistake, then gives a similar question to try. The central rule: **code decides, a model never does.** A step is called wrong only when the maths engine or the answer key proves it. Models are used to read handwriting, phrase explanations and (optionally) tutor, and they can at most ask the student to look again.

## 2. Architecture

```mermaid
flowchart TB
  subgraph Clients
    W["Student web app<br/>web/app.html (PWA)"]
    M["Marketing site<br/>/home, /sat, /gre, /gmat (generated)"]
    F["Flutter app<br/>mobile/prepzy_app (not yet compiled)"]
    S["Staff CMS<br/>/cms"]
    A["Operator page<br/>/admin"]
  end
  subgraph Edge
    LB["Load balancer: TLS, trusted proxies"]
  end
  subgraph App["One FastAPI process (uvicorn prepzy_check.api:app)"]
    API["api.py: student routes /v1/*"]
    SITE["site_routes + marketing_copy: pages, CMS copy tokens"]
    CMS["cms_*: roles, 2-person changes, content, flags, AI routing"]
    CHK["checker.py: the check<br/>engine (maths) + answer key + decide"]
    PRAC["practice, adaptive, learning, mocks, journey"]
    TR["transcribe: photo and ink reading, student confirms every uncertain line"]
    AI["ai_cost + ai_routing: all model calls metered, capped, fail closed"]
    BILL["billing, limits, consent, guardian, erasure, retention"]
  end
  subgraph Content["Question banks"]
    CART["cartridges/*: questions.jsonl, skills, traps"]
    GATE["serve_gate.py: only proved or human-approved items<br/>load_cartridge = single choke point"]
    AUD["bank_integrity.py: audit, quarantine"]
  end
  subgraph Data
    PG[("PostgreSQL 16<br/>SQLite for local and tests")]
  end
  subgraph Providers["External (keys only for features switched on)"]
    LLM["OpenAI / Anthropic"]
    MP["Mathpix"]
    PAY["Razorpay, Stripe"]
    SMTP["SMTP (SES Mumbai)"]
  end
  SCH["scheduler: scripts/daily_jobs.py<br/>retention, monitors, reports"]
  W --> LB
  M --> LB
  F --> LB
  S --> LB
  A --> LB
  LB --> API
  LB --> SITE
  LB --> CMS
  API --> CHK
  API --> PRAC
  API --> TR
  CHK --> GATE
  PRAC --> GATE
  GATE --> CART
  AUD --> CART
  API --> BILL
  TR --> AI
  CHK -. phrasing only .-> AI
  AI --> LLM
  TR --> MP
  BILL --> PAY
  API --> SMTP
  API --> PG
  CMS --> PG
  SCH --> PG
```

One image serves everything. Scale by adding containers (one worker each). `docker-compose.yml` shows four services: `db`, `migrate` (once per release), `app`, `scheduler`.

## 3. Code map

| Area | Where | Notes |
|---|---|---|
| The check (start here) | `src/prepzy_check/checker.py` | Header docstring lists the seven steps. Engine in `engine/`. |
| API | `api.py`, `app_routes.py`, `journey_routes.py`, `commercial_routes.py` | Routes under `/v1`. |
| Question banks | `cartridges/<exam>/` | `cartridge.py` loads them. `catalog.py` says which exams are live. |
| Serve gate | `serve_gate.py`, `cartridge.py` | See section 4. |
| Bank generation | `seed_gen_*.py`, `family_gen.py`, `templates*.py`, `geofig.py` | Generated items are labelled by origin and difficulty. |
| Audit and review | `bank_integrity.py`, `auto_review.py`, `level_audit.py`, `scripts/strict_5h_report.py` | Reports in `reports/strict_5h_20261119/`. |
| Transcription | `transcribe.py`, web `inkMount` | Off by default (`transcription_v2`). Student confirms every uncertain line. |
| Thinking Space | `web/app.html` (`bothmode`, `#privnote`) | Write, Type or Both. Private notes stay on the device. |
| Marketing site | `site_*.py`, `scripts/build_site.py`, `web/` | Pages are generated; edit the source, not `web/*.html`. Copy is CMS-configurable (`marketing_copy*.py`, tokens `{{COPY:key}}`). Company details in `site_content.py`. |
| CMS | `cms_*.py` | Roles, two-person approval for retire/restore, content revisions, feature flags (`flags.py`), AI routing. |
| Money and limits | `billing.py`, `limits.py`, `ai_cost.py` | Daily/monthly AI caps fail closed to code-built text. |
| Privacy | `consent.py`, `guardian.py`, `erasure.py`, `retention.py` | Minors need guardian approval for AI processing. |
| Database | `db.py`, `migrate.py`, `migrations/` | Postgres in production. |
| Mobile | `mobile/prepzy_app/lib/` | Flutter. `tool/verify.sh` builds and tests. |
| Tests | `tests/` (unit), `tests/e2e/` (browser) | See section 6. |

## 4. The rules that must not be broken

1. **A model never decides correctness.** Do not add a path where a model verdict marks a step wrong.
2. **Serve gate.** In the three open banks (`sat_math`, `gre_quant`, `gmat_quant`) an item is served only if the deterministic checks pass AND (its key is proved by code OR a person's approval is on record). The only way to load questions is `cartridge.load_cartridge` (`include_unserved=False` by default). Admin and generator code passes `include_unserved=True`; a grep test enforces the allow-list. Skills with fewer than 20 servable items are dropped.
3. **Fail closed.** AI over budget, missing key, unconfirmed transcription: fall back to code-built text or refuse. Never guess.
4. **Transcription:** nothing is preselected; the student confirms uncertain lines; no silent correction.
5. **Claims guard:** marketing text must not claim what is unproven (checker coverage, human review, diagrams). Tests in `tests/test_r7_conditional_claims.py`.
6. **Secrets** live only in the host secret store. Never commit `.env`.
7. **Commits** carry only the attribution lines the project owner sets.

## 5. Run it locally

```
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
uvicorn prepzy_check.api:app --reload      # student app at /, site at /home, CMS at /cms (set PREPZY_CMS_DEV_LOGIN=1 locally)
python scripts/build_site.py               # regenerate marketing pages after editing site_*.py
```
`docker compose up` runs the full stack (see the hosting sheet `docs/HOSTING_PILOT_PACKAGE.md`).

## 6. Testing

- Unit tests are heavy on memory: run per file (`python scripts/test_stages.py --expr fast` gives the marker expression). Parallel runs can be OOM-killed. Last full per-file run (20 Nov): 1,819 passed, 0 unexplained failures after the fixes in the CHANGELOG.
- Browser tests: `python -m pytest tests/e2e -m e2e` (Playwright and Chromium). Fixtures in `tests/e2e/conftest.py`. Set `PREPZY_TRANSCRIPTION_V2=1` for ink tests.
- Screenshots at six widths, light and dark: `tests/e2e/test_e2e_viewports_r8.py` writes to `reports/strict_5h_20261119/screenshots/`.
- Render sweep of every served item's maths: `scripts/render_sweep.py`.
- Flutter: `bash mobile/prepzy_app/tool/verify.sh` on a Mac (see `docs/FLUTTER_MAC_STEPS.md`).

## 7. Known gaps (do not promise these to students)

- 2,246 items are held back because their keys are not proved by code and no person has approved them. The list is `reports/strict_5h_20261119/review_queue.csv`. No approvals exist yet. The CMS cannot yet open held-back items for editing (only served items); review is through the command-line tools.
- Checker coverage on unseen questions is below the 95% target (91.9% on the tuned corpus). The judge-first checker (`checker_v3`) is not started.
- Handwriting reading has no real-student evidence. Flutter has never been compiled. No penetration or load test. Legal pages are drafts for counsel.
- Of the 300 items in the frozen level-review sample, 56 were later retired from the bank.

## 8. Where to read next

`docs/DEVELOPER_HANDOVER_2026-11-19.md` (hosting), `docs/42_DEPLOY_V016.md` (deploy and launch checklist), `docs/03_CARTRIDGES.md` (banks), `docs/48*` (CMS), `docs/54*`, `docs/65a_TRANSCRIPTION_ROLLOUT_RUNBOOK.md` (transcription), `CHANGELOG.md`, `reports/strict_5h_20261119/handoff.md`.
