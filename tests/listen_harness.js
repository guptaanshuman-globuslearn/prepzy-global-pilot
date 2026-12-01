// Runs the IELTS Listening player block of web/app.html (LISTEN:BEGIN..END) under node with fake
// speech synthesis, audio and timers. Usage: node listen_harness.js web/app.html < scenario.json
const fs = require("fs");
const html = fs.readFileSync(process.argv[2], "utf8");
const a = html.indexOf("/*LISTEN:BEGIN*/"), b = html.indexOf("/*LISTEN:END*/");
if (a < 0 || b < 0) { console.error("LISTEN markers missing"); process.exit(2); }
const esc = (t) => String(t ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const lib = new Function("esc", html.slice(a, b) + "\nreturn {listenAssign,listenPlan,listenSplit,listenCreate,listenPanel};")(esc);
const sc = JSON.parse(fs.readFileSync(0, "utf8"));

function world(opts) {
  const w = { spoken: [], cancelled: 0, claims: [], audio: [], now: 0, timers: [], nextId: 1, mode: opts.mode || "practice" };
  w.synth = opts.noSynth ? null : { speak: (u) => { w.spoken.push(u); }, cancel: () => { w.cancelled++; }, pause() {}, resume() {} };
  w.Utter = opts.noSynth ? null : function (t) { this.text = t; };
  w.Audio = opts.noAudio ? null : function (url) { this.url = url; w.audio.push(this); this.play = () => Promise.resolve(); this.pause = () => {}; };
  w.setT = (fn, ms) => { const id = w.nextId++; w.timers.push({ id, at: w.now + ms, fn }); return id; };
  w.clearT = (id) => { w.timers = w.timers.filter((t) => t.id !== id); };
  w.advance = (ms) => { const end = w.now + ms; for (;;) { w.timers.sort((x, y) => x.at - y.at); const t = w.timers[0]; if (!t || t.at > end) break; w.timers.shift(); w.now = t.at; t.fn(); } w.now = end; };
  w.finishSpeech = () => { // end every queued utterance in order
    for (let guard = 0; guard < 500; guard++) { const u = w.spoken.find((x) => !x.done); if (!u) { w.advance(1000); if (!w.spoken.find((x) => !x.done)) break; continue; } u.done = true; u.onend && u.onend(); w.advance(1000); }
  };
  w.L = lib.listenCreate({ synth: w.synth, Utter: w.Utter, Audio: w.Audio, voices: () => opts.voices || [], setT: w.setT, clearT: w.clearT,
    mode: () => w.mode, claim: async (p) => { if (opts.denyClaim) throw new Error("already played"); w.claims.push(p); } });
  return w;
}
const out = {};
const stim = sc.stim, voices = sc.voices;
// 1. voices: distinct per speaker, locale preference
const plan = lib.listenPlan(stim, voices);
out.plan = plan.map((p) => ({ speaker: p.speaker, voice: p.voice && p.voice.name, lang: p.lang, rate: p.rate, pitch: p.pitch }));
out.assign = Object.fromEntries(Object.entries(lib.listenAssign(voices, stim.voices)).map(([k, v]) => [k, v.voice && v.voice.name]));
out.assignOne = Object.fromEntries(Object.entries(lib.listenAssign(voices.slice(0, 1), stim.voices)).map(([k, v]) => [k, [v.voice && v.voice.name, v.pitch]]));
out.assignNone = Object.fromEntries(Object.entries(lib.listenAssign([], stim.voices)).map(([k, v]) => [k, v.voice]));
// 2. exam: pre-read, play, claim once, then blocked
(async () => {
  let w = world({ mode: "exam", voices });
  const st = { ...stim, pre_read_seconds: 30 };
  const p1 = w.L.start(st); await p1;
  out.examPre = [w.L.state, w.L.left, w.claims.slice()];
  w.advance(29000); out.examStillPre = [w.L.state, w.spoken.length];
  w.advance(1500); out.examPlaying = [w.L.state, w.spoken.length > 0];
  w.finishSpeech(); out.examAfter = [w.L.state, w.L.left];
  w.advance(31000); out.examDone = w.L.state;
  await w.L.start(st); out.examReplay = [w.L.state, w.claims.length, w.L.msg];
  out.examPanel = lib.listenPanel(w.L, st, "exam");
  w.L.pause(); out.examPauseIgnored = w.L.state;
  // 3. exam: a server refusal blocks playback
  w = world({ mode: "exam", voices, denyClaim: true });
  await w.L.start(st); w.advance(60000); out.denied = [w.L.state, w.spoken.length, w.L.msg];
  // 4. practice: replay allowed, pause/stop available, pre-read skippable
  w = world({ mode: "practice", voices });
  await w.L.start(st); out.pracPre = w.L.state; w.L.skipPre(); out.pracSkipped = [w.L.state, w.spoken.length > 0];
  out.pracPanel = lib.listenPanel(w.L, st, "practice");
  w.L.pause(); out.pracPaused = w.L.state; w.L.resume(); out.pracResumed = w.L.state;
  w.finishSpeech(); out.pracDone = w.L.state;
  await w.L.start(st); w.L.skipPre(); out.pracReplay = [w.L.state, w.claims.length];
  w.L.stop(); out.pracStopped = w.L.state;
  // 5. unsupported browser
  w = world({ mode: "exam", noSynth: true });
  await w.L.start(st); out.unsupported = [w.L.state, w.L.msg, w.claims.length];
  out.unsupportedPanel = lib.listenPanel(w.L, st, "exam");
  // 6. audio_url preferred over speech
  w = world({ mode: "practice", voices });
  const hosted = { ...st, audio_url: "/audio/t01-p1.mp3", pre_read_seconds: 0 };
  await w.L.start(hosted); out.hosted = [w.L.state, w.audio.length, w.audio[0] && w.audio[0].url, w.spoken.length];
  w.audio[0].onended(); out.hostedDone = w.L.state;
  // 7. hosted audio with no Audio constructor but speech present still says unavailable
  w = world({ mode: "practice", voices, noAudio: true });
  await w.L.start(hosted); out.hostedNoAudio = w.L.state;
  // 8. each part is its own play in exam mode
  w = world({ mode: "exam", voices });
  const st2 = { ...st, part: 2, pre_read_seconds: 0 };
  await w.L.start({ ...st, pre_read_seconds: 0 }); w.finishSpeech(); w.advance(31000);
  await w.L.start(st2); out.part2 = [w.claims.slice(), w.L.state];
  process.stdout.write(JSON.stringify(out));
})();
