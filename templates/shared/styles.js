// Ten canvas animation styles. Each is draw(ctx, W, H, t) and depends only on t, so any frame can be rendered on its own.
const STYLES = (() => {
  const TAU = Math.PI * 2;
  const rng = seed => () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
  const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
  const ease = x => 1 - Math.pow(1 - clamp(x, 0, 1), 3);
  const off = {};
  const buffer = (key, w, h) => {
    if (!off[key]) { const c = document.createElement("canvas"); c.width = w; c.height = h; off[key] = { c, g: c.getContext("2d"), img: null }; }
    return off[key];
  };
  // smooth value noise
  const PERM = (() => { const r = rng(7), p = [...Array(256).keys()]; for (let i = 255; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [p[i], p[j]] = [p[j], p[i]]; } return p.concat(p); })();
  const VAL = (() => { const r = rng(11); return Array.from({ length: 256 }, r); })();
  const sm = x => x * x * (3 - 2 * x);
  const vn = (x, y) => {
    const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi;
    const h = (a, b) => VAL[PERM[(PERM[a & 255] + b) & 255]];
    const a = h(xi, yi), b = h(xi + 1, yi), c = h(xi, yi + 1), d = h(xi + 1, yi + 1);
    const u = sm(xf), v = sm(yf);
    return a + (b - a) * u + (c - a) * v + (a - b - c + d) * u * v;
  };
  const fbm = (x, y) => vn(x, y) * 0.55 + vn(x * 2.1, y * 2.1) * 0.3 + vn(x * 4.3, y * 4.3) * 0.15;

  // 1. synthwave sunset
  function synthwave(g, W, H, t) {
    const hz = H * 0.58;
    let sky = g.createLinearGradient(0, 0, 0, hz);
    sky.addColorStop(0, "#12021f"); sky.addColorStop(0.6, "#4a0b4f"); sky.addColorStop(1, "#ff6a3d");
    g.fillStyle = sky; g.fillRect(0, 0, W, hz);
    const r = H * 0.27, cx = W / 2, cy = hz - r * 0.35;
    g.save(); g.beginPath(); g.rect(0, 0, W, hz); g.clip();
    const sun = g.createLinearGradient(0, cy - r, 0, cy + r);
    sun.addColorStop(0, "#ffe26a"); sun.addColorStop(1, "#ff2e88");
    g.fillStyle = sun; g.shadowColor = "#ff5ea8"; g.shadowBlur = H * 0.08;
    g.beginPath(); g.arc(cx, cy, r, 0, TAU); g.fill(); g.shadowBlur = 0;
    g.fillStyle = "#4a0b4f";
    for (let i = 0; i < 7; i++) { const y = cy + r * (0.05 + i * 0.14) + ((t * 18) % (r * 0.14)); g.fillRect(cx - r, y, r * 2, 2 + i * 1.6); }
    g.restore();
    g.fillStyle = "#1a0526"; g.beginPath(); g.moveTo(0, hz);
    for (let x = 0; x <= W; x += W / 40) g.lineTo(x, hz - H * 0.09 * fbm(x / W * 5 + 3, 1.7) * 1.6);
    g.lineTo(W, hz); g.fill();
    g.fillStyle = "#0b0214"; g.fillRect(0, hz, W, H - hz);
    g.strokeStyle = "#ff3df0"; g.lineWidth = 2; g.shadowColor = "#ff3df0"; g.shadowBlur = 10;
    for (let k = 0; k < 18; k++) { const f = ((k + t * 1.6) % 18) / 18; const y = hz + (H - hz) * Math.pow(f, 2.4); g.globalAlpha = 0.25 + f * 0.75; g.beginPath(); g.moveTo(0, y); g.lineTo(W, y); g.stroke(); }
    g.globalAlpha = 1;
    for (let k = -14; k <= 14; k++) { g.beginPath(); g.moveTo(cx + k * W * 0.012, hz); g.lineTo(cx + k * W * 0.16, H); g.stroke(); }
    g.shadowBlur = 0;
  }

  // 2. aurora
  const STARS = (() => { const r = rng(3); return Array.from({ length: 220 }, () => [r(), r(), r()]); })();
  function aurora(g, W, H, t) {
    const bg = g.createLinearGradient(0, 0, 0, H); bg.addColorStop(0, "#020611"); bg.addColorStop(1, "#06221f");
    g.fillStyle = bg; g.fillRect(0, 0, W, H);
    for (const [x, y, s] of STARS) { g.globalAlpha = 0.3 + 0.7 * Math.abs(Math.sin(t * 2 + s * 20)); g.fillStyle = "#fff"; g.fillRect(x * W, y * H * 0.7, 1 + s * 1.5, 1 + s * 1.5); }
    g.globalAlpha = 1; g.globalCompositeOperation = "lighter";
    const bands = [["#2dffb0", 0.35, 0.0], ["#38b6ff", 0.45, 1.7], ["#b45cff", 0.3, 3.1]];
    for (const [col, base, ph] of bands) {
      for (let x = 0; x < W; x += 3) {
        const u = x / W;
        const y = H * (base + 0.12 * Math.sin(u * 5 + t * 0.9 + ph) + 0.06 * Math.sin(u * 13 - t * 1.4 + ph));
        const h = H * (0.18 + 0.14 * fbm(u * 6 + t * 0.4, ph));
        const gr = g.createLinearGradient(0, y - h, 0, y);
        gr.addColorStop(0, "rgba(0,0,0,0)"); gr.addColorStop(0.75, col); gr.addColorStop(1, "rgba(0,0,0,0)");
        g.globalAlpha = 0.22; g.fillStyle = gr; g.fillRect(x, y - h, 3, h);
      }
    }
    g.globalCompositeOperation = "source-over"; g.globalAlpha = 1;
    g.fillStyle = "#01040a"; g.beginPath(); g.moveTo(0, H);
    for (let x = 0; x <= W; x += W / 60) g.lineTo(x, H * 0.86 - H * 0.12 * fbm(x / W * 7, 9));
    g.lineTo(W, H); g.fill();
  }

  // 3. particle galaxy
  const GAL = (() => { const r = rng(5); return Array.from({ length: 2600 }, () => { const rad = Math.pow(r(), 0.7); const arm = Math.floor(r() * 3); return { rad, a: arm * TAU / 3 + rad * 5.2 + (r() - 0.5) * 0.7 * (1 - rad * 0.5), s: r() }; }); })();
  function galaxy(g, W, H, t) {
    g.fillStyle = "#03030a"; g.fillRect(0, 0, W, H);
    const cx = W / 2, cy = H / 2, R = H * 0.62;
    g.globalCompositeOperation = "lighter";
    for (const p of GAL) {
      const a = p.a + t * (0.5 / (p.rad + 0.25));
      const x = cx + Math.cos(a) * p.rad * R * 1.25, y = cy + Math.sin(a) * p.rad * R * 0.55;
      const hue = 30 + p.rad * 200;
      g.fillStyle = `hsla(${hue},90%,${70 - p.rad * 25}%,${0.5 + p.s * 0.5})`;
      const z = 0.8 + p.s * 1.8; g.fillRect(x, y, z, z);
    }
    const core = g.createRadialGradient(cx, cy, 0, cx, cy, H * 0.25);
    core.addColorStop(0, "rgba(255,230,190,0.9)"); core.addColorStop(1, "rgba(255,160,90,0)");
    g.fillStyle = core; g.fillRect(0, 0, W, H);
    g.globalCompositeOperation = "source-over";
  }

  // 4. lava lamp metaballs
  function lava(g, W, H, t) {
    const w = 320, h = 180, b = buffer("lava", w, h);
    if (!b.img) b.img = b.g.createImageData(w, h);
    const balls = Array.from({ length: 9 }, (_, i) => [w * (0.12 + 0.76 * (0.5 + 0.5 * Math.sin(t * 0.55 + i * 1.9))), h * (0.5 + 0.48 * Math.sin(t * (0.45 + i * 0.11) + i * 2.4)), 16 + (i % 3) * 7]);
    const d = b.img.data;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      let s = 0, gx = 0, gy = 0;
      for (const [bx, by, r] of balls) { const dx = x - bx, dy = y - by, q = dx * dx + dy * dy + 4, v = (r * r) / q; s += v; gx -= 2 * v * dx / q; gy -= 2 * v * dy / q; }
      const i = (y * w + x) * 4, v = y / h, edge = clamp((s - 1) * 5, 0, 1);
      const k = 22 / (s * s), nx = -gx * k, ny = -gy * k, nz = 1, nl = Math.hypot(nx, ny, nz);
      const lam = clamp((nx * -0.5 + ny * -0.6 + nz * 0.62) / nl, 0, 1), spec = Math.pow(lam, 24);
      const bgR = 30 + 40 * v, bgG = 6 + 10 * v, bgB = 50 + 30 * (1 - v);
      const R = 255 * (0.35 + 0.65 * lam) + 120 * spec, G = (80 + 120 * (1 - v)) * (0.3 + 0.7 * lam) + 160 * spec, B = 60 * lam + 170 * spec;
      d[i] = bgR + edge * (clamp(R, 0, 255) - bgR); d[i + 1] = bgG + edge * (clamp(G, 0, 255) - bgG); d[i + 2] = bgB + edge * (clamp(B, 0, 255) - bgB); d[i + 3] = 255;
    }
    b.g.putImageData(b.img, 0, 0);
    g.imageSmoothingEnabled = true; g.drawImage(b.c, 0, 0, W, H);
    const glow = g.createRadialGradient(W / 2, H, 0, W / 2, H, H); glow.addColorStop(0, "rgba(255,120,60,0.25)"); glow.addColorStop(1, "rgba(255,120,60,0)");
    g.fillStyle = glow; g.fillRect(0, 0, W, H);
  }

  // 5. topographic map
  function topo(g, W, H, t) {
    const w = 384, h = 216, b = buffer("topo", w, h);
    if (!b.img) b.img = b.g.createImageData(w, h);
    const d = b.img.data;
    for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) {
      const n = fbm(x / 70 + t * 0.12, y / 70 - t * 0.05) * 12, fr = n - Math.floor(n);
      const line = fr < 0.07 ? 1 : 0, major = Math.floor(n) % 4 === 0 && line;
      const i = (y * w + x) * 4;
      d[i] = 236 - n * 6 - line * 180; d[i + 1] = 226 - n * 5 - line * 150; d[i + 2] = 205 - n * 3 - line * 120 - major * 40; d[i + 3] = 255;
    }
    b.g.putImageData(b.img, 0, 0);
    g.imageSmoothingEnabled = true; g.drawImage(b.c, 0, 0, W, H);
    g.strokeStyle = "rgba(120,80,50,0.35)"; g.lineWidth = 1;
    for (let i = 1; i < 8; i++) { g.beginPath(); g.moveTo(i * W / 8, 0); g.lineTo(i * W / 8, H); g.stroke(); }
    for (let i = 1; i < 5; i++) { g.beginPath(); g.moveTo(0, i * H / 5); g.lineTo(W, i * H / 5); g.stroke(); }
    const px = W * (0.5 + 0.3 * Math.sin(t * 0.8)), py = H * (0.5 + 0.25 * Math.cos(t * 0.6));
    g.fillStyle = "#d1452f"; g.beginPath(); g.arc(px, py, H * 0.02, 0, TAU); g.fill();
  }

  // 6. isometric city
  const CITY = (() => { const r = rng(21), out = []; for (let i = 0; i < 7; i++) for (let j = 0; j < 7; j++) out.push({ i, j, h: (i + j) % 4 === 0 ? 0.15 : 0.4 + r() * 1.6, c: Math.floor(r() * 4), d: r() }); return out; })();
  function city(g, W, H, t) {
    const bg = g.createLinearGradient(0, 0, 0, H); bg.addColorStop(0, "#bfe3ff"); bg.addColorStop(1, "#fbe7d0");
    g.fillStyle = bg; g.fillRect(0, 0, W, H);
    const s = H * 0.062, ox = W / 2, oy = H * 0.3;
    const pal = [["#ff8a65", "#e0684a", "#c4563c"], ["#7ec8e3", "#5aa9c6", "#468ba5"], ["#ffd166", "#e6b84a", "#c99d35"], ["#a5d6a7", "#86ba89", "#6b9c6e"]];
    const iso = (x, y, z) => [ox + (x - y) * s * 1.0, oy + (x + y) * s * 0.55 - z * s];
    g.fillStyle = "#9aa6b2"; const q = [iso(-0.5, -0.5, 0), iso(6.5, -0.5, 0), iso(6.5, 6.5, 0), iso(-0.5, 6.5, 0)];
    g.beginPath(); q.forEach(([x, y], k) => k ? g.lineTo(x, y) : g.moveTo(x, y)); g.fill();
    for (const b of [...CITY].sort((a, c) => a.i + a.j - (c.i + c.j))) {
      const z = b.h * 2.2 * ease((t - b.d * 0.6) * 1.8), [top, left, right] = pal[b.c];
      const x0 = b.i - 0.38, x1 = b.i + 0.38, y0 = b.j - 0.38, y1 = b.j + 0.38;
      const poly = (pts, col) => { g.fillStyle = col; g.beginPath(); pts.forEach(([x, y], k) => k ? g.lineTo(x, y) : g.moveTo(x, y)); g.closePath(); g.fill(); };
      poly([iso(x0, y1, 0), iso(x1, y1, 0), iso(x1, y1, z), iso(x0, y1, z)], left);
      poly([iso(x1, y0, 0), iso(x1, y1, 0), iso(x1, y1, z), iso(x1, y0, z)], right);
      poly([iso(x0, y0, z), iso(x1, y0, z), iso(x1, y1, z), iso(x0, y1, z)], top);
    }
  }

  // 7. code rain
  const RAIN = (() => { const r = rng(9); return Array.from({ length: 48 }, () => ({ sp: 6 + r() * 10, off: r() * 40, seed: Math.floor(r() * 1000) })); })();
  const GLYPHS = "01<>{}[]=+*#$%&/\\;:ALCHEMIST";
  function rain(g, W, H, t) {
    g.fillStyle = "#010603"; g.fillRect(0, 0, W, H);
    const cw = W / RAIN.length, rows = Math.ceil(H / cw) + 1;
    g.font = `bold ${Math.floor(cw * 0.95)}px monospace`; g.textAlign = "center";
    RAIN.forEach((c, k) => {
      const head = (c.off + t * c.sp) % (rows + 18);
      for (let j = 0; j < 18; j++) {
        const row = Math.floor(head) - j; if (row < 0 || row > rows) continue;
        const ch = GLYPHS[(c.seed + row * 7 + Math.floor(t * 8) * (j === 0 ? 1 : 0)) % GLYPHS.length];
        g.fillStyle = j === 0 ? "#eafff0" : `rgba(40,255,120,${1 - j / 18})`;
        g.fillText(ch, k * cw + cw / 2, row * cw);
      }
    });
  }

  // 8. paper layers
  function paper(g, W, H, t) {
    const bg = g.createLinearGradient(0, 0, 0, H); bg.addColorStop(0, "#ffd7b5"); bg.addColorStop(1, "#ff9f80");
    g.fillStyle = bg; g.fillRect(0, 0, W, H);
    g.fillStyle = "#fff4e0"; g.beginPath(); g.arc(W * 0.7, H * 0.3, H * 0.12, 0, TAU); g.fill();
    const cols = ["#f28c6f", "#d9665b", "#a8465a", "#6e2f55", "#3b1d45"];
    cols.forEach((col, L) => {
      const base = H * (0.42 + L * 0.12), shift = t * (20 + L * 40);
      g.fillStyle = col; g.shadowColor = "rgba(0,0,0,0.35)"; g.shadowBlur = 18; g.shadowOffsetY = -4;
      g.beginPath(); g.moveTo(0, H);
      for (let x = 0; x <= W + 10; x += 8) { const u = (x + shift) / W; g.lineTo(x, base - H * 0.1 * (Math.sin(u * (3 + L) + L * 2) * 0.6 + fbm(u * 3, L * 5) * 0.8)); }
      g.lineTo(W, H); g.closePath(); g.fill();
    });
    g.shadowBlur = 0; g.shadowOffsetY = 0;
  }

  // 9. wireframe globe
  const CITIES = (() => { const r = rng(13); return Array.from({ length: 26 }, () => [Math.asin(r() * 1.6 - 0.8), r() * TAU]); })();
  function globe(g, W, H, t) {
    g.fillStyle = "#050504"; g.fillRect(0, 0, W, H);
    const cx = W / 2, cy = H / 2, R = H * 0.38, rot = t * 0.6, tilt = 0.35;
    const P = (lat, lon) => { const x = Math.cos(lat) * Math.sin(lon + rot), y = Math.sin(lat), z = Math.cos(lat) * Math.cos(lon + rot); const y2 = y * Math.cos(tilt) - z * Math.sin(tilt), z2 = y * Math.sin(tilt) + z * Math.cos(tilt); return [cx + x * R, cy - y2 * R, z2]; };
    const glow = g.createRadialGradient(cx, cy, R * 0.6, cx, cy, R * 1.4); glow.addColorStop(0, "rgba(200,148,110,0.18)"); glow.addColorStop(1, "rgba(200,148,110,0)");
    g.fillStyle = glow; g.fillRect(0, 0, W, H);
    g.lineWidth = 1.2;
    const line = pts => { for (let k = 1; k < pts.length; k++) { const [x0, y0, z0] = pts[k - 1], [x1, y1, z1] = pts[k]; g.strokeStyle = `rgba(230,181,131,${z0 > 0 ? 0.75 : 0.12})`; g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke(); } };
    for (let la = -75; la <= 75; la += 15) line(Array.from({ length: 73 }, (_, k) => P(la * Math.PI / 180, k * TAU / 72)));
    for (let lo = 0; lo < 360; lo += 15) line(Array.from({ length: 49 }, (_, k) => P(-Math.PI / 2 + k * Math.PI / 48, lo * Math.PI / 180)));
    CITIES.forEach(([la, lo], k) => { const [x, y, z] = P(la, lo); if (z > 0) { g.fillStyle = "#fff3e0"; g.beginPath(); g.arc(x, y, 3, 0, TAU); g.fill(); } });
    for (let k = 0; k < 9; k++) {
      const [a1, o1] = CITIES[k], [a2, o2] = CITIES[k + 9], prog = clamp((t * 0.9 + k * 0.17) % 1.6, 0, 1);
      const pts = []; for (let s = 0; s <= 30 * prog; s++) { const u = s / 30, la = a1 + (a2 - a1) * u, lo = o1 + (o2 - o1) * u, lift = 1 + 0.25 * Math.sin(u * Math.PI); const [x, y, z] = P(la, lo); pts.push([cx + (x - cx) * lift, cy + (y - cy) * lift, z]); }
      g.strokeStyle = "#ffcf8a"; g.lineWidth = 2;
      for (let s = 1; s < pts.length; s++) if (pts[s][2] > -0.1) { g.beginPath(); g.moveTo(pts[s - 1][0], pts[s - 1][1]); g.lineTo(pts[s][0], pts[s][1]); g.stroke(); }
    }
  }

  // 10. kinetic type
  function kinetic(g, W, H, t) {
    g.fillStyle = "#e9e2d4"; g.fillRect(0, 0, W, H);
    const rowH = H / 6;
    g.font = `900 ${rowH * 0.95}px Nunito, sans-serif`; g.textBaseline = "middle";
    for (let r = 0; r < 7; r++) {
      const dir = r % 2 ? 1 : -1, txt = "ONE PROMPT · ONE PROMPT · ONE PROMPT · ", tw = g.measureText(txt).width;
      const x = ((t * 260 * dir) % tw + tw) % tw - tw;
      g.fillStyle = r === 3 ? "#c8946e" : "rgba(20,18,16,0.85)";
      if (r !== 3) { g.lineWidth = 2; g.strokeStyle = "#141210"; }
      for (let k = 0; k < 3; k++) r === 3 ? g.fillText(txt, x + k * tw, rowH * (r - 0.0)) : g.strokeText(txt, x + k * tw, rowH * r);
    }
    const s = 1 + 0.08 * Math.sin(t * 6);
    g.save(); g.translate(W / 2, H / 2); g.rotate(-0.06); g.scale(s, s);
    g.fillStyle = "#141210"; g.fillRect(-W * 0.34, -rowH * 0.62, W * 0.68, rowH * 1.24);
    g.fillStyle = "#e6b583"; g.textAlign = "center"; g.font = `900 ${rowH * 0.9}px Nunito, sans-serif`; g.fillText("ALCHEMIST", 0, 4);
    g.restore(); g.textAlign = "start";
  }

  return [
    { name: "Synthwave Sunset", draw: synthwave },
    { name: "Aurora", draw: aurora },
    { name: "Particle Galaxy", draw: galaxy },
    { name: "Lava Lamp", draw: lava },
    { name: "Topographic Map", draw: topo },
    { name: "Isometric City", draw: city },
    { name: "Code Rain", draw: rain },
    { name: "Paper Layers", draw: paper },
    { name: "Wireframe Globe", draw: globe },
    { name: "Kinetic Type", draw: kinetic },
  ];
})();
