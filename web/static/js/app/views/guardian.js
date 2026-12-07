// The parent or guardian's page (/guardian#<token>), opened from the approval email. No sign-in:
// the one-time link is the credential. Approve, decline, or (from the confirmation email) withdraw.
"use strict";
import { el, logo, busy, fill } from "../ui.js";
import { post } from "../api.js";

export async function guardianView() {
  document.title = "Parent or guardian approval · Prepzy";
  const token = location.hash.slice(1);
  history.replaceState({}, "", "/guardian");
  const box = el("div", { class: "auth-form" }, el("h1", {}, "One moment…"));
  document.getElementById("root").replaceChildren(el("div", { class: "ob" },
    el("header", { class: "ob-top" }, logo("/"), el("span")), el("main", { class: "ob-body", id: "main" }, box)));
  const fail = (msg) => fill(box, el("h1", {}, "This link didn't work"), el("p", { class: "sub" }, msg));
  if (!token) return fail("The link is incomplete. Open it again from the email.");
  let p;
  try { p = await post("/v1/guardian/preview", { token }, { auth: false }); } catch (e) {
    return fail(e.status && e.status < 500 ? "It may have expired or already been used. Ask the student to send a new request from their settings." : e.message);
  }
  if (p.kind === "revoke") {
    if (p.revoked) return fill(box, el("h1", {}, "Approval already withdrawn"), el("p", { class: "sub" }, "Nothing more to do."));
    const btn = el("button", { class: "btn btn-danger btn-lg", type: "button", dataset: { busyLabel: "Withdrawing…" } }, "Withdraw approval");
    btn.addEventListener("click", () => busy(btn, async () => {
      try { await post("/v1/guardian/revoke", { token }, { auth: false }); fill(box, el("h1", {}, "Approval withdrawn"), el("p", { class: "sub" }, "The optional features are switched off from now on.")); }
      catch (e) { fail(e.message); }
    }));
    return fill(box, el("h1", {}, "Withdraw your approval?"),
      el("p", { class: "sub" }, "The optional AI-assisted features switch off straight away. Practice, mock tests and mistake fixing keep working."), btn);
  }
  const name = el("input", { class: "input", id: "g-name", autocomplete: "name", maxlength: "120" });
  const agree = el("input", { type: "checkbox", id: "g-agree" });
  const ok = el("button", { class: "btn btn-primary btn-lg", type: "button", dataset: { busyLabel: "Saving…" } }, "Approve");
  const no = el("button", { class: "btn btn-lg", type: "button", dataset: { busyLabel: "Saving…" } }, "Decline");
  const err = el("p", { class: "field-error", role: "alert", hidden: true });
  ok.addEventListener("click", () => {
    if (!name.value.trim() || !agree.checked) { err.textContent = "Type your name and tick the box to approve."; err.hidden = false; return; }
    busy(ok, async () => {
      try { await post("/v1/guardian/confirm", { token, agree: true, guardian_name: name.value.trim() }, { auth: false });
        fill(box, el("h1", {}, "Thank you. Approval recorded."), el("p", { class: "sub" }, "We've emailed you a link you can use to withdraw it at any time.")); }
      catch (e) { fail(e.message); }
    });
  });
  no.addEventListener("click", () => busy(no, async () => {
    try { await post("/v1/guardian/decline", { token }, { auth: false });
      fill(box, el("h1", {}, "Declined"), el("p", { class: "sub" }, "The optional features stay off. The student can still practise.")); }
    catch (e) { fail(e.message); }
  }));
  fill(box, 
    el("h1", {}, `${p.student_first_name || "A student"} would like your approval`),
    el("p", { class: "sub" }, "They're preparing for an exam with Prepzy. Students under 18 need a parent or guardian to approve a few optional features."),
    el("div", { class: "panel" }, el("p", { class: "small" }, p.text || "")),
    el("div", { class: "field" }, el("label", { for: "g-name" }, "Your full name"), name),
    el("label", { class: "check", for: "g-agree" }, agree, el("span", {}, "I am this student's parent or legal guardian and I agree to the text above.")),
    err, el("div", { class: "row" }, ok, no));
}
