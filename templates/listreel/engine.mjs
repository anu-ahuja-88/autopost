// List-reveal reel engine for the "One prompt" series. Items are HTML snippets shown in a 892x498 preview.
//   import { build } from "../engine/listreel.mjs"; build({ ... }, "project/index.html")
import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const THEMES = JSON.parse(readFileSync(join(dirname(fileURLToPath(import.meta.url)), "..", "shared", "themes.json"), "utf8")).listreel;

const f = n => (+n).toFixed(3);

export function build(cfg, outFile) {
  const { fonts = [], kicker = "ALCHEMIST AI", head, sub, items, grid, endHead, ctaA, ctaC, ask = "", note = "", step = 1.5, t0 = 0.8, css = "", theme = "noir-gold" } = cfg;
  const TH = THEMES[theme] ?? THEMES["noir-gold"];
  const N = items.length, ENDS = t0 + step * N, END = +(ENDS + 4.7).toFixed(2);
  const rows = Math.ceil(N / 2), rowH = rows > 5 ? 40 : 48;
  // Centre each scene's content block vertically. Content is laid out from y=240 (kicker); CENTRE_Y sits a touch
  // above 960 so the bottom of the block stays clear of the Instagram/TikTok caption overlay.
  const TOP = 240, CENTRE_Y = 930;
  const mainBottom = 1004 + rows * rowH, endBottom = ask ? 1265 : 1195;
  const dyMain = Math.round(CENTRE_Y - (TOP + mainBottom) / 2), dyEnd = Math.round(CENTRE_Y - (TOP + endBottom) / 2);
  const SFX = [{ n: "whoosh", at: 0, v: 0.5 }, ...items.map((_, i) => ({ n: "tick", at: t0 + i * step, v: 0.55 })), { n: "whoosh", at: ENDS - 0.1, v: 0.6 }, { n: "ding", at: ENDS + 0.9, v: 0.6 }];
  const LEN = { whoosh: 0.6, tick: 0.12, ding: 1.2 };

  const list = items.map((it, i) => `<div class="li" style="left:${i < rows ? 130 : 560}px; top:${(i % rows) * rowH}px"><span class="num">${i + 1})</span> <span id="nm${i}" class="nm">${it.name}</span></div>`).join("\n          ");
  const layers = items.map((it, i) => `<div id="it${i}" class="item">${it.html}</div>`).join("\n          ");
  const gridHTML = grid.map((s, k) => `<div class="gc" style="left:${k % 2 ? 560 : 70}px; top:${Math.floor(k / 2) * 275}px"><div class="gin">${items[s].html}</div></div>`).join("\n        ");
  const sfx = SFX.map((s, i) => `<audio id="sfx${i}" src="assets/sfx/${s.n}.wav" data-start="${f(s.at)}" data-duration="${f(LEN[s.n])}" data-volume="${s.v}" data-track-index="${40 + (i % 4)}"></audio>`).join("\n      ");

  const anim = items.map((it, i) => {
    const at = t0 + i * step;
    return `      tl.set(".item", { opacity: 0 }, ${f(at)}); tl.set("#it${i}", { opacity: 1 }, ${f(at)});
      tl.fromTo("#it${i}", { scale: 1.08 }, { scale: 1, duration: ${f(step)}, ease: "power1.out" }, ${f(at)});
      tl.fromTo("#flash", { opacity: 0.5 }, { opacity: 0, duration: 0.3, ease: "power2.out", immediateRender: false }, ${f(at)});
      tl.fromTo("#pv", { scale: 0.95 }, { scale: 1, duration: 0.35, ease: "back.out(2.5)", immediateRender: false }, ${f(at)});
      tl.set("#ctrn", { textContent: "${String(i + 1).padStart(2, "0")}" }, ${f(at)});
      tl.fromTo("#nm${i}", { opacity: 0, x: -30, color: "${TH.accentHi}" }, { opacity: 1, x: 0, duration: 0.25, ease: "power3.out" }, ${f(at)});
      tl.to("#nm${i}", { color: "${TH.muted}", duration: 0.2 }, ${f(at + step)});
${it.anim ? it.anim(`#it${i}`, at, step).split("\n").map(l => "      " + l).join("\n") : ""}`;
  }).join("\n");

  const html = `<!doctype html>
<html lang="en" data-resolution="portrait">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=1080, height=1920" />
    <script src="assets/vendor/gsap.min.js"></script>
    <style>
      :root { --bg: ${TH.bg}; --glow: ${TH.glow}; --gold: ${TH.accent}; --gold-hi: ${TH.accentHi}; --ink: ${TH.ink}; --muted: ${TH.muted}; --acc-rgb: ${TH.accentRgb}; }
      * { margin: 0; padding: 0; box-sizing: border-box; }
      html, body { width: 1080px; height: 1920px; overflow: hidden; background: var(--bg); color: var(--ink); }
      #root { position: relative; width: 1080px; height: 1920px; overflow: hidden; background: radial-gradient(1200px 900px at 50% 40%, var(--glow) 0%, var(--bg) 70%); }
      .kicker { position: absolute; left: 0; top: 240px; width: 1080px; text-align: center; font-family: "Lato", sans-serif; font-weight: 700; font-size: 30px; letter-spacing: 0.45em; color: var(--gold-hi); }
      .head { position: absolute; left: 0; top: 296px; width: 1080px; text-align: center; font-family: "Nunito", sans-serif; font-weight: 900; font-size: 96px; line-height: 1.0; letter-spacing: -0.02em; color: var(--ink); }
      .head .hl { color: var(--gold-hi); }
      .sub { position: absolute; left: 0; top: 398px; width: 1080px; text-align: center; font-family: "Nunito", sans-serif; font-weight: 800; font-size: 50px; color: var(--ink); }
      .sub b { color: var(--gold-hi); }
      #pv { position: absolute; left: 90px; top: 478px; width: 900px; height: 506px; border-radius: 28px; overflow: hidden; border: 4px solid var(--gold); box-shadow: 0 30px 90px rgba(0,0,0,0.45), 0 0 80px rgba(var(--acc-rgb),0.25); background: #111; }
      .item { position: absolute; left: 0; top: 0; width: 892px; height: 498px; overflow: hidden; opacity: 0; }
      #it0 { opacity: 1; }
      #flash { position: absolute; inset: 0; background: #fff; opacity: 0; }
      #ctr { position: absolute; left: 22px; top: 18px; padding: 6px 16px; border-radius: 12px; background: var(--ink); opacity: 0.92; font-family: "Lato", sans-serif; font-weight: 700; font-size: 28px; letter-spacing: 0.15em; color: var(--bg); }
      #note { position: absolute; right: 22px; top: 18px; padding: 6px 16px; border-radius: 12px; background: var(--ink); opacity: 0.92; font-family: "Lato", sans-serif; font-weight: 700; font-size: 28px; letter-spacing: 0.1em; color: var(--bg); }
      #list { position: absolute; left: 0; top: 1004px; width: 1080px; height: 300px; }
      .li { position: absolute; font-family: "Nunito", sans-serif; font-weight: 800; font-size: ${rows > 5 ? 30 : 34}px; white-space: nowrap; }
      .li .nm { display: inline-block; opacity: 0; }
      #endbg { position: absolute; inset: 0; background: radial-gradient(1200px 900px at 50% 40%, var(--glow) 0%, var(--bg) 70%); }
      #gridwrap { position: absolute; left: 0; top: 410px; width: 1080px; height: 560px; }
      .gc { position: absolute; width: 450px; height: 253px; border-radius: 20px; overflow: hidden; border: 3px solid rgba(var(--acc-rgb),0.7); background: #111; }
      .gin { position: absolute; left: 0; top: 0; width: 892px; height: 498px; transform: scale(0.4978); transform-origin: 0 0; }
      #cta { position: absolute; left: 90px; top: 965px; width: 900px; text-align: center; }
      #cta .a { font-family: "Nunito", sans-serif; font-weight: 900; font-size: 76px; line-height: 1.05; }
      #cta .a b { color: var(--gold-hi); }
      #cta .ask { margin-top: 22px; font-family: "Nunito", sans-serif; font-weight: 800; font-size: 44px; line-height: 1.15; color: var(--gold-hi); }
      #cta .c { margin-top: 18px; font-family: "Lato", sans-serif; font-size: 34px; color: var(--muted); }
${css}
    </style>
  </head>
  <body>
    <div id="root" data-composition-id="main" data-start="0" data-duration="${END}" data-width="1080" data-height="1920">
      <div id="main" class="clip" data-start="0" data-duration="${f(ENDS)}" data-track-index="1" style="position:absolute; inset:0;">
        <div class="stage" style="position:absolute; inset:0; transform:translateY(${dyMain}px);">
        <div class="kicker" data-layout-allow-safe-zone>${kicker}</div>
        <div class="head">${head}</div>
        <div class="sub">${sub}</div>
        <div id="pv">
          ${layers}
          ${fonts.map(fn => `<div style="position:absolute; opacity:0; font-family:'${fn}'">a</div>`).join("")}<div id="flash"></div><div id="ctr"><span id="ctrn">01</span> / ${String(N).padStart(2, "0")}</div>${note ? `<div id="note">${note}</div>` : ""}
        </div>
        <div id="list">
          ${list}
        </div>
        </div>
      </div>
      <div id="end" class="clip" data-start="${f(ENDS)}" data-duration="${f(END - ENDS)}" data-track-index="2" style="position:absolute; inset:0;">
        <div id="endbg"></div>
        <div class="stage" style="position:absolute; inset:0; transform:translateY(${dyEnd}px);">
        <div class="kicker" data-layout-allow-safe-zone>${kicker}</div>
        <div class="head" style="font-size:80px; top:300px">${endHead}</div>
        <div id="gridwrap">
        ${gridHTML}
        </div>
        <div id="cta"><div class="a">${ctaA}</div>${ask ? `<div class="ask">${ask}</div>` : ""}<div class="c">${ctaC}</div></div>
        </div>
      </div>
      ${sfx}
    </div>
    <script>
      const tl = gsap.timeline({ paused: true });
      tl.fromTo(".head", { y: 40, opacity: 0 }, { y: 0, opacity: 1, duration: 0.35, ease: "power3.out" }, 0);
      tl.fromTo(".sub", { y: 30, opacity: 0 }, { y: 0, opacity: 1, duration: 0.35, ease: "power3.out" }, 0.12);
      tl.fromTo("#pv", { y: 120, opacity: 0 }, { y: 0, opacity: 1, duration: 0.45, ease: "power3.out" }, 0.05);
      tl.fromTo(".li", { opacity: 0 }, { opacity: 1, duration: 0.3, stagger: 0.03 }, 0.25);
${anim}
      tl.fromTo("#end", { opacity: 0 }, { opacity: 1, duration: 0.3 }, ${f(ENDS)});
      tl.fromTo(".gc", { scale: 0.6, opacity: 0 }, { scale: 1, opacity: 1, duration: 0.4, ease: "back.out(1.8)", stagger: 0.07 }, ${f(ENDS + 0.05)});
      tl.fromTo("#cta", { y: 80, opacity: 0 }, { y: 0, opacity: 1, duration: 0.4, ease: "power3.out" }, ${f(ENDS + 0.8)});
      tl.to("#cta .a", { scale: 1.04, duration: 0.5, yoyo: true, repeat: 5, ease: "sine.inOut" }, ${f(ENDS + 1.3)});
      tl.to("#gridwrap", { y: -8, duration: ${f(END - ENDS)}, ease: "none" }, ${f(ENDS)});
      window.__timelines = window.__timelines || {};
      window.__timelines["main"] = tl;
    </script>
  </body>
</html>
`;
  writeFileSync(outFile, html);
  return END;
}
