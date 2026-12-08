// Entry point: routes, the sign-in guard and the onboarding guard.
"use strict";
import { route, fallback, start, navigate } from "./router.js";
import { auth } from "./api.js";
import { el, logoMark, errorToast } from "./ui.js";
import { loadMe, loadGoal, needsOnboarding, state } from "./state.js";
import { signupView, signinView, forgotView, resetView, verifyView } from "./views/auth.js";
import { onboardingView, diagnosticView } from "./views/onboarding.js";
import { todayView } from "./views/today.js";
import { practiceHome, sessionView } from "./views/practice.js";
import { solveView } from "./views/solve.js";
import { mistakesView, fixView } from "./views/mistakes.js";
import { mocksHome, mockPlayer, mockResults } from "./views/mocks.js";
import { settingsView } from "./views/settings.js";
import { guardianView } from "./views/guardian.js";
import { askView } from "./views/ask.js";
import { planView } from "./views/plan.js";

let booted = false;
async function ensureSession({ allowOnboarding = false } = {}) {
  if (!auth.signedIn) {
    sessionStorage.setItem("pz_after_auth", location.pathname + location.search);
    navigate("/signin", { replace: true });
    return false;
  }
  if (!booted || !state.me) {
    try {
      await Promise.all([loadMe(), loadGoal()]);
      booted = true;
    } catch (e) {
      if (e.status === 401) { navigate("/signin", { replace: true }); return false; }
      if (e.code === "legal_reaccept_required") { navigate("/app/welcome", { replace: true }); return false; }
      errorToast(e);
      return false;
    }
  }
  if (!allowOnboarding && needsOnboarding()) {
    navigate("/app/welcome", { replace: true });
    return false;
  }
  return true;
}

const guarded = (view, opts) => async (...args) => { if (await ensureSession(opts)) return view(...args); };

route("/signup", signupView);
route("/signin", signinView);
route("/forgot", forgotView);
route("/reset", resetView);
route("/verify", verifyView);
route("/guardian", guardianView);
route("/app/welcome", guarded(onboardingView, { allowOnboarding: true }));
route("/app/welcome/diagnostic", guarded(diagnosticView, { allowOnboarding: true }));
route("/app", guarded(todayView));
route("/app/ask", guarded(askView));
route("/app/plan", guarded(planView));
route("/app/practice", guarded(practiceHome));
route("/app/practice/s/:sid", guarded(sessionView));
route("/app/solve/:cartridge/:item", guarded(solveView));
route("/app/mistakes", guarded(mistakesView));
route("/app/mistakes/:id", guarded(fixView));
route("/app/mocks", guarded(mocksHome));
route("/app/mocks/:id", guarded(mockPlayer));
route("/app/mocks/:id/results", guarded(mockResults));
route("/app/settings", guarded(settingsView));
fallback(() => {
  document.getElementById("root").replaceChildren(el("div", { class: "boot" }, el("div", { class: "empty" },
    logoMark(), el("h1", { class: "h3" }, "This page doesn't exist"), el("a", { class: "btn btn-primary", href: "/app" }, "Go to Today"))));
});

auth.onSignedOut(() => { booted = false; state.me = null; navigate("/signin", { replace: true }); });
window.addEventListener("unhandledrejection", (e) => { if (e.reason && e.reason.status) { errorToast(e.reason); e.preventDefault(); } });
start();

// Offline shell + install as an app. Registering on every load also makes the browser pick up a changed sw.js,
// which replaces any older worker still holding stale files. Signing out clears its caches (sw.js, rule 5).
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => { navigator.serviceWorker.register("/sw.js", { updateViaCache: "none" }).catch(() => {}); });
  auth.onSignedOut(() => { if (navigator.serviceWorker.controller) navigator.serviceWorker.controller.postMessage({ type: "CLEAR" }); });
}
