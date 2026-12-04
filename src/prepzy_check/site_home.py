"""The marketing home page and the "How we verify" page, version 2 (Round 5, Workstream B).

Pure functions from facts to HTML, called by scripts/build_site.py. Nothing here reads a file or a flag by itself: the
builder passes in the demo pack, the plans and the coverage, all read from the same source modules the app uses
(billing.PLANS, catalog.LIVE, flags.DEFAULTS), so the site cannot drift from the app.

Copy rules (owner brief, Round 5 Part 2): plain student language, no internal terms, nothing that is behind a flag shown
as generally available. `site_content.GATED_CLAIMS` lists the words that need a hedge; the build and the tests check them.
"""
from __future__ import annotations

import html
from typing import Any

from prepzy_check import marketing_copy as MC, site_content as C

ICON_TICK = ('<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" '
             'stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M5 12.5l4.5 4.5L19 7.5"/></svg>')
ICON = {
    "valid": ICON_TICK,
    "first_wrong": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" aria-hidden="true" focusable="false"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    "unchecked": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" aria-hidden="true" focusable="false"><path d="M7 12h10"/></svg>',
    "cannot_prove": '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false"><path d="M9.2 9a3 3 0 1 1 4.6 2.5c-1 .7-1.8 1.2-1.8 2.5"/><circle cx="12" cy="17.5" r=".6" fill="currentColor"/></svg>',
}
EXAM_TAB = {"sat_math": "SAT", "gre_quant": "GRE", "gmat_quant": "GMAT"}
EXAM_LONG = {"sat_math": "SAT Math", "gre_quant": "GRE Quant", "gmat_quant": "GMAT Quant"}
LABELS = {**C.SECTION_LABELS}


def esc(s: Any) -> str:
    return html.escape(str(s), quote=True)


def _pill(kind: str) -> str:
    return f'<span class="pill {kind}">{ {"live": "Live", "limited": "Limited", "coming": "Coming"}[kind] }</span>'


def line_html(w: dict, *, marked: bool = False) -> str:
    st = f'<span class="st" aria-hidden="true">{ICON[w["verdict"]] if marked else ""}</span>'
    cls = f"ln {w['verdict']} done" if marked else "ln"
    return (f'<li class="{cls}" data-n="{w["n"]}"><span class="n" aria-hidden="true">{w["n"]}</span>'
            f'<span class="tx"><span class="sr">Line {w["n"]}: </span>{esc(w["text"])}</span>{st}<span class="ring" aria-hidden="true"></span></li>')


def question_html(s: dict) -> tuple[str, str]:
    ch = s["question"]["choices"]
    choices = "".join(f'<li><b>{esc(k)}</b>{esc(v)}</li>' for k, v in ch.items()) if ch else ""
    return esc(s["question"]["stem"]), choices


def demo_html(pack: dict, app: str) -> str:
    s0 = pack["samples"][0]
    stem, choices = question_html(s0)
    tabs = "".join(f'<button type="button" data-exam="{k}" aria-pressed="{"true" if k == s0["exam"] else "false"}">{v}</button>'
                   for k, v in EXAM_TAB.items())
    opts = "".join(f'<option value="{esc(x["sample_id"])}"{" selected" if x is s0 else ""}>{i}. {esc(x["skill"])}</option>'
                   for i, x in enumerate([y for y in pack["samples"] if y["exam"] == s0["exam"]], 1))
    lines = "".join(line_html(w) for w in s0["working"])
    return f"""<div class="demo" id="try" role="region" aria-labelledby="demo-h" data-app="{esc(app)}" data-pack="/site/demo_pack.json">
<div class="demo-top"><div class="ttl"><h2 id="demo-h">Try a check</h2><span class="pill">Recorded example</span></div>
<div class="seg" role="group" aria-label="Choose an exam" id="exam-seg">{tabs}</div></div>
<div class="demo-body">
<div class="qpick"><label for="sample-sel">Question</label><select id="sample-sel">{opts}</select></div>
<div><p class="q-stem" id="q-stem">{stem}</p><ul class="q-choices" id="q-choices"{"" if choices else " hidden"}>{choices}</ul></div>
<div><p class="q-label" id="w-label">Your working</p>
<div class="paper" id="paper" aria-labelledby="w-label"><ol class="lines" id="lines">{lines}</ol><p class="note" id="note" hidden></p></div></div>
<div class="run-row"><button class="btn" id="check" type="button">Check my working</button>
<button class="btn ghost" id="guess" type="button" aria-pressed="false">Guess the wrong line first</button>
<button class="btn ghost" id="replay" type="button" hidden>Replay</button></div>
<p class="fine" id="guess-hint" hidden>Tap the line you think is wrong, then check.</p>
<p class="sr" id="live" role="status" aria-live="polite"></p>
<div class="stage" id="stage"><div class="verdict" id="verdict" hidden tabindex="-1"></div>
<div class="twin" id="twin" hidden tabindex="-1"></div>
<div class="twin" id="nextbox" hidden tabindex="-1"></div>
<div class="handoff" id="handoff" hidden tabindex="-1"></div></div>
</div>
<div class="demo-foot"><p class="fine" id="proof-note">A recorded example. The checker ran on these exact lines when this page was built; nothing is checked live and no AI model wrote the verdict. Your own working is checked after you sign up.</p></div>
</div>"""


def story_html(pack: dict) -> str:
    s = next(x for x in pack["samples"] if x["sample_id"] == "sat-001")
    fw = s["first_wrong"]
    stem = esc(s["question"]["stem"])
    lines = "".join(line_html(w, marked=True) if False else line_html(w) for w in s["working"])
    steps = [
        ("Attempt", "You write your working", "One step per line, the way you would on paper."),
        ("First provable error", "It circles the first line it can prove false", f"Each line is re-derived by code. The first line it can prove false is circled, with one sentence on why. {fw['reason']} If it can't prove a line, it says \"I can't pin down the line\" and doesn't circle one."),
        ("Named mistake", "It names the pattern when it can", f"Here the line matches a known pattern: {fw['misconception_name']}. A named pattern is easier to beat than a bad day, and your mistakes list remembers it. Some wrong answers don't match a known pattern, and then it won't name one."),
        ("Fresh twin", "You get a twin question", "Same trap, new numbers. The twin and its answer key are computed from a template, not written by a model."),
        ("Delayed review and transfer", "It is not fixed until it holds", "A few days later you get a review question, then the same skill in a different shape. Only then does it count as mastered, and a wrong answer reopens it."),
    ]
    txt = "".join(f'<li class="st-step" data-stage="{i}"><span class="num">Stage {i} of 5 · {esc(a)}</span><h3>{esc(b)}</h3><p>{esc(c)}</p></li>'
                  for i, (a, b, c) in enumerate(steps, 1))
    dots = "".join(f'<li data-d="{i}"></li>' for i in range(1, 6))
    loop = "".join(f'<li data-s="{i}"><b>{a}</b><span>{b}</span></li>' for i, (a, b) in enumerate(
        [("Practising", "two fresh twins in a row"), ("Review", "about 3 days later"), ("Transfer", "same skill, new shape"), ("Mastered", "proven after a delay")], 1))
    return f"""<div class="story-grid">
<div class="story-card" id="story-card" data-stage="2" aria-label="One worked example, shown at each stage">
<ol class="progress" aria-hidden="true">{dots}</ol>
<p class="q-stem small">{stem}</p>
<div class="paper mini"><ol class="lines" id="s-lines">{lines.replace('class="ln"', 'class="ln"')}</ol>
<p class="note show" id="s-note">Here it goes wrong.</p></div>
<div class="c-panels">
<p class="c-name"><b>Named mistake</b> {esc(fw['misconception_name'])}</p>
<div class="c-twin"><b>Fresh twin</b><span>{esc(s['twin']['stem'])}</span></div>
<ol class="c-loop">{loop}</ol></div>
</div>
<ol class="story-steps">{txt}</ol></div>"""


# The recorded walk-through (scripts/record_how_it_works.py): one real bank question on a demo account. Closed by
# default so the phone page grows by one line; nothing loads until it is opened (preload="none"), and it never plays
# with sound or on its own when the reader asks for reduced motion (home.js starts it muted, only on open).
HOW_VIDEO_STEPS = (
    "A real SAT Math question from the bank: the student picks 25/3, which is wrong.",
    "They tap \"Show me where I went wrong\" and type their working, one step per line.",
    "Code finds the first line it can prove wrong (line 2: the 5 was added instead of subtracted).",
    "They tap \"Beat this mistake\", rewrite their working from line 2 and check the fix.",
    "A fresh question on the same trap, with new numbers, answered right.",
)


def how_video_html(ver: dict | None = None) -> str:
    v = ver or {}
    q = lambda n: f"/assets/{n}" + (f"?v={v[n]}" if v.get(n) else "")  # noqa: E731
    steps = "".join(f"<li>{esc(x)}</li>" for x in HOW_VIDEO_STEPS)
    return f"""<details class="hiw-video" id="hiw-video"><summary><span class="hiw-play" aria-hidden="true">&#9654;</span><span>Watch it on a real question <span class="hiw-len">(45 seconds, no sound)</span></span></summary>
<figure><video controls muted playsinline preload="none" poster="{q('how-it-works.jpg')}" width="390" height="844" aria-describedby="hiw-cap">
<source src="{q('how-it-works.webm')}" type="video/webm">
<track kind="captions" src="{q('how-it-works.vtt')}" srclang="en" label="English" default>
<p>Your browser can't play this video. What it shows is written out under it.</p></video>
<figcaption id="hiw-cap" class="hiw-label">Recorded from the real app, demo account. Captions describe each step.</figcaption></figure>
<details class="hiw-steps"><summary>Read what the video shows</summary><ol>{steps}</ol></details></details>"""


def differences_html() -> str:
    big = [
        ("It says when it can't be sure", "live", "Code, not a model, decides what is wrong. When it can't prove which line is wrong, it says \"I can't pin down the line\".", "see-cant"),
        ("It checks your own working", "limited", "Type your steps and it checks them line by line. Photo and handwriting input is limited and not open to everyone yet.", ""),
        ("It closes the loop", "live", "A fresh question on the same trap, a delay, then a different kind of question. Mastered means proven, not understood.", ""),
        ("It remembers", "live", "A named list of the mistakes in your checked work: when each started, when it came back, and when you beat it.", ""),
    ]
    cards = "".join(
        f'<li class="mc"><div class="mc-head"><h3>{esc(t)}</h3>{_pill(k)}</div><p>{esc(d)}</p>'
        + ('<button class="btn ghost sm" type="button" data-sample-kind="cannot_prove">See when it can\'t pin down the line</button>' if x else "")
        + "</li>" for t, k, d, x in big)
    more = [
        ("Built for the exam", "live", "Questions in the answer formats of the real SAT, GRE and GMAT maths sections."),
        ("Tells you what to do next", "coming", "A daily plan from your test date and your due reviews. The new Today screen is not open yet."),
        ("Hints before answers", "live", "The step-by-step helper gives a nudge first and the full solution last."),
    ]
    rows = "".join(f'<li><span><b>{esc(t)}</b> {esc(d)}</span>{_pill(k)}</li>' for t, k, d in more)
    return f'<ul class="mc-grid">{cards}</ul><ul class="more">{rows}</ul>'


def honest_html(passed: int, slices: int, evidence: str = "") -> str:
    pts = [
        ("Typed working is what we have tested.", "We have not measured photos or handwriting yet, so we don't promise them."),
        ("Often it can't pin down the line.", f"It can usually tell that an answer is wrong, but it finds the exact line much less often. Then it says \"I can't pin down the line\" and offers the worked steps, a similar question or Ask Prepzy. {passed} of {slices} in-scope benchmark slices also meet our own limit on how often it declines to judge; the rest decline too often. We would rather tell you than guess."),
        ("No student results or reviews yet.", "We publish none until real students in our beta give them."),
    ]
    li = "".join(f'<li><b>{esc(a)}</b> {esc(b)}</li>' for a, b in pts)
    return f'<ul class="cant">{li}</ul><p class="fine">{evidence}</p>'


def pricing_html(ctx: dict) -> str:
    pm, pq, fl, pl = ctx["pm"], ctx["pq"], ctx["free"], ctx["paid"]
    app = ctx["app"]

    def price(p):
        return (f'<span class="price"><span class="cur-usd">{ctx["usd"](p.price["USD"])}</span><span class="cur-inr">{ctx["inr"](p.price["INR"])}</span>'
                f'<small> for {p.days} days</small></span>')

    def alt(p):
        return f'<span class="alt cur-usd">{ctx["inr"](p.price["INR"])} in India</span><span class="alt cur-inr">{ctx["usd"](p.price["USD"])} outside India</span>'
    feats = lambda p: "".join(f"<li>{esc(f)}</li>" for f in ctx["features"](p))
    open_chips = "".join(f'<li>{esc(x)}</li>' for x in ctx["open"])
    soon_chips = "".join(f'<li>{esc(x)}</li>' for x in ctx["soon"])
    lim = "".join(f'<li>{esc(x)}</li>' for x in ctx["limited"])
    return f"""<p class="lede">One payment, no auto-renewal. Start free and upgrade only if you want more.</p>
<div class="cur-toggle" role="group" aria-label="Show prices in"><button type="button" class="cur-btn" data-cur="in" aria-pressed="false">₹ INR</button><button type="button" class="cur-btn" data-cur="us" aria-pressed="true">$ USD</button></div>
<div class="free-card"><div><h3>Free, every day</h3><p class="fine">No card needed.</p></div>
<ul class="free-list"><li><b>{fl['practice']}</b> practice questions</li><li><b>{fl['check']}</b> working checks</li><li><b>{fl['section']}</b> timed section</li></ul>
<a class="btn" href="{app}/">Check my own working</a></div>
<div class="plans">
<div class="plan"><h3>{esc(pm.name.capitalize())}</h3><p>{price(pm)}</p><p class="fine">{alt(pm)} One payment, no auto-renewal.</p>
<ul>{feats(pm)}<li>{pl['check']} working checks a day</li></ul><a class="btn ghost" href="{app}/#plans">Choose in the app</a></div>
<div class="plan best"><h3>{esc(pq.name.capitalize())}</h3><p>{price(pq)}</p><p class="fine">{alt(pq)} One payment, no auto-renewal. Saves {ctx["save"]} against three 1-month passes.</p>
<ul>{feats(pq)}</ul><a class="btn ghost" href="{app}/#plans">Choose in the app</a></div></div>
{included_html(ctx.get("included", []))}
<div class="cov"><div><h3>Open today</h3><ul class="chips open">{open_chips}</ul></div>
<div><h3>Coming soon</h3><ul class="chips">{soon_chips}</ul></div>
<div><h3>Limited or coming</h3><ul class="chips">{lim}</ul></div></div>
<p class="fine">Students under 18 need a guardian's approval for AI-assisted features such as the tutor; see <a href="/legal/guardian-consent">guardian consent</a>. Refunds: <a href="/legal/refund">refund policy</a>.</p>"""


def included_html(rows: list[tuple[str, str, str]]) -> str:
    """T3: one table that says, per plan, what is included. Rows come from billing limits and the production flag
    defaults (build_site.home_ctx), so a feature that is switched off reads "Not open yet" and is never advertised."""
    if not rows:
        return ""
    body = "".join(f'<tr><th scope="row">{esc(a)}</th><td>{esc(b)}</td><td>{esc(c)}</td></tr>' for a, b, c in rows)
    return ('<table class="incl"><caption>What each plan includes</caption><colgroup><col class="f"><col><col></colgroup><thead><tr><th scope="col">Feature</th>'
            '<th scope="col">Free</th><th scope="col">Pass</th></tr></thead><tbody>' + body + '</tbody></table>')


def home_main(ctx: dict) -> str:
    pack, app = ctx["pack"], ctx["app"]
    return f"""<section class="hero" aria-labelledby="h1"><div class="wrap hero-grid">
<div class="hero-copy">
<p class="eyebrow">SAT Math, GRE Quant and GMAT Quant</p>
<h1 id="h1">{MC.tok("hero_heading")}</h1>
<p class="lede">{MC.tok("hero_lede")}</p>
<div class="cta-row"><a class="btn" href="{app}/" id="hero-cta">Check my own working</a><a class="textlink" href="#try">Or try the example first</a></div>
<p class="cta-note">Free to start. No card.</p>
<p class="pilot-line"><span>{MC.tok("pilot_line")}</span> <a href="{app}/">Sign up</a></p>
<ul class="bullets trust" aria-label="Why you can trust a verdict"><li>{ICON_TICK}<span><b>Code-checked.</b> Code decides what is wrong, and the answer keys are checked by code, not by a model.</span></li><li>{ICON_TICK}<span><b>Fails closed.</b> If it can't prove a line is wrong, it says so instead of guessing.</span></li><li>{ICON_TICK}<span><b>Private by default.</b> Read the <a href="/legal/privacy">privacy policy</a>; under-18s need a guardian's approval for AI-assisted features.</span></li></ul>
<div class="today" aria-label="What works today"><p class="today-h">What works today</p>
<ul><li><span>Typed working, one step per line</span>{_pill("live")}</li><li><span>Photo and handwriting input</span>{_pill("limited")}</li><li><span>Full-length practice tests</span>{_pill("coming")}</li></ul></div>
</div>
{demo_html(pack, app)}
</div></section>
<div class="divider" aria-hidden="true"></div>
<section class="story" id="how" aria-labelledby="story-h"><div class="wrap">
<div class="sec-head"><p class="eyebrow">How it works</p><h2 id="story-h">From a wrong line to a mastered skill</h2><p class="lede">Watch the same worked example at each of five stages. The first stop is the circled line.</p></div>
{how_video_html(ctx.get("media_v"))}
{story_html(pack)}</div></section>
<div class="divider" aria-hidden="true"></div>
<section id="differences" aria-labelledby="vs-h"><div class="wrap">
<div class="sec-head"><p class="eyebrow">Prepzy vs a chat window</p><h2 id="vs-h">What a chat window isn't built to do</h2></div>
{differences_html()}</div></section>
<div class="divider" aria-hidden="true"></div>
<section id="honest" aria-labelledby="honest-h"><div class="wrap">
<div class="sec-head"><p class="eyebrow">Honest proof</p><h2 id="honest-h">What Prepzy can't do yet</h2></div>
{honest_html(ctx["passed"], ctx["slices"], ctx.get("evidence", ""))}<p><a href="/how-we-verify">How we verify, and the details &rarr;</a></p></div></section>
<div class="divider" aria-hidden="true"></div>
<section id="pricing" aria-labelledby="pr-h"><div class="wrap">
<div class="sec-head"><p class="eyebrow">Pricing</p><h2 id="pr-h">Pay once. No auto-renewal.</h2></div>
{pricing_html(ctx)}</div></section>
"""


def sticky_cta(app: str) -> str:
    return f'<div class="sticky-cta" id="sticky-cta" hidden><a class="btn" href="{app}/">Check my own working</a></div>'


DEMO_ROLES = (("student", "Student"), ("parent", "Parent"), ("tutor", "Tutor"), ("school", "School"))


def demo_request_html() -> str:
    """1 Dec 2026 (owner request): "Request a demo", above the closing call to action. A plain form that posts to
    /v1/demo-requests (demo_requests.py) and works without JavaScript; demo-request.js posts it as JSON and answers in
    place. Copy comes from marketing_copy blocks (claims guard); the consent line is fixed text with the privacy link.
    `website` is a honeypot: hidden from people and assistive technology, a bot that fills it is thanked and ignored."""
    exams = "".join(f'<option value="{k}">{esc(v)}</option>' for k, v in EXAM_LONG.items())
    roles = "".join(f'<label class="dr-role"><input type="radio" name="role" value="{k}"{" required" if i == 0 else ""}>'
                    f'<span>{v}</span></label>' for i, (k, v) in enumerate(DEMO_ROLES))
    return f"""<section id="demo" class="demo-req" aria-labelledby="dr-h"><div class="wrap dr-grid">
<div class="dr-copy"><p class="eyebrow">Request a demo</p><h2 id="dr-h">{MC.tok("demo_heading")}</h2>
<p class="lede">{MC.tok("demo_lede")}</p></div>
<form class="dr-form" id="demo-form" method="post" action="/v1/demo-requests" aria-labelledby="dr-h">
<div class="dr-row"><div class="dr-field"><label for="dr-name">Your name</label><input id="dr-name" name="name" type="text" required maxlength="100" autocomplete="name"></div>
<div class="dr-field"><label for="dr-email">Email</label><input id="dr-email" name="email" type="email" required maxlength="254" autocomplete="email" spellcheck="false"></div></div>
<div class="dr-field"><label for="dr-exam">Exam</label><select id="dr-exam" name="exam" required><option value="">Choose an exam</option>{exams}</select></div>
<fieldset class="dr-field dr-roles"><legend>I am a</legend><div class="dr-role-row">{roles}</div></fieldset>
<div class="dr-field"><label for="dr-msg">Message <span class="muted">(optional)</span></label><textarea id="dr-msg" name="message" rows="3" maxlength="500" aria-describedby="dr-msg-hint"></textarea>
<p class="fine" id="dr-msg-hint">Up to 500 characters.</p></div>
<div class="dr-hp" aria-hidden="true"><label for="dr-website">Leave this field empty</label><input id="dr-website" name="website" type="text" tabindex="-1" autocomplete="off"></div>
<label class="dr-consent"><input type="checkbox" name="consent" value="true" required><span>I agree that Prepzy may email me about this demo, and only for that. See the <a href="/legal/privacy">Privacy Notice</a>.</span></label>
<div class="dr-actions"><button class="btn" type="submit" id="dr-send">{MC.tok("demo_button")}</button></div>
<p class="dr-status" id="dr-status" role="status" aria-live="polite" tabindex="-1"></p>
<p class="dr-next" id="dr-next" hidden>While you wait: <a href="{{{{APP_URL}}}}/">try it now, free</a>.</p>
</form></div></section>"""
