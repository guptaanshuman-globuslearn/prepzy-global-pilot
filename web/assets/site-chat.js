/* Prepzy Global public site: "Ask Prepzy" marketing chat. Loaded by site.js only when the server says the chat is on
   (GET /v1/site/chat/config). Answers come from the site's own facts (see /facts); nothing the visitor types is stored.
   Rendered with textContent only. Keyboard: the launcher is a button, Esc closes, focus returns to the launcher. */
(function () {
  "use strict";
  var cfg = null, open = false, busy = false;
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function post(url, body) {
    return fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, status: r.status, body: j }; }); });
  }
  var launcher = el("button", "pzc-launch", "Ask Prepzy");
  launcher.type = "button"; launcher.setAttribute("aria-haspopup", "dialog"); launcher.setAttribute("aria-expanded", "false");
  var panel = el("section", "pzc-panel"); panel.hidden = true; panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", "Ask Prepzy about this website"); panel.id = "pzc-panel"; launcher.setAttribute("aria-controls", "pzc-panel");
  var head = el("div", "pzc-head"); head.appendChild(el("strong", "", "Ask Prepzy"));
  var close = el("button", "pzc-close", "Close"); close.type = "button"; head.appendChild(close);
  var note = el("p", "pzc-note", "I answer from what is published on this website, with the page each answer comes from. I do not know your account or your scores, I keep nothing you type, and I will say when I do not know.");
  var log = el("div", "pzc-log"); log.setAttribute("role", "log"); log.setAttribute("aria-live", "polite"); log.setAttribute("aria-relevant", "additions");
  var form = el("form", "pzc-form"); form.setAttribute("novalidate", "novalidate");
  var lab = el("label", "pzc-sr", "Your question about Prepzy"); lab.htmlFor = "pzc-q";
  var input = el("input", "pzc-input"); input.id = "pzc-q"; input.type = "text"; input.maxLength = 400; input.autocomplete = "off";
  input.placeholder = "For example: how much does it cost?";
  var send = el("button", "pzc-send", "Ask"); send.type = "submit";
  form.appendChild(lab); form.appendChild(input); form.appendChild(send);
  // Scratchpad: a plain text box for jotting working while you read. It lives only in this page: it is never sent, never
  // stored (no browser storage, no cookie) and is gone when the page closes. There is deliberately no photo or file upload here.
  var padBtn = el("button", "pzc-padbtn", "Scratchpad (stays on this page)"); padBtn.type = "button"; padBtn.setAttribute("aria-expanded", "false");
  var pad = el("textarea", "pzc-pad"); pad.rows = 4; pad.hidden = true; pad.id = "pzc-pad"; pad.setAttribute("aria-label", "Scratchpad. Nothing you write here is sent or saved.");
  pad.placeholder = "Jot working here. It is not sent or saved. To have working checked, sign up and use the app.";
  padBtn.setAttribute("aria-controls", "pzc-pad");
  padBtn.addEventListener("click", function () { pad.hidden = !pad.hidden; padBtn.setAttribute("aria-expanded", pad.hidden ? "false" : "true"); if (!pad.hidden) pad.focus(); });
  panel.appendChild(head); panel.appendChild(note); panel.appendChild(log); panel.appendChild(padBtn); panel.appendChild(pad); panel.appendChild(form);

  function say(who, text, extra) {
    var m = el("div", "pzc-msg pzc-" + who); m.appendChild(el("p", "", text));
    if (extra) m.appendChild(extra);
    log.appendChild(m); log.scrollTop = log.scrollHeight; return m;
  }
  function sources(list, label) {
    var d = el("p", "pzc-src");
    if (label) d.appendChild(el("span", "pzc-label", label));
    if (list && list.length) {
      d.appendChild(el("span", "", " Source: "));
      list.forEach(function (s, i) {
        var a = el("a", "", s.title); a.href = s.page; if (i) d.appendChild(document.createTextNode(", ")); d.appendChild(a);
      });
    }
    return d;
  }
  function contactForm(h) {
    var f = el("form", "pzc-contact"); f.setAttribute("novalidate", "novalidate");
    var l1 = el("label", "", "Your email"); var em = el("input", "pzc-input"); em.type = "email"; em.autocomplete = "email"; em.required = true; em.id = "pzc-em"; l1.htmlFor = "pzc-em";
    var l2 = el("label", "", "Your message"); var ms = el("textarea", "pzc-input"); ms.rows = 3; ms.maxLength = 1000; ms.id = "pzc-ms"; l2.htmlFor = "pzc-ms";
    var hp = el("input", "pzc-hp"); hp.type = "text"; hp.tabIndex = -1; hp.setAttribute("aria-hidden", "true"); hp.autocomplete = "off";
    var cl = el("label", "pzc-consent"); var cb = el("input"); cb.type = "checkbox"; cb.id = "pzc-cb"; cl.htmlFor = "pzc-cb";
    cl.appendChild(cb); cl.appendChild(document.createTextNode(" " + h.consent_text));
    var go = el("button", "pzc-send", "Send to the team"); go.type = "submit";
    var msg = el("p", "pzc-status"); msg.setAttribute("role", "status");
    [l1, em, l2, ms, hp, cl, go, msg].forEach(function (n) { f.appendChild(n); });
    f.addEventListener("submit", function (e) {
      e.preventDefault(); msg.textContent = "";
      if (!cb.checked) { msg.textContent = "Tick the box to agree to be contacted at this address."; cb.focus(); return; }
      go.disabled = true;
      post(h.form, { email: em.value, message: ms.value, kind: h.kind, consent: true, consent_version: h.consent_version, source: "form", website: hp.value })
        .then(function (r) { msg.textContent = r.ok ? r.body.message : (r.body.detail || "That did not send. Please check the email address."); if (r.ok) f.reset(); })
        .catch(function () { msg.textContent = "That did not send. You can also write to " + h.email + "."; })
        .then(function () { go.disabled = false; });
    });
    return f;
  }
  function ask(q) {
    if (busy) return; busy = true; send.disabled = true; say("you", q);
    post("/v1/site/chat", { question: q }).then(function (r) {
      var b = r.body || {};
      var text = b.answer || b.detail || "Something went wrong. Please try again.";
      var extra = (b.sources && b.sources.length) || b.label ? sources(b.sources, b.status === "answered" ? b.label : "") : null;
      var m = say("bot", text, extra);
      if (b.note) m.appendChild(el("p", "pzc-note", b.note));
      if (b.handoff) m.appendChild(contactForm(b.handoff));
      else if (r.status === 429 && b.handoff) m.appendChild(contactForm(b.handoff));
    }).catch(function () { say("bot", "I could not reach the server. Please try again in a moment."); })
      .then(function () { busy = false; send.disabled = false; input.focus(); });
  }
  function toggle(v) {
    if (!v) { pad.value = ""; }
    open = v; panel.hidden = !v; launcher.setAttribute("aria-expanded", v ? "true" : "false");
    if (v) { if (!log.childNodes.length) say("bot", "Hello. Ask me about the exams Prepzy covers, how the checking works, pricing or privacy."); input.focus(); }
    else launcher.focus();
  }
  launcher.addEventListener("click", function () { toggle(!open); });
  close.addEventListener("click", function () { toggle(false); });
  panel.addEventListener("keydown", function (e) { if (e.key === "Escape") { e.stopPropagation(); toggle(false); } });
  form.addEventListener("submit", function (e) { e.preventDefault(); var q = input.value.trim(); if (q) { input.value = ""; ask(q); } });
  window.__pzChatStart = function (c) { cfg = c; document.body.appendChild(launcher); document.body.appendChild(panel); };
})();
