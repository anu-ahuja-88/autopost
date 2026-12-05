// "Story" reel engine: one continuous animated explainer driven by a fast voiceover.
// Dark stage, a glow whose colour follows the story's mood (warm = problem, good = fixed), a status chip that
// changes per scene, big 1-3 word captions with the current word in the accent colour.
//   node engine.mjs <runDir>   reads <runDir>/spec.json (.story) + <runDir>/timing.json, writes <runDir>/project/index.html
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const run = process.argv[2];
if (!run) { console.error("usage: node engine.mjs <runDir>"); process.exit(2); }
const T = JSON.parse(readFileSync(join(run, "timing.json"), "utf8"));
const S = JSON.parse(readFileSync(join(run, "spec.json"), "utf8")).story;
const THEMES = JSON.parse(readFileSync(join(HERE, "..", "shared", "themes.json"), "utf8")).story;
const TH = THEMES[S.theme] ?? THEMES.ember;
const f = n => (+n).toFixed(3);
const esc = s => String(s).replace(/&/g, "&amp;").replace(/</g, "&lt;");
const SEG = T.segments.map((s, i) => ({ ...s, next: T.segments[i + 1]?.start ?? T.total + 0.6 }));
const END = +(T.total + 0.8).toFixed(2);
const MOOD = m => TH[m] ?? TH.warm;

// ---------- helpers ----------
const countAnim = (sel, from, to, at, dur, { prefix = "", suffix = "", dp = 0 } = {}) =>
  `(() => { const o = { v: ${from} }, el = document.querySelector("${sel}");
        tl.to(o, { v: ${to}, duration: ${f(dur)}, ease: "power2.out", onUpdate: () => { el.textContent = ${JSON.stringify(prefix)} + o.v.toFixed(${dp}).replace(/\\B(?=(\\d{3})+(?!\\d))/g, ",") + ${JSON.stringify(suffix)}; } }, ${f(at)}); })();`;
const typeAnim = (sel, text, at, dur) =>
  `(() => { const o = { n: 0 }, el = document.querySelector("${sel}"), s = ${JSON.stringify(text)};
        tl.to(o, { n: s.length, duration: ${f(dur)}, ease: "none", onUpdate: () => { el.textContent = s.slice(0, Math.round(o.n)); } }, ${f(at)}); })();`;
const note = ui => (ui.note ? `<div class="tag">${esc(ui.note)}</div>` : "");
const ARC = 2 * Math.PI * 230 * 0.75; // 270-degree gauge arc length (r = 230)

// ---------- scene types: each returns { html, anim(a, b) } ----------
const UI = {
  hook: (id, ui, c) => UI.gauge(id, { from: 0, to: 1, unit: "", ...ui, big: ui.big }, c),
  gauge: (id, ui, c) => ({
    html: `<div class="gauge"><svg viewBox="0 0 520 520" width="520" height="520">
        <circle cx="260" cy="260" r="230" fill="none" stroke="${TH.line}" stroke-width="18" stroke-linecap="round" stroke-dasharray="${f(ARC)} 2000" transform="rotate(135 260 260)"/>
        <circle id="${id}arc" cx="260" cy="260" r="230" fill="none" stroke="${c}" stroke-width="18" stroke-linecap="round" stroke-dasharray="0 2000" transform="rotate(135 260 260)"/>
        <g id="${id}ndl" style="transform-origin:260px 260px"><rect x="256" y="58" width="8" height="70" rx="4" fill="${TH.ink}"/></g></svg>
        <div class="gnum" id="${id}n" style="color:${c}; font-size:${ui.big && ui.big.length > 4 ? Math.max(76, Math.round(128 * 4.4 / ui.big.length)) : 128}px">${ui.big ? esc(ui.big) : ""}</div><div class="glab">${esc(ui.label ?? "")}</div></div>${note(ui)}`,
    anim: (a, b) => {
      const lo = Math.max(0, Math.min(1, ui.pctFrom ?? 0.08)), hi = Math.max(0, Math.min(1, ui.pctTo ?? 0.92)), d = Math.max(0.6, (b - a) * 0.7);
      return `tl.fromTo("#${id}arc", { attr: { "stroke-dasharray": "${f(ARC * lo)} 2000" } }, { attr: { "stroke-dasharray": "${f(ARC * hi)} 2000" }, duration: ${f(d)}, ease: "power2.out" }, ${f(a + 0.15)});
      tl.fromTo("#${id}ndl", { rotation: ${-135 + 270 * lo} }, { rotation: ${-135 + 270 * hi}, duration: ${f(d)}, ease: "power2.out" }, ${f(a + 0.15)});
      ${ui.big ? `tl.fromTo("#${id}n", { scale: 0.6, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.35, ease: "back.out(2)" }, ${f(a + 0.25)});`
               : countAnim(`#${id}n`, ui.from ?? 0, ui.to ?? 0, a + 0.15, d, { prefix: ui.prefix, suffix: ui.suffix ?? ui.unit, dp: ui.dp ?? 0 })}`;
    },
  }),
  chat: (id, ui, c) => ({
    html: `<div class="win"><div class="bar"><i></i><i></i><i></i><span><b style="color:${c}">✳</b> ${esc(ui.label ?? "Claude")}</span></div>
        <div class="input"><span id="${id}t"></span><b class="caret" style="background:${c}"></b><em class="send" id="${id}s" style="background:${c}">↑</em></div></div>${note(ui)}`,
    anim: (a, b) => `${typeAnim(`#${id}t`, ui.text, a + 0.2, Math.min(b - a - 0.6, ui.text.length * 0.028))}
      tl.fromTo("#${id}s", { scale: 1 }, { scale: 1.25, duration: 0.15, yoyo: true, repeat: 1 }, ${f(b - 0.35)});`,
  }),
  counter: (id, ui, c) => ({
    html: `<div class="ring"><svg viewBox="0 0 440 440" width="440" height="440">
        <circle cx="220" cy="220" r="190" fill="none" stroke="${TH.line}" stroke-width="22" stroke-dasharray="10 14"/>
        <circle id="${id}r" cx="220" cy="220" r="190" fill="none" stroke="${c}" stroke-width="22" stroke-dasharray="10 14" style="clip-path: inset(0 0 0 0)" transform="rotate(-90 220 220)"/></svg>
        <div class="rnum" id="${id}n" style="color:${c}">0</div><div class="rlab">${esc(ui.label)}</div></div>${note(ui)}`,
    anim: (a, b) => `tl.fromTo("#${id}r", { opacity: 0.2 }, { opacity: 1, duration: ${f(Math.max(0.6, (b - a) * 0.7))} }, ${f(a + 0.1)});
      ${countAnim(`#${id}n`, 0, ui.to, a + 0.1, Math.max(0.6, (b - a) * 0.7), { prefix: ui.prefix, suffix: ui.suffix })}`,
  }),
  list: (id, ui, c) => ({
    html: `<div class="list"><div class="lhd"><b style="color:${c}">✳</b> ${esc(ui.title)}</div>${ui.items.map((it, k) =>
        `<div class="row" id="${id}r${k}"><span class="dot" style="background:${it.tone === "bad" ? TH.warm : it.tone === "good" ? TH.good : TH.muted}"></span>${esc(it.label)}<span class="badge ${it.tone}" id="${id}b${k}">${esc(it.badge ?? "")}</span></div>`).join("")}</div>${note(ui)}`,
    anim: (a, b) => {
      const flips = ui.flip ? ui.items.map((it, k) => [it, k]).filter(([it]) => it.tone === "bad") : [];
      return `tl.fromTo("#${id} .row", { x: 50, opacity: 0 }, { x: 0, opacity: 1, duration: 0.25, stagger: ${f(Math.min(0.12, (b - a) * 0.4 / ui.items.length))}, ease: "power3.out" }, ${f(a + 0.1)});
      ${flips.map(([, k]) => `tl.set("#${id}b${k}", { textContent: ${JSON.stringify(ui.flip.badge)}, backgroundColor: "${TH.good}", color: "${TH.bg}" }, ${f(a + (b - a) * 0.62)});
      tl.fromTo("#${id}b${k}", { scale: 1.3 }, { scale: 1, duration: 0.25, ease: "back.out(3)" }, ${f(a + (b - a) * 0.62)});`).join("\n      ")}`;
    },
  }),
  compare: (id, ui, c) => ({
    html: `<div class="cmp"><div class="cc"><div class="cl">${esc(ui.left.label)}</div><div class="cv" style="color:${TH.warm}">${esc(ui.left.value)}</div></div>
        <div class="arrow" style="color:${c}">→</div>
        <div class="cc hi" style="border-color:${c}"><div class="cl">${esc(ui.right.label)}</div><div class="cv" style="color:${TH.good}">${esc(ui.right.value)}</div></div></div>${note(ui)}`,
    anim: (a, b) => `tl.fromTo("#${id} .cc", { y: 60, opacity: 0 }, { y: 0, opacity: 1, duration: 0.3, stagger: ${f(Math.min(0.5, (b - a) * 0.35))}, ease: "power3.out" }, ${f(a + 0.1)});
      tl.fromTo("#${id} .arrow", { x: -30, opacity: 0 }, { x: 0, opacity: 1, duration: 0.25 }, ${f(a + 0.3)});`,
  }),
  big: (id, ui, c) => ({
    html: `<div class="bigt" style="--c:${c}">${ui.text}</div>`,
    anim: (a) => `tl.fromTo("#${id} .bigt", { scale: 0.7, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.3, ease: "back.out(2)" }, ${f(a + 0.05)});`,
  }),
  cta: (id, ui, c) => ({
    html: `<div class="cta"><div class="save"><span class="bm" style="background:${c}"></span>${esc(ui.save)}</div>
        <div class="fol">${esc(ui.top ?? "Follow for")}</div><div class="pill" style="background:${c}; color:${TH.bg}">${esc(ui.pill ?? "one a day")}</div>
        <div class="ask">${esc(S.ask)}</div></div>`,
    anim: (a) => `tl.fromTo("#${id} .cta > *", { y: 50, opacity: 0 }, { y: 0, opacity: 1, duration: 0.3, stagger: 0.12, ease: "power3.out" }, ${f(a + 0.05)});
      tl.to("#${id} .pill", { scale: 1.06, duration: 0.4, yoyo: true, repeat: 3, ease: "sine.inOut" }, ${f(a + 0.7)});`,
  }),
};

// ---------- scenes ----------
const scenes = [], anims = [];
S.scenes.forEach((sc, k) => {
  const s = SEG[k], id = `sc${k}`, c = MOOD(sc.mood), ui = UI[sc.ui.type](id, sc.ui, c);
  scenes.push(`<div id="${id}" class="clip scene" data-start="${f(s.start)}" data-duration="${f(s.next - s.start)}" data-track-index="3">
        <div class="chip"><span class="bars" style="color:${c}"><i></i><i></i><i></i></span>${esc(sc.chip)}</div>
        <div class="stage">${ui.html}</div></div>`);
  anims.push(`tl.to("#glow", { color: "${c}", duration: 0.4, ease: "sine.inOut" }, ${f(Math.max(0, s.start - 0.1))});
      tl.fromTo("#${id} .stage", { scale: 0.94, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.25, ease: "power3.out" }, ${f(s.start)});
      tl.fromTo("#${id} .chip", { x: -20, opacity: 0 }, { x: 0, opacity: 1, duration: 0.2 }, ${f(s.start)});
      ${ui.anim(s.start, s.next)}`);
});

// ---------- captions: up to 3 words, current word in the scene's accent ----------
const words = T.segments.flatMap((s, k) => s.words.map(w => ({ ...w, c: MOOD(S.scenes[k].mood) })));
const groups = [];
for (let i = 0; i < words.length;) {
  const g = [words[i++]];
  while (g.length < 3 && i < words.length && words[i].start - g[g.length - 1].end < 0.2 && !/[.,?!:]$/.test(g[g.length - 1].text)) g.push(words[i++]);
  groups.push(g);
}
const caps = groups.map((g, i) => {
  const a = g[0].start, b = i + 1 < groups.length ? Math.min(groups[i + 1][0].start, g[g.length - 1].end + 0.5) : g[g.length - 1].end + 0.5;
  return `<div id="cap${i}" class="clip cap" data-start="${f(a)}" data-duration="${f(Math.max(0.05, b - a))}" data-track-index="20">${g.map((w, k) => `<span id="cw${i}_${k}">${esc(w.text)}</span>`).join(" ")}</div>`;
});
const capAnim = groups.map((g, i) => `tl.fromTo("#cap${i}", { scale: 0.92 }, { scale: 1, duration: 0.12 }, ${f(g[0].start)}); ` +
  g.map((w, k) => `tl.set("#cw${i}_${k}", { color: "${w.c}" }, ${f(w.start)}); tl.set("#cw${i}_${k}", { color: "${TH.ink}" }, ${f(w.end + 0.02)});`).join(" ")).join("\n      ");

const SFX = [...SEG.map((s, k) => ({ n: "whoosh", at: s.start, v: k === 0 ? 0.35 : 0.18 })), { n: "ding", at: SEG[SEG.length - 1].start + 0.1, v: 0.4 }];
const LEN = { whoosh: 0.6, ding: 1.2 };
const sfx = SFX.map((s, i) => `<audio id="sfx${i}" src="assets/sfx/${s.n}.wav" data-start="${f(s.at)}" data-duration="${f(LEN[s.n])}" data-volume="${s.v}" data-track-index="${40 + (i % 4)}"></audio>`).join("\n      ");

const html = `<!doctype html>
<html lang="en" data-resolution="portrait">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="assets/vendor/gsap.min.js"></script>
    <style>
      :root { --bg: ${TH.bg}; --ink: ${TH.ink}; --muted: ${TH.muted}; --card: ${TH.card}; --line: ${TH.line}; --warm: ${TH.warm}; --good: ${TH.good}; }
      * { margin: 0; padding: 0; box-sizing: border-box; }
      html, body { width: 1080px; height: 1920px; overflow: hidden; background: var(--bg); color: var(--ink); }
      #root { position: relative; width: 1080px; height: 1920px; overflow: hidden; background: var(--bg); }
      #glow { position: absolute; inset: 0; color: ${MOOD(S.scenes[0].mood)}; background: radial-gradient(760px 640px at 50% 44%, currentColor 0%, transparent 70%); opacity: 0.2; }
      .scene { position: absolute; inset: 0; }
      .chip { position: absolute; left: 70px; top: 400px; display: flex; align-items: center; gap: 12px; font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 26px; letter-spacing: 0.08em; color: var(--ink); text-transform: uppercase; }
      .bars { display: inline-flex; align-items: flex-end; gap: 4px; height: 24px; }
      .bars i { display: block; width: 6px; border-radius: 2px; background: currentColor; }
      .bars i:nth-child(1) { height: 9px; } .bars i:nth-child(2) { height: 16px; } .bars i:nth-child(3) { height: 24px; }
      .stage { position: absolute; left: 90px; top: 530px; width: 900px; height: 720px; display: flex; align-items: center; justify-content: center; }
      .tag { position: absolute; right: 10px; bottom: -6px; padding: 4px 12px; border-radius: 8px; background: var(--card); border: 1px solid var(--line); font-family: "JetBrains Mono", monospace; font-size: 20px; color: var(--muted); }
      .gauge { position: relative; width: 520px; height: 560px; }
      .gauge svg { position: absolute; left: 0; top: 0; }
      .gnum { position: absolute; left: -190px; width: 900px; top: 196px; height: 128px; display: flex; align-items: center; justify-content: center; text-align: center; font-family: "Inter", sans-serif; font-weight: 900; font-size: 128px; line-height: 1; letter-spacing: -0.03em; text-shadow: 0 0 40px currentColor; }
      .glab { position: absolute; left: -190px; width: 900px; top: 490px; text-align: center; font-family: "Inter", sans-serif; font-weight: 700; font-size: 34px; color: var(--muted); }
      .win { width: 860px; border-radius: 28px; background: var(--card); border: 1px solid var(--line); box-shadow: 0 40px 90px rgba(0,0,0,0.5); overflow: hidden; }
      .win .bar { height: 64px; display: flex; align-items: center; gap: 10px; padding-left: 24px; border-bottom: 1px solid var(--line); }
      .win .bar i { width: 14px; height: 14px; border-radius: 50%; background: var(--line); }
      .win .bar span { margin-left: 250px; font-family: "Inter", sans-serif; font-weight: 700; font-size: 26px; color: var(--muted); }
      .input { position: relative; margin: 34px; min-height: 230px; padding: 26px 90px 26px 28px; border: 2px solid var(--line); border-radius: 22px; font-family: "JetBrains Mono", monospace; font-size: 33px; line-height: 1.4; color: var(--ink); }
      .caret { display: inline-block; width: 4px; height: 36px; vertical-align: -6px; margin-left: 2px; }
      .send { position: absolute; right: 20px; bottom: 20px; width: 58px; height: 58px; border-radius: 16px; color: var(--bg); font-style: normal; font-size: 32px; text-align: center; line-height: 58px; }
      .ring { position: relative; width: 440px; height: 440px; }
      .ring svg { position: absolute; left: 0; top: 0; }
      .rnum { position: absolute; left: -230px; width: 900px; top: 145px; text-align: center; font-family: "Inter", sans-serif; font-weight: 900; font-size: 150px; line-height: 1; letter-spacing: -0.03em; }
      .ring { margin-bottom: 70px; }
      .rlab { position: absolute; left: -230px; width: 900px; top: 470px; text-align: center; font-family: "Inter", sans-serif; font-weight: 700; font-size: 34px; color: var(--muted); }
      .list { width: 860px; border-radius: 28px; background: var(--card); border: 1px solid var(--line); padding: 26px 34px 18px; box-shadow: 0 40px 90px rgba(0,0,0,0.5); }
      .lhd { font-family: "Inter", sans-serif; font-weight: 700; font-size: 26px; color: var(--muted); margin-bottom: 10px; }
      .row { position: relative; display: flex; align-items: center; gap: 22px; height: 84px; border-top: 1px solid var(--line); font-family: "Inter", sans-serif; font-weight: 700; font-size: 36px; }
      .dot { width: 16px; height: 16px; border-radius: 50%; }
      .badge { position: absolute; right: 0; padding: 6px 16px; border-radius: 10px; font-family: "JetBrains Mono", monospace; font-weight: 700; font-size: 22px; }
      .badge.bad { background: var(--warm); color: var(--bg); } .badge.good { background: var(--good); color: var(--bg); } .badge.neutral { background: var(--line); color: var(--ink); }
      .cmp { display: flex; align-items: center; gap: 28px; }
      .cc { width: 380px; padding: 40px 30px; border-radius: 28px; background: var(--card); border: 2px solid var(--line); text-align: center; }
      .cl { font-family: "Inter", sans-serif; font-weight: 700; font-size: 30px; color: var(--muted); }
      .cv { margin-top: 12px; font-family: "Inter", sans-serif; font-weight: 900; font-size: 84px; letter-spacing: -0.02em; }
      .arrow { font-family: "Inter", sans-serif; font-weight: 900; font-size: 70px; }
      .bigt { width: 900px; text-align: center; font-family: "Inter", sans-serif; font-weight: 900; font-size: 104px; line-height: 1.05; letter-spacing: -0.03em; }
      .bigt em { font-style: normal; color: var(--c); }
      .cta { width: 900px; text-align: center; }
      .save { display: inline-flex; align-items: center; gap: 16px; padding: 14px 28px; border-radius: 18px; border: 2px solid var(--line); font-family: "Inter", sans-serif; font-weight: 700; font-size: 34px; }
      .bm { width: 26px; height: 34px; clip-path: polygon(0 0, 100% 0, 100% 100%, 50% 72%, 0 100%); }
      .fol { margin-top: 56px; font-family: "Inter", sans-serif; font-weight: 900; font-size: 84px; }
      .pill { display: inline-block; margin-top: 14px; padding: 14px 44px; border-radius: 999px; font-family: "Inter", sans-serif; font-weight: 900; font-size: 64px; }
      .ask { margin-top: 48px; font-family: "Inter", sans-serif; font-weight: 800; font-size: 46px; line-height: 1.2; color: var(--ink); }
      .cap { position: absolute; left: 60px; top: 1325px; width: 960px; text-align: center; font-family: "Inter", sans-serif; font-weight: 900; font-size: 66px; line-height: 1.1; letter-spacing: -0.01em; color: var(--ink); text-shadow: 0 4px 24px rgba(0,0,0,0.6); }
      .handle { position: absolute; left: 0; top: 1420px; width: 1080px; text-align: center; font-family: "Inter", sans-serif; font-weight: 600; font-size: 22px; color: var(--muted); opacity: 0.7; }
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="${END}" data-width="1080" data-height="1920">
      <div id="glow"></div>
      ${scenes.join("\n      ")}
      ${caps.join("\n      ")}
      <div class="handle">@alchem1stai</div>
      <audio id="vo" src="assets/voice.mp3" data-start="0" data-duration="${f(T.total)}" data-volume="1" data-track-index="30"></audio>
      ${sfx}
    </div>
    <script>
      const tl = gsap.timeline({ paused: true });
      ${anims.join("\n      ")}
      ${capAnim}
      window.__timelines = window.__timelines || {};
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
`;
writeFileSync(join(run, "project", "index.html"), html);
console.log(JSON.stringify({ end: END, scenes: scenes.length, captionGroups: groups.length }));
