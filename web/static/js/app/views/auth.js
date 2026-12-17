// Sign up, sign in, forgot / reset password, email verification and the Google sign-in return.
"use strict";
import { el, logo, googleIcon, busy, toast, fill } from "../ui.js";
import { get, post, auth, ApiError } from "../api.js";
import { navigate } from "../router.js";

let providers = null;
async function sso() {
  if (providers) return providers;
  try { providers = await get("/v1/auth/sso/providers", null, { auth: false }); } catch { providers = {}; }
  return providers;
}

const EMAIL_RE = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;

function frame(form) {
  const root = document.getElementById("root");
  fill(root, el("div", { class: "auth" },
    el("aside", { class: "auth-aside" },
      logo("/"),
      el("div", { class: "auth-quote" },
        el("h2", {}, "Find the mistake. Fix it. ", el("em", {}, "Prove it's fixed.")),
        el("div", { class: "auth-mini", "aria-hidden": "true" },
          el("span", { class: "hw" }, "2x − 6 = 10"), el("span", { class: "hw w" }, "2x = 4"),
          el("span", { class: "note" }, "Line 2: −6 crossed the = sign but kept its sign.")),
        el("ul", { class: "auth-points" },
          el("li", {}, el("b", {}, "1"), "A study plan built from your test date and your gaps"),
          el("li", {}, el("b", {}, "2"), "Timed mocks in the real exam format"),
          el("li", {}, el("b", {}, "3"), "The first wrong line in your own working, proven by code")))),
    el("main", { class: "auth-main", id: "main" },
      el("div", { class: "auth-top" }, logo("/"), el("a", { class: "btn btn-ghost btn-sm", href: "/" }, "← Back to home")),
      form)));
  const first = form.querySelector("input");
  if (first && matchMedia("(min-width: 900px)").matches) first.focus();
}

function field({ id, label, type = "text", autocomplete, placeholder, hint, value }) {
  const input = el("input", { class: "input", id, name: id, type, autocomplete, placeholder, value, required: true, "aria-describedby": id + "-err" });
  const err = el("p", { class: "field-error", id: id + "-err", hidden: true });
  const node = el("div", { class: "field" }, el("label", { for: id }, label));
  if (type === "password") {
    const t = el("button", { type: "button", class: "pw-toggle", "aria-label": "Show password", "aria-pressed": "false" }, "Show");
    t.addEventListener("click", () => {
      const show = input.type === "password";
      input.type = show ? "text" : "password";
      t.textContent = show ? "Hide" : "Show";
      t.setAttribute("aria-pressed", String(show));
      t.setAttribute("aria-label", show ? "Hide password" : "Show password");
    });
    node.append(el("div", { class: "pw-wrap" }, input, t));
  } else node.append(input);
  if (hint) node.append(hint);
  node.append(err);
  return {
    node, input,
    error(msg) { err.textContent = msg || ""; err.hidden = !msg; input.setAttribute("aria-invalid", msg ? "true" : "false"); },
  };
}

function strength(pw) {
  let s = 0;
  if (pw.length >= 8) s++;
  if (pw.length >= 12) s++;
  if (/[a-z]/.test(pw) && /[A-Z]/.test(pw)) s++;
  if (/\d/.test(pw) && /[^A-Za-z0-9]/.test(pw)) s++;
  return pw ? Math.max(1, s) : 0;
}

async function googleBlock(label) {
  const p = await sso();
  if (!p.google) return null;
  return el("div", { class: "oauth" },
    el("a", { class: "btn btn-google btn-block", href: "/v1/auth/sso/google/start", rel: "nofollow" }, googleIcon(), label),
    el("div", { class: "divider" }, "or"));
}

function alertBox() { return el("div", { class: "alert alert-bad", role: "alert", hidden: true }); }
function showAlert(box, msg, kind = "bad") { box.className = "alert alert-" + kind; box.textContent = msg; box.hidden = !msg; }

async function afterAuth(tokens) {
  auth.set(tokens);
  const intent = sessionStorage.getItem("pz_after_auth");
  sessionStorage.removeItem("pz_after_auth");
  navigate(intent && intent.startsWith("/app") ? intent : "/app", { replace: true });
}

/* ---------------------------------------------------------------- sign up */
export async function signupView(params, q) {
  document.title = "Create your account · Prepzy";
  if (auth.signedIn) return navigate("/app", { replace: true });
  if (q.get("exam")) sessionStorage.setItem("pz_exam_pick", q.get("exam"));
  if (q.get("plan")) sessionStorage.setItem("pz_plan_pick", q.get("plan"));
  const name = field({ id: "name", label: "Your name", autocomplete: "name", placeholder: "First and last name" });
  const email = field({ id: "email", label: "Email", type: "email", autocomplete: "email", placeholder: "you@example.com" });
  const meter = el("div", { class: "meter", "data-s": "0", "aria-hidden": "true" }, el("i"), el("i"), el("i"), el("i"));
  const pwHint = el("p", { class: "hint" }, "At least 8 characters.");
  const pw = field({ id: "password", label: "Password", type: "password", autocomplete: "new-password", placeholder: "Create a password", hint: el("div", {}, meter, pwHint) });
  pw.input.addEventListener("input", () => {
    const s = strength(pw.input.value);
    meter.dataset.s = String(s);
    pwHint.textContent = !pw.input.value ? "At least 8 characters." : pw.input.value.length < 8 ? `${8 - pw.input.value.length} more character${8 - pw.input.value.length === 1 ? "" : "s"}` : ["", "Weak", "OK", "Good", "Strong"][s] + " password";
  });
  const alert = alertBox();
  // a real box for the Terms (recorded as "signup_checkbox"), and research as its own, optional box, unticked
  const terms = el("input", { type: "checkbox", id: "accept-terms" });
  const research = el("input", { type: "checkbox", id: "research" });
  const submit = el("button", { class: "btn btn-primary btn-lg btn-block", type: "submit", dataset: { busyLabel: "Creating your account…" } }, "Create account");
  const form = el("form", { class: "auth-form", novalidate: true },
    el("div", {}, el("h1", {}, "Start learning"), el("p", { class: "sub" }, "Free to start. Set up takes two minutes.")),
    await googleBlock("Continue with Google"),
    alert, name.node, email.node, pw.node,
    el("label", { class: "check", for: "accept-terms" }, terms, el("span", {}, "I agree to the ",
      el("a", { href: "/legal/terms", target: "_blank", rel: "noopener" }, "Terms"), " and ",
      el("a", { href: "/legal/privacy", target: "_blank", rel: "noopener" }, "Privacy Policy"), ".")),
    el("label", { class: "check", for: "research" }, research, el("span", { class: "small muted" },
      "Optional: Prepzy may use my working, without my name, to improve how it checks maths (adults only; change it any time in Settings).")),
    submit,
    el("p", { class: "auth-switch" }, "Already have an account? ", el("a", { href: "/signin" }, "Sign in")));
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    showAlert(alert, "");
    let ok = true;
    const n = name.input.value.trim(), em = email.input.value.trim(), p = pw.input.value;
    name.error(n ? "" : "Tell us your name."); ok = ok && !!n;
    email.error(EMAIL_RE.test(em) ? "" : "Enter a valid email address."); ok = ok && EMAIL_RE.test(em);
    pw.error(p.length >= 8 ? "" : "Use at least 8 characters."); ok = ok && p.length >= 8;
    if (!ok) return form.querySelector("[aria-invalid=true]")?.focus();
    if (!terms.checked) { showAlert(alert, "Please tick the box to accept the Terms and Privacy Policy."); return terms.focus(); }
    busy(submit, async () => {
      try {
        const exam = sessionStorage.getItem("pz_exam_pick") || "";
        const out = await post("/v1/auth/signup", { name: n, email: em, password: p, exam, accept_terms: true, research_consent: research.checked }, { auth: false });
        if (out && out.token) return afterAuth(out);
        // a server still in "verify" mode answers 202 and emails a link instead
        showAlert(alert, (out && out.message) || "Check your inbox to finish creating your account.", "ok");
      } catch (err) {
        if (err.status === 422 && /exist/i.test(err.message)) {
          showAlert(alert, "There's already an account with this email. Sign in instead, or reset your password.");
        } else showAlert(alert, err.message);
      }
    });
  });
  frame(form);
}

/* ---------------------------------------------------------------- sign in */
export async function signinView(params, q) {
  document.title = "Sign in · Prepzy";
  const hash = location.hash.slice(1);
  if (hash.startsWith("sso/")) return ssoExchange(hash.slice(4));
  if (hash.startsWith("reset/")) return navigate("/reset#" + hash.slice(6), { replace: true });
  if (hash.startsWith("verify/")) return navigate("/verify#" + hash.slice(7), { replace: true });
  if (auth.signedIn && !hash.startsWith("sso-error")) return navigate("/app", { replace: true });
  const email = field({ id: "email", label: "Email", type: "email", autocomplete: "username", placeholder: "you@example.com" });
  const pw = field({ id: "password", label: "Password", type: "password", autocomplete: "current-password", placeholder: "Your password" });
  const alert = alertBox();
  if (hash.startsWith("sso-error/")) {
    const why = hash.slice(10);
    showAlert(alert, why === "busy" ? "Too many attempts. Wait a few minutes and try again."
      : why === "unavailable" ? "Google sign-in isn't available right now. Use your email and password."
        : "Google sign-in didn't complete. Please try again.");
    history.replaceState({}, "", "/signin");
  }
  const submit = el("button", { class: "btn btn-primary btn-lg btn-block", type: "submit", dataset: { busyLabel: "Signing in…" } }, "Sign in");
  const form = el("form", { class: "auth-form", novalidate: true },
    el("div", {}, el("h1", {}, "Welcome back"), el("p", { class: "sub" }, "Pick up exactly where you left off.")),
    await googleBlock("Continue with Google"),
    alert, email.node, pw.node,
    el("div", { class: "row-between" }, el("span"), el("a", { href: "/forgot", class: "small" }, "Forgot password?")),
    submit,
    el("p", { class: "auth-switch" }, "New to Prepzy? ", el("a", { href: "/signup" }, "Create a free account")));
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    showAlert(alert, "");
    const em = email.input.value.trim(), p = pw.input.value;
    email.error(EMAIL_RE.test(em) ? "" : "Enter a valid email address.");
    pw.error(p ? "" : "Enter your password.");
    if (!EMAIL_RE.test(em) || !p) return;
    busy(submit, async () => {
      try {
        afterAuth(await post("/v1/auth/signin", { email: em, password: p }, { auth: false }));
      } catch (err) {
        showAlert(alert, err.status === 401 || err.status === 400 ? "That email and password don't match. Try again or reset your password." : err.message);
        pw.input.select();
      }
    });
  });
  frame(form);
}

async function ssoExchange(code) {
  history.replaceState({}, "", "/signin");
  frame(el("div", { class: "auth-form" }, el("h1", {}, "Signing you in…"), el("p", { class: "sub" }, "One moment.")));
  try {
    afterAuth(await post("/v1/auth/sso/exchange", { code }, { auth: false }));
  } catch (err) {
    navigate("/signin#sso-error/failed", { replace: true });
  }
}

/* ---------------------------------------------------------------- forgot / reset / verify */
export function forgotView() {
  document.title = "Reset your password · Prepzy";
  const email = field({ id: "email", label: "Email", type: "email", autocomplete: "email", placeholder: "you@example.com" });
  const alert = alertBox();
  const submit = el("button", { class: "btn btn-primary btn-lg btn-block", type: "submit", dataset: { busyLabel: "Sending…" } }, "Send reset link");
  const form = el("form", { class: "auth-form", novalidate: true },
    el("div", {}, el("h1", {}, "Forgot your password?"), el("p", { class: "sub" }, "Enter your email and we'll send you a link to set a new one.")),
    alert, email.node, submit,
    el("p", { class: "auth-switch" }, "Remembered it? ", el("a", { href: "/signin" }, "Sign in")));
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const em = email.input.value.trim();
    email.error(EMAIL_RE.test(em) ? "" : "Enter a valid email address.");
    if (!EMAIL_RE.test(em)) return;
    busy(submit, async () => {
      try {
        await post("/v1/auth/forgot", { email: em }, { auth: false });
        showAlert(alert, "If an account uses that email, a reset link is on its way. It works for one hour.", "ok");
      } catch (err) { showAlert(alert, err.message); }
    });
  });
  frame(form);
}

export function resetView() {
  document.title = "Choose a new password · Prepzy";
  const token = location.hash.slice(1) || new URLSearchParams(location.search).get("token") || "";
  history.replaceState({}, "", "/reset");
  const pw = field({ id: "password", label: "New password", type: "password", autocomplete: "new-password", placeholder: "At least 8 characters" });
  const alert = alertBox();
  const submit = el("button", { class: "btn btn-primary btn-lg btn-block", type: "submit", dataset: { busyLabel: "Saving…" } }, "Save new password");
  const form = el("form", { class: "auth-form", novalidate: true },
    el("div", {}, el("h1", {}, "Choose a new password"), el("p", { class: "sub" }, "You'll be signed out everywhere else.")),
    alert, pw.node, submit);
  if (!token) showAlert(alert, "This reset link is incomplete. Request a new one from the sign-in page.");
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    if (pw.input.value.length < 8) return pw.error("Use at least 8 characters.");
    pw.error("");
    busy(submit, async () => {
      try {
        const out = await post("/v1/auth/reset", { token, new_password: pw.input.value }, { auth: false });
        if (out && out.token) return afterAuth(out);
        toast("Password updated. Sign in with your new password.", "ok");
        navigate("/signin", { replace: true });
      } catch (err) {
        showAlert(alert, err.status === 410 || err.status === 400 || err.status === 401 ? "This link has expired or was already used. Request a new one." : err.message);
      }
    });
  });
  frame(form);
}

export async function verifyView() {
  document.title = "Confirm your email · Prepzy";
  const token = location.hash.slice(1);
  history.replaceState({}, "", "/verify");
  const box = el("div", { class: "auth-form" }, el("h1", {}, "Confirming your email…"));
  frame(box);
  try {
    const out = await post("/v1/auth/verify-email", { token }, { auth: false });
    if (out && out.token) { toast("Email confirmed.", "ok"); return afterAuth(out); }
    fill(box, el("h1", {}, "Email confirmed"), el("p", { class: "sub" }, "Thanks. You're all set."),
      el("a", { class: "btn btn-primary btn-lg btn-block", href: auth.signedIn ? "/app" : "/signin" }, auth.signedIn ? "Continue" : "Sign in"));
  } catch (err) {
    fill(box, el("h1", {}, "This link didn't work"),
      el("p", { class: "sub" }, err instanceof ApiError && err.status < 500 ? "It may have expired or already been used. You can request a new one from Settings after signing in." : err.message),
      el("a", { class: "btn btn-primary btn-lg btn-block", href: auth.signedIn ? "/app/settings" : "/signin" }, "Continue"));
  }
}
