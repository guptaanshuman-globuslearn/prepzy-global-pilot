# Verified Step-Check API (white label)

The Prepzy Check engine as a multi-tenant B2B API with no Prepzy branding. Full guide:
[../docs/12_WHITE_LABEL.md](../docs/12_WHITE_LABEL.md).

```bash
cp tenants.example.json tenants.json        # set each tenant's key_sha256
TENANTS_FILE=whitelabel/tenants.json uvicorn verify_api:app --app-dir whitelabel --port 8100
```

Tests: `tests/test_v2.py::test_whitelabel_tenants_are_isolated_and_limited`.

## Institute pilot kit (library + CLI, not API routes)

`roster.py` imports a CSV roster (`student_ref` required; `class` optional; `name` and `email` are
ignored and never stored) with strict row-numbered validation and a dry run. `class_dashboard.py`
returns the class misconception view (aggregate only, cells under 5 students suppressed, every rate
with its 95% interval). `pilot_cli.py` runs both. Pilot docs: `../docs/pilot/`.
