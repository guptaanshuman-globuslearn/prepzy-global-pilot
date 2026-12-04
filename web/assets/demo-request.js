/* Home page "Request a demo" form (site_home.demo_request_html, server demo_requests.py). Without this script the form still
   posts and the server answers with a short page; with it the form posts JSON to the same route and answers in place.
   Sends only what the visitor typed; no identifiers, no cookie, no browser storage. Text is set with textContent only. */
(function () {
  "use strict";
  var form = document.getElementById("demo-form");
  if (!form || !window.fetch) return;
  var status = document.getElementById("dr-status"), send = document.getElementById("dr-send");
  function say(text, kind) { status.textContent = text; status.className = "dr-status" + (kind ? " " + kind : ""); }
  /* UX audit E9: the field the server could not accept is marked and takes focus; the message is tied to it */
  function clearMarks() { var m = form.querySelectorAll("[aria-invalid]"); for (var i = 0; i < m.length; i++) { m[i].removeAttribute("aria-invalid"); m[i].removeAttribute("aria-describedby"); } }
  function mark(name) {
    var f = form.elements[name]; if (!f) return false;
    if (f.length && !f.tagName) f = f[0];                          /* radio group: the first option */
    f.setAttribute("aria-invalid", "true"); f.setAttribute("aria-describedby", "dr-status"); f.focus(); return true;
  }
  form.addEventListener("submit", function (e) {
    e.preventDefault();
    if (send.disabled) return;
    var body = {};
    ["name", "email", "exam", "message", "website"].forEach(function (k) { var f = form.elements[k]; body[k] = f ? f.value : ""; });
    var role = form.querySelector('input[name="role"]:checked');
    body.role = role ? role.value : "";
    body.consent = !!(form.elements.consent && form.elements.consent.checked);
    send.disabled = true; clearMarks(); say("Sending…", "");
    fetch(form.getAttribute("action"), { method: "POST", credentials: "omit", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (j) { return { ok: r.ok, body: j }; }); })
      .then(function (res) {
        send.disabled = false;
        if (res.ok) {
          var to = body.email; form.reset();
          say((res.body.message || "Thank you. We will email you to arrange a demo.") + " We will write to " + to + ".", "ok");
          var next = document.getElementById("dr-next"); if (next) { next.hidden = false; next.querySelector("a").focus(); }
          return;
        }
        var d = res.body && res.body.detail;
        var text = typeof d === "string" ? d : "Please check the fields and try again.";
        say(text.charAt(0).toUpperCase() + text.slice(1) + (/[.!?]$/.test(text) ? "" : "."), "err");
        if (!(res.body && res.body.field && mark(res.body.field))) status.focus();
      })
      .catch(function () { send.disabled = false; say("Your request could not be sent. Check your connection and try again.", "err"); });
  });
})();
