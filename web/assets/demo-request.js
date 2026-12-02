/* Home page "Request a demo" form (site_home.demo_request_html, server demo_requests.py). Without this script the form still
   posts and the server answers with a short page; with it the form posts JSON to the same route and answers in place.
   Sends only what the visitor typed; no identifiers, no cookie, no browser storage. Text is set with textContent only. */
(function () {
  "use strict";
  var form = document.getElementById("demo-form");
  if (!form || !window.fetch) return;
  var status = document.getElementById("dr-status"), send = document.getElementById("dr-send");
  function say(text, kind) { status.textContent = text; status.className = "dr-status" + (kind ? " " + kind : ""); }
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    if (send.disabled) return;
    var body = {};
    ["name", "email", "exam", "message", "website"].forEach(function (k) { var f = form.elements[k]; body[k] = f ? f.value : ""; });
    var role = form.querySelector('input[name="role"]:checked');
    body.role = role ? role.value : "";
    body.consent = !!(form.elements.consent && form.elements.consent.checked);
    send.disabled = true; say("Sending…", "");
    fetch(form.getAttribute("action"), { method: "POST", credentials: "omit", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return { ok: r.ok, body: j }; }); })
      .then(function (res) {
        send.disabled = false;
        if (res.ok) { form.reset(); say(res.body.message || "Thank you. We will email you to arrange a demo.", "ok"); return; }
        var d = res.body && res.body.detail;
        var text = typeof d === "string" ? d : "Please check the fields and try again.";
        say(text.charAt(0).toUpperCase() + text.slice(1) + (/[.!?]$/.test(text) ? "" : "."), "err");
      })
      .catch(function () { send.disabled = false; say("Your request could not be sent. Check your connection and try again.", "err"); });
  });
})();
