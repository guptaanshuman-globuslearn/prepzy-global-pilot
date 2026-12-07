// Onboarding: exam -> goal and date -> about you (age gate, guardian, terms) -> a short diagnostic -> plan.
"use strict";
import { el, icon, logo, busy, errorToast, skeleton, toast, fill } from "../ui.js";
import { get, post, put, patch } from "../api.js";
import { state, EXAMS, loadMe, loadGoal } from "../state.js";
import { navigate } from "../router.js";
import { itemPlayer, progressHeader } from "./player.js";

const COUNTRIES = [["IN", "India"], ["US", "United States"], ["GB", "United Kingdom"], ["CA", "Canada"], ["AU", "Australia"], ["AE", "United Arab Emirates"],
  ["SG", "Singapore"], ["NG", "Nigeria"], ["PK", "Pakistan"], ["BD", "Bangladesh"], ["NP", "Nepal"], ["LK", "Sri Lanka"], ["DE", "Germany"], ["FR", "France"], ["", "Somewhere else"]];

function frame(step, total, body) {
  const root = document.getElementById("root");
  fill(root, el("div", { class: "ob" },
    el("header", { class: "ob-top" }, logo("/app"),
      el("div", { class: "ob-steps", role: "img", "aria-label": `Step ${step} of ${total}` }, Array.from({ length: total }, (_, i) => el("i", { class: i < step ? "on" : "" }))),
      el("span", { class: "small muted" }, `Step ${step} of ${total}`)),
    el("main", { class: "ob-body", id: "main" }, body)));
  const h = root.querySelector("h1");
  if (h) { h.setAttribute("tabindex", "-1"); h.focus({ preventScroll: true }); }
}

function radioCards(options, value, onPick) {
  const cards = options.map((o) => {
    const b = el("button", { type: "button", class: "pick-card", role: "radio", "aria-checked": String(o.value === value) },
      o.badge ? el("span", { class: "badge2" }, o.badge) : null,
      el("span", { class: "t" }, el("b", {}, o.label), o.sub ? el("span", {}, o.sub) : null),
      el("span", { class: "rad", "aria-hidden": "true" }));
    b.addEventListener("click", () => { cards.forEach((c) => c.setAttribute("aria-checked", String(c === b))); onPick(o.value); });
    return b;
  });
  return el("div", { class: "pick", role: "radiogroup" }, cards);
}
function chips(options, value, onPick, label) {
  const cs = options.map(([v, t]) => {
    const b = el("button", { type: "button", class: "chip", role: "radio", "aria-checked": String(v === value) }, t);
    b.addEventListener("click", () => { cs.forEach((c) => c.setAttribute("aria-checked", String(c === b))); onPick(v); });
    return b;
  });
  return el("div", { class: "chips", role: "radiogroup", "aria-label": label }, cs);
}

export async function onboardingView(params, q) {
  document.title = "Set up · Prepzy";
  document.getElementById("root").replaceChildren(el("div", { class: "boot" }, skeleton(40)));
  try { await Promise.all([loadMe(), loadGoal()]); } catch (e) { return errorToast(e); }
  const me = state.me;
  const draft = {
    exam: EXAMS[sessionStorage.getItem("pz_exam_pick")] ? sessionStorage.getItem("pz_exam_pick") : (EXAMS[me.exam] ? me.exam : null),
    test_date: me.exam_date || "", unsure: false, target: null, hours: 6,
    birth_year: me.birth_year || "", guardian: "",
    country: me.country || ((Intl.DateTimeFormat().resolvedOptions().timeZone || "").startsWith("Asia/Kol") ? "IN" : ""),
    terms: !(me.legal && me.legal.required && me.legal.required.length),
  };
  const needAbout = me.birth_year == null || !draft.terms;
  const total = needAbout ? 4 : 3;

  /* step 1: exam */
  function stepExam() {
    const next = el("button", { class: "btn btn-primary btn-lg", type: "button", disabled: !draft.exam }, "Continue", icon("arrow"));
    next.addEventListener("click", stepGoal);
    frame(1, total, [
      el("div", {}, el("h1", {}, `Hi${state.firstName ? " " + state.firstName : ""}. Which exam are you preparing for?`)),
      el("p", { class: "sub" }, "Prepzy focuses on the maths section. You can switch any time."),
      radioCards(Object.entries(EXAMS).map(([id, e]) => ({ value: id, badge: e.short, label: e.name, sub: e.sub })), draft.exam,
        (v) => { draft.exam = v; draft.target = null; next.disabled = false; }),
      el("div", { class: "ob-actions" }, el("span"), next)]);
  }

  /* step 2: date, target, hours */
  function stepGoal() {
    const ex = EXAMS[draft.exam];
    const scale = (state.scales[ex.goal] && state.scales[ex.goal].scale) || null;
    const [lo, hi] = scale || [0, 100];
    const stepSize = ex.goal === "sat" ? 10 : ex.goal === "gmat" ? 10 : 1;
    if (draft.target == null && scale) draft.target = ex.goal === "sat" ? 1400 : ex.goal === "gre" ? 320 : 655;
    const val = el("span", { class: "val" }, String(draft.target ?? ""));
    const range = scale ? el("input", { type: "range", min: String(lo), max: String(hi), step: String(stepSize), value: String(draft.target), "aria-label": `Target ${ex.short} score` }) : null;
    if (range) range.addEventListener("input", () => { draft.target = Number(range.value); val.textContent = range.value; });
    const today = new Date(); const min = today.toISOString().slice(0, 10);
    const date = el("input", { class: "input", type: "date", id: "test-date", min, value: draft.test_date, disabled: draft.unsure });
    date.addEventListener("change", () => { draft.test_date = date.value; });
    const unsure = el("input", { type: "checkbox", checked: draft.unsure });
    unsure.addEventListener("change", () => { draft.unsure = unsure.checked; date.disabled = unsure.checked; if (unsure.checked) { draft.test_date = ""; date.value = ""; } });
    const back = el("button", { class: "btn btn-ghost", type: "button", onclick: stepExam }, icon("back"), "Back");
    const next = el("button", { class: "btn btn-primary btn-lg", type: "button" }, "Continue", icon("arrow"));
    next.addEventListener("click", () => {
      if (!draft.unsure && !draft.test_date) { date.focus(); return errorToast({ message: "Pick your test date, or tick “I haven't booked yet”." }); }
      needAbout ? stepAbout() : save();
    });
    frame(2, total, [
      el("div", {}, el("h1", {}, "Let's set your goal.")),
      el("p", { class: "sub" }, `Your plan works back from your ${ex.short} date and target.`),
      el("div", { class: "field" }, el("label", { for: "test-date" }, "When is your test?"), date,
        el("label", { class: "check" }, unsure, el("span", {}, "I haven't booked yet. Plan for about 8 weeks."))),
      scale ? el("div", { class: "field slider" }, el("label", {}, `Target ${ex.short} score`), val, range,
        el("div", { class: "range-labels" }, el("span", {}, String(lo)), el("span", {}, String(hi)))) : null,
      el("div", { class: "field" }, el("span", { class: "label" }, "How much time can you study each week?"),
        chips([[3, "~3 hours"], [6, "~6 hours"], [10, "~10 hours"], [15, "15+ hours"]], draft.hours, (v) => { draft.hours = v; }, "Hours per week")),
      el("div", { class: "ob-actions" }, back, next)]);
  }

  /* step 3: about you (age gate, guardian, country, terms) */
  function stepAbout() {
    const thisYear = new Date().getFullYear();
    const years = [];
    for (let y = thisYear - 10; y >= 1940; y--) years.push(y);
    const by = el("select", { class: "select", id: "by", disabled: me.birth_year != null },
      el("option", { value: "" }, "Select year"), years.map((y) => el("option", { value: String(y), selected: String(draft.birth_year) === String(y) }, String(y))));
    const gWrap = el("div", { class: "field", hidden: true });
    const g = el("input", { class: "input", id: "guardian", type: "email", autocomplete: "off", placeholder: "parent@example.com", value: draft.guardian });
    gWrap.append(el("label", { for: "guardian" }, "Parent or guardian's email"), g,
      el("p", { class: "hint" }, "Because you're under 18, we'll ask them to approve a few features. Practice works straight away."));
    const minor = () => { const y = Number(by.value); return y && thisYear - y < 19; };
    const sync = () => { gWrap.hidden = !(minor() && me.birth_year == null); };
    by.addEventListener("change", () => { draft.birth_year = by.value; sync(); });
    sync();
    const country = el("select", { class: "select", id: "country" }, COUNTRIES.map(([c, n]) => el("option", { value: c, selected: c === draft.country }, n)));
    country.addEventListener("change", () => { draft.country = country.value; });
    const terms = draft.terms ? null : el("input", { type: "checkbox" });
    const back = el("button", { class: "btn btn-ghost", type: "button", onclick: stepGoal }, icon("back"), "Back");
    const next = el("button", { class: "btn btn-primary btn-lg", type: "button", dataset: { busyLabel: "Saving…" } }, "Build my plan", icon("arrow"));
    next.addEventListener("click", () => {
      if (me.birth_year == null && !by.value) { by.focus(); return errorToast({ message: "Select the year you were born." }); }
      if (me.birth_year == null && minor() && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(g.value.trim())) { g.focus(); return errorToast({ message: "Enter your parent or guardian's email." }); }
      if (terms && !terms.checked) { terms.focus(); return errorToast({ message: "Please accept the Terms and Privacy Policy to continue." }); }
      draft.guardian = g.value.trim();
      busy(next, save);
    });
    frame(3, total, [
      el("div", {}, el("h1", {}, "A little about you.")),
      el("p", { class: "sub" }, "We ask your age once, to keep younger students' data safe. It can't be changed later."),
      el("div", { class: "field" }, el("label", { for: "by" }, "Year you were born"), by),
      gWrap,
      el("div", { class: "field" }, el("label", { for: "country" }, "Where do you live?"), country, el("p", { class: "hint" }, "Sets the currency for prep passes.")),
      terms ? el("label", { class: "check" }, terms, el("span", {}, "I agree to the ", el("a", { href: "/legal/terms", target: "_blank", rel: "noopener" }, "Terms"), " and ",
        el("a", { href: "/legal/privacy", target: "_blank", rel: "noopener" }, "Privacy Policy"), ".")) : null,
      el("div", { class: "ob-actions" }, back, next)]);
  }

  async function save() {
    const ex = EXAMS[draft.exam];
    try {
      if (!draft.terms) await post("/v1/me/legal", { accept: ["terms", "privacy"] });
      if (me.birth_year == null && draft.birth_year) {
        await post("/v1/me/age", { birth_year: Number(draft.birth_year), guardian_email: draft.guardian || null });
        if (draft.guardian) await post("/v1/guardian/request", { guardian_email: draft.guardian }).catch(() => null);
      }
      let date = draft.test_date;
      if (!date) { const d = new Date(); d.setDate(d.getDate() + 56); date = d.toISOString().slice(0, 10); }
      await patch("/v1/me", { exam: draft.exam, exam_date: draft.unsure ? null : draft.test_date, ...(draft.country ? { country: draft.country } : {}) });
      await put("/v1/goals", { exam: ex.goal, target: draft.target, test_date: date, hours_per_week: draft.hours });
      localStorage.setItem("pz_exam", draft.exam);
      sessionStorage.removeItem("pz_exam_pick");
      await Promise.all([loadMe(), loadGoal()]);
      stepDiagnosticIntro();
    } catch (e) { errorToast(e); }
  }

  /* step 4: the diagnostic */
  function stepDiagnosticIntro() {
    const ex = EXAMS[state.exam];
    const go = el("button", { class: "btn btn-hl btn-lg", type: "button", dataset: { busyLabel: "Preparing…" } }, "Find my gaps", icon("arrow"));
    go.addEventListener("click", () => navigate("/app/welcome/diagnostic", { replace: true }));
    const skip = el("button", { class: "btn btn-ghost", type: "button", dataset: { busyLabel: "One moment…" } }, "Skip for now");
    skip.addEventListener("click", () => busy(skip, async () => { await post("/v1/journey/onboarding", { stage: "done" }).catch(() => null); navigate("/app", { replace: true }); }));
    frame(total, total, [
      el("div", {}, el("h1", {}, "Last step: let's find your gaps.")),
      el("p", { class: "sub" }, `12 ${ex.short} questions, about 15 minutes. No timer, no pressure. Prepzy uses your answers to build your plan and spot your first mistake patterns.`),
      el("ul", { class: "plan-list" },
        el("li", { class: "plan-item" }, el("span", { class: "ic hl" }, icon("target")), el("span", { class: "txt" }, el("b", {}, "Covers every area of the test"), el("span", {}, "So your plan starts where the points are"))),
        el("li", { class: "plan-item" }, el("span", { class: "ic" }, icon("refresh")), el("span", { class: "txt" }, el("b", {}, "Stop after 5 if you need to"), el("span", {}, "You'll still get a first read, and can finish later")))),
      el("div", { class: "ob-actions" }, skip, go)]);
  }
  if (me.birth_year != null && state.goal && !(me.legal && me.legal.required && me.legal.required.length)) return stepDiagnosticIntro();
  stepExam();
}

/* ---------------------------------------------------------------- diagnostic session */
export async function diagnosticView(params, q, alive) {
  document.title = "Find your gaps · Prepzy";
  const root = document.getElementById("root");
  const cart = state.exam;
  let sess;
  try { sess = await post("/v1/practice/sessions", { cartridge: cart, mode: "diagnostic" }); } catch (e) {
    if (e.status === 409) return report(null);
    return errorToast(e);
  }
  const sid = sess.session_id;
  const body = el("main", { class: "ob-body", id: "main" });
  fill(root, el("div", { class: "ob" }, el("header", { class: "ob-top" }, logo("/app"), el("span", { class: "small muted" }, "Diagnostic · " + EXAMS[cart].name)), body));
  async function next() {
    let n;
    try { n = await get(`/v1/practice/sessions/${encodeURIComponent(sid)}/next`); } catch (e) { return errorToast(e); }
    if (!alive()) return;
    if (n.done || !n.item) return report(sid);
    const it = n.item;
    const pos = it.position || 1;
    const stop = { label: "Stop here and see results", onclick: () => report(sid) };
    fill(body, itemPlayer(it, {
      header: progressHeader((it.position || 1) - 1, it.total || 12, "Diagnostic progress"),
      quiet: true, allowSolve: false,
      submit: (response, seconds) => post(`/v1/practice/sessions/${encodeURIComponent(sid)}/answer`, { item_id: it.id, response, seconds }),
      next, nextLabel: it.position >= it.total ? "See my results" : "Next question",
      // enough to find a pattern after five answers: from the fifth question on, the student may stop
      skip: pos > 5 ? stop.onclick : null, skipLabel: stop.label,
      after: pos >= 5 && pos < (it.total || 12) ? stop : null,
    }));
  }
  async function report(id) {
    fill(body, skeleton(260));
    let r = null;
    try {
      if (!id) { const st = await get("/v1/journey/diagnostic", { cartridge: cart }); id = st.session_id; }
      if (id) r = await get(`/v1/journey/diagnostic/${encodeURIComponent(id)}`);
    } catch { /* the plan still works without the report */ }
    await post("/v1/journey/onboarding", { stage: "done" }).catch(() => null);
    const tops = (r && r.top_mistakes) || [];
    const gaps = (r && r.unnamed_by_skill) || [];
    if (!root.querySelector(".ob")) fill(root, el("div", { class: "ob" }, el("header", { class: "ob-top" }, logo("/app")), body));
    fill(body, 
      el("div", {}, el("h1", {}, r ? `${r.correct} of ${r.answered} right. Here's what we found.` : "Your plan is ready.")),
      r && r.headline ? el("p", { class: "sub" }, r.headline) : null,
      tops.length || gaps.length ? el("ul", { class: "plan-list" },
        tops.map((t) => el("li", { class: "plan-item" }, el("span", { class: "ic bad" }, icon("mistakes")),
          el("span", { class: "txt" }, el("b", {}, t.name || t.skill_name), el("span", {}, `${t.skill_name || ""}${t.count > 1 ? ` · ${t.count} times` : ""}`)))),
        gaps.map((g) => el("li", { class: "plan-item" }, el("span", { class: "ic hl" }, icon("target")),
          el("span", { class: "txt" }, el("b", {}, g.skill_name), el("span", {}, `${g.count} missed: worth practising`))))) :
        el("div", { class: "alert alert-ok" }, "No mistake patterns yet. Your plan will start with timed practice to find where the points are."),
      r && r.note ? el("p", { class: "small muted" }, r.note) : null,
      el("div", { class: "ob-actions" }, el("span"), el("a", { class: "btn btn-hl btn-lg", href: "/app" }, "See my plan", icon("arrow"))));
    toast("Your plan is ready.", "ok");
  }
  next();
}
