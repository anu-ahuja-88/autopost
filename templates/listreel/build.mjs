// Build a list-reveal reel from <runDir>/spec.json (.listreel).
//   node build.mjs <runDir>   ->  <runDir>/project/index.html, prints {"end": seconds}
// An item's optional `anim` is a GSAP snippet string; $SEL, $AT and $STEP are replaced per item.
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { build } from "./engine.mjs";

const run = process.argv[2];
if (!run) {
  console.error("usage: node build.mjs <runDir>");
  process.exit(2);
}

const spec = JSON.parse(readFileSync(join(run, "spec.json"), "utf8")).listreel;

const toAnim = (snippet) => (sel, at, step) =>
  snippet.replaceAll("$SEL", sel).replaceAll("$AT", at.toFixed(3)).replaceAll("$STEP", step.toFixed(3));

const items = spec.items.map(({ name, html, anim }) => ({ name, html, ...(anim ? { anim: toAnim(anim) } : {}) }));

const end = build({ ...spec, items }, join(run, "project", "index.html"));
console.log(JSON.stringify({ end }));
