# Instructions: run, verify, and continue

> Historical record (v0.9.2, Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## 1. Run (5 minutes)
```bash
unzip Prepzy_Global_v0.9.2.zip && cd prepzy-global
git log --oneline            # every change since v0.7.0 is a separate commit
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest                                           # expect 139 passed
PYTHONPATH=src uvicorn prepzy_check.api:app --port 8000    # open http://localhost:8000
```
Windows PowerShell: `$env:PYTHONPATH="src"` before the uvicorn line.

## 1b. Open the student app (v0.9)
```bash
export PREPZY_AUTH_SECRET=change-me-32-random-characters-x PROFILE_SECRET=change-me-another-32-chars-xx
PYTHONPATH=src uvicorn prepzy_check.api:app --port 8000   # http://localhost:8000 (checker: /check)
```
Create an account, take the 12-question check, then try a mock exam. Payments need test keys
(docs/18).

## 2. Verify the USP yourself
```bash
# a proven slip (GMAT): line 1 is wrong, with a number to check
PYTHONPATH=src python -m prepzy_check.cli --cartridge gmat_quant --question gmat-alg-001 \
  --working "4x - 2x = 9 - 7" "2x = 2" "x = 1" "Answer: A"
# a question we do not host: extracted, verified by code, then checked
PYTHONPATH=src python -m prepzy_check.cli --cartridge sat_math \
  --question-text "A lamp costs \$120 after a 40% discount. What was its original price? (A) \$168 (B) \$200 (C) \$72 (D) \$210" \
  --working "40% of 120 = 48" "120 + 48 = 168" "Answer: A"
# the accuracy report (about 3 minutes)
PYTHONPATH=src python -m prepzy_check.tools benchmark --per-template 100 --out reports/run
```
(The CLI enables off-bank checking through the API by default; from the CLI, the second
example runs without a key unless you use the API or `Checker(..., resolver=OffBankResolver())`.)

## 2b. Try the v0.8 student loop (API running, PROFILE_SECRET set)
```bash
export PROFILE_SECRET=change-me-to-32-random-chars
# a token for student s1 (in production your sign-in service issues this)
TOKEN=$(PYTHONPATH=src python -c "from prepzy_check.skill_profile import ProfileStore;import os;print(ProfileStore('.profiles', os.environ['PROFILE_SECRET'].encode()).issue_token('s1'))")
curl -s -X POST localhost:8000/v1/check -H "X-Student-Id: s1" -H "X-Student-Token: $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"cartridge":"sat_math","question_id":"sat-psd-001","working":"20% of 40 = 8\n40 + 8 = 48\nAnswer: B"}'
curl -s "localhost:8000/v1/plan?cartridge_id=sat_math" -H "X-Student-Id: s1" -H "X-Student-Token: $TOKEN"
```
The plan returns a twin question id that sets the same trap; check it with `question_id`.

## 2c. Turn on photo reading
```bash
export PREPZY_LLM=anthropic PREPZY_LLM_MODEL=<the model id you benchmarked> ANTHROPIC_API_KEY=...
# or: PREPZY_LLM=openai PREPZY_LLM_MODEL=... OPENAI_API_KEY=...
```
Use no-retention terms with the vendor before sending students' photos (SECURITY.md).

## 3. Other services
* White-label B2B API: `whitelabel/README.md`
* Doubt solver with the check handoff: `doubt_solver_app/README.md` (needs LLM keys)

## 4. What to build next
Read `docs/16_V08_REVIEW.md` (what changed and the ordered next steps), then
`docs/13_NEXT_PHASE.md` phases A to F, starting with the real-script benchmark.

## 5. Working with git
* `main` holds releases; tags `v0.7.0` (as received) and `v0.8.0`.
* One change per commit, message `type(scope): summary` (fix, feat, docs, test, chore).
* Before tagging a release: `python -m pytest`, `PYTHONPATH=src python -m prepzy_check.tools content-audit`,
  then regenerate `release_record.json` (step below) and add a CHANGELOG entry.
* `PYTHONPATH=src python -c "from prepzy_check.release import write_record; write_record('.')"`
