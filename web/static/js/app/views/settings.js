// Settings: account, goal, plan and payments, security, guardian approval, your data.
"use strict";
import { el, icon, busy, errorToast, toast, dialog, fmtDate, fill } from "../ui.js";
import { get, post, put, patch, auth } from "../api.js";
import { state, EXAMS, loadMe, loadGoal } from "../state.js";
import { shell, setTitle } from "../layout.js";
import { navigate } from "../router.js";

const money = (minor, cur) => new Intl.NumberFormat(cur === "INR" ? "en-IN" : "en-US", { style: "currency", currency: cur, maximumFractionDigits: 0 }).format(minor / 100);

function sec(id, title, desc, ...body) {
  return el("section", { class: "set-sec", id }, el("div", {}, el("h2", {}, title), desc ? el("p", { class: "d" }, desc) : null), el("div", { class: "body" }, body));
}

export async function signOut(everywhere = false) {
  try {
    if (everywhere) await post("/v1/auth/logout-all", {});
    else await post("/v1/auth/logout", { refresh_token: auth.refreshToken() });
  } catch { /* signing out locally is what matters */ }
  auth.clear();
  location.assign("/");
}

export async function settingsView() {
  setTitle("Settings");
  const main = shell(el("div"), { narrow: true });
  try { await Promise.all([loadMe(), loadGoal()]); } catch (e) { errorToast(e); }
  const me = state.me || {};
  let plans = [];
  try { plans = await get("/v1/plans"); } catch { plans = []; }

  /* account */
  const name = el("input", { class: "input", id: "s-name", value: me.name || "", maxlength: "80", autocomplete: "name" });
  const saveName = el("button", { class: "btn", type: "submit", dataset: { busyLabel: "Saving…" } }, "Save");
  const sendSlot = el("span");
  const accountForm = el("form", {}, el("div", { class: "field" }, el("label", { for: "s-name" }, "Name"), name),
    el("div", { class: "field" }, el("span", { class: "label" }, "Email"), el("div", { class: "row" }, el("span", {}, me.email || ""),
      me.email_verified ? el("span", { class: "pill pill-ok" }, "Confirmed") : el("span", { class: "pill pill-hl" }, "Not confirmed"), sendSlot)),
    el("div", { class: "row" }, saveName));
  accountForm.addEventListener("submit", (e) => { e.preventDefault(); busy(saveName, async () => {
    try { await patch("/v1/me", { name: name.value.trim() }); await loadMe(); toast("Saved.", "ok"); } catch (er) { errorToast(er); } }); });
  if (!me.email_verified && me.has_password) {
    const send = el("button", { class: "btn btn-sm", type: "button", dataset: { busyLabel: "Sending…" } }, "Send confirmation link");
    send.addEventListener("click", () => busy(send, async () => {
      try { const r = await post("/v1/auth/verify-email/resend", {}); toast(r.sent ? "Check your inbox for the link." : "Your email is already confirmed.", "ok"); } catch (er) { errorToast(er); } }));
    sendSlot.replaceWith(send);
  }

  /* goal */
  const goal = state.examGoal || {};
  const ex = el("select", { class: "select", id: "s-exam" }, Object.entries(EXAMS).map(([id, e]) => el("option", { value: id, selected: id === state.exam }, e.name)));
  const date = el("input", { class: "input", type: "date", id: "s-date", value: goal.test_date || "" });
  const target = el("input", { class: "input", type: "number", id: "s-target", value: goal.target ?? "", inputmode: "numeric" });
  const hours = el("select", { class: "select", id: "s-hours" }, [3, 6, 10, 15].map((h) => el("option", { value: String(h), selected: Number(goal.hours_per_week) === h }, `About ${h} hours a week`)));
  const saveGoal = el("button", { class: "btn btn-primary", type: "submit", dataset: { busyLabel: "Saving…" } }, "Update plan");
  // each exam keeps its own date, target and hours: picking another exam shows that exam's goal (empty if none yet)
  ex.addEventListener("change", () => {
    const g = state.goals[EXAMS[ex.value].goal] || {};
    date.value = g.test_date || ""; target.value = g.target ?? "";
    hours.value = String([3, 6, 10, 15].includes(Number(g.hours_per_week)) ? Number(g.hours_per_week) : 6);
  });
  const goalForm = el("form", {},
    el("div", { class: "field" }, el("label", { for: "s-exam" }, "Exam"), ex),
    el("div", { class: "grid-2" }, el("div", { class: "field" }, el("label", { for: "s-date" }, "Test date"), date),
      el("div", { class: "field" }, el("label", { for: "s-target" }, "Target score"), target)),
    el("div", { class: "field" }, el("label", { for: "s-hours" }, "Study time"), hours), el("div", { class: "row" }, saveGoal));
  goalForm.addEventListener("submit", (e) => { e.preventDefault(); busy(saveGoal, async () => {
    try {
      await patch("/v1/me", { exam: ex.value, exam_date: date.value || null });
      await put("/v1/goals", { exam: EXAMS[ex.value].goal, target: target.value ? Number(target.value) : null, test_date: date.value || null, hours_per_week: Number(hours.value) });
      localStorage.setItem("pz_exam", ex.value);
      await Promise.all([loadMe(), loadGoal()]);
      toast("Your plan is updated.", "ok");
    } catch (er) { errorToast(er); } }); });

  /* plan */
  const ent = me.entitlement || {};
  const cur = me.country === "IN" ? "INR" : "USD";
  const planBody = state.paid
    ? [el("div", { class: "alert alert-ok" }, `Your ${ent.plan === "pass_quarter" ? "3-month" : "1-month"} pass is active until ${fmtDate(ent.active_until)}.`)]
    : [el("p", { class: "muted small" }, "Free: 15 practice questions and 1 timed section a day, plus your plan and mistake fixing."),
      el("div", { class: "plans-mini" }, plans.map((p) => {
        const b = el("button", { class: "btn btn-primary btn-block", type: "button", dataset: { busyLabel: "Opening checkout…" } }, "Get " + p.name.replace(" prep pass", ""));
        b.addEventListener("click", () => busy(b, () => checkout(p.id)));
        return el("div", { class: "plan-m" }, el("b", {}, p.name), el("span", { class: "p" }, money(p.price[cur], cur)),
          el("span", { class: "small muted" }, `One payment · ${p.days} days`),
          el("ul", { class: "small" }, (p.features || []).map((f) => el("li", {}, f))), b);
      }))];

  /* security */
  const curPw = el("input", { class: "input", type: "password", id: "s-cur", autocomplete: "current-password" });
  const newPw = el("input", { class: "input", type: "password", id: "s-new", autocomplete: "new-password", minlength: "8" });
  const savePw = el("button", { class: "btn", type: "submit", dataset: { busyLabel: "Saving…" } }, "Change password");
  const pwForm = el("form", {}, el("div", { class: "field" }, el("label", { for: "s-cur" }, "Current password"), curPw),
    el("div", { class: "field" }, el("label", { for: "s-new" }, "New password"), newPw, el("p", { class: "hint" }, "At least 8 characters. You'll stay signed in here.")),
    el("div", { class: "row" }, savePw));
  pwForm.addEventListener("submit", (e) => { e.preventDefault();
    if (newPw.value.length < 8) return errorToast({ message: "Use at least 8 characters." });
    busy(savePw, async () => { try { const t = await post("/v1/auth/password", { current_password: curPw.value, new_password: newPw.value }); if (t && t.token) auth.set(t); curPw.value = newPw.value = ""; toast("Password changed.", "ok"); } catch (er) { errorToast(er.status === 401 || er.status === 403 ? { message: "Your current password isn't right." } : er); } }); });

  /* guardian */
  const c = me.consent || {};
  let guardian = null;
  if (["none", "pending", "declined", "revoked"].includes(c.state)) {
    const send = el("button", { class: "btn btn-sm", type: "button", dataset: { busyLabel: "Sending…" } }, c.state === "pending" ? "Send the request again" : "Ask for approval");
    send.addEventListener("click", () => busy(send, async () => { try { await post("/v1/guardian/request", {}); toast("We've emailed your parent or guardian.", "ok"); } catch (er) { errorToast(er); } }));
    guardian = sec("guardian", "Parent or guardian", "Students under 18 need a parent or guardian to approve some features.",
      el("p", {}, c.state === "pending" ? `Waiting for approval from ${c.guardian_email_hint || "your parent or guardian"}.` : c.state === "declined" ? "Your parent or guardian declined. Practice still works." : "Not approved yet. Practice, mocks and mistake fixing all work in the meantime."),
      c.can_request !== false ? send : null);
  }

  /* data */
  const exportBtn = el("button", { class: "btn btn-sm", type: "button", dataset: { busyLabel: "Preparing…" } }, "Download my data");
  exportBtn.addEventListener("click", () => busy(exportBtn, async () => {
    try {
      const data = await get("/v1/me/export");
      const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
      const a = el("a", { href: url, download: "prepzy-my-data.json" }); document.body.append(a); a.click(); a.remove();
      setTimeout(() => URL.revokeObjectURL(url), 5000);
    } catch (er) { errorToast(er); } }));
  const eraseBtn = el("button", { class: "btn btn-danger btn-sm", type: "button" }, "Delete my account");
  eraseBtn.addEventListener("click", async () => {
    const pw = el("input", { class: "input", type: "password", autocomplete: "current-password", "aria-label": "Your password" });
    const typed = el("input", { class: "input", "aria-label": "Type ERASE MY DATA", placeholder: "ERASE MY DATA" });
    const ok = await dialog({ title: "Delete your account?", danger: true, confirm: "Delete everything",
      body: el("div", { class: "stack" }, el("p", { class: "muted" }, "This permanently deletes your account, answers, mistakes and plan. It can't be undone."),
        me.has_password ? el("div", { class: "field" }, el("label", {}, "Password"), pw) : null,
        el("div", { class: "field" }, el("label", {}, "Type ERASE MY DATA to confirm"), typed)) });
    if (!ok) return;
    try { await post("/v1/me/erase", { password: pw.value, confirm: typed.value }); auth.clear(); location.assign("/?deleted=1"); } catch (er) { errorToast(er); }
  });

  fill(main, 
    el("div", { class: "page-head" }, el("div", {}, el("h1", {}, "Settings"))),
    sec("account", "Account", null, accountForm),
    sec("goal", "Goal and plan", "Change these any time; your plan adjusts.", goalForm),
    sec("plan", "Prep pass", "One payment. Nothing renews automatically.", ...planBody),
    guardian,
    me.has_password ? sec("security", "Password", null, pwForm) : sec("security", "Sign-in", null, el("p", { class: "muted" }, "You sign in with Google.")),
    sec("sessions", "Devices", null, el("div", { class: "row" },
      el("button", { class: "btn btn-sm", type: "button", onclick: () => signOut(false) }, icon("logout"), "Sign out"),
      el("button", { class: "btn btn-sm btn-ghost", type: "button", onclick: async () => { if (await dialog({ title: "Sign out everywhere?", body: "You'll be signed out on every device, including this one.", confirm: "Sign out everywhere" })) signOut(true); } }, "Sign out of all devices"))),
    sec("data", "Your data", "Download a copy, or delete your account for good.", el("div", { class: "row" }, exportBtn, eraseBtn)),
    sec("legal", "Legal", null, el("div", { class: "row small" }, el("a", { href: "/legal/terms", target: "_blank" }, "Terms"), el("a", { href: "/legal/privacy", target: "_blank" }, "Privacy"), el("a", { href: "/legal/refund", target: "_blank" }, "Refunds"))));
  if (location.hash) { const t = document.getElementById(location.hash.slice(1)); if (t) t.scrollIntoView(); }
}

async function checkout(planId) {
  try {
    const out = await post("/v1/billing/checkout", { plan: planId });
    if (out.url) { location.assign(out.url); return; }            // Stripe-hosted checkout
    if (out.provider === "razorpay" && out.order_id) return razorpay(out);
    toast("Checkout started.", "ok");
  } catch (e) {
    errorToast(e.code === "payments_unavailable" ? { message: "Payments aren't switched on yet. Your free plan keeps working." } : e);
  }
}

function razorpay(out) {
  const opts = { key: out.key_id, amount: out.amount, currency: out.currency, order_id: out.order_id, name: out.name || "Prepzy",
    prefill: { email: (state.me && state.me.email) || "", name: (state.me && state.me.name) || "" }, theme: { color: "#141b34" } };
  const s = document.createElement("script");
  s.src = "https://checkout.razorpay.com/v1/checkout.js";
  s.onload = () => {
    /* global Razorpay */
    const rz = new window.Razorpay({ ...opts, handler: async (resp) => {
      try { await post("/v1/billing/razorpay/verify", { ref: out.ref, ...resp }); toast("Payment received. Your pass is active.", "ok"); navigate("/app/settings#plan"); } catch (e) { errorToast(e); }
    } });
    rz.open();
  };
  document.head.append(s);
}
