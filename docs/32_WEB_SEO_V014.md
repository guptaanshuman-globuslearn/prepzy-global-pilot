# 32 · Public website, SEO and GEO, drafts for lawyers (v0.14, branch `v14-web`)

> Historical record (v0.14, 9 Nov 2026). It describes the product at that release and is not updated. For the current state see docs/00_START_HERE.md.

## Changed

| Area | Files |
|---|---|
| Content and facts, one place | `src/prepzy_check/site_content.py` (copy, exam coverage, FAQ, base-URL constant), `src/prepzy_check/site_legal.py` (legal drafts; retention numbers and plan prices are imported from `retention.py` and `billing.py`) |
| Generator | `scripts/build_site.py` renders every page; `--check` fails if files on disk are stale. Reads cartridges (bank sizes), `billing.PLANS`, `reports/v013.json` (benchmark table), and asserts the claims it prints (0 wrong verdicts, 0 false alarms, bound under 1%) |
| Pages (generated) | `web/index.html` (marketing home), `web/trust.html` (all 32 benchmark rows, limits, failing row shown), `web/exams/{sat,act,gre,gmat,lsat,ielts,toefl}.html`, `web/legal/{privacy,terms,refund,guardian-consent}.html`, `web/site_facts.json` |
| Hand-written assets | `web/assets/site.css` (one stylesheet, light and dark), `web/assets/site.js` (theme toggle only, about 1 KB) |
| Serving | `src/prepzy_check/site_routes.py` (`site_router`); `api.py` gains ONE line inside `if serve_web:` |
| Tests | `tests/test_site.py` (86 tests); `tests/test_guardian_gates.py` gains the 10 new public routes in `CLASSIFICATION` (intended change: that suite fails on any unclassified route) |
| Docs | this file, `docs/33_MARKETING_COPY.md` |

Routes: `/home`, `/trust`, `/exams/{slug}`, `/legal/{doc}`, `/assets/{name}`, `/favicon.svg`,
`/robots.txt`, `/sitemap.xml`, `/llms.txt`, `/llms-full.txt`. `/` is still the student app (not
changed); `web/index.html` used to be the old one-page checker (api.py already served `app.html` at
`/`; nothing referenced the old file's content).

Design: an exercise-book identity (paper, red margin rule, red-pen circle on the first wrong step,
green tick, highlighter), system serif and sans fonts (no web fonts, no images, no CDN, zero third-party
requests), inline SVG only, no inline styles (so CSP `style-src 'self'` holds), mobile-first, sticky
header with no-JS menu, 44 px targets, skip link, visible focus, reduced-motion respected, light/dark
by OS plus a toggle. All text/background pairs are AA in both themes (tested).

SEO/GEO: unique title and description per page; canonical, hreflang (en, x-default; add locales in
`site_content.LOCALES`), Open Graph and Twitter summary cards; JSON-LD Organization, WebSite,
SoftwareApplication (EducationalApplication, one Offer per plan and currency, no ratings),
FAQPage (the schema text is asserted to be visible on the page), BreadcrumbList; semantic landmarks
and one h1 per page; answer-first FAQ copy; robots.txt (allows AI crawlers explicitly, keeps `/v1/`
private); sitemap with lastmod and hreflang alternates; `/llms.txt` and `/llms-full.txt`.
The host comes from `site_content.BASE_URL_DEFAULT` (ASSUMPTION `https://global.prepzy.ai`) or env
`PREPZY_SITE_URL`; pages hold the token `{{BASE_URL}}`.

Claims policy: only docs/27 numbers, always labelled synthetic benchmark / typed working. Exam format
facts live in one `FORMAT-BLOCK` per exam page marked "to be verified" (working notes from docs/20 plus
the official URL); tests check there is exactly one block per page.

## Verified (exact commands and outputs)

```
$ PYTHONPATH=src python scripts/build_site.py
wrote 14 pages
$ PYTHONPATH=src python scripts/build_site.py --check
ok
$ python -m pytest -q tests/test_site.py tests/test_guardian_gates.py
94 passed in 10.23s
$ python -m pytest -q
546 passed in 147.19s (0:02:27)      # no failures, including the three formerly known-failing offbank tests
```
Also checked by hand: Playwright with system Chrome at 390 px and 1280 px, light and dark: no
horizontal scroll (`scrollWidth` equals viewport on /home, /exams/sat, /trust, /legal/privacy); hero and
exam-table screenshots reviewed and two layout bugs fixed (uppercase "X" in the question, mobile header wrap,
mobile coverage table now stacks). NOT run: Lighthouse (not installed here), a screen reader, real devices,
Safari/Firefox.

## Assumed or open

1. Production host `https://global.prepzy.ai` is an assumption; mailbox `contact@prepzy.ai` and the
   company address/CIN (taken from the founder's profile) are marked CONFIRM.
2. `/` serves the student app, so marketing lives at `/home` and the canonical home URL is `/home`.
   To make marketing the root, the owner must move the app (for example to `/app`) and change `HOME_PATH`.
3. No social image exists (Open Graph uses a text card). Add one and `og:image`.
4. Legal pages are drafts, still indexable and in the sitemap (brief: sitemap lists every page). Flip to
   `noindex` or drop from the sitemap until counsel signs off if you prefer.
5. Legal text: every [COUNSEL] point is a real open decision (legal bases, DPDP s.9 for minors, guardian
   method, transfers, tax, refund window, liability, governing law). Vendor names and their no-retention
   contracts are unconfirmed; the guardian flow does not exist and the pages say so.
6. The trust page shows the failing GRE Algebra off-bank row from `reports/v013.json`. The root-sum fix
   has landed since but the report was not regenerated; rebuild the site after the coordinator re-runs the
   benchmark (`PYTHONPATH=src python scripts/build_site.py`; the builder asserts the claim wording still holds).
7. Bank sizes are measured at build time (`gmat_quant` loads 750 items although its jsonl files hold more
   lines; the page uses what the loader serves).
8. Format facts are unverified by design; the exams track should update the FORMAT blocks in
   `site_content.EXAMS[*]["format"]` and rebuild.
9. Pricing section lists `billing.PLANS` only; whether live payments are enabled depends on provider keys.

## Integration with the merged v0.14 tree (follow-up on `master`)

| # | Change |
|---|---|
| 1 | `site_routes.APP_SHELL_PAGES = {app.html, offline.html}`: app-shell (PWA) pages are not marketing pages; the page-list and base-URL tests exclude them by that constant, so any other new `web/*.html` still has to be in `PAGES` and the sitemap |
| 2 | Site rebuilt (`scripts/build_site.py`) for the grown banks |
| 3 | Mock claims: GMAT Verbal (23 q / 45 min) and LSAT (2 x 25 LR) rows and "not yet" lists updated; the test now checks both ways that a row claims a mock exactly when `mocks.FORMATS` has the cartridge (no hand-kept list) |
| 4 | FORMAT blocks are generated from `content/exam_specs.json` (docs/35): every section's figures, its confidence, notes, all official source URLs and the check date (2026-11-09). TOEFL keeps "to be verified before the timer is fixed" (sources disagree); LSAT shows the August 2027 restructure. To change a fact, edit the JSON and rebuild. Tests assert each cited source, stage count/minutes and confidence appear |
| 5 | Trust page and home stats read `reports/v014.json` (32 of 32 PASS; highest "take another look" rate 5.5%, LSAT off-bank). The page still says the v0.13 run failed one slice and why |
| 6 | Guardian copy corrected: the approval flow now exists (docs/34). FAQ, pricing note, legal drafts (privacy table gains guardian evidence, reset and SSO data, retention rows; guardian page describes the real 7-day email-link flow and says it is not identity proof), llms-full and docs/33 updated. A test fails if the site says the flow is unbuilt |

**`/` left as the student app, not moved to `/app`.** The manifest `start_url` is `/?source=pwa` with
`scope: "/"`, the service worker's shell and cache key is `/`, the TWA draft uses `/?source=twa`, `/check`
redirects to `/#check`, hash routes (`#guardian/<token>`, `#reset/<token>`, `#sso/<code>`) are in emailed links, and
many tests and installed PWAs assume `/`. Moving the app touches the UX track's files and breaks installed apps for
a marketing gain that a redirect on the domain (or `PREPZY` host split: marketing on the apex, app on a subdomain)
gives without code changes. Marketing stays at `/home`.

Verified: `python -m pytest -q` gives 722 passed, 1 failed. The failure, `tests/test_robustness.py::test_student_journey_across_features`
(`KeyError: 'value'` on `q.answer["value"]`), is intermittent and not caused by this change (passes with these
changes stashed, and 3 of 4 runs with them; it picks a random item whose answer has no `value`). It belongs to the
robustness test's owner.
