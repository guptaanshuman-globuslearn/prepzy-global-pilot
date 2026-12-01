# v0.9.2 next-upgrade candidate: photo review, learning handoffs and measurement

> Historical record (v0.9.2 candidate, Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

This is an **unreleased candidate**. It does not change the checker verdict policy or the release
benchmark gate.

## Student photo journey

1. The authenticated student app uploads up to four client-resized photos to
   `POST /v1/check/photo/preview`.
2. The server consumes one `check` unit before invoking the photo reader and returns the extracted
   lines with read-confidence indicators. It does not issue a mathematical verdict at this stage.
3. The student edits the transcription in the app and explicitly confirms it.
4. `POST /v1/check/photo/confirm` runs the existing fail-closed checker against the confirmed text.
   The short-lived preview ticket is random, account-bound, expires for access after 15 minutes, and is
   single-use. Confirmation does not charge a second check unit.
5. A preview may be restored after a page refresh through
   `GET /v1/check/photo/preview/{preview_id}`. The database stores the OCR transcription and
   associated question reference while the ticket exists; original photo bytes are not stored.
   Expired tickets are pruned lazily on a subsequent photo preview or confirmation request (the
   current candidate does not yet run a separate scheduled retention worker).

The older `POST /v1/check/photo` endpoint remains for backwards compatibility with trusted API
integrations. The student web app uses the review/confirm flow. `/check` redirects to `/#check`
so old bookmarks enter the authenticated app instead of a duplicate unauthenticated page.

## Student-app handoffs

Wrong answers in practice feedback, wrong items in mock review, and entries in the mistake notebook
now have a **Check my working** action. The linked question ID is carried into the checker so a
bank-item attempt can be matched and, where the existing persistence/tutor eligibility rules allow,
become available to the mistake notebook and Talk it through.

## Latency telemetry

The API records only route name, duration in milliseconds, HTTP status and timestamp for typed
checks, photo preview, photo confirmation and the legacy photo route. It does not store student
working, photo bytes, question text or student identifiers in the latency table. Responses also
carry `X-Prepzy-Latency-Ms`. The browser displays typed round-trip time and separates photo-read /
upload time from the subsequent verification time; time spent by the student correcting OCR is
not counted as processing latency.

For an operator report, use the SQLite database configured by `PREPZY_DB` and query:

```sql
SELECT feature,
       COUNT(*) AS requests,
       ROUND(AVG(duration_ms), 1) AS mean_ms,
       ROUND(MAX(duration_ms), 1) AS max_ms
FROM request_latency
WHERE created >= datetime('now', '-7 days')
GROUP BY feature;
```

For p50/p95, export the same filtered `duration_ms` values to the deployment's metrics system.
A single-node SQLite aggregate is not a substitute for production percentile monitoring.

## Real-photo benchmark contract

`prepzy_check.photo_benchmark.run_photo_benchmark` accepts a JSONL manifest and a directory of
consented, labelled photos. Each line has this shape:

```json
{"case_id":"p001","cartridge":"sat_math","question_id":"sat-alg-001","images":["p001-page1.jpg"],"expected_lines":["3x + 5 = 20","3x = 15","x = 5"],"expected_wrong":false,"expected_first_wrong_line":null}
```

`expected_wrong` is the human label for whether a proof-backed error exists. When true, set
`expected_first_wrong_line` to the annotated 1-based location. The harness reports character error
rate, line / complete-solution exact match, proof-backed false-wrong rate on clean cases, first-wrong
line localisation accuracy and abstention rate. It includes a 95% Wilson interval for the
false-wrong proportion. It refuses missing files and paths outside the supplied image directory.


Example runner (supply your configured vision provider and your consented photo corpus):

```python
import json
from engine.providers.http import from_env
from prepzy_check.cartridge import load_all
from prepzy_check.checker import Checker
from prepzy_check.photo_benchmark import run_photo_benchmark
from prepzy_check.plugins import VisionLLMReader

llm = from_env()
checker = Checker(load_all("cartridges"), llm=llm, reader=VisionLLMReader(llm))
report = run_photo_benchmark(checker, "photo_manifest.jsonl", "labelled_photos")
with open("photo_benchmark_report.json", "w", encoding="utf-8") as out:
    json.dump(report, out, indent=2)
```

Before making accuracy claims, collect at least 300 independently labelled photo solutions across
phone models, lighting, handwriting styles, page layouts and multi-page work. For the harness's
two-sided 95% Wilson interval, demonstrating a false-wrong upper bound below 1% with zero observed
false alarms requires approximately 381 clean (known-correct) cases specifically. Include both correct
and deliberately incorrect workings, and stratify the report by subject and input conditions.
The harness does not create evidence by itself: without a labelled, representative photo corpus,
real handwriting accuracy remains **unmeasured**. Keep synthetic / TranscriptReader tests separate
from the real-photo results.

## Known limitations carried forward

- OCR transcription text is temporarily stored in SQLite for page-refresh recovery. Preview access
  expires after 15 minutes, but physical deletion is currently lazy (on a later photo action), not
  guaranteed by a scheduled retention job. Add a purge worker and align it with the P1 data-lifecycle
  work before a public launch.
- No real-photo dataset was supplied with this source archive, so no real-world handwriting
  accuracy or false-wrong rate can be reported yet.
- This change adds instrumentation, not model-side latency optimisation. Actual p50/p95 latency
  improvements require measurements on the target deployment and provider.
- Minor consent / age assurance, account erasure, auth lifecycle and payment-event hardening remain
  P1 launch blockers from the independent review.
- The clean typed benchmark and GMAT Quant off-bank attribution gate remain red. This candidate is
  not a release tag and does not change that gate.
