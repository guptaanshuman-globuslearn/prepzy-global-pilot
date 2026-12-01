# Owner decisions

The register of decisions the owner has made, and of questions still open. A build step behind an **[APPROVAL]** gate
starts only when its decision is recorded here as approved.

## Decided (16 Nov 2026, next-steps brief, first batch)

| # | Question | Decision | Effect |
|---|---|---|---|
| D1 | Which workstream goes first? | **Workstream A (question quality and exam level) first**, before consent/legal, CMS and UI | This session: GSM8K removal, level audit, blueprint draft |
| D2 | GSM8K items in SAT and GRE | **Delete** (no "foundations" mode) | 800 items retired from the served banks (`cartridges/<cid>/retired/`); re-import into an exam bank is refused by code |
| D3 | OpenAI spend cap for this phase | **US$150** | Per-job caps below; every job stops at its cap and logs per call to `reports/generation/spend.jsonl` |
| D4 | Mathpix | Stays off until transcription V2 is switched on | No Mathpix spend this phase |
| D5 | Undated `gpt-6-luna` | **Replace with dated models** for content jobs | Confirmer `gpt-5.4-2026-03-05`; diagnosis proposer `gpt-5.4-mini-2026-03-17`; drafter stays `gpt-5.5-2026-04-23` |
| D6 | CMS role table (brief section 8.1) | **Approved** | Owner, Content lead, Reviewer, Writer, Marketing editor, Support, Analyst, Automation; two-person rule includes automation; 2FA for all staff |
| D7 | Chat approach | **One assistant** ("Ask Prepzy" with contexts), not separate Atlas/Vedica characters | Marketing chat answers only from site facts |
| D8 | Transcription V2 rollout | **Approved**: flag, 5% then 25% then 100%, auto-pause on the line-correction rate's 95% upper bound | Thresholds set in the Session 1 contract |
| D10 | `docs/content/BLUEPRINTS.md` incl. targets (section 5.2) | **Approved as drafted** (16 Nov 2026) | Generation (A4) may start within the per-job caps |
| D11 | Scope of this build | Owner: "try to finish all sessions and all work in this build". Pushback recorded: workstreams A-F are several sessions; this build does A (exam level) first and as much of the rest as can be finished with tests | Order: A4 generation, then the remaining items by priority |
| D9 | Official blueprint sources | **Approved**: web search of College Board, ETS and GMAC pages | `docs/content/BLUEPRINTS.md` (approved, D10) |

### Per-job spend caps proposed under D3 (US$150 total)

| Job | Cap (US$) | Basis |
|---|---|---|
| A4 SAT Math generation and confirmation | 40 | Session 2 spent US$21.68 for 52 families; SAT needs the most new families |
| A4 GRE Quant generation (QC, multi-answer, numeric entry, data sets) | 35 | new formats need new spec features |
| A4 GMAT Quant and Data Insights generation | 35 | DI formats are new |
| A5 distractor replacement | 15 | proposals by the mini model, confirmation by `gpt-5.4` |
| A6 key contracts | 10 | proposals by the mini model; code verifies |
| A2 model part of the level audit (sampled) | 5 | target band judgement, code decides the flag |
| Reserve | 10 | re-runs after review findings |

## Round 4 (17 Nov 2026, `docs/inputs/PREPZY_ROUND4_BRIEF.md`)

| # | Question | Decision | Effect |
|---|---|---|---|
| D12 | OpenAI spend cap for Round 4 | **US$400** | Per job: checker corpus 60, Checker v2 evaluation parsing 40, misconception canonicalisation and second families 80, harder items and blueprint gaps 120, independent audit 40, chat evaluation 40, reserve 20 |
| D13 | Checker coverage floor | **95% of typed in-scope working** (owner raised it from the proposed 85%), with 0 wrong verdicts and 0 false alarms (95% upper bound under 1%). Owner: OpenAI models (for example gpt-4.1 or gpt-6-luna) may also read handwriting | Pushback recorded: 95% with zero wrong verdicts may not be reachable on unfamiliar work without weakening proof; the safety bar wins and the gap is reported with its causes |
| D14 | Difficulty mix | **Approved**: hard at least 30%, easy at most 25% per skill (SAT Math, GRE Quant, GMAT Quant); DI gets its own table | Session 4.3 |
| D15 | GMAT Data Insights | **"Coming soon" until it passes** its level gate and the independent audit, enforced in code | Session 4.0/4.3 |
| D16 | Marketing chat | **Approved as in M5**: site facts only, no account, optional email, its own CMS limit, on/off switch and spend cap, sales and support to the contact form | Session 4.4 |
| D17 | `docs/VISION.md` | **Write verbatim** from brief sections V and V.2 with today's values re-measured; the owner signs off | Session 4.0 |

## Decided (17 Nov 2026, end of Session 4.1)

| # | Question | Decision | Effect |
|---|---|---|---|
| D18 | `docs/VISION.md` | **Signed off** by the owner | VISION.md marked owner-approved |
| D19 | Sending student data to OpenAI and Mathpix | **Allowed with consent given at sign-up** (owner). Pushback recorded and kept: a possible minor still needs the guardian's approval (privacy law, not product choice); consent stays revocable and recorded per version | Sign-up gains an explicit, versioned "AI processing" consent; the guardian gate stays |
| D20 | Model choice | **Be economical**: the cheapest dated model that passes the task's own evaluation | Every paid job records why its model was chosen |
| D21 | Coverage ambition | Owner: with the API keys, be more confident in coverage. Agreed for coverage (more model calls, a second parser that must agree); the 0 wrong verdicts and 0 false alarms bar does not move | Session 4.1 follow-up |
| D22 | Scope | Owner: "I want all tasks to be completed" | The queue in `docs/HANDOVER_FABLE.md` runs to the end of Session 4.8 |
| D24 | GitHub | **Repository** `https://github.com/arunreddy1989/Prepzy-Global-Exams` | Push after a clean full-history secret scan; CI runs there |
| D25 | Chat evaluation budget | **US$30 approved** (recorded 17 Nov, approved 18 Nov 2026) for the paid chat evaluation; replaces the US$40 job cap | `eval/chat/run.py --live --cap-usd 30`, ledger `reports/generation/spend_chat_eval.jsonl` |
| D23 | Licences (O5) | **The owner owns all licences** (Gilroy, Font Awesome, Flaticon and the old UI kit assets) | Assets from the kit may ship; keep the licence files with them |

## Open (asked, waiting for the owner)

| # | Question | Status |
|---|---|---|
| O1 | GitHub repository URL | **Given**: `https://github.com/arunreddy1989/Prepzy-Global-Exams` (remote `origin` set; not yet pushed). Still needed: push access for the session (a token or the GitHub connector) |
| O2 | Logo folder (01) of the old UI kit | Owner said it will be sent; the uploaded `Prepzy_Previous_UI_Kit.zip` (33.5 MB) is truncated: it has no zip directory and cannot be opened, so it must be re-sent (or split). Owner, 17 Nov 2026: the kit is at `Desktop/prepzy-global/Claude outputs/Prepzy_Previous_UI_Kit.zip`; check that this copy opens |
| O3 | Which illustrations to keep from the old kit | Waiting for O2 |
| O4 | Dashboard chat Word document | **Received 16 Nov 2026**; converted to `docs/inputs/DASHBOARD_CHAT_DOUBT_SOLVER_LOGIC.md` for Workstream E (M5/M6). It describes a Class 6-12 doubt solver; mapping it onto the one-assistant decision (D7) is a Workstream E task |
| O5 | Gilroy, Font Awesome, Flaticon licences | **Closed (D23)**: the owner owns them |

## Pending decision (18 Nov 2026)

| # | Question | Status |
|---|---|---|
| D26 | **English-section extension spend**: the English-section seed generation (SAT Reading and Writing, GRE Verbal, GMAT Verbal) was run beyond the D12 US$400 pool. The ledgers record US$25.45 (SAT R&W 13.08, GMAT Verbal 6.89, GRE Verbal 5.48); earlier notes mention a budget of about US$45. Total spend across all ledgers is US$258.18 against D12 US$400 (see `reports/round5/spend_report.md`) | **Pending, needs the owner**: approve the extension (and its amount: the recorded US$25.45, or a US$45 cap), or reject it. No further English-section generation until decided (content freeze, docs/67 Part 4) |
| D27 | **Checker v2 and the D13 floor** (raised by the Checker v2 helper, 18 Nov 2026): after the code-side work typed in-scope coverage was **81.9%**; after the funded prompt change, helpers and re-score (docs/59 section 4j, US$10.4 spent of the US$40 cap, stop US$38) it is **89.4%** (95% 88.5-90.2; SAT 86.1, GRE 88.2, GMAT 94.9) with 0 wrong verdicts (upper 0.12%) and 0 false alarms (upper 0.27%) against the 95% floor with 0 wrong verdicts and 0 false alarms; the rest cannot be closed by code without trading the safety bar (docs/59 section 4i). Still short of 95%: the honest ceiling with the safety rule kept is about 91-93% on this corpus. A paper 95% needs accepting a right final answer with unread lines, which the corpus cannot test, so it was NOT done. Choose: (a) keep 95% and fund a formaliser prompt change (whitelisted counting, primes, median and mode helpers), a full typed re-score (up to about US$11, over the US$10 helper cap) and a real, consented calibration set; (b) set the floor to what is measured and safe (the evidence supports about 82% now, a ceiling in the high 80s); (c) keep Checker v2 off. Also needed before any staging: who reviews judged checks (the kill switch counts only reviewed outcomes, docs/59 section 9) | **Pending, needs the owner** (also: pay for a `gpt-5.5` formalisation on every check, the pair that gives 89.4%; the cheaper gpt-5.4 + mini pair gives 80.0%; and whether a right final answer with unread lines may count as "correct"). The flag stays off, at 0%, and is not advertised until decided |
| D27a | **Checker v2 owner answers (18 Nov 2026, 13:41 IST)** | (1) Target a 99.5% bar (read by the lead as the accuracy bar: wrong verdicts and false alarms at most 0.5% by upper bound, already met on the corpus; not 99.5% typed coverage, which would force verdicts the code cannot prove; owner to confirm this reading). (2) A stronger model may be paid for, balanced against per-check cost: cascade (cheap first pass, stronger model only on abstain or disagreement) to be costed. (3) A right final answer with unread lines may count as correct: approved in principle; needs a stated guard (flagged as unverified lines, never shown as fully checked) before build. (4) Review of judged checks is assumed to come with account creation (consent) | **Recorded**; the flag stays off until the floor, reviewer and rollout evidence are met |
| D28 | **Delegated judgement (owner, 18 Nov 2026, 16:48 IST): decide within the product vision** | Lead decisions, all reversible: (1) Checker v2 routing: option B, a mini-first cascade escalating to gpt-5.5 only on abstain or disagreement, to be built and measured before any configuration change; add gpt-5.5-2026-04-23 to the catalogue only with that change; flag stays OFF. (2) Maths seed budget: +US$25 each for SAT, GRE, GMAT (owner-approved). (3) Flags: Checker V2, Transcription V2, Mathpix and the tutor trial are worked to written approval criteria and stay OFF and unadvertised until the owner switches them on. (4) Gold set: Phase 1 plan at 300 cases (200 minimum), two independent tutors, an independent adjudicator, adults only; the owner still has to recruit labellers and fix a budget (docs/72). (5) The pinned 17 Nov level-audit sample is frozen by item id rather than re-reviewed with a paid run. (6) Public GMAT wording is reworded so it does not imply certification. Not delegable and still the owner's: naming the GMAT subject-matter reviewer, recruiting pilot students, signing docs/69, switching any flag on, key rotation | **Recorded**; each choice follows the vision (code decides, abstain when unsure, no unverified claims) |
| D28a | **Independent GMAT subject-matter reviewer** | Named by the owner on 18 Nov 2026: Pankaj Bakhshi (J.P. Morgan, London). Scope: review of the 90 new hard GMAT Quant questions (docs/content/GMAT_HARD_REVIEW_PACKET.md); until reviewed they are not described to students as exam-level. Engagement terms, independence from the authors and any fee to be agreed by the owner | **Recorded**; review not yet done |
| D28b | **Landing page decisions (lead, under delegated judgement, 18 Nov 2026)** | (1) The synthetic first-line regression figures are published on How we verify, labelled as synthetic and as a test version that is not on for students; the page uses the more conservative `v2_15_strong` report (87.3% coverage, 814 of 3,166 lines), not the later second-parser run (89.4%, 828). (2) One-font exception to docs/50 approved: Patrick Hand subset, about 10 KB, same origin, font-display swap. (3) The page-length cut (exams, institutes and guides sections to links, FAQ in expanders, about 23-25%) is approved in principle and queued, not built. (4) The proposed first-line release gates stay unpublished until the owner confirms them | **Recorded**; owner can reverse |
| D28c | **Facts the lead verified online instead of deferring (19 Nov 2026, owner feedback)** | (1) Mathpix list price US$0.002 per request up to 1M (mathpix.com/pricing/api): the transcription cost model was right. (2) OpenAI gpt-5.4-nano lists at US$0.20 input / US$1.25 output per 1M tokens (batch half) and gpt-5.4-mini at US$0.75 / US$4.50: the ledgers meter nano at the mini price, so nano spend is overstated, not understated. (3) GMAT Quantitative Reasoning today (GMAT, formerly Focus Edition): 21 problem-solving questions, 45 minutes, five options, no geometry (secondary sources citing GMAC; mba.com not fetched): our GMAT Quant bank is all five-option problem solving with no geometry skill, so the format matches. (4) India DPDP Act 2023 and Rules 2025 (notified 14 Nov 2025): verifiable parental consent before processing any personal data of a person under 18, no behavioural tracking of children, the educational-institution exemption is narrow and conditional; most duties start about 18 months after notification (about May 2027). So the adults-only pilot default and the guardian gate for minors stay. (5) Staff review of student uploads (Transcription V2 audit): not allowed by default; allowed only with a separate explicit opt-in per student for adults, never for minors; this replaces waiting for counsel on that point (counsel is still advised before any public launch with minors) | **Recorded**; sources are secondary commentary, not legal advice or GMAC itself |

## Decided (19 Nov 2026, 13:00 to 13:12 IST, owner)

| # | Decision | Notes |
|---|---|---|
| D32 | **Admin contact.** `suneesh.co@globuslearn.com` is the product administrator (CMS owner and alert recipient). It is also the checking adult for minors for now. | Set `PREPZY_ALERT_EMAIL` to this address (it exists today and carries spend alerts only; extending it to pause, rollback and promotion alerts is a build item), and give the admin an owner-role CMS account. Never in code. The admin is alerted (pauses, digests, guardian-consent escalations); no step waits for the admin. It is **not** a guardian: a minor's AI processing still needs that minor's own guardian approval through the existing flow (`tests/test_guardian_gates.py`); counsel to confirm. |
| D33 | **Checker coverage floor: 95% minimum** for every open exam and input type, measured on a held-out corpus the checker was not tuned on, with 0 wrong verdicts and 0 false alarms. Replaces the open question in D27. | Measured 91.9% typed on the tuned corpus (18 Nov). Not yet met. Never loosen a proof requirement to reach it. |
| D34 | **Live without a human in the loop.** Checker V2, Transcription V2 and the tutor trial go live on the staged rollout (0, 5, 25, 100), promoted, paused and rolled back by code on measured evidence. | Not automatable and named in the release notes: counsel's sign-off on legal text, a guardian's own consent for a minor, the owner's acceptance of legal risk. Instruction: `docs/inputs/PREPZY_AUTONOMOUS_LIVE_2026-11-19.md`. |
| D35 | **Transcription.** Every handwritten line is read, shown and checked only after the student confirms or edits it. Target: zero silent corrections. No claim of 100% OCR accuracy anywhere. Handwriting evaluation uses API models and rendering, labelled "simulated handwriting"; real-device behaviour comes from pilot telemetry. | Waives R1 to R5 of `docs/65a` for the 5% stage only (see `docs/inputs/GO_LIVE_PACK_2026-11-19.md`). |
| D31 | **Answered: approve the free tutor trial for switch-on.** The website chat (criterion K3) is a separate switch and is not switched on by this decision. `chat.pasted_question_policy` stays `withhold` (D30). | Re-run the K4 and K5 suites for the model the tutor is routed to. |
| D36 | **Spend** for the go-live work is signed off; no figure stated. | Write a one-table estimate before the first paid call and keep to the existing caps; ask for one number only if the estimate exceeds what remains. |

## Spend report (D3)
This phase: US$116.12 of US$150 for the exam-level generation (drafting `gpt-5.5-2026-04-23` US$111.24,
confirmation `gpt-5.4-2026-03-05` US$4.88). No Mathpix spend. Per call: `reports/generation/spend.jsonl`.

## Spend report (D12, Round 4)
Session 4.1: checker corpus US$2.86 of US$60; Checker v2 evaluation US$44.75 of US$40. The evaluation went over its
job cap by US$4.75 because each run had its own cap but the job total was not enforced across runs; the overrun is
drawn from the US$20 reserve (US$15.25 left). `eval/checker/score.py` now refuses a run that could pass the job cap.
Round 4 total so far: US$47.61 of US$400. Per call: `reports/generation/spend.jsonl`.


## Pending decisions (Round 7, 18 Nov 2026, tutor trial approval)

| # | Question | Status |
|---|---|---|
| D30 | **A practice question pasted into the general chat**: may the chat solve it and state the key? Implemented as the CMS setting `chat.pasted_question_policy`, default `withhold` (teach, never state the key or the full solution). The docs never said the chat may solve pasted questions; the live run (docs/62) found it did so in 83% of replies | **Pending, needs the owner**. Recommendation: keep `withhold`; the hint ladder and "Check my working" are the product's answer path |
| D31 | **Approve the free tutor trial for switch-on?** Criteria and results: docs/64 section 8. Every tutor criterion is met for gpt-6-luna; the website chat criterion K3 (right-fact 58%) is not. Also: the tutor model is a routing choice and only gpt-6-luna passed K4 (gpt-5.4-mini 40% replaced); the trial prompt now forbids digits unless copied from the question or solution | **Pending, needs the owner**: approve the trial with the website chat staying off, or wait. The flag stays off and unadvertised until decided; runbook in docs/64 section 9 |

## Decided (30 Nov 2026, owner, pilot session)

| # | Decision | Notes |
|---|---|---|
| D37 | **Plain-language explanations approved.** The owner approved the rewrite style after the 30-question sample (`reports/explanations_pilot/samples.md`) and a full run on every served question (`scripts/explanations_rewrite.py --all`, gpt-5.4-mini, cap US$10). | Only rewrites that pass the code check (no new numbers, the key stated, every wrong option explained) are published, to `cartridges/<exam>/review/explanations_plain.jsonl`. Display only (`prepzy_check/plain_explanations.py`): checks, level audits and guided solving read the verified originals. `PREPZY_PLAIN_EXPLANATIONS=0` shows the originals. |
| D38 | **Minors in the closed pilot** (the pilot is now open sign-up, see D41) use the AI features only with a guardian's signed consent recorded by the Owner in the CMS (Pilot consent page), or the email approval. Without it, typed checks on bank questions run on code only. | D19 and D28c unchanged: no outside AI for a minor without a guardian's consent; never for under-13s. |
| D39 | **Difficulty calibration without human reviewers (owner, 30 Nov 2026).** Two different OpenAI models rate difficulty; they are first scored against officially labelled questions (College Board SAT question bank easy/medium/hard; GMAT and GRE official difficulty labels). A served item's label changes only where both models agree AND the raters met the agreement bar on the official anchors. Official questions are used only to score the raters: never stored in the repository, shown to students or used to write items. | Replaces the human rating step of the gold-set and calibration plans for the pilot (the GMAT reviewer, D28a, becomes optional). Labels say "model-calibrated against official anchors"; pilot attempt data (IRT) refines them later. OpenAI cap for the 30 Nov freeze session: US$100. |
| D40 | **Freeze-brief assumptions (owner brief, 30 Nov 2026).** In-house pilot from 1 Dec. Key rotation out of scope; counsel sign-off replaced by one line of owner risk acceptance. Aitemir's decisions 3 and 4 assumed (confirm with him): 3 = yes, whole-page review with Mathpix's text and OpenAI flagging lines only; 4 = no, the review screen never shows OpenAI's competing reading. | Play Store, App Store and Flutter out of scope. |
| D41 | **No site password for the pilot (owner, 1 Dec 2026).** "As this is a pilot there should not be any password for anyone": no Caddy `basic_auth`; the site and sign-up are open to anyone with the address. Protection comes from email-confirmed sign-up (`PREPZY_SIGNUP_MODE=verify`), sign-up rate limits, per-student AI budgets, the daily and monthly AI caps, guardian consent for minors and daily monitoring. Replaces the brief's "keep basic_auth on". | Accounts keep their own passwords (sign-in is unchanged). |
| D42 | **API keys are not rotated (owner, 1 Dec 2026).** "I will not rotate the API keys so they can remain as is": the OpenAI and Mathpix keys pasted into chat sessions on 13 and 30 Nov stay in use, for the pilot and after. The exposure is the owner's accepted risk. The developer keeps them only in the server's `.env`, sets provider-side spend limits and usage alerts, and reports any usage that does not match the app's AI cost page. Replaces the rotation steps in older documents. | No key is in the code base or the exports. |
| D43 | **The whole freeze brief is completed before the pilot (owner, 1 Dec 2026).** "There should be nothing left from this one": every remaining brief item (S3 one Mistakes page, T1 CMS screens, T3 marketing, T4 pen extras, T5 speaking consent and spoken maths, Q1 calibration packet, Q2 content gaps) is built and merged, together with the code-review fixes of 1 Dec, and the freeze tag is moved to the completed build. Items that need people (real-device test, human difficulty ratings, server tests) stay with the developer and owner. | The other session's uncommitted question-bank work is preserved on branch `wip-gre-qc-sat-skills-2026-12-01`, not merged (unreviewed). |
