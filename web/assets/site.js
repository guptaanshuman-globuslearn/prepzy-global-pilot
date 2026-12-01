/* Prepzy Global public site: theme toggle only. Loaded synchronously in <head> (about 1 KB) so the
   saved theme is applied before first paint (no flash). Storage access is always guarded. */
(function () {
  var root = document.documentElement, KEY = "pz_theme";
  function saved() { try { return localStorage.getItem(KEY); } catch (e) { return null; } }
  function save(v) { try { localStorage.setItem(KEY, v); } catch (e) { /* private mode: fine */ } }
  var s = saved();
  if (s === "light" || s === "dark") root.setAttribute("data-theme", s);
  function isDark() {
    var t = root.getAttribute("data-theme");
    if (t) return t === "dark";
    return window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  }
  document.addEventListener("DOMContentLoaded", function () {
    var b = document.getElementById("theme");
    if (!b) return;
    function sync() { b.setAttribute("aria-pressed", isDark() ? "true" : "false"); }
    b.addEventListener("click", function () {
      var next = isDark() ? "light" : "dark";
      root.setAttribute("data-theme", next); save(next); sync();
    });
    sync();
  });
  /* "Ask Prepzy" (marketing chat): the widget is fetched only when the server reports the chat is switched on. */
  document.addEventListener("DOMContentLoaded", function () {
    if (!window.fetch || document.body.hasAttribute("data-no-chat")) return;
    fetch("/v1/site/chat/config", { headers: { Accept: "application/json" } }).then(function (r) { return r.ok ? r.json() : null; }).then(function (c) {
      if (!c || !c.enabled) return;
      var l = document.createElement("link"); l.rel = "stylesheet"; l.href = "/assets/site-chat.css"; document.head.appendChild(l);
      var s = document.createElement("script"); s.src = "/assets/site-chat.js";
      s.onload = function () { if (window.__pzChatStart) window.__pzChatStart(c); }; document.head.appendChild(s);
    }).catch(function () { /* the site works without the chat */ });
  });
})();
