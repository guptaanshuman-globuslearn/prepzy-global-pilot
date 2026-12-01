# 12 · White label: the Verified Step-Check API

Status: current for v0.19.1.

`whitelabel/verify_api.py` offers the checker to other businesses under their brand: coaching
chains (SAT/GMAT institutes), tutoring companies, school platforms and other edtech apps. It is a
separate FastAPI application from the Prepzy student app and shares only the checker, the engine and
the cartridge files. The image contains the folder, but neither the image's default command nor
`docker-compose.yml` starts it: run it as its own process.

| Feature | How |
|---|---|
| No Prepzy branding | Responses carry no product name; the engine's internals are removed |
| API keys | One per tenant; only its SHA-256 is stored (`tenants.json`) |
| Exam access | Each tenant lists the shared cartridges it bought |
| Bring your own bank | `private_dir` loads the tenant's cartridges, namespaced `tenant:cartridge`, invisible to others |
| Rate limits | Per tenant, per minute (429 when exceeded) |
| Remediation | The tenant's own doubt-solver URL in the handoff, or none |
| Class insights | Optional `cohort` code on a check (a class or batch code, never a name); `GET /v1/cohorts/{cohort}/insights` returns what the class gets wrong most, by misconception and stage, with a class drill |
| Student data | None accepted: tenants keep their own student records |

Routes: `GET /health`, `GET /v1/cartridges`, `POST /v1/check`, `GET /v1/cohorts/{cohort}/insights`. Every
route except `/health` needs the header `X-API-Key`: 401 for an unknown key, 404 for a cartridge the key does
not include, 429 over the per-minute limit. The check runs on proofs and the answer key alone: no model is
called, so the AI budgets and consent gates of the student app do not apply here.

```bash
python -c "import hashlib;print(hashlib.sha256(b'YOUR-KEY').hexdigest())"   # into tenants.json
TENANTS_FILE=whitelabel/tenants.json uvicorn verify_api:app --app-dir whitelabel --port 8100
curl -H "X-API-Key: YOUR-KEY" -H "Content-Type: application/json" -X POST \
     localhost:8100/v1/check -d '{"cartridge":"sat_math","question_id":"sat-alg-001",
     "working":"3x + 5 = 20\n3x = 25"}'
```

## Limits of this service

- Tenants are read once at start from the JSON file named by `TENANTS_FILE` (`whitelabel/tenants.example.json`
  shows the shape). The file holds key hashes: mount it from the secret store. Changing a tenant needs a restart.
- The rate limiter and the cohort counts are in memory, per process: run one process, and expect class
  insights to reset on restart.
- CMS overlays and pulls live in the student app's database; this service reads the cartridge files only, so
  it serves the file version of every item.
- It has no deployment workflow of its own (docs/42 covers the student app).

## Institute pilot kit

Library and command line, not API routes: `whitelabel/roster.py` imports a CSV roster (`student_ref`
required; `class` optional; names and e-mail addresses are ignored and never stored), and
`whitelabel/class_dashboard.py` returns the class misconception view (aggregate only, cells under 5 students
suppressed, every rate with its 95% interval). `whitelabel/pilot_cli.py` runs both. The pilot documents are
`docs/pilot/PILOT_ONE_PAGER.md` and `docs/pilot/PILOT_AGREEMENT_TEMPLATE.md`. Tests:
`tests/test_v2.py` (tenant isolation and limits), `tests/test_v08_cohorts.py`, `tests/test_v17_pilot_kit.py`.
