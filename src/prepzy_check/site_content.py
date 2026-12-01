"""Facts and copy for the public website, in one place.

Everything the marketing pages, the per-exam pages, /llms.txt and the JSON-LD say about the
product comes from this module, so the visible page and the machine-readable page cannot drift.
`scripts/build_site.py` renders web/ from it (edit this file, never the generated HTML);
`site_routes.py` serves web/ and builds robots, sitemap and the llms files from it.

Claim policy (docs/27_GATE_V013.md, reports/v013.json): the only accuracy claims are the
synthetic-benchmark numbers, always labelled "typed working, synthetic questions". Exam format
facts come from content/exam_specs.json (docs/35, official sources, checked 2026-11-09): each exam page
renders them in one FORMAT block with its sources, confidence and the points still to be verified.
"""

from __future__ import annotations
from pathlib import Path

# ----------------------------------------------------------------------------- site config
# ASSUMPTION: the production host is https://global.prepzy.ai. Override with PREPZY_SITE_URL.
# This is the ONLY place the default lives; pages carry the token {{BASE_URL}} and the router
# fills it in at request time.
BASE_URL_DEFAULT = "https://global.prepzy.ai"
BASE_URL_ENV = "PREPZY_SITE_URL"
LAST_UPDATED = "2026-11-10"            # fallback date; per-page lastmod comes from web/site_lastmod.json
# hreflang: none. There is one English page per URL; INR/USD pricing is shown on the same page, so en-IN and
# en-US variants would be duplicates, not localized pages. Add a locale here ONLY with real translated pages
# under their own paths; the builder and the sitemap then emit hreflang alternates (plus x-default).
LOCALES: tuple[str, ...] = ()
# The student app's origin (docs/42: https://app.<domain>). Marketing CTAs link there; unset (dev, single host)
# means same-origin "/". Canonical URLs never use it: they always use the site origin above.
APP_URL_ENV = "PREPZY_PUBLIC_URL"
# AI answer engines and AI search crawlers (GEO). Allowed on marketing pages by default; private paths stay
# disallowed for them as for everyone. To opt out: set AI_CRAWLERS_ALLOWED = False (each agent then gets
# "Disallow: /") or delete a name, and redeploy. Google-Extended and Applebot-Extended only control use for
# AI training/grounding; normal Google and Apple search indexing is unaffected.
AI_CRAWLERS_ALLOWED = True
AI_CRAWLERS = ("GPTBot", "OAI-SearchBot", "ChatGPT-User", "ClaudeBot", "Claude-SearchBot", "Claude-User",
               "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot-Extended")
# Never crawled: the API, the signed-in app shell, operator and CMS screens, health and metrics endpoints.
PRIVATE_PREFIXES = ("/v1/", "/app", "/admin", "/cms", "/check", "/health", "/readyz", "/metrics")

BRAND = "Prepzy Global"
COMPANY = "GlobusLearn Services India Private Limited"
COMPANY_GSTIN = "03AALCG0755A1Z5"                         # GST registration certificate (REG-06), regular, Punjab, valid from 27 Jan 2025
COMPANY_CIN = "U85500PB2024PTC060905"                      # [COUNSEL] confirm before publishing
COMPANY_ADDRESS = "First Floor, SCF 27, Phase IX, Sector 63, Mohali, Punjab 160062, India"
CONTACT_EMAIL = "contact@prepzy.ai"                         # TO CONFIRM (grievance + support)
APP_PATH = "/"                                              # the student app (web/app.html)

PROMISE = ("Type your working, one step per line. Prepzy marks the first line it can prove false and, when it can tie "
           "that line to a known mistake, names it. When it cannot pin down the line it says so. Then you practise on fresh "
           "questions until the skill holds on a delayed review and on a different kind of question.")

# ----------------------------------------------------------------------------- pages
HOME_PATH = "/home"      # marketing home. On the apex the edge redirects "/" here (docs/42); "/" on the app host
                         # is the student app.
EXAM_SLUGS = ("sat", "act", "gre", "gmat", "lsat", "ielts", "toefl")
LEGAL_DOCS = ("privacy", "terms", "refund", "guardian-consent")
TRUST_PATH = "/trust"
VERIFY_PATH = "/how-we-verify"
EXAMS_PATH = "/exams"    # index of the exam hubs
FACTS_PATH = "/facts"    # the canonical fact sheet (same facts as /llms-full.txt)
GUIDE_SLUGS = ("how-step-checking-works", "fix-repeated-math-mistakes")

# One sentence that defines the entity, used near the top of every hub and guide (GEO: engines quote it).
# The "about" and "how it works" copy follows docs/VISION.md (owner-approved, Round 4 brief section V).
ENTITY = ("Prepzy (Prepzy Global) is an exam-practice web app from GlobusLearn Services India Private Limited "
          "that checks a student's written maths working with code, marks the first step it can prove wrong, "
          "and then drills that exact mistake with fresh questions with a code-checked answer key until it is mastered.")

# Who owns each exam name (non-affiliation notice on each hub). Names are trademarks of these owners.
EXAM_OWNERS = {"sat": "the College Board", "act": "ACT", "gre": "ETS", "toefl": "ETS", "gmat": "GMAC",
               "lsat": "LSAC",
               "ielts": "the IELTS partners (British Council, IDP IELTS and Cambridge University Press & Assessment)"}

# ----------------------------------------------------------------------------- exams
# status: how much of the exam the product covers TODAY (from cartridges, mocks.FORMATS and
# web/app.html CHECKER_EXAMS at v0.13). Bank sizes are measured at build time, see build_site.py.
# cart = cartridge ids whose question counts feed `{n:<cart>}` tokens.
EXAMS: dict[str, dict] = {
    "sat": {
        "name": "SAT", "long": "digital SAT",
        "lead": ("Prepzy covers SAT Math today: step-by-step working checks, fixes for each mistake on "
                 "fresh questions, and timed two-module practice. SAT Reading and Writing and the "
                 "full-length practice test are coming soon."),
        "rows": [
            ("Math", "Check my working (typed), adaptive practice, twin questions "
                     "for every mistake, timed two-module mock", "sat_math", "Live: step check"),
            ("Reading and Writing", "Practice with answer evidence and a named trap for every "
                                    "wrong option, timed two-module mock", "sat_rw",
             "Live: practice"),
        ],
        "not_yet": ["Charts and graphs in Reading and Writing (tables only for now)",
                    "Calibration of the full-test estimate against official score reports"],
        "specs": ('sat.rw', 'sat.math'),
    },
    "act": {
        "name": "ACT", "long": "ACT",
        "lead": ("Coming soon: Prepzy is preparing ACT Math with working checks, ACT English and Reading with "
                 "verified keys and full-length passages, and the optional Science section with "
                 "charts drawn from data. A full ACT practice test runs every section in order, "
                 "and the Writing task has a timed workspace."),
        "rows": [
            ("Math", "Check my working, adaptive practice, twin questions, timed mock", "act_math",
             "Live: step check"),
            ("English and Reading", "Practice with verified keys and named traps, nine-question "
                                    "Reading passages including three paired-passage sets, full-length "
                                    "English and Reading sections",
             "act_english", "Live: practice"),
            ("Science (optional)", "Experiments with charts and tables drawn from data; every "
                                   "data question keyed by code", "act_science", "Live: practice"),
        ],
        "not_yet": ["Scores for the Writing test (the workspace gives a checklist, not a score)",
                    "More than three paired Reading passage sets"],
        "specs": ('act.english', 'act.math', 'act.reading', 'act.science', 'act.writing', 'act.composite'),
    },
    "gre": {
        "name": "GRE", "long": "GRE General Test",
        "lead": ("Prepzy covers GRE Quantitative Reasoning today, with working checks (including "
                 "Quantitative Comparison and multiple-answer questions) and timed Quant sections. GRE "
                 "Verbal, Analyze an Issue and the full practice tests are coming soon."),
        "rows": [
            ("Quantitative Reasoning", "Check my working, adaptive practice, twin questions, "
                                       "two-section mock", "gre_quant", "Live: step check"),
            ("Verbal Reasoning", "Text Completion, Sentence Equivalence and Reading "
                                 "Comprehension practice with named traps, two-section mock",
             "gre_verbal", "Live: practice"),
        ],
        "not_yet": ["Scored essay feedback for Analyze an Issue (checklist only for now)"],
        "specs": ('gre.aw', 'gre.verbal', 'gre.quant'),
    },
    "gmat": {
        "name": "GMAT", "long": "GMAT Focus Edition",
        "lead": ("Prepzy covers GMAT Quantitative Reasoning today: working checked step by step, and "
                 "each mistake practised on fresh questions until it is proven fixed. Data Insights, "
                 "Verbal and the full three-section practice test are coming soon."),
        "rows": [
            ("Quantitative Reasoning", "Check my working, adaptive practice, twin questions, "
                                       "question-by-question adaptive mock with a review phase",
             "gmat_quant", "Live: step check"),
            ("Data Insights", "Data Sufficiency, Table Analysis, Graphics Interpretation, "
                              "Two-Part Analysis and Multi-Source Reasoning",
             "gmat_di", "Coming soon"),
            ("Verbal Reasoning", "Reading Comprehension and Critical Reasoning practice with named "
                                 "traps and a 23-question, 45-minute timed simulation (no score "
                                 "estimate)", "gmat_verbal", "Live: practice"),
        ],
        "not_yet": ["Calibration of the 205 to 805 practice estimate against official score reports",
                    "Scored feedback is not offered for Verbal beyond raw performance"],
        "specs": ('gmat.quant', 'gmat.verbal', 'gmat.di'),
    },
    "lsat": {
        "name": "LSAT", "long": "LSAT",
        "lead": ("Coming soon: Prepzy is preparing LSAT Logical Reasoning built around conditional logic. Every "
                 "answer is proven by truth table, and every wrong option is labelled with the "
                 "specific reasoning error it contains. Reading Comprehension (12 passages, including three "
                 "comparative pairs) and prose arguments are hand-written with cited evidence, and "
                 "three full LSAT practice tests run LR, RC and LR with the intermission."),
        "rows": [
            ("Logical Reasoning and Reading Comprehension", "Conditional-logic items proven by truth table, "
                                                            "prose argument questions (assumption, strengthen, "
                                                            "weaken, flaw, main conclusion) and twelve Reading "
                                                            "Comprehension passages including three comparative pairs; "
                                                            "two-section LR simulation and three full LSAT practice tests",
             "lsat", "Live: practice"),
        ],
        "not_yet": ["The unscored variable section", "Check my working for LSAT in the student app "
                    "(coming soon)"],
        "specs": ('lsat.lr', 'lsat.rc', 'lsat.structure'),
    },
    "ielts": {
        "name": "IELTS", "long": "IELTS",
        "lead": ("Prepzy has two full IELTS Listening practice tests, two full Academic Reading practice tests and one "
                 "full General Training Reading practice test (40 questions each, original content, every key checked "
                 "by code), plus a small Reading starter bank. Listening plays through your browser's built-in speech "
                 "voices from stored scripts, so it is practice audio, not studio recordings. Writing has a timed "
                 "workspace with a checklist but no score. Speaking has cue-card practice (Parts 1 to 3) with timers "
                 "that runs on your device and gives no score or band, so Prepzy is not yet a complete IELTS "
                 "preparation product."),
        "rows": [
            ("Reading", "Two full Academic Reading tests (three passages, 40 questions each; all main task "
                        "types except matching sentence endings, which is in the starter bank) and starter "
                        "practice across 12 task families; one full General Training Reading test (three sections, "
                        "40 questions, raw score only)", "ielts_english:Reading", "Live: practice"),
            ("Listening", "Two full Listening tests (four parts, 40 questions each) with form, note, table, "
                          "flow-chart and sentence completion, multiple choice, matching, plan labelling and "
                          "short answer; heard once in exam mode, replayable in practice",
             "ielts_english:Listening", "Live: practice"),
        ],
        "not_yet": ["More than one General Training Reading test",
                    "Studio-recorded Listening audio (practice audio uses your browser's voices)",
                    "Scored feedback for Writing Task 1 and Task 2 (timed workspace with a checklist today)",
                    "Scored Speaking (the cue cards are practice only, with no score or band)",
                    "Band score estimates (the Listening and Reading tests show a raw score out of 40)"],
        "specs": ('ielts.listening', 'ielts.reading.academic', 'ielts.reading.general', 'ielts.writing', 'ielts.speaking', 'ielts.delivery'),
    },
    "toefl": {
        "name": "TOEFL", "long": "TOEFL iBT",
        "lead": ("Prepzy follows the 2026 TOEFL iBT format: multistage Reading and Listening "
                 "practice (a router module then an easier or harder module), Build a Sentence, "
                 "Write an Email and Academic Discussion prompts in a timed workspace, and "
                 "Speaking practice (Listen and Repeat, Interview) that runs on your device. "
                 "Prepzy does not score writing or speaking and gives no TOEFL score estimate."),
        "rows": [
            ("Reading and Build a Sentence", "Multistage Reading practice and a starter bank for "
                                             "Complete the Words, Read in Daily Life, Read an "
                                             "Academic Passage and Build a Sentence",
             "toefl_english", "Live: practice"),
            ("Listening", "Multistage Listening practice with a router and adaptive modules, played "
                          "from stored scripts through your browser's voices", "toefl_english",
             "Live: practice"),
            ("Writing and Speaking", "Write an Email and Academic Discussion in a timed workspace "
                                     "with a checklist; on-device Speaking practice with Listen and "
                                     "Repeat and Interview tasks", "toefl_english", "Practice, no score"),
        ],
        "not_yet": ["Scored feedback for Write an Email, Academic Discussion and Speaking "
                    "(checklists and self-review today)",
                    "Studio-recorded Listening audio (practice audio uses your browser's voices)",
                    "A full four-skill timed test", "Score estimates"],
        "specs": ('toefl.reading', 'toefl.listening', 'toefl.writing', 'toefl.speaking'),
    },
}

# Per-hub SEO and GEO copy. title <= 60 and desc <= 155 characters (the builder refuses longer ones).
# practice: the practice types on offer. verify: how answers are checked for this exam. answers: answer-first
# replies to the questions people put to search and AI engines; they are shown on the page AND in FAQPage.
_MATH_VERIFY = ("Maths working is checked by code, not by an AI model: each line is re-derived with symbolic "
                "maths and compared with the line before it, the question's givens and a stored answer key. A "
                "line is marked wrong only when code can prove it wrong; otherwise Prepzy says \"take another "
                "look\" and gives no verdict.")
_KEY_VERIFY = ("Multiple-choice answers are marked against a stored answer key that passes Prepzy's automated "
               "content audit, and each wrong option carries a named trap explaining why it tempts.")
_FIX_LOOP = ("In Prepzy you type the working; code marks the first line it can prove wrong (or "
             "says \"take another look\"), names the misconception, and serves fresh twin questions built to "
             "trigger it. A skill counts as mastered only after two fresh twins, a spaced review and a transfer "
             "question, and the mistakes memory shows if it comes back.")
EXAM_SEO: dict[str, dict] = {
    "sat": {
        "title": "SAT Math working checks and practice | Prepzy",
        "desc": ("Prepzy checks your SAT Math working line by line, shows where it can prove a line is wrong, names the mistake "
                 "and gives you a similar question to try."),
        "practice": ["Check my working on SAT Math",
                     "Adaptive practice by skill with twin questions for every mistake",
                     "Reading and Writing questions with answer evidence and a named trap per wrong option",
                     "Timed two-module section practice for Math and for Reading and Writing",
                     "A full-length practice test with a 400 to 1600 practice estimate, never an official score"],
        "verify": _MATH_VERIFY + " " + _KEY_VERIFY,
        "answers": [
            ("What is the best way to fix repeated SAT Math mistakes?",
             "Fix the step, not the score: find the exact line where the error first appears, name the "
             "misconception behind it, then answer fresh questions that trigger that same misconception "
             "until you get them right, and check it again a few days later. Retaking whole practice tests "
             "shows that a mistake exists but rarely isolates it. " + _FIX_LOOP),
        ],
    },
    "act": {
        "title": "ACT Math working checks (coming soon) | Prepzy",
        "desc": ("Coming soon: Prepzy is preparing ACT Math working checks and English, Reading and optional Science practice."),
        "practice": ["Check my working on ACT Math",
                     "Adaptive Math practice with twin questions for every mistake",
                     "English and Reading practice with verified keys, named traps and full-length passages",
                     "Optional Science section practice with charts and tables drawn from data",
                     "A full ACT practice test in section order, and a timed Writing workspace (checklist, no score)"],
        "verify": _MATH_VERIFY + " " + _KEY_VERIFY + " Science data questions are keyed by code from the "
                  "same data the chart is drawn from.",
        "answers": [
            ("How do I stop making the same ACT Math mistakes?",
             "Work out where each mistake starts, not just which answers were wrong: the first wrong line "
             "usually points to one habit, such as multiplying a bracket into only its first term. Practise "
             "that habit on new questions until you get them right, then revisit it under time. " + _FIX_LOOP),
        ],
    },
    "gre": {
        "title": "GRE Quant working checks and practice | Prepzy",
        "desc": ("Prepzy checks GRE Quant working step by step, including Quantitative Comparison, names the "
                 "mistake and gives you a similar question to try."),
        "practice": ["Check my working on GRE Quant, including Quantitative Comparison and multiple-answer items",
                     "Adaptive Quant practice with twin questions for every mistake",
                     "Text Completion, Sentence Equivalence and Reading Comprehension practice with named traps",
                     "Data-interpretation sets",
                     "Three full Verbal and Quant practice tests, and a timed Analyze an Issue workspace (no score)"],
        "verify": _MATH_VERIFY + " Quantitative Comparison answers use the GRE's fixed meanings for A to D. "
                  + _KEY_VERIFY,
        "answers": [
            ("Can Prepzy check my GRE Quant working step by step?",
             "Yes. Type your working for a GRE Quantitative Reasoning question and Prepzy marks "
             "the first line that code can prove wrong, checks the final answer against a stored key (exact "
             "sets for multiple-answer questions), and says \"take another look\" instead of guessing when it "
             "cannot prove a line wrong. Verbal is practice with keys, not a working check."),
        ],
    },
    "gmat": {
        "title": "GMAT Focus Quant working checks | Prepzy",
        "desc": ("Prepzy checks GMAT Focus Quant working step by step and fixes each mistake on fresh "
                 "questions. Data Insights and Verbal are coming soon."),
        "practice": ["Check my working on GMAT Quantitative Reasoning",
                     "Question-by-question adaptive Quant mock with a review phase",
                     "Data Insights and Verbal: coming soon"],
        "verify": _MATH_VERIFY + " " + _KEY_VERIFY,
        "answers": [
            ("Does Prepzy cover GMAT Focus Data Insights?",
             "Not yet. Data Insights is coming soon: it opens when we have enough questions we are confident match the section's format and difficulty. We do not claim any official review. "
             "Today Prepzy covers GMAT Quantitative Reasoning."),
        ],
    },
    "lsat": {
        "title": "LSAT practice (coming soon) | Prepzy",
        "desc": ("Coming soon: Prepzy is preparing LSAT practice that proves conditional-logic answers by truth "
                 "table and names the reasoning error in each wrong option."),
        "practice": ["Conditional-logic Logical Reasoning items proven by truth table",
                     "Prose argument questions: assumption, strengthen, weaken, flaw, main conclusion, "
                     "parallel reasoning and evaluate",
                     "Twelve Reading Comprehension passages, including three comparative pairs",
                     "Two-section Logical Reasoning simulation and three full LSAT practice tests",
                     "A timed Argumentative Writing workspace (checklist, no score)"],
        "verify": ("Conditional-logic answers are proven by truth table, and parallel-reasoning keys are "
                   "checked by matching logical form. Prose arguments and Reading Comprehension use "
                   "hand-written keys with cited evidence. Each wrong option names the reasoning error it "
                   "contains. The app does not check written LSAT working."),
        "answers": [
            ("How does Prepzy check LSAT Logical Reasoning answers?",
             "For conditional-logic questions, code builds a truth table and proves which option must follow; "
             "each wrong option is labelled with its specific reasoning error, such as confusing a necessary "
             "condition with a sufficient one. Prose argument and Reading Comprehension keys are hand-written "
             "with the evidence cited. Prepzy does not predict an LSAT score."),
        ],
    },
    "ielts": {
        "title": "IELTS practice (coming soon) | Prepzy",
        "desc": ("Coming soon: Prepzy is preparing IELTS Academic and General Training practice with code-checked keys. No band is promised."),
        "practice": ["Two full Listening tests (four parts, 40 questions each), played by your browser's voices",
                     "Two full Academic Reading tests and one full General Training Reading test",
                     "A Reading starter bank across 12 task families",
                     "Timed Writing workspace for Academic Task 1 and Task 2, with a checklist and no score",
                     "Speaking cue cards for Parts 1 to 3 with timers, on your device, with no score or band"],
        "verify": ("Every Listening and Reading key is checked by code against the stored script or passage. "
                   "Tests show a raw score out of 40 and no band. Writing and Speaking are not scored."),
        "variants": [
            ("IELTS Academic", "Two full Academic Reading tests (three passages, 40 questions each), the "
             "shared Listening tests, and a Writing workspace for Academic Task 1 (describe a figure) and "
             "Task 2 (essay). Speaking practice is the same for both modules."),
            ("IELTS General Training", "One full General Training Reading test (three sections, 40 questions, "
             "raw score only), the shared Listening tests and Speaking cue cards. General Training Writing "
             "Task 1 (the letter) has no prompts yet; Task 2 practice uses the shared essay workspace."),
        ],
        "answers": [
            ("Does Prepzy give an IELTS band score?",
             "No. Prepzy's IELTS Listening and Reading tests show a raw score out of 40 and no band, and "
             "Writing and Speaking practice is not scored. Listening audio is your browser's built-in speech "
             "voices reading stored scripts, not studio recordings, so treat it as practice audio."),
        ],
    },
    "toefl": {
        "title": "TOEFL iBT practice (coming soon) | Prepzy",
        "desc": ("Coming soon: Prepzy is preparing 2026 TOEFL iBT practice. No score estimate is promised."),
        "practice": ["Multistage Reading practice: a router module, then an easier or harder module",
                     "Complete the Words, Read in Daily Life, Read an Academic Passage and Build a Sentence",
                     "Multistage Listening from stored scripts through your browser's voices",
                     "Write an Email and Academic Discussion in a timed workspace with a checklist",
                     "On-device Speaking practice: Listen and Repeat, and Interview"],
        "verify": ("Reading, Listening and Build a Sentence keys are checked by code. Writing and Speaking are "
                   "practice with checklists and self-review; Prepzy gives no TOEFL score estimate."),
        "answers": [
            ("Does Prepzy score TOEFL writing or speaking?",
             "No. Write an Email and Academic Discussion use a timed workspace with a checklist, and Speaking "
             "practice runs on your device for self-review. Prepzy gives no TOEFL score or estimate. Reading "
             "and Listening follow the 2026 multistage format; section timings are marked to be verified "
             "where official sources disagree."),
        ],
    },
}
assert set(EXAM_SEO) == set(EXAM_SLUGS)

# Short list used in the hero and llms files: what the in-app "Check my working" supports today, in the
# production catalog (catalog.LIVE). ACT Math has a working check too, but ACT is coming soon (v0.22.1).
STEP_CHECK_EXAMS = ("SAT Math", "GRE Quant", "GMAT Quant")

# ----------------------------------------------------------------------------- benchmark
EXAM_SPECS = "content/exam_specs.json"
BENCHMARK_REPORT = "reports/v022_round3_benchmark.json"
BENCHMARK_REPORT_MD = "reports/v022_round3_benchmark.md"
BENCHMARK_RUN = {"version": "v0.22.1-dev", "date": "2026-11-17", "per_template": 150,
                 "command": "python -m prepzy_check.tools benchmark --per-template 150",
                 "method": "one-sided exact (Clopper-Pearson) 95% confidence bounds"}
BENCHMARK_LABEL = ("Synthetic benchmark, v0.22.1-dev (17 Nov 2026): template-generated questions with typed working "
                   "and seeded errors. It does not measure real student photos, handwriting or "
                   "real exam wording.")

# ----------------------------------------------------------------------------- line-finding rates (R7 step 4)
# Figures for How we verify, read from the committed evaluation report so the page cannot drift from it. They are synthetic,
# model-written working on questions outside our bank, measured on a test version of the checker that is NOT switched on for
# students: a regression measure, never a claim about real students, and never advertised as a feature.
LINE_EVAL_REPORT = "reports/checker_eval/v2_15_strong.md"
_CELL = r"([0-9.]+)% \((\d+)/(\d+); 95% ([0-9.]+)%-([0-9.]+)%\)"


def line_eval_figures(root: Path | None = None) -> dict:
    """The `all` rows of the two overall tables in LINE_EVAL_REPORT: each figure as {pct, n, d, lo, hi} (counts, not rounded)."""
    import re
    text = ((root or Path(__file__).resolve().parents[2]) / LINE_EVAL_REPORT).read_text(encoding="utf-8")
    rows = [ln for ln in text.splitlines() if ln.startswith("| all |")]
    if len(rows) != 2:
        raise ValueError(f"{LINE_EVAL_REPORT}: expected two 'all' rows, found {len(rows)}")

    def cells(row: str) -> list[dict]:
        out = [dict(zip(("pct", "n", "d", "lo", "hi"), (float(a), int(b), int(c), float(d), float(e))))
               for a, b, c, d, e in re.findall(_CELL, row)]
        return out
    a, b = cells(rows[0]), cells(rows[1])
    if len(a) != 5 or len(b) != 4:
        raise ValueError(f"{LINE_EVAL_REPORT}: unexpected table shape")
    return {"working": int(re.match(r"\| all \| (\d+) \|", rows[0]).group(1)),
            "judged": a[0], "abstained": a[1], "wrong_verdicts": a[2], "false_alarms": a[3], "named_not_labelled": a[4],
            "line_of_judged_wrong": b[0], "line_of_all_wrong": b[1], "misconception_of_labelled": b[2],
            "misconception_of_named": b[3]}


def benchmark_scope(report: dict | None = None, live: tuple[str, ...] | None = None) -> dict:
    """The release benchmark split by the open scope (Round 4 brief 2.1.3). The headline counts only slices of
    exams students can use (catalog.LIVE: SAT Math, GRE Quant, GMAT Quant); slices of
    coming-soon exams (ACT, LSAT) stay in the full table as an appendix. Every page and doc quotes this."""
    import json
    from pathlib import Path
    from prepzy_check import catalog
    if report is None:
        report = json.loads((Path(__file__).resolve().parents[2] / BENCHMARK_REPORT).read_text())
    live = tuple(catalog.LIVE if live is None else live)
    ins = {k: r for k, r in report.items() if k.split("|", 1)[0] in live}
    out = {k: r for k, r in report.items() if k.split("|", 1)[0] not in live}
    failed = sorted(k for k, r in ins.items() if not r["gate"])
    reasons = sorted({x for k in failed for x in report[k]["gate_reasons"]})
    return {"slices": len(ins), "passed": len(ins) - len(failed), "failed": failed,
            "failed_on_abstention_only": all(r == "abstention above 15%" for r in reasons),
            "all_slices": len(report), "all_passed": sum(1 for r in report.values() if r["gate"]),
            "in_scope": ins, "out_of_scope": out,
            "out_of_scope_exams": sorted({CARTRIDGE_LABEL.get(k.split("|", 1)[0], k.split("|", 1)[0]) for k in out})}


def benchmark_headline(scope: dict | None = None) -> str:
    """The one sentence every page and doc leads with, e.g. "13 of 22 in-scope slices pass; 9 fail on abstention"."""
    b = scope or benchmark_scope()
    n_fail = len(b["failed"])
    why = " on abstention" if b["failed_on_abstention_only"] else ""
    return (f"{b['passed']} of {b['slices']} in-scope slices pass" + (f"; {n_fail} fail{why}" if n_fail else ""))


# names of the open (catalog.LIVE) sections as the benchmark headline lists them
SCOPE_LABEL = {"sat_math": "SAT Math", "gre_quant": "GRE Quant", "gmat_quant": "GMAT Quant",
               "gmat_di": "GMAT Data Insights"}
CARTRIDGE_LABEL = {"act_math": "ACT Math", "gmat_di": "GMAT Data Sufficiency",
                   "gmat_quant": "GMAT Quant", "gre_quant": "GRE Quant", "lsat": "LSAT Logic",
                   "sat_math": "SAT Math"}

# ----------------------------------------------------------------------------- guides (original, answer-first)
# Each guide: title (<= 60), desc (<= 155), h1, answer (the first paragraph, quotable on its own), sections
# [(h2, [paragraph, ...])], exams it applies to (hub links), and FAQ pairs shown on the page.
GUIDES: dict[str, dict] = {
    "how-step-checking-works": {
        "title": "How Prepzy checks maths working step by step",
        "desc": ("How Prepzy re-derives each line of your working with code, marks the first step it can "
                 "prove wrong, and says \"take another look\" when it cannot prove it."),
        "h1": "How Prepzy checks your working, step by step",
        "answer": ("Prepzy reads your working line by line and uses code to test whether each line follows "
                   "from the one before it, from the question's givens and from a stored answer key. It marks "
                   "the earliest line it can prove wrong and leaves the lines after it unmarked. If it cannot "
                   "prove a line right or wrong, it says \"take another look\" and gives no verdict. An AI "
                   "model may explain a mistake in words, but it never decides a verdict or an answer key."),
        "sections": [
            ("What counts as proof", [
                "A line is proved wrong in one of a few ways: it does not follow from the previous line (code "
                "finds a value that makes one line true and the other false); a plain calculation is false, "
                "such as 7 × 8 = 54; the first line contradicts the question's givens; a line that uses the "
                "unknowns is false at the known answer; or a claimed identity fails for some value.",
                "Lines can also be proved true, by the same checks. Proven-true lines are what let Prepzy say "
                "that a later wrong line is the first mistake rather than a consequence of an earlier one.",
                "A line that holds at the answer key's values is never called wrong, because the key encodes "
                "the question's conventions (lengths are positive, angles are in degrees)."]),
            ("Why only the first wrong step", [
                "Once a line is wrong, everything after it is built on a false statement, so marking later "
                "lines would mostly repeat the same mistake. Prepzy points at the first line it can prove wrong, "
                "names the likely misconception when it can, and gives you a fresh question that targets it."]),
            ("When the answer is wrong but no line is proved wrong", [
                "The verdict is still \"incorrect\" because the final answer is compared with the key. Prepzy then says "
                "plainly \"I can't pin down the line\" and does not circle one. You are offered three next steps: compare "
                "your lines with the worked steps, try a similar question, or ask Prepzy about it. A line may be offered "
                "as \"take another look\", never as a proof. Shortcuts such "
                "as plugging in numbers, backsolving and estimation count as valid working when the "
                "arithmetic is true or the answer is right."]),
            ("Photos and handwriting", [
                "Typed working is the supported way to use the working check today. Photo and handwriting input "
                "is limited: it is not open to every account yet, and handwriting accuracy has not been "
                "measured. Where it is switched on for you, you see the text it read and correct it before "
                "anything is checked, and the photo is not kept."]),
            ("How well it works, and the limits", [
                "Finding the exact line is the hard part, and Prepzy does it less often than it can tell that an answer is wrong: "
                "see How we verify for the measured rates. On Prepzy's synthetic release benchmark (template-generated questions with typed working and "
                "seeded errors), no wrong verdicts and no correct steps marked wrong were observed in any "
                "slice; the trust page lists every slice with its sample size and 95% bound. That benchmark "
                "does not measure real photos, handwriting or real exam wording, where Prepzy will decline "
                "to judge more often.",
                "The working check runs today on SAT Math, GRE Quant and GMAT Quant. ACT Math is coming soon."]),
        ],
        "exams": ("sat", "gre", "gmat"),
        "faq": [
            ("Does an AI model decide whether my step is wrong?",
             "No. Verdicts and answer keys are decided by code: symbolic maths, arithmetic checks and stored "
             "keys. An AI model may help explain a mistake in words, but nothing it says can "
             "create a proof or change the final-answer comparison."),
            ("What does \"take another look\" mean?",
             "It means Prepzy could not prove the line right or wrong, so it gives no verdict on it and asks "
             "you to re-check. Prepzy is built to fail closed: declining to judge is preferred to guessing."),
        ],
    },
    "fix-repeated-math-mistakes": {
        "title": "How to fix repeated maths mistakes on test day",
        "desc": ("A method for SAT, GRE and GMAT maths: work out the first wrong line, name the misconception, "
                 "practise twin questions, then check it stays fixed."),
        "h1": "How to fix repeated maths mistakes on the SAT, GRE and GMAT",
        "answer": ("Fix the step, not the score. Find the exact line where the error first appears, name the "
                   "misconception behind it, answer fresh questions that trigger that same misconception "
                   "until you get them right without help, and come back to it a few days later to make sure "
                   "it stayed fixed. Retaking whole practice tests shows that a mistake exists but rarely "
                   "isolates the habit causing it."),
        "sections": [
            ("1. Keep your working", [
                "You cannot find a step that was never written down. Write each line, even on questions you "
                "get right, so a pattern can show up across questions."]),
            ("2. Locate the first wrong line", [
                "Go back line by line until you reach the first line that does not follow from the one before "
                "it. Later lines are usually consequences, not separate mistakes. In Prepzy, code does this "
                "and marks only a line it can prove wrong."]),
            ("3. Name the misconception", [
                "Give the mistake a specific name, such as \"multiplied the bracket into the first term only\" "
                "(3(x − 2) written as 3x − 2) or \"took a percentage of the new value instead of the "
                "original\". A named mistake can be practised; \"careless\" cannot."]),
            ("4. Practise twins until they stick", [
                "Answer new questions built to trigger the same misconception, not just more questions on the "
                "topic. In Prepzy a skill counts as mastered only after two fresh twins, a spaced review and a "
                "transfer question are all right."]),
            ("5. Check that it stays fixed", [
                "Return to the skill after a few days and under time. Prepzy's mistakes memory records when "
                "each mistake was first seen, every recurrence and whether it came back after you had made "
                "progress, and a weekly report lists what you no longer get wrong."]),
        ],
        "exams": ("sat", "gre", "gmat"),
        "faq": [
            ("Is redoing full practice tests enough to fix mistakes?",
             "Usually not on its own. A full test measures where you are, but a repeated mistake is fixed by "
             "isolating the step where it starts and practising that step on new questions until it holds."),
            ("Which exams does this method apply to in Prepzy?",
             "The step-by-step working check runs on SAT Math, GRE Quant and GMAT Quant, and GMAT Data "
             "Insights is checked by code too. ACT, LSAT, IELTS, TOEFL and the English sections are coming soon."),
        ],
    },
}
assert tuple(GUIDES) == GUIDE_SLUGS

# ----------------------------------------------------------------------------- fact sheet (/facts, llms-full.txt)
# Features added in v0.17 and v0.18 (docs/46, docs/47), worded as the product does them today.
RECENT_FEATURES = [
    ("Mistakes memory", "One entry per misconception within each exam: when it was first seen, every "
     "recurrence, whether it came back after progress, twins solved, review and mastered dates."),
    ("Weekly report", "\"What you no longer get wrong\", with the evidence for each line. In-app by "
     "default; email only if the student opts in."),
    ("Ask about this question", "After answering, a student can ask about the question. The reply is "
     "grounded on the stored key and solution; a model reply that contradicts the key is discarded for the "
     "code-built explanation. Not available during a timed section."),
    ("Report a problem and pulled items", "Every answered question has a report button. When three "
     "different students report an answer-accuracy problem the question is pulled automatically: it is no "
     "longer served in practice, twins, plans or new full tests, and a full test that would include it is "
     "scored as a labelled shortened form (raw score only)."),
    ("AI spending limits", "Per-student daily and monthly AI allowances and global spending caps; when "
     "a limit is reached, features fall back to their code-built answers."),
]
# What Prepzy does NOT claim. Shown on /facts and in llms-full.txt; tests keep the copy consistent with it.
NOT_CLAIMED = [
    "It does not give or predict official scores. Timed tests give practice estimates that have not been "
    "calibrated against official score reports.",
    "It is not affiliated with, sponsored by or endorsed by the College Board, ACT, ETS, GMAC, LSAC or the IELTS "
    "partners, and it does not use or paraphrase official exam questions.",
    "It does not promise any score increase or admission outcome.",
    "Its accuracy figures come from a synthetic benchmark on typed working; real photographed handwriting and "
    "real exam wording have not been benchmarked.",
    "It does not score essays or speaking responses. English sections, writing and speaking are coming soon.",
    "It publishes no user ratings, reviews or testimonials.",
]

# ----------------------------------------------------------------------------- FAQ (answer-first)
# {PRICE_*} tokens are filled by the builder from billing.PLANS.
FAQ: list[tuple[str, str]] = [
    ("What is Prepzy Global?",
     "Prepzy Global is a web app that checks a student's written working on SAT, GRE and GMAT "
     "maths questions, marks the first line it can prove false, and then gives a fresh question with a code-checked answer key that "
     "targets that mistake until it is mastered. It also offers timed "
     "maths section tests, an Ask Prepzy chat with voice, a study plan and a progress view. ACT, "
     "LSAT, IELTS, TOEFL, GMAT Data Insights and the English sections of the SAT, GRE and GMAT are coming soon."),
    ("How does Prepzy decide which line is wrong?",
     "Code decides, not an AI model. Prepzy re-derives each line of the student's working with "
     "symbolic maths and a stored answer key, and marks a step wrong only when it can prove the "
     "step is wrong. It cannot always: when the final answer is wrong but no single line can be proved false, "
     "it says \"I can't pin down the line\" and suggests next steps. An AI model may help explain a mistake in words, but it never decides "
     "a verdict or an answer key."),
    ("Does Prepzy ever mark a correct step wrong?",
     "In its synthetic benchmark it did not: 0 false alarms in every one of {SLICES} in-scope slices, with a 95% "
     "upper bound under 1% in each. That benchmark uses template-generated questions and typed "
     "working, so it is not a measurement of real photographed handwriting or real exam wording. "
     "Real-world error rates are not yet measured."),
    ("What does Prepzy do when it is not sure?",
     "It says \"take another look\" and does not guess. Prepzy is built to fail closed: if it "
     "cannot prove a step is right or wrong, it asks the student to re-check instead of giving a "
     "verdict. The cost is that it will decline to judge some real-world working. And when the final answer is "
     "wrong but no line can be proved false, it says \"I can't pin down the line\" instead of guessing, then "
     "offers the worked steps, a similar question or Ask Prepzy."),
    ("Which exams does Prepzy support?",
     "Today: SAT Math, GRE Quant and GMAT Quant, with working checked step by step. Coming soon: GMAT "
     "Data Insights, ACT, LSAT, IELTS and TOEFL, and the English sections of the SAT, GRE and "
     "GMAT, with full-length tests. Each opens when its checking meets the same standard as the "
     "maths. Each exam page lists what is available and what is not."),
    ("Can I photograph or handwrite my working?",
     "Not for everyone yet. Typed working, one step per line, is how the working check is supported today. "
     "Photo and handwriting input is limited to some accounts and is still being tested: handwriting "
     "accuracy has not been measured. Where it is switched on for you, you correct the text it read before "
     "anything is checked, and Prepzy does not keep the photo."),
    ("Can students under 18 use Prepzy?",
     "Yes. Practice and mocks work without approval. Features that send a student's work to an AI "
     "service (photo check, typed AI check, the tutor and essay scoring) need a parent or "
     "guardian's approval for anyone under 18, and are unavailable under 13 even with approval. "
     "The student asks, the guardian gets a single-use email link valid for 7 days and confirms "
     "on a page that shows exactly what is agreed, and can withdraw at any time. This is "
     "email-link consent: it shows control of a mailbox, not proof of identity, and it is under "
     "legal review."),
    ("How much does Prepzy cost?",
     "{PRICE_FAQ}"),
    ("Are the questions copied from official exams?",
     "No. Practice questions are written or generated by Prepzy, and maths answer keys are checked by code. "
     "Prepzy does not copy or paraphrase official exam questions, and it is not affiliated with the College Board, ACT, ETS, GMAC, "
     "LSAC or IELTS."),
    ("Does Prepzy have full-length practice tests?",
     "Not yet. Today there are timed section tests for SAT Math, GRE Quant and GMAT Quant, "
     "with the real timing and a pause between sections held by the server. Full-length SAT, GRE "
     "and GMAT tests open with their English sections, which are coming soon. They are practice "
     "simulations, not official replicas."),
    ("What is Ask Prepzy?",
     "A study chat you can type or speak to, with a daily allowance. It can explain a concept or "
     "a mistake and help plan your study. It never decides an answer key or a working-check "
     "verdict, it is switched off during timed exams, and under-18 students need guardian "
     "approval first. Replies are kept for 30 days."),
    ("Does Prepzy predict my exam score?",
     "No. Full-length tests give a practice estimate (for example 400 to 1600 for the SAT), "
     "never an official score; it has not been calibrated against official score reports. IELTS "
     "tests show a raw score out of 40 and no band, and writing and speaking tasks are not scored."),
    ("Is there a mobile app on the App Store or Google Play?",
     "Not yet. Prepzy works in your phone or computer browser today. A mobile app is being prepared and is "
     "not in the App Store or Google Play yet."),
    ("Can I download or delete my data?",
     "Yes. A signed-in student can download all their data and permanently erase their account "
     "from Settings. Erasure deletes learning data, and keeps only paid payment records in "
     "pseudonymised form because tax law requires them."),
    ("Can coaching institutes use Prepzy's engine?",
     "Yes. The checking engine is available as a white-label API with no Prepzy branding, one API "
     "key per institute, per-exam access, rate limits and optional private question banks. "
     "Institutes keep their own student records. Contact {CONTACT_EMAIL}."),
]

# ----------------------------------------------------------------------------- llms.txt
LLMS_SUMMARY = (
    "Prepzy Global is a web app and white-label API for exam preparation, open today for SAT, GRE and "
    "GMAT maths (ACT, LSAT, IELTS, TOEFL and the English sections are coming soon). Its core feature checks a student's written working on quantitative "
    "questions, marks the first line it can prove false, and then serves a fresh question with a code-checked answer key that "
    "targets that mistake until it is mastered. Verdicts and answer keys are decided by code, "
    "never by an AI model, and the system declines to judge (\"take another look\") when it "
    "cannot prove a step wrong.")


# ----------------------------------------------------------------------------- Round 5 B: claims registry
# Public names for open and coming sections (plain student language; no internal terms).
SECTION_LABELS = {"sat_math": "SAT Math", "gre_quant": "GRE Quant", "gmat_quant": "GMAT Quant", "sat_rw": "SAT Reading and Writing",
                  "act_math": "ACT Math", "act_english": "ACT English", "act_science": "ACT Science", "gre_verbal": "GRE Verbal",
                  "gmat_verbal": "GMAT Verbal", "gmat_di": "GMAT Data Insights", "lsat": "LSAT", "ielts_english": "IELTS",
                  "toefl_english": "TOEFL"}

# Features that are behind a feature flag or an account rule. Public pages may name them only with a hedge ("limited",
# "coming", "not yet" ...). flag name (flags.DEFAULTS) -> (student-facing name, words that need a hedge).
GATED_CLAIMS = {
    "transcription_v2": ("Photo and handwriting input", ("photo", "photograph", "handwrit", "stylus", "ink pad")),
    "checker_v2": ("Checks for questions outside our question bank", ("outside our question bank", "any question you paste")),
    "writing_pad_repair": ("Pen-and-paper repair", ("writing pad", "writing-pad")),
    "full_mocks": ("Full-length practice tests", ("full-length", "full length", "full mock", "full-mock")),
}
# Flags that are never described as generally available, whatever their default (owner instruction 7, 17 Nov 2026).
ALWAYS_LIMITED = ("transcription_v2", "checker_v2", "writing_pad_repair")
HEDGES = ("limited", "coming", "not yet", "not open", "isn't", "aren't", "hasn't", "haven't", "have not", "has not", "no ",
          "not ", "never", "only", "where it is switched on", "still being", "are not", "will ", "when it opens", "until")
