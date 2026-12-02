"""DRAFT legal text for lawyer review. Not legal advice; not in force.

Written from what the code actually does (retention.py, erasure.py, consent.py, billing.py,
accounts.py, docs/29). Every point that needs counsel's decision carries the literal marker
[COUNSEL]; things the business or engineering must confirm carry [CONFIRM]. The builder renders
both markers as highlighted tags. Edit here, never the generated HTML.

Block format: ("p", text) | ("ul", [text, ...]) | ("table", header, rows) | ("h3", text).
Retention numbers are imported from retention.py so the policy page cannot drift from the code.
"""

from __future__ import annotations

from prepzy_check import retention as R
from prepzy_check.billing import FREE_LIMITS, PAID_LIMITS, PLANS
from prepzy_check.site_content import (COMPANY, COMPANY_ADDRESS, COMPANY_CIN, CONTACT_EMAIL)

DRAFT_VERSION = "Draft 0.2 (draft for counsel review), 10 November 2026"
INTRO = ("DRAFT FOR LAWYER REVIEW. This text is not legal advice and is not yet in force. "
         "Every point that needs a lawyer's decision is marked [COUNSEL]; every fact the business "
         "or engineering must confirm is marked [CONFIRM].")


def _money(minor: int, cur: str) -> str:
    major = minor / 100
    return f"₹{major:,.0f}" if cur == "INR" else f"${major:,.0f}"


def _passes() -> list[list[str]]:
    return [[p.name, f"{p.days} days", _money(p.price["INR"], "INR"), _money(p.price["USD"], "USD")]
            for p in PLANS.values()]


WHO = [
    ("h2", "1. Who we are"),
    ("p", f"Prepzy Global (the \"Service\") is operated by {COMPANY} (\"we\", \"us\"), CIN "
          f"{COMPANY_CIN} [CONFIRM], of {COMPANY_ADDRESS} [CONFIRM]. In India's Digital Personal "
          "Data Protection Act, 2023 (\"DPDP Act\") we are the data fiduciary; under the EU and UK "
          "GDPR we are the controller."),
    ("p", f"Questions, complaints and rights requests: {CONTACT_EMAIL} [CONFIRM mailbox exists and "
          "is monitored]. [COUNSEL: name the grievance officer and the response times required by "
          "the DPDP Act and Rules, the Consumer Protection (E-Commerce) Rules 2020 and the IT "
          "Rules; decide whether a Data Protection Officer is required, and whether processing "
          "children's data could make us a Significant Data Fiduciary.]"),
    ("p", "[COUNSEL: if we offer the Service to people in the EU or UK, decide whether an Article "
          "27 representative is needed, and which regulator is our lead authority.]"),
]

PRIVACY: list = WHO + [
    ("h2", "2. What we collect"),
    ("table", ["Data", "Details", "Where it comes from"], [
        ["Account", "Email, password (stored only as a salted scrypt hash, never in plain text), "
                    "display name (up to 80 characters), country, exam, exam date, birth year, "
                    "and a parent or guardian email for students under 18", "You, at sign-up"],
        ["Learning record", "Practice attempts and answers, working checks and their results, "
                            "mistakes and the skills they relate to, skill mastery profile, "
                            "ability estimate, mock exam state, learning events, in-app "
                            "notifications and your notification settings", "Your use of the Service"],
        ["Guardian approval (students under 18)", "When a student asks for approval: the guardian's "
                                                  "email. When the guardian approves: the time, the "
                                                  "version and a fingerprint (SHA-256) of the text "
                                                  "agreed, the name they typed, and keyed hashes of "
                                                  "their email and network address. Approval links "
                                                  "are single-use and expire in 7 days",
         "The student and the guardian"],
        ["Password reset and optional Google or Apple sign-in", "Single-use reset links (30 minutes). "
                                                                "If sign-in with Google or Apple is "
                                                                "switched on and you use it, the "
                                                                "provider's account identifier and "
                                                                "verified email [CONFIRM providers "
                                                                "are live]", "You and the provider"],
        ["Your working", "Text you type for a working check, and the text read from a photo you "
                         "upload (you review and correct it before it is checked)",
         "You"],
        ["Photos", "Photos are sent to a third-party reading service to turn handwriting into text. "
                   "We do not store the photo itself. The text read from it is stored for up to "
                   f"{R.PHOTO_PREVIEW_MINUTES} minutes and is readable for 15", "You"],
        ["Pages for the handwriting review", "Where the line-by-line handwriting review is switched on: the "
                   "photos or PDF pages you upload, or pages you write on screen with their pen strokes, unchanged, with a "
                   "smaller copy of each page, every reading "
                   "of each line, and each version you confirm or correct. They are kept so you can compare "
                   "each line with what you wrote, and deleted when you discard them, after "
                   f"{R.TRANSCRIPTION_DEFAULT_DAYS} days, or when you delete your account, whichever comes first, unless "
                   "you opt in to keeping them (next row). Without that opt-in they are used for nothing else. "
                   "[COUNSEL TO VERIFY: purpose limitation, minors, retention period]", "You"],
        ["Handwritten pages you choose to let us keep (optional, adults only)", "Only if you are 18 or over and "
                   "tick \"Keep my handwritten pages for 12 months to help improve Prepzy's handwriting reading\" "
                   "(never ticked for you, never offered to anyone who may be under 18): the pages above that you "
                   "upload or write while it is on, with the lines you confirmed and the check's result, are kept 12 months "
                   "from upload. "
                   "We record when you chose and which wording you saw. Prepzy staff may export them, under a code "
                   "instead of your name or email, to test and improve how Prepzy reads handwriting; each export is "
                   "logged. You can withdraw in Settings at any time: withdrawing deletes the kept pages (those older "
                   f"than {R.TRANSCRIPTION_DEFAULT_DAYS} days at the next daily deletion run; newer ones follow the "
                   f"ordinary {R.TRANSCRIPTION_DEFAULT_DAYS} days). [COUNSEL TO VERIFY: consent wording, purpose, "
                   "retention period]", "You"],
        ["AI tutor and essay scoring", "Your messages and the replies, and counters of how often "
                                       "you use AI features", "You"],
        ["Payments", "A checkout record (plan, amount, currency, status, dates, payment provider "
                     "and its payment reference). Card and bank details are handled by Stripe or "
                     "Razorpay and never reach us", "You and the payment provider"],
        ["Sign-in and security", "Signed-in device sessions and hashed refresh tokens; a short log "
                                 "of failed sign-ins keyed by a hash of your email and network "
                                 "address, used to limit guessing attacks", "Your devices"],
        ["Service performance", "Route name, duration, status and time of requests to the checking "
                                "feature. This log holds no student identifier, no working and no "
                                "question text", "Our servers"],
        ["Contact form and website chat (no account)", "Only if you choose to send it: your email address, your "
                                                       "message and the wording version you agreed to. The website "
                                                       "chat itself keeps no question or answer; it counts messages "
                                                       "per day using a keyed hash of your network address, not the "
                                                       "address", "You, on the public website"],
        ["Marketing-email choice", "Whether you opted in to offers and product news by email "
                                   "(off unless you turn it on), with the date and wording version "
                                   "of each change, so we can show your choice and honour your "
                                   "withdrawal", "You, in Settings"],
        ["Browser storage", "See the table \"Cookies and browser storage\" below. We use no "
                            "advertising cookies, no tracking pixels and no third-party analytics "
                            "[CONFIRM: none is added before launch]", "Your browser"],
    ]),
    ("h2", "3. Why we use it, and on what basis"),
    ("ul", ["To give you the Service: check working, run practice and mocks, build your skill "
            "profile and mistake list.",
            "To take payment and prevent fraud and abuse.",
            "To keep the Service secure and working (rate limits, performance log).",
            "To send you offers and product news by email, only if you turn that on in Settings "
            "(off by default, separate from account and security emails, withdrawable at any time).",
            "To meet legal duties such as tax and accounting records.",
            "We do not use your data for advertising, we do not sell it, and we do not track or "
            "monitor the behaviour of children for advertising. [COUNSEL: confirm this wording "
            "matches DPDP Act section 9(3)-(4) and COPPA; confirm that building a skill profile "
            "from a child's practice is not prohibited behavioural monitoring.]",
            "[COUNSEL: set out the legal basis for each purpose under GDPR Article 6 (contract, "
            "legitimate interests, consent, legal obligation) and the DPDP Act grounds (consent "
            "or a legitimate use). Decide whether any consent must be separate and unbundled.]"]),
    ("h2", "4. Who receives it"),
    ("ul", ["Reading and AI services: when you use photo check, a typed AI check, the tutor or "
            "essay scoring, the relevant content (photos, question text, your working, essay text) "
            "is sent to a third-party OCR or language-model provider for processing. Provider "
            "names: [CONFIRM]. We require, and the product is designed on the basis, that the "
            "provider does not keep the data after processing or use it to train models. "
            "[COUNSEL: those no-retention and no-training terms must be in a signed contract or "
            "the provider's enforceable terms before launch; confirm the status.]",
            "Payment providers: Stripe (outside India) and Razorpay (India) process payments as "
            "independent controllers or processors [COUNSEL: classify].",
            "Hosting and infrastructure providers [CONFIRM names and regions].",
            "Authorities, where the law requires.",
            "Coaching institutes that use our white-label API receive no data from the student "
            "app and send us no student records."]),
    ("h3", "Subprocessors and other recipients (draft list)"),
    ("table", ["Recipient", "Role", "What they receive", "Only when", "Location"], [
        ["Language-model provider (Anthropic or OpenAI, whichever the deployment is configured "
         "with) [CONFIRM which]", "Processor", "Your messages to Ask Prepzy and the Talk it through "
         "tutor, working and essay text sent for AI-assisted checks", "You use an AI feature and "
         "are old enough / have guardian approval", "[CONFIRM region]"],
        ["OCR provider (Mathpix) [CONFIRM if enabled]", "Processor", "The photograph of your "
         "handwritten working", "You use photo check", "[CONFIRM region]"],
        ["Stripe (outside India)", "Independent controller or processor", "Email, plan, amount, "
         "payment details you enter with them", "You buy a pass", "[CONFIRM]"],
        ["Razorpay (India)", "Independent controller or processor", "Email, plan, amount, payment "
         "details you enter with them", "You buy a pass", "India"],
        ["Google or Apple (sign-in) [CONFIRM if enabled]", "Independent controller", "Your sign-in "
         "identity and verified email", "You choose Sign in with Google or Apple", "[CONFIRM]"],
        ["Email delivery (SMTP provider) [CONFIRM name]", "Processor", "Your email address and the "
         "text of account, security and guardian emails", "We send you an email", "[CONFIRM]"],
        ["Hosting, database and backups [CONFIRM names]", "Processor", "All data in this notice", "Always",
         "[CONFIRM region]"],
    ]),
    ("p", "We do not sell your personal data, we do not share it for cross-context behavioural "
          "advertising, and we do not use it to train models or let providers do so. [COUNSEL: classify each role above as controller or processor; "
          "confirm the provider contracts say this; update this table whenever a provider "
          "changes and tell users of material changes.]"),
    ("h3", "Cookies and browser storage"),
    ("table", ["Name", "Kind", "Purpose", "Lifetime"], [
        ["pz_token, pz_refresh", "Local storage (this app)", "Keep you signed in: the short-lived "
         "access token and the rotating refresh token", "Until you sign out, the token is revoked, "
         "or the session reaches 90 days"],
        ["pz_exam, pz_theme", "Local storage", "Remember your selected exam and light or dark theme",
         "Until you clear site data"],
        ["pz_resume, pz_ask, pz_photo_preview, pz_photo_review", "Session storage", "Return you to "
         "the page you were on after signing in; keep the open Ask Prepzy thread id; hold the id and "
         "text of a photo check you are reviewing", "Until you close the tab"],
        ["pz_sso", "Cookie (strictly necessary, HttpOnly, only on the sign-in path)", "Binds a "
         "Google or Apple sign-in attempt to your browser to stop forgery", "Minutes; removed when "
         "sign-in ends"],
        ["prepzy-shell-v1", "Service-worker cache", "Lets the app open offline. Holds only the app "
         "shell and icons, never data from your account; deleted when you sign out", "Until a new "
         "version or sign-out"],
    ]),
    ("p", "All of these are strictly necessary for the Service or are choices you made, so we show "
          "no cookie banner and set no analytics or advertising cookies or identifiers. [COUNSEL: "
          "confirm no consent is needed under ePrivacy / PECR for the above; if analytics are added "
          "later, a consent choice must come first.]"),
    ("h2", "5. Sending data abroad"),
    ("p", "We are in India. Some providers process data in other countries. [COUNSEL: DPDP Act "
          "section 16 (restricted countries), GDPR Chapter V transfers (standard contractual "
          "clauses, UK addendum), and what to say about each provider's location.]"),
    ("h2", "6. How long we keep it"),
    ("p", "These periods are enforced by an automatic job that hard-deletes data (the job runs at "
          f"start-up and every {R.PURGE_INTERVAL_SECONDS // 60} minutes)."),
    ("table", ["Data", "Kept for"], [
        ["Text read from a photo", f"{R.PHOTO_PREVIEW_MINUTES} minutes after it is created"],
        ["Handwriting review pages, readings and confirmed versions",
         f"{R.TRANSCRIPTION_DEFAULT_DAYS} days after upload (the whole upload is deleted together); 12 months after "
         "upload for an adult who opted in to keeping their handwritten pages, until they withdraw"],
        ["Performance log (no student identifier)", f"{R.REQUEST_LATENCY_DAYS} days"],
        ["Contact form email and message", f"{R.SITE_CONTACT_DAYS} days, or sooner if you ask us to delete it"],
        ["In-app notifications", f"{R.NOTIFICATION_AFTER_EXPIRY_DAYS} days after they expire, or "
                                 f"{R.NOTIFICATION_MAX_AGE_DAYS} days after creation if they "
                                 "never expire"],
        ["Expired or revoked sign-in sessions and spent refresh tokens",
         f"{R.AUTH_SESSION_GRACE_DAYS} day"],
        ["Failed sign-in log", f"{R.AUTH_THROTTLE_SECONDS // 3600} hour"],
        ["Password-reset links and sign-in hand-off codes", f"{R.AUTH_SESSION_GRACE_DAYS} day after they expire"],
        ["Guardian approval links", f"{R.GUARDIAN_REQUEST_DAYS} days after they expire. The record of "
                                    "what the guardian agreed stays with the account and is deleted "
                                    "when the account is erased"],
        ["Unpaid checkout records", f"{R.ABANDONED_CHECKOUT_DAYS} days"],
        ["Ask Prepzy conversations", f"{R.CHAT_RETENTION_DAYS} days after each message"],
        ["Unfinished sign-up (verification link)", f"{R.AUTH_SESSION_GRACE_DAYS} day after the link "
                                                   "expires, or at once when used"],
        ["Marketing-email consent record", "While your account exists (it is the proof of your "
                                           "choice); deleted when you erase it"],
        ["Account, learning record, skill profile, mocks, writing drafts, Talk it through "
         "conversations and AI usage counters", "While your account exists; deleted when you erase "
                     "it. There is currently no automatic deletion for inactive accounts [COUNSEL: "
                     "decide a period, e.g. 24 months of inactivity, and whether to warn by email]"],
        ["Paid payment records", "Kept after erasure in pseudonymised form because tax and "
                                 "accounting law requires it [COUNSEL: confirm the period and "
                                 "which fields may be kept, per country]"],
    ]),
    ("p", "Erasure does not reach backups, server logs, or data that a third party already "
          "received (the reading and AI provider, Stripe, Razorpay). [COUNSEL and CONFIRM: backup "
          "retention period; provider deletion terms.]"),
    ("h2", "7. Your rights and how to use them"),
    ("ul", ["Download your data: Settings, then \"Download my data\". You receive every record "
            "tied to your account in a machine-readable file (JSON), without your password hash.",
            "Erase your account: Settings, then \"Erase account\". You confirm with your password "
            "and by typing ERASE MY DATA. Everything tied to your account is deleted in one step, "
            "except paid payment records, which are kept without your identity as described above.",
            "Correct your details: Settings, then \"Your details\" lets you change your name, "
            "country, exam and exam date. Your email address and birth year cannot be edited "
            "there (the birth year is fixed so it cannot be changed to avoid the guardian "
            "rules); write to us to correct them.",
            "Withdraw marketing consent: Settings, then the marketing-email switch, or the "
            "unsubscribe link in any such email. Account and security emails are not marketing and "
            "continue. A parent or guardian can withdraw their approval of the AI features at any "
            "time from the link in the confirmation email, or the student can from Settings.",
            "California (CCPA/CPRA) and other US state residents: you may ask to know, access, "
            "correct and delete your personal information and to opt out of its sale or sharing. "
            "We do not sell or share it for advertising, so there is nothing to opt out of, and we "
            "do not treat you differently for using these rights. An authorised agent may write "
            "to us on your behalf. [COUNSEL: confirm thresholds and the exact notice at collection "
            "wording; confirm CPRA 'sensitive' categories do not apply.]",
            "Object, or ask us to restrict processing: write to us. [COUNSEL: "
            "scope of each right under the DPDP Act, GDPR and UK GDPR; response times; identity "
            "checks; nominating another person under the DPDP Act.]",
            "Complain: to us first, then to the Data Protection Board of India, or if you are in "
            "the EU or UK, to your data protection authority. [COUNSEL]"]),
    ("h2", "8. Children and students under 18"),
    ("p", "We collect a birth year and, for students under 18, a parent or guardian email. We treat "
          "a student as possibly one year younger than the birth year implies. Features that send "
          "a student's work to an outside AI service (photo check, typed AI check, the AI tutor and "
          "essay scoring) are blocked when the age is unknown, blocked for anyone possibly under "
          "13 even with approval, and for anyone possibly under 18 allowed only after a parent or "
          "guardian approves. Approval works by an emailed single-use link; see the guardian "
          "consent page."),
    ("p", "Open points: (1) approval by email link shows control of a mailbox, not that the person "
          "is the child's parent or an adult; (2) practice, mocks and the learning record run for "
          "under-18s without approval. [COUNSEL: DPDP Act section 9 and COPPA may require "
          "verifiable parental consent, by a stronger method, before any processing of a child's "
          "data, in which case minors must be blocked from the whole app until it exists. Decide "
          "whether to accept students under 13 at all.] Age is self-declared, so it can be "
          "false. [COUNSEL: acceptable level of age assurance.]"),
    ("h2", "9. Security"),
    ("ul", ["Passwords are hashed with scrypt; sign-in is rate-limited per email and per network "
            "address.",
            "Access tokens last 1 hour; refresh tokens are stored only as hashes, last up to 30 "
            "days and are replaced on every use; reuse of a spent token ends the whole session; "
            "sessions have a 90-day absolute limit; you can sign out of every device.",
            "Answer keys and solutions are never sent to your browser before you answer.",
            "No system is perfectly secure. [COUNSEL: breach notification duties and timelines "
            "(DPDP Rules, GDPR Article 33) and the notice we will give you.]"]),
    ("h2", "10. Contact and grievance officer"),
    ("ul", [f"Rights requests, complaints and questions: {CONTACT_EMAIL} [CONFIRM mailbox exists].",
            "Grievance Officer (DPDP Act 2023 and IT Rules): [CONFIRM name and designation], "
            f"{COMPANY}, {COMPANY_ADDRESS} [CONFIRM], email {CONTACT_EMAIL} [CONFIRM a dedicated "
            "address]. We acknowledge a complaint within [COUNSEL: 24-72 hours] and resolve it "
            "within [COUNSEL: the period the DPDP Rules and IT Rules set].",
            "If you are not satisfied: the Data Protection Board of India (once constituted), or if "
            "you are in the EU or UK, your national data protection authority. "
            "[COUNSEL: name the DPO or EU/UK representative if required.]"]),
    ("h2", "11. If personal data is breached"),
    ("p", "If a breach puts your data at risk we will, without undue delay, find the cause, stop "
          "it, and tell you by email and in the app what happened, what data was involved, what we "
          "have done and what you can do (for example, change your password). For students under "
          "18 we will also tell the parent or guardian. We will notify the Data Protection Board "
          "of India and, where GDPR or UK GDPR applies, the supervisory authority within 72 hours "
          "of becoming aware, as the law requires. [COUNSEL: confirm the DPDP Rules timelines "
          "and content, state breach-notification laws in the US, and who signs off the notice. "
          "CONFIRM: a written incident-response runbook exists.]"),
    ("h2", "12. Institutes and school records"),
    ("p", "Institutes that use our white-label API keep their own student records and send us none "
          "(see section 4). If an institute ever sends us education records on its behalf we would "
          "act as its service provider under its direction only (FERPA 'school official' role) and "
          "would not use them for our own purposes. [COUNSEL: FERPA, and a data-processing "
          "agreement template; the current product does not accept institute-held records.]"),
    ("h2", "13. Changes to this policy"),
    ("p", "We will post changes here and, for material changes, tell signed-in users. [COUNSEL: "
          "notice and re-consent mechanics for material changes, and for children's accounts.]"),
]

TERMS: list = [
    ("h2", "1. Agreement"),
    ("p", f"These terms are between you and {COMPANY} (\"Prepzy\", \"we\") for the Prepzy Global "
          "website, app and related services (the \"Service\"). By creating an account or using "
          "the Service you accept them. [COUNSEL: clickwrap mechanics and record of acceptance.]"),
    ("h2", "2. Who may use the Service"),
    ("ul", ["You must give accurate sign-up details, including your birth year.",
            "If you are under 18, a parent or guardian must agree to these terms for you and "
            "supply a guardian email. [COUNSEL: under the Indian Contract Act a minor cannot "
            "contract; decide how a guardian accepts, and whether under-13s may hold an account "
            "at all.]",
            "Features that send your work to an outside AI service need a guardian's approval "
            "for anyone under 18 and are unavailable under 13 (see the guardian consent page)."]),
    ("h2", "3. The Service and its limits"),
    ("ul", ["Prepzy checks a student's working and marks a step wrong only when code can prove it "
            "wrong. When it cannot tell, it says \"take another look\" and gives no verdict.",
            "Our accuracy figures come from a synthetic benchmark on typed working. They do not "
            "measure real photographs, handwriting or real exam wording, and we give no "
            "guarantee that a verdict, answer key, explanation or mock estimate is error-free.",
            "Mock results are practice estimates, not official scores. Prepzy does not predict, "
            "and does not guarantee, any exam score, admission or outcome.",
            "Prepzy is independent. It is not affiliated with or endorsed by the College Board, "
            "ACT, ETS, GMAC, LSAC or IELTS. Exam names are used only to say what the Service "
            "helps with.",
            "AI-assisted features depend on third-party providers and may be unavailable, slow or "
            "limited. An AI tutor reply is a study aid, not a verdict."]),
    ("h2", "4. Your account"),
    ("p", "Keep your password secret and do not share your account. You can sign out of all "
          "devices and change your password in Settings. Tell us promptly if you think your "
          "account was accessed without permission."),
    ("h2", "5. Acceptable use"),
    ("ul", ["Do not copy, scrape, resell or republish our questions, explanations or answer data, "
            "or use automated tools to extract them.",
            "Do not try to bypass usage limits, age or consent checks, or security controls.",
            "Do not upload content you have no right to upload, or content that is unlawful or "
            "harmful, and do not upload other people's personal data.",
            "Do not use the Service to cheat in a real exam. [COUNSEL: confirm wording.]"]),
    ("h2", "6. Your content and our content"),
    ("p", "You keep ownership of what you type and upload. You give us a limited licence to "
          "process it to run the Service for you (including sending it to our AI and reading "
          "providers as described in the privacy policy). We and our licensors own the Service, "
          "questions, explanations, software and brand. [COUNSEL: licence scope, and confirm "
          "that we do not use student content to train our own or any provider's models.]"),
    ("h2", "7. Plans, prices and payment"),
    ("p", "Prepzy is free with daily limits. Paid passes are single purchases for a fixed number "
          "of days. They do not renew automatically; buying another pass adds days to your "
          "access. Prices are those configured in the product at the time of purchase:"),
    ("table", ["Pass", "Access", "Price in India", "Price elsewhere"], _passes()),
    ("p", f"Free plan limits per day: {FREE_LIMITS['practice']} practice questions, "
          f"{FREE_LIMITS['check']} working checks, {FREE_LIMITS['section']} timed section, no AI "
          f"tutor. Paid passes: practice without a daily cap, {PAID_LIMITS['check']} working checks, "
          f"{PAID_LIMITS['section']} timed sections and {PAID_LIMITS['tutor']} AI tutor messages a "
          "day. Limits may change. Indian accounts are charged in rupees through Razorpay and "
          "others in US dollars through Stripe. [CONFIRM live payment configuration.] "
          "[COUNSEL: tax (GST and other indirect taxes) and whether prices are tax-inclusive; "
          "invoicing; currency conversion disclosures; consumer price display rules.]"),
    ("h2", "8. Refunds and disputes"),
    ("p", "See the refund policy. If a payment is refunded or disputed through the payment "
          "provider, the unused days that purchase granted are removed from your access."),
    ("h2", "9. Suspension and ending"),
    ("p", "You may stop using the Service and erase your account at any time. We may suspend or "
          "end access for breach of these terms, non-payment, abuse or legal reasons. [COUNSEL: "
          "notice, and treatment of unused paid days on termination.]"),
    ("h2", "10. Disclaimers and liability"),
    ("p", "The Service is provided \"as is\". To the extent the law allows, we are not liable for "
          "indirect or consequential loss, or for exam results. [COUNSEL: drafting of the "
          "exclusion and cap, and carve-outs required by consumer law in India, the EU and the "
          "UK, including for death, personal injury and fraud.]"),
    ("h2", "11. Governing law and disputes"),
    ("p", "These terms are governed by the laws of India. [COUNSEL: choose courts (for example "
          "Mohali, Punjab) or arbitration and its seat; mandatory local consumer rights for users "
          "outside India; online dispute resolution notices.]"),
    ("h2", "12. Institutes"),
    ("p", "Coaching institutes and platforms that use our white-label step-check API do so under "
          "a separate written agreement. [COUNSEL: B2B terms, data processing agreement, service "
          "levels and what accuracy statements, if any, may be given.]"),
    ("h2", "13. Changes and contact"),
    ("p", f"We may update these terms and will tell signed-in users of material changes. Contact: "
          f"{CONTACT_EMAIL} [CONFIRM]."),
]

REFUND: list = [
    ("h2", "1. How passes work"),
    ("p", "A paid pass is a one-time payment for a fixed number of days of paid features. It never "
          "renews silently. Buying again adds days after your current access ends."),
    ("table", ["Pass", "Access", "Price in India", "Price elsewhere"], _passes()),
    ("h2", "2. Our refund promise (applies everywhere)"),
    ("p", "[RECOMMENDED DEFAULT, confirm before publishing] If a pass is not right for you, ask "
          "within 7 days of purchase and we will refund it in full, provided you have not taken a "
          "full-length practice test or used more than 20 checks on that pass. After that, or once "
          "those features are used, refunds are at our discretion, except where the law of your "
          "country gives you more (section 3). One refund per student per 12 months."),
    ("p", f"To ask, write to {CONTACT_EMAIL} [CONFIRM] from your account email with your checkout "
          "reference or payment id, or use Settings → Passes. We reply within 2 business days and "
          "send approved refunds within 5 business days to the original payment method; your bank "
          "may take 5 to 10 more days."),
    ("h2", "3. Your rights where you live (these add to section 2 and are never reduced by it)"),
    ("table", ["Where you live", "What the law gives you", "How we apply it"], [
        ["India", "Consumer Protection Act 2019 and E-Commerce Rules 2020: clear refund terms, "
                  "a grievance officer, acknowledgement within 48 hours and resolution within one "
                  "month; GST-compliant invoices.",
         "Section 2 applies; grievance officer in the privacy notice; refunds via Razorpay to "
         "the original UPI, card or bank account."],
        ["EU and EEA", "14-day right of withdrawal for online purchases. For digital content you "
                       "can lose it only if you ask us to start immediately and acknowledge this "
                       "at checkout.",
         "If you did not give that consent, you may withdraw within 14 days for a full refund; "
         "if you did, section 2 still applies."],
        ["United Kingdom", "Consumer Contracts Regulations 2013 and Consumer Rights Act 2015: the "
                          "same 14-day rule for digital content, and a repair or refund if digital "
                          "content is faulty.",
         "As for the EU; faulty content is refunded in full."],
        ["United States", "No general federal refund right, but state laws (for example "
                          "California and New York automatic-renewal laws) and card-network "
                          "chargeback rights apply.",
         "Passes never auto-renew; section 2 applies; you keep your chargeback rights."],
        ["Canada", "Provincial consumer laws, including distance-contract cancellation rules in "
                   "some provinces.", "Section 2 applies, or longer where your province requires it."],
        ["Australia and New Zealand", "Consumer guarantees (Australian Consumer Law; NZ Consumer "
                                      "Guarantees Act) that cannot be excluded: a remedy if a "
                                      "service is not as described or fit for purpose.",
         "Faulty or misdescribed passes are refunded or extended, beyond section 2."],
        ["UAE and GCC, Singapore and elsewhere", "Local consumer-protection laws (for example "
                                                 "the UAE Consumer Protection Law and "
                                                 "Singapore's Lemon Law for goods) and card rules.",
         "Section 2 applies, or more where local law requires it."]]),
    ("p", "[COUNSEL: confirm each row for the markets you launch in; add the EU/UK checkout "
          "consent wording and withdrawal form; confirm GST/VAT invoicing and price display "
          "(tax-inclusive in the EU, UK, Australia and India).]"),
    ("h2", "4. What happens in the product when a payment is reversed"),
    ("ul", ["A full refund removes the unused days that purchase granted. Days from other, later "
            "passes you bought are kept. If that pass has already finished, nothing changes.",
            "A partial refund does not remove access. [CONFIRM policy choice.]",
            "When a dispute (chargeback) is opened, the unused days of that purchase are removed "
            "at once. If the dispute is later decided in your favour, access is not restored "
            "automatically; contact us and we will restore it. [CONFIRM policy choice.]",
            "A refunded or disputed purchase can never be re-activated by a repeated payment "
            "notification, and a refund that reaches us before its payment grants nothing.",
            "You receive an in-app notification when access is removed because of a refund or "
            "dispute. Refunds are paid back by the payment provider to the original payment "
            "method; timing depends on the provider and your bank. [CONFIRM typical timing.]",
            "Payments made before the refund feature was introduced have no payment id stored, so "
            "a later refund event for them cannot be matched automatically; we handle those by "
            "hand."]),
    ("h2", "5. Failed or duplicate payments"),
    ("p", "Access is granted only after the provider confirms the payment, and only if the amount "
          "and currency match what we recorded. If you were charged and access did not start, "
          f"write to {CONTACT_EMAIL} [CONFIRM] with your payment id. Unpaid checkouts are deleted "
          f"after {R.ABANDONED_CHECKOUT_DAYS} days."),
    ("h2", "6. Complaints"),
    ("p", f"Grievance contact: {CONTACT_EMAIL} [CONFIRM]. [COUNSEL: name the grievance officer and "
          "the acknowledgement and resolution times that the Consumer Protection (E-Commerce) "
          "Rules 2020 require.]"),
]

GUARDIAN: list = [
    ("h2", "1. Why we ask for a parent or guardian"),
    ("p", "Prepzy is built for students preparing for exams, many of whom are under 18. The law in "
          "several countries limits how a child's personal data may be handled and asks for a "
          "parent or guardian's consent: India's Digital Personal Data Protection Act 2023 "
          "(under 18), the US Children's Online Privacy Protection Act (under 13), and the EU "
          "and UK GDPR (the age of digital consent varies by country, 13 to 16). "
          "[COUNSEL: confirm the thresholds, how they apply to a student in each country, and "
          "which law governs when they conflict.]"),
    ("h2", "2. How approval works today"),
    ("ul", ["The student asks for approval in the app, giving the guardian's email.",
            "Prepzy emails the guardian a signed, single-use link that works for 7 days. Asking "
            "again cancels earlier links.",
            "The guardian opens the link, reads the consent text, types their name, ticks a box "
            "to confirm they are the student's parent or legal guardian and an adult, and "
            "approves (or declines).",
            "We record the time, the text version and its SHA-256 fingerprint, the name typed, and "
            "keyed hashes of the guardian's email and network address.",
            "The confirmation email has a link to withdraw approval; the student can also "
            "withdraw. The AI features then switch off at once."]),
    ("div-notice", "Approval by email link shows that someone controls the mailbox the student "
                   "named. It does not prove that person is the child's parent or an adult. "
                   "[COUNSEL: whether this meets DPDP Act section 9 and COPPA, or a stronger "
                   "verifiable method is required.]"),
    ("h2", "3. What requires consent"),
    ("table", ["Student", "Practice, mocks, learning record", "Photo check, typed AI check, AI tutor, essay scoring"], [
        ["Birth year not given", "Allowed", "Blocked until age is verified"],
        ["Possibly under 13", "Allowed [COUNSEL]", "Blocked, even if a guardian consents"],
        ["Possibly under 18", "Allowed [COUNSEL]", "Allowed only after a guardian's consent is recorded"],
        ["18 or over", "Allowed", "Allowed"],
    ]),
    ("p", "Because only the birth year is stored, we treat a student as possibly one year younger "
          "than it implies. Age is self-declared. [COUNSEL: whether letting minors use practice "
          "and the learning record without consent is acceptable, or whether the whole app must "
          "wait for consent.]"),
    ("h2", "4. What the AI-assisted features send"),
    ("p", "A photo check sends your child's photo to a third-party reading service; the typed AI "
          "check, tutor and essay scoring send the question text, your child's working, messages "
          "or essay to a third-party language-model provider. We do not store the photo. The text "
          f"read from it is deleted within {R.PHOTO_PREVIEW_MINUTES} minutes. We require that the "
          "provider does not retain the data or train on it. [COUNSEL: those terms must be in "
          "force before any child's data is sent.] [CONFIRM: account identifiers such as email "
          "and name are not sent to the provider.]"),
    ("h2", "5. Stronger verification (to be decided)"),
    ("ul", ["[COUNSEL: decide whether a stronger, verifiable method is needed for India and for COPPA, for example "
            "verification through a government-recognised digital identity or token service as "
            "contemplated by the DPDP Rules, a small card transaction, a signed form, or a video "
            "call.]",
            "The consent text is versioned (currently 2026-11-v2); a change of wording means a "
            "new version and a new approval. [COUNSEL: review the text and decide whether each "
            "purpose needs its own consent.]",
            "[COUNSEL: guardian must be shown to be the child's parent or lawful guardian; what "
            "evidence is enough; how disputes between parents are handled.]"]),
    ("h2", "6. A guardian's rights"),
    ("p", "A guardian can ask us, at the contact below, to show, download, correct or delete the "
          "child's data, and to withdraw consent. A signed-in student can already download all "
          "their data and erase their account from Settings. We do not use a child's data for "
          "advertising or behavioural tracking. [COUNSEL: confirm; response times; verifying that "
          "the person asking is the guardian.]"),
    ("h2", "7. What the guardian is asked to agree to"),
    ("p", "The in-app text (version 2026-11-v2) says, in summary: practice and mocks work "
          "without approval. Approval switches on photo reading, AI-assisted checking of typed "
          "working, essay feedback and the tutor, for which the student's working, photos, essays "
          "or messages are sent to an AI provider; Prepzy's own code, not the AI, decides every "
          "right-or-wrong verdict; a photo check's photo is not stored and its text is deleted within 20 minutes, while handwriting-review pages are kept for 30 days after upload; the guardian can withdraw at "
          "any time; the student can download or erase their data; and by approving the guardian "
          "confirms they are the student's parent or legal guardian and an adult. The exact text "
          "shown to the guardian is the version stored with each approval. [COUNSEL: wording, "
          "language versions, and separate consent for each purpose.]"),
    ("h2", "8. Contact"),
    ("p", f"{CONTACT_EMAIL} [CONFIRM]. {COMPANY}, {COMPANY_ADDRESS} [CONFIRM]."),
]

DOCS: dict[str, dict] = {
    "privacy": {"title": "Privacy policy (draft)", "h1": "Privacy policy",
                "desc": "Draft privacy policy for Prepzy Global: what data we collect, how long "
                        "we keep it, who receives it, and how students and guardians can export "
                        "or erase it.", "blocks": PRIVACY},
    "terms": {"title": "Terms of use (draft)", "h1": "Terms of use",
              "desc": "Draft terms of use for Prepzy Global: who may use it, what the service "
                      "does and does not promise, plans, acceptable use and liability.",
              "blocks": TERMS},
    "refund": {"title": "Refund and dispute policy (draft)", "h1": "Refund and dispute policy",
               "desc": "Draft refund policy for Prepzy Global prep passes: how passes work, how to "
                       "ask for a refund and what happens to access after a refund or dispute.",
               "blocks": REFUND},
    "guardian-consent": {"title": "Guardian consent (draft)", "h1": "Parent and guardian consent",
                         "desc": "Draft explanation of why Prepzy Global asks for a parent or "
                                 "guardian's consent for students under 18, what it covers and "
                                 "how it works today.", "blocks": GUARDIAN},
}
