// "How to X with Claude in N steps" engine. Scenes are timed from timing.json (one voiced segment per scene).
//   node engine.mjs <runDir>   reads <runDir>/spec.json (.howto) + <runDir>/timing.json, writes <runDir>/project/index.html
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const HERE = dirname(fileURLToPath(import.meta.url));
const run = process.argv[2];
if (!run) { console.error("usage: node engine.mjs <runDir>"); process.exit(2); }
const T = JSON.parse(readFileSync(join(run, "timing.json"), "utf8"));
const config = JSON.parse(readFileSync(join(run, "spec.json"), "utf8")).howto;
const f = n => (+n).toFixed(3);
const esc = s => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");
const SEG = Object.fromEntries(T.segments.map((s, i) => [s.id, { ...s, next: (T.segments[i + 1]?.start ?? T.total + 0.6) }]));
const END = +(T.total + 0.8).toFixed(2);
const THEMES = JSON.parse(readFileSync(join(HERE, "..", "shared", "themes.json"), "utf8")).howto;
const TH = THEMES[config.theme] ?? THEMES.latte;
const steps = config.steps;
const N = steps.length;

// ---------- window mock pieces ----------
const win = (inner, title = "Claude") => `<div class="win"><div class="bar"><i></i><i></i><i></i><span>${title}</span></div><div class="wbody">${inner}</div></div>`;
const chat = (id, extra = "") => win(`<div class="glyph" id="${id}g">✳</div><div class="greet">${config.greeting}</div>${extra}<div class="input"><span id="${id}in"></span><b class="caret"></b><em class="send">↑</em></div>`);

const UI = {
  open: (id) => ({ html: chat(id), anim: (a) => `tl.fromTo("#${id}g", { rotation: -90, scale: 0.4, opacity: 0 }, { rotation: 0, scale: 1, opacity: 1, duration: 0.6, ease: "back.out(2)" }, ${f(a + 0.2)});` }),
  type: (id, ui) => ({ html: chat(id), anim: (a, b) => typeAnim(`#${id}in`, ui.text, a + 0.4, Math.min(b - a - 0.8, ui.text.length * 0.045)) }),
  styles: (id, ui) => ({
    html: win(`<div class="cards">${ui.cards.map((c, k) => `<div class="sc" id="${id}c${k}" style="background:${c.bg}; color:${c.fg}"><div class="sct" style="font-family:${c.font}">${c.head}</div><div class="scl">${c.label}</div></div>`).join("")}</div><div class="chip" id="${id}chip">🖼 ${ui.chip}</div>`),
    anim: (a, b) => `tl.fromTo("#${id} .sc", { y: 80, opacity: 0, rotation: (i) => [-8, 0, 8][i] }, { y: 0, opacity: 1, rotation: (i) => [-5, 0, 5][i], duration: 0.45, stagger: 0.12, ease: "back.out(1.7)" }, ${f(a + 0.3)});
      tl.to("#${id}c${ui.pick}", { scale: 1.08, boxShadow: "0 0 0 6px ${TH.acc}", duration: 0.3, ease: "power2.out" }, ${f(a + (b - a) * 0.45)});
      tl.fromTo("#${id}chip", { y: 30, opacity: 0 }, { y: 0, opacity: 1, duration: 0.35, ease: "power3.out" }, ${f(a + (b - a) * 0.62)});`,
  }),
  code: (id, ui) => ({
    html: win(`<div class="bub" id="${id}b">${ui.ask}</div><div class="file" id="${id}f"><div class="fn">📄 ${ui.file}</div><pre>${ui.lines.map((l, k) => `<span class="cl" id="${id}l${k}">${esc(l)}</span>`).join("\n")}</pre></div>`),
    anim: (a, b) => `tl.fromTo("#${id}b", { x: 60, opacity: 0 }, { x: 0, opacity: 1, duration: 0.35, ease: "power3.out" }, ${f(a + 0.3)});
      tl.fromTo("#${id}f", { y: 40, opacity: 0 }, { y: 0, opacity: 1, duration: 0.4, ease: "power3.out" }, ${f(a + 0.9)});
      tl.fromTo("#${id} .cl", { opacity: 0 }, { opacity: 1, duration: 0.05, stagger: ${f((b - a - 1.6) / ui.lines.length)} }, ${f(a + 1.2)});`,
  }),
  phone: (id, ui) => ({
    html: `<div class="phone" id="${id}p"><div class="notch"></div><div class="scr"><div class="site" id="${id}s">${ui.site}</div></div></div>`,
    anim: (a, b) => `tl.fromTo("#${id}p", { y: 300, rotation: 6, opacity: 0 }, { y: 0, rotation: 0, opacity: 1, duration: 0.55, ease: "power3.out" }, ${f(a + 0.2)});
      tl.fromTo("#${id}s", { y: 0 }, { y: -260, duration: ${f(b - a - 1.4)}, ease: "power1.inOut" }, ${f(a + 1.0)});`,
  }),
  edit: (id, ui) => ({
    html: `<div class="phone sm" id="${id}p"><div class="notch"></div><div class="scr"><div class="site" id="${id}s">${ui.site}</div></div></div><div class="bubs">${ui.asks.map((q, k) => `<div class="bub r" id="${id}q${k}">${q}</div>`).join("")}<div class="bub ok" id="${id}ok">Updated ✓</div></div>`,
    anim: (a, b) => {
      const s = (b - a) / (ui.asks.length + 1.4);
      return ui.asks.map((_, k) => `tl.fromTo("#${id}q${k}", { x: 60, opacity: 0 }, { x: 0, opacity: 1, duration: 0.3, ease: "power3.out" }, ${f(a + 0.4 + k * s)});`).join("\n      ") + `
      tl.to("#${id} .hero-img", { scale: 1.35, duration: 0.5, ease: "back.out(2)" }, ${f(a + 0.6 + s * 0.4)});
      tl.to("#${id} .site", { backgroundColor: "${TH.tint}", duration: 0.5 }, ${f(a + 0.6 + s * 1.4)});
      tl.fromTo("#${id}ok", { scale: 0.5, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.35, ease: "back.out(2)" }, ${f(a + 0.6 + s * 2.1)});`;
    },
  }),
  drop: (id, ui) => ({
    html: win(`<div class="dz" id="${id}z"><div class="dzt">Drag and drop your site here</div></div><div class="ficon" id="${id}i">📄<br/><small>${ui.file}</small></div><div class="live" id="${id}live">● Live &nbsp;<span>${ui.url}</span></div>`, ui.title),
    anim: (a, b) => `tl.fromTo("#${id}i", { x: 420, y: -220, rotation: 20, opacity: 0 }, { x: 0, y: 0, rotation: 0, opacity: 1, duration: 0.8, ease: "power2.inOut" }, ${f(a + 0.5)});
      tl.to("#${id}z", { borderColor: "${TH.acc}", backgroundColor: "${TH.tint}", duration: 0.2 }, ${f(a + 1.2)});
      tl.to("#${id}i", { scale: 0, opacity: 0, duration: 0.25 }, ${f(a + 1.5)});
      tl.fromTo("#${id}live", { y: 30, opacity: 0 }, { y: 0, opacity: 1, duration: 0.4, ease: "back.out(2)" }, ${f(a + (b - a) * 0.6)});`,
  }),
};

UI.canvas = (id, ui) => ({
  html: win(`<canvas id="${id}cv" class="cv" width="820" height="490"></canvas>${ui.ask ? `<div class="bub" id="${id}ask">${ui.ask}</div>` : ""}${ui.rec ? `<div class="rec" id="${id}rec"><i></i>REC <span id="${id}rt">0:00</span></div><div class="keys">${ui.rec}</div>` : ""}`, ui.title),
  anim: (a, b) => { CANVAS.push({ id: `${id}cv`, style: ui.style, a, b }); return (ui.ask ? `tl.fromTo("#${id}ask", { x: 60, opacity: 0 }, { x: 0, opacity: 1, duration: 0.35, ease: "power3.out" }, ${f(a + 0.4)});
      ` : "") + (ui.rec ? `tl.fromTo("#${id}rec", { opacity: 0 }, { opacity: 1, duration: 0.2 }, ${f(a + 0.6)});
      tl.fromTo("#${id} .keys", { y: 30, opacity: 0 }, { y: 0, opacity: 1, duration: 0.35, ease: "back.out(2)" }, ${f(a + 0.3)});` : ""); },
});
const CANVAS = [];

function typeAnim(sel, text, at, dur) {
  return `(() => { const o = { n: 0 }, el = document.querySelector("${sel}"), s = ${JSON.stringify(text)};
        tl.to(o, { n: s.length, duration: ${f(dur)}, ease: "none", onUpdate: () => { el.textContent = s.slice(0, Math.round(o.n)); } }, ${f(at)}); })();`;
}

// ---------- scenes ----------
const scenes = [], anims = [];
// Scenes are laid out for y~270..1220; DY shifts every scene (and the captions) so content sits around the
// frame's centre and stays clear of the caption overlay at the bottom.
const DY = 170;
const clip = (id, seg, inner, track = 3) => `<div id="${id}" class="clip scene" data-start="${f(seg.start)}" data-duration="${f(seg.next - seg.start)}" data-track-index="${track}"><div style="position:absolute; inset:0; transform:translateY(${DY}px);">${inner}</div></div>`;

{ const s = SEG.title;
  scenes.push(clip("sc-title", s, `<div class="kick">${config.kicker}</div><div class="ttl">${config.title}</div><div class="tbar">${Array.from({ length: 5 }, () => "<i></i>").join("")}<b id="ph"></b></div>`));
  anims.push(`tl.fromTo("#sc-title .ttl", { y: 30 }, { y: 0, duration: 0.5, ease: "power3.out" }, 0);
      tl.fromTo("#ph", { x: 0 }, { x: 560, duration: ${f(s.next)}, ease: "none" }, 0);`); }
{ const s = SEG.easy;
  scenes.push(clip("sc-easy", s, `<div class="easy">${config.easy}</div><div class="only">only</div><div class="bign">${N}</div><div class="stp">steps</div>`));
  anims.push(`tl.fromTo("#sc-easy .easy", { y: 120 }, { y: -40, duration: 0.5, ease: "power3.inOut" }, ${f(s.start + (s.next - s.start) * 0.35)});
      tl.fromTo(["#sc-easy .only", "#sc-easy .bign", "#sc-easy .stp"], { opacity: 0, y: 40 }, { opacity: 1, y: 0, duration: 0.4, stagger: 0.1, ease: "power3.out" }, ${f(s.start + (s.next - s.start) * 0.45)});`); }

steps.forEach((st, k) => {
  const s = SEG[`s${k + 1}`], id = `st${k}`;
  const ui = UI[st.ui.type](id, st.ui);
  scenes.push(clip(id, s, `<div class="prog">${steps.map((_, j) => `<i class="${j < k ? "done" : ""}">${j === k ? `<b id="${id}pf"></b>` : ""}</i>`).join("")}</div>
        <div class="slab">Step ${k + 1}</div><div class="shead">${st.head} <em>${st.accent}</em></div><div class="stage">${ui.html}</div>`));
  anims.push(`tl.fromTo("#${id}pf", { scaleX: 0 }, { scaleX: 1, duration: 0.5, ease: "power2.out" }, ${f(s.start + 0.1)});
      tl.fromTo("#${id} .shead", { y: 24, opacity: 0 }, { y: 0, opacity: 1, duration: 0.35, ease: "power3.out" }, ${f(s.start)});
      tl.fromTo("#${id} .win", { y: 60, opacity: 0, scale: 0.96 }, { y: 0, opacity: 1, scale: 1, duration: 0.45, ease: "power3.out" }, ${f(s.start + 0.1)});
      ${ui.anim(s.start, s.next)}`);
});
{ const s = SEG.recap;
  scenes.push(clip("sc-recap", s, `<div class="shead c">That's <em>it</em></div><div class="win list">${steps.map((st, j) => `<div class="li"><b>${j + 1}</b>${st.head} ${st.accent}<span class="tick">✓</span></div>`).join("")}</div>`));
  anims.push(`tl.fromTo("#sc-recap .tick", { scale: 0, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.15, stagger: ${f((s.next - s.start - 0.3) / N)}, ease: "back.out(3)" }, ${f(s.start + 0.15)});`); }
{ const s = SEG.save;
  scenes.push(clip("sc-save", s, `<div class="save">Save.</div><svg class="bm" viewBox="0 0 100 130"><path d="M10 0 H90 V130 L50 96 L10 130 Z" fill="${TH.acc}"/></svg><div class="savesub">so you don't <em>forget</em></div>`));
  anims.push(`tl.fromTo("#sc-save .bm", { y: -260, opacity: 0 }, { y: 0, opacity: 1, duration: 0.5, ease: "bounce.out" }, ${f(s.start + 0.15)});`); }
{ const s = SEG.cta;
  scenes.push(clip("sc-cta", s, `<div class="cmt">${config.ctaTop ?? "Comment"}</div><div class="kw" style="font-size:${config.keyword.length > 5 ? Math.round(150 * 5 / config.keyword.length) : 150}px">${config.keyword}</div><div class="ctasub">${config.ctaSub}</div>${config.ask ? `<div class="ask">${config.ask}</div>` : ""}<div class="brand">ALCHEMIST AI</div>`));
  anims.push(`tl.fromTo("#sc-cta .kw", { scale: 0.3, opacity: 0, rotation: -6 }, { scale: 1, opacity: 1, rotation: 0, duration: 0.45, ease: "back.out(1.8)" }, ${f(s.start + 0.1)});
      tl.to("#sc-cta .kw", { scale: 1.06, duration: 0.45, yoyo: true, repeat: 3, ease: "sine.inOut" }, ${f(s.start + 0.7)});`); }

// ---------- captions: up to 3 words, current word in accent ----------
const words = T.segments.flatMap(s => s.words.map(w => ({ ...w, text: w.text })));
const groups = [];
for (let i = 0; i < words.length;) {
  const g = [words[i++]];
  while (g.length < 3 && i < words.length && words[i].start - g[g.length - 1].end < 0.25 && !/[.,]$/.test(g[g.length - 1].text)) g.push(words[i++]);
  groups.push(g);
}
const caps = groups.map((g, i) => {
  const a = g[0].start, b = i + 1 < groups.length ? Math.min(groups[i + 1][0].start, g[g.length - 1].end + 0.6) : g[g.length - 1].end + 0.6;
  return `<div id="cap${i}" class="clip cap" data-start="${f(a)}" data-duration="${f(b - a)}" data-track-index="20">${g.map((w, k) => `<span id="cw${i}_${k}">${esc(w.text)}</span>`).join(" ")}</div>`;
});
const capAnim = groups.map((g, i) => g.map((w, k) => `tl.set("#cw${i}_${k}", { color: "${TH.acc}" }, ${f(w.start)}); tl.set("#cw${i}_${k}", { color: "${TH.ink}" }, ${f(w.end + 0.02)});`).join(" ")).join("\n      ");

const SFX = [{ n: "whoosh", at: 0, v: 0.3 }, ...steps.map((_, k) => ({ n: "tick", at: SEG[`s${k + 1}`].start + 0.1, v: 0.45 })), { n: "pop", at: SEG.save.start + 0.5, v: 0.5 }, { n: "ding", at: SEG.cta.start + 0.15, v: 0.45 }];
const LEN = { whoosh: 0.6, tick: 0.12, pop: 0.3, ding: 1.2 };
const sfx = SFX.map((s, i) => `<audio id="sfx${i}" src="assets/sfx/${s.n}.wav" data-start="${f(s.at)}" data-duration="${f(LEN[s.n])}" data-volume="${s.v}" data-track-index="${40 + (i % 4)}"></audio>`).join("\n      ");

const html = `<!doctype html>
<html lang="en" data-resolution="portrait">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="assets/vendor/gsap.min.js"></script>
    <style>
      :root { --paper: ${TH.paper}; --ink: ${TH.ink}; --soft: ${TH.soft}; --acc: ${TH.acc}; --line: ${TH.line}; --card: ${TH.card}; --tint: ${TH.tint}; --acc-soft: ${TH.accSoft}; --dots: ${TH.dots}; }
      * { margin: 0; padding: 0; box-sizing: border-box; }
      html, body { width: 1080px; height: 1920px; overflow: hidden; background: var(--paper); color: var(--ink); }
      #root { position: relative; width: 1080px; height: 1920px; overflow: hidden; background: radial-gradient(900px 700px at 50% 38%, ${TH.bgA} 0%, ${TH.paper} 60%, ${TH.bgB} 100%); }
      .scene { position: absolute; inset: 0; }
      em { font-style: italic; color: var(--acc); }
      .kick { position: absolute; left: 0; top: 520px; width: 1080px; text-align: center; font-family: "Lato", sans-serif; font-weight: 700; font-size: 26px; letter-spacing: 0.3em; color: var(--acc); }
      .ttl { position: absolute; left: 60px; top: 570px; width: 960px; text-align: center; font-family: "Fraunces", serif; font-weight: 400; font-size: 118px; line-height: 1.0; letter-spacing: -0.02em; }
      .tbar { position: absolute; left: 240px; top: 980px; width: 600px; height: 26px; display: flex; gap: 8px; }
      .tbar i { flex: 1; border-radius: 6px; background: var(--acc-soft); }
      .tbar b { position: absolute; left: 10px; top: -8px; width: 4px; height: 42px; background: var(--ink); border-radius: 2px; }
      .easy { position: absolute; left: 0; top: 560px; width: 1080px; text-align: center; font-family: "Fraunces", serif; font-size: 120px; }
      .only { position: absolute; left: 0; top: 690px; width: 1080px; text-align: center; font-family: "Lato", sans-serif; font-size: 30px; color: var(--soft); }
      .bign { position: absolute; left: 0; top: 700px; width: 1080px; text-align: center; font-family: "Fraunces", serif; font-size: 360px; line-height: 1; color: var(--acc); }
      .stp { position: absolute; left: 0; top: 1070px; width: 1080px; text-align: center; font-family: "Lato", sans-serif; font-weight: 700; font-size: 34px; }
      .prog { position: absolute; left: 90px; top: 270px; width: 900px; height: 8px; display: flex; gap: 10px; }
      .prog i { position: relative; flex: 1; border-radius: 4px; background: var(--line); overflow: hidden; }
      .prog i.done { background: var(--acc); }
      .prog i b { position: absolute; inset: 0; background: var(--acc); transform-origin: 0 50%; }
      .slab { position: absolute; left: 90px; top: 300px; font-family: "Lato", sans-serif; font-weight: 700; font-size: 26px; letter-spacing: 0.2em; color: var(--acc); text-transform: uppercase; }
      .shead { position: absolute; left: 90px; top: 340px; width: 900px; font-family: "Fraunces", serif; font-size: 84px; line-height: 1.0; letter-spacing: -0.02em; }
      .shead.c { text-align: center; left: 90px; top: 300px; }
      .stage { position: absolute; left: 90px; top: 500px; width: 900px; height: 620px; }
      .win { position: absolute; left: 40px; top: 30px; width: 820px; height: 540px; border-radius: 26px; background: var(--card); box-shadow: 0 30px 80px rgba(80,50,20,0.16), 0 2px 0 rgba(0,0,0,0.04); overflow: hidden; }
      .win .bar { height: 50px; display: flex; align-items: center; gap: 9px; padding-left: 20px; border-bottom: 1px solid var(--line); }
      .win .bar i { width: 13px; height: 13px; border-radius: 50%; background: var(--dots); }
      .win .bar span { margin-left: 260px; font-family: "Lato", sans-serif; font-weight: 700; font-size: 22px; color: var(--soft); }
      .wbody { position: relative; height: 490px; }
      .glyph { position: absolute; left: 0; top: 70px; width: 820px; text-align: center; font-size: 74px; color: var(--acc); }
      .greet { position: absolute; left: 0; top: 175px; width: 820px; text-align: center; font-family: "Fraunces", serif; font-size: 44px; }
      .input { position: absolute; left: 40px; right: 40px; bottom: 34px; min-height: 120px; padding: 22px 80px 22px 26px; border: 2px solid var(--line); border-radius: 22px; font-family: "Lato", sans-serif; font-size: 30px; line-height: 1.35; color: var(--ink); }
      .caret { display: inline-block; width: 3px; height: 32px; background: var(--acc); vertical-align: -5px; margin-left: 2px; }
      .send { position: absolute; right: 18px; bottom: 18px; width: 52px; height: 52px; border-radius: 14px; background: var(--acc); color: #fff; font-style: normal; font-size: 30px; text-align: center; line-height: 52px; }
      .cards { position: absolute; left: 30px; top: 40px; width: 760px; height: 300px; }
      .sc { position: absolute; top: 0; width: 240px; height: 300px; border-radius: 18px; padding: 22px; box-shadow: 0 14px 30px rgba(0,0,0,0.12); }
      .sc:nth-child(1) { left: 0; } .sc:nth-child(2) { left: 260px; } .sc:nth-child(3) { left: 520px; }
      .sct { font-size: 40px; line-height: 1.0; }
      .scl { position: absolute; left: 22px; bottom: 18px; font-family: "Lato", sans-serif; font-weight: 700; font-size: 22px; letter-spacing: 0.1em; opacity: 0.8; }
      .chip { position: absolute; left: 30px; top: 380px; padding: 16px 24px; border-radius: 16px; background: var(--tint); font-family: "Lato", sans-serif; font-weight: 700; font-size: 28px; color: var(--ink); }
      .bub { position: absolute; right: 36px; top: 30px; max-width: 600px; padding: 18px 24px; border-radius: 20px 20px 6px 20px; background: var(--tint); font-family: "Lato", sans-serif; font-size: 30px; }
      .file { position: absolute; left: 36px; top: 130px; width: 748px; height: 330px; border-radius: 18px; background: #1d1712; padding: 18px 24px; }
      .fn { font-family: "Lato", sans-serif; font-weight: 700; font-size: 24px; color: #e6b583; margin-bottom: 10px; }
      .file pre { font-family: "JetBrains Mono", monospace; font-size: 22px; line-height: 1.5; color: #f3efe7; white-space: pre; }
      .phone { position: absolute; left: 270px; top: 0; width: 360px; height: 620px; border-radius: 52px; background: #1d1712; padding: 14px; box-shadow: 0 30px 80px rgba(80,50,20,0.25); }
      .phone.sm { left: 60px; }
      .notch { position: absolute; left: 130px; top: 22px; width: 100px; height: 26px; border-radius: 14px; background: #1d1712; z-index: 2; }
      .scr { width: 332px; height: 592px; border-radius: 40px; overflow: hidden; background: #fff; }
      .site { width: 332px; min-height: 900px; background: #faf7f2; padding: 70px 26px 30px; font-family: "Lato", sans-serif; color: #1d1712; }
      .bubs { position: absolute; left: 470px; top: 60px; width: 420px; }
      .bubs .bub { position: relative; right: auto; top: auto; margin-bottom: 22px; display: inline-block; }
      .bub.ok { background: #e3efe0; color: #2d5a32; }
      .dz { position: absolute; left: 60px; top: 50px; width: 700px; height: 300px; border: 4px dashed var(--line); border-radius: 24px; }
      .dzt { position: absolute; left: 0; top: 125px; width: 700px; text-align: center; font-family: "Lato", sans-serif; font-weight: 700; font-size: 30px; color: var(--soft); }
      .ficon { position: absolute; left: 350px; top: 140px; width: 120px; text-align: center; font-size: 70px; line-height: 1; }
      .ficon small { font-family: "Lato", sans-serif; font-size: 20px; }
      .live { position: absolute; left: 60px; top: 390px; padding: 18px 26px; border-radius: 16px; background: #e3efe0; font-family: "Lato", sans-serif; font-weight: 700; font-size: 30px; color: #2d5a32; }
      .live span { font-family: "JetBrains Mono", monospace; font-weight: 500; color: var(--ink); }
      .win.list { top: 480px; left: 170px; width: 740px; height: auto; padding: 26px 34px; }
      .li { font-family: "Lato", sans-serif; font-weight: 700; font-size: 34px; line-height: 2.0; position: relative; }
      .li b { display: inline-block; width: 46px; height: 46px; margin-right: 18px; border-radius: 50%; background: var(--tint); color: var(--acc); text-align: center; line-height: 46px; font-size: 24px; vertical-align: 4px; }
      .tick { position: absolute; right: 0; top: 0; color: #2d5a32; }
      .save { position: absolute; left: 0; top: 480px; width: 1080px; text-align: center; font-family: "Fraunces", serif; font-size: 150px; }
      .bm { position: absolute; left: 470px; top: 700px; width: 140px; height: 182px; }
      .savesub { position: absolute; left: 0; top: 930px; width: 1080px; text-align: center; font-family: "Fraunces", serif; font-size: 56px; }
      .cmt { position: absolute; left: 0; top: 520px; width: 1080px; text-align: center; font-family: "Fraunces", serif; font-size: 96px; }
      .kw { position: absolute; left: 290px; top: 660px; width: 500px; padding: 18px 0 26px; border-radius: 30px; background: var(--acc); color: #fff; text-align: center; font-family: "Nunito", sans-serif; font-weight: 900; font-size: 150px; line-height: 1; }
      .ask { position: absolute; left: 90px; top: 950px; width: 900px; text-align: center; font-family: "Fraunces", serif; font-style: italic; font-size: 48px; line-height: 1.15; color: var(--acc); }
      .ctasub { position: absolute; left: 0; top: 880px; width: 1080px; text-align: center; font-family: "Lato", sans-serif; font-size: 34px; color: var(--soft); }
      .brand { position: absolute; left: 0; top: 1090px; width: 1080px; text-align: center; font-family: "Lato", sans-serif; font-weight: 700; font-size: 26px; letter-spacing: 0.45em; color: var(--acc); }
      .cv { position: absolute; left: 0; top: 0; width: 820px; height: 490px; }
      .rec { position: absolute; left: 22px; top: 20px; padding: 8px 16px; border-radius: 12px; background: rgba(0,0,0,0.6); color: #fff; font-family: "Lato", sans-serif; font-weight: 700; font-size: 24px; }
      .rec i { display: inline-block; width: 14px; height: 14px; border-radius: 50%; background: #ff3b30; margin-right: 8px; }
      .keys { position: absolute; left: 0; bottom: 26px; width: 820px; text-align: center; font-family: "Lato", sans-serif; font-weight: 700; font-size: 30px; color: #fff; text-shadow: 0 2px 10px rgba(0,0,0,0.6); }
      .keys kbd { display: inline-block; padding: 6px 14px; margin: 0 4px; border-radius: 10px; background: #fffdf9; color: #1d1712; font-family: "Lato", sans-serif; box-shadow: 0 4px 0 #cbbca9; }
      .cap { position: absolute; left: 90px; top: ${1170 + DY}px; width: 900px; text-align: center; font-family: "Lato", sans-serif; font-weight: 900; font-size: 40px; color: var(--ink); }
${config.css || ""}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="${END}" data-width="1080" data-height="1920">
      ${scenes.join("\n      ")}
      ${caps.join("\n      ")}
      <audio id="vo" src="assets/voice.mp3" data-start="0" data-duration="${f(T.total)}" data-volume="1" data-track-index="30"></audio>
      ${sfx}
    </div>
    <script>
      const tl = gsap.timeline({ paused: true });
      ${anims.join("\n      ")}
      ${capAnim}
      ${CANVAS.length ? `${readFileSync(join(HERE, "..", "shared", "styles.js"), "utf8")}
      const CV = ${JSON.stringify(CANVAS)}.map(c => ({ ...c, g: document.getElementById(c.id).getContext("2d") }));
      const clk = { t: 0 };
      tl.to(clk, { t: ${END}, duration: ${END}, ease: "none", onUpdate: () => { for (const c of CV) if (clk.t >= c.a - 0.05 && clk.t <= c.b + 0.05) { const st = STYLES.find(x => x.name === c.style); c.g.save(); st.draw(c.g, 820, 490, clk.t - c.a + 1.0); c.g.restore(); } } }, 0);` : ""}
      window.__timelines = window.__timelines || {};
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
`;
writeFileSync(join(run, "project", "index.html"), html);
console.log(JSON.stringify({ end: END, scenes: scenes.length, captionGroups: groups.length }));
console.error("howto", "end", END, "scenes", scenes.length, "caption groups", groups.length);
