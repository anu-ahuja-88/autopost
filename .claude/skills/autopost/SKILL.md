---
name: autopost
description: AlchemistAI's daily faceless-video agent. Finds an idea (from the idea bank), builds a list reel or how-to reel from our templates, checks it, and posts it to Instagram and TikTok with a caption and music. Use for "/autopost run" (the scheduled daily post), "/autopost dry-run" (build without posting, keeps it as a spare), "/autopost stock N" (build N spares), "/autopost pause|resume|status|report", "/autopost ideas|add-idea|scan", and "/autopost setup-ig|setup-tiktok". Also use when Anu pastes an Instagram/TikTok/YouTube reel link as an idea for AlchemistAI.
---

# /autopost

Home: `C:\Users\ferre\Documents\Claude\Projects\alchemist-ai\autopost` (call it AP). Run every pipeline command from AP as
`python -m pipeline <cmd>`. Each prints one JSON object. Read `AP\README.md` if anything here is unclear.

This often runs headless from Task Scheduler with nobody watching. Never ask questions mid-run. Decide, log and carry on.
If something is truly blocked, stop cleanly. The pipeline emails Anu.

Every subcommand accepts `--day YYYY-MM-DD` (default today): `prepare --day`, `publish <runDir> --day`,
`backlog-post --day`. Use the Bash tool only, exactly as `python -m pipeline ...`. If a command is denied, don't retry it
through another shell or tool. Stop and report what was denied.

## Commands
| Arg | Do |
|---|---|
| `run` (default) | The daily post: steps 1 to 8 below. For a voiced video, prefer `story` over `howto` (Anu, 2026-12-04). |
| `dry-run` | Steps 1 to 7, then `python -m pipeline stock <runDir>` instead of publishing. Use `--day` with a future date if today's run folder is taken. |
| `stock N` | dry-run N times with different topics, using `--day` = today+1 ... today+N for the run folders. |
| `pause` / `resume` / `status` | `python -m pipeline pause --reason "..."`, `resume`, `status`. |
| `report` | Read `history.json` and `performance.json`, then summarise the last 14 days: what was posted, views, saves, shares, which template or topic is working, and one recommendation. |
| `setup-ig` / `setup-tiktok` | Walk Anu through `AP\SETUP.md` one step at a time. Never ask for or type passwords. |
| `ideas` | `python -m pipeline.ideas list`, then show Anu the open ideas (id, source, one line each). |
| `add-idea <link or text>` (or Anu pastes a reel link) | `python -m pipeline.ideas add "<link>" --note "<why it's good, in Anu's words or yours>"`. Don't open or scrape the link; if there's no note, ask Anu in one line what they liked about it. |
| `scan` | The weekly web trend scan (below), any day. |
| `skip-idea <id>` | `python -m pipeline.ideas skip <id>`. |

## The daily run
1. **Prepare.** `python -m pipeline prepare`. Exit 3 (paused, or already posted today) means stop and say why.
   Otherwise read `<runDir>\context.json` and `<runDir>\signals.json`.
2. **Weekly web scan (only if `idea_bank.webscan_due` is true).** Run 3 or 4 web searches for what's new or trending
   this week: e.g. r/ClaudeAI and r/ChatGPT top posts this week, "new Claude feature", "AI for small business" news.
   Add 2 to 5 ideas that fit our templates with `python -m pipeline.ideas add "<one-line idea>" --source webscan
   --note "<where it came from, why now>"` (use the page URL as the first argument when there is one), then
   `python -m pipeline.ideas scanned`.
3. **Pick ONE idea.** It must fit a template and must not repeat anything in `recent_topics` (that's every post ever, plus
   spares; `POSTED.md` is the readable list, and the validator blocks repeats). Prefer, in order:
   - an `idea_bank.open` idea with `source: "shared"` (Anu picked it);
   - another `idea_bank.open` idea, best score first, whose *format* we can rebuild with our own content (copy
     structure, never their content, names or assets). Skip ones that are engagement bait, off-topic or can't be made
     with our templates: `python -m pipeline.ideas skip <id>`;
   - a topic in the same family as `performance.best`;
   - an `evergreen_ideas` entry.

   When the idea came from the bank, set `"source": {"type": "bank", "idea_id": "<id>", "url": "...", "why": "..."}`
   so publishing marks it used. Weight the template choice by `template_weights`. If Anu asks for a video that
   doesn't need sound, use `listreel`. Business owners and curious beginners are the audience. Keep it practical.
4. **Write `<runDir>\spec.json`** (schema below). Any fake business needs a made-up name; web-search it with "NZ" to
   check it isn't a real business, and say "made up" on screen (the `note` or `ctaC` field).
5. **Produce.** `python -m pipeline produce <runDir>`.
   - On `stage: spec`, fix the listed problems and rerun.
   - On `render` or `music`, read the error, fix the spec (usually item HTML), and rerun once.
   - On `qa` problems, fix and rerun once.
   - If it still fails after 2 fixes, go to step 8b.
6. **Look at the frames.** Read every image listed in `qa.frames` and check for:
   - text clipped or overlapping;
   - anything unreadable at phone size;
   - empty or broken previews;
   - wrong facts or wrong app names;
   - anything off-brand, rude, political, or about Anu's job, money or private life.

   Write `<runDir>\review.json` = `{"ok": true|false, "notes": "..."}`. If it's not ok, fix and produce again (this counts
   toward the 2 fixes).
7. **Caption.** It lives in `spec.json` and was already linted. Check it still matches the final video.
8. **Publish.**
   - a. `python -m pipeline publish <runDir>`. It posts to Instagram (and to the TikTok inbox), logs history and emails Anu.
   - b. If today's video can't pass: `python -m pipeline backlog-post` posts the oldest spare instead.
   - Report one short paragraph: what went out, the links, and anything that needs a human (e.g. "tap Post in TikTok").

## PAUSED: voiced videos (2026-12-05)
Anu says the AI voice still sounds bad. Until they say otherwise, make `listreel` only, never `howto` or `story`;
their template weights are 0. Don't un-pause them yourself.

## Every video (Anu's rules)
- **Mix the look.** Set `theme`, and don't reuse the theme from the last post (`recent_topics[-1].theme`).
  - listreel: noir-gold, ocean, cream, forest, berry.
  - howto: latte, sage, midnight, coral, plum.
- **Something to save.** listreel `ctaA` gives a reason to save (e.g. "Save this for your next rebrand"). The how-to
  already has a Save scene. The caption ends with a save line too.
- **A comment prompt.** `ask` is a real question people can answer (e.g. "Which one would you pick? Comment the
  number."). Never use "Comment KEYWORD"; the validator blocks it while auto-DM is off. Repeat the question in the caption.
- **The cover is automatic.** Publish sets the reel's cover frame (Instagram `thumb_offset`), so don't change it.

## Voice (AlchemistAI)
- Flat, dry, NZ English (colour, organise, "heaps" is fine).
- No em or en dashes anywhere.
- No hype words; `config.yaml` has the banned list and the linter enforces it.
- No emojis on screen. At most one in a caption.
- Captions:
  - Line 1 says what it is in plain words.
  - Line 2 is optional: one dry, specific detail.
  - Then a blank line and at most 3 hashtags (always `#claudeai`, plus 1 or 2 specific ones).
- `auto_dm` is false, so there are no "Comment X" calls to action. Use "Follow for one a day" or "Save this for later".
- Never name Anu's employer, clients, friends or family. Use made-up businesses only.

## spec.json
```json
{
  "template": "listreel" | "howto" | "story",
  "topic": "8 logo styles for one fake café",          // plain English, <=120 chars
  "topic_key": "logos-fake-cafe",                      // kebab-case, used to stop repeats
  "source": {"type": "signal" | "evergreen" | "own", "url": "optional", "why": "one line"},
  "caption": "...",
  "listreel": { ... } | "howto": { ... } | "story": { ... }   // exactly one, matching template
}
```

### listreel: "N styles of X", one preview per item, then a 4-up grid and CTA (about 12 to 20 s, no voice)
```json
{"kicker": "ALCHEMIST AI", "head": "8 <span class=\"hl\">logos</span>", "sub": "One <b>Claude</b> prompt each",
 "note": "Fake café", "step": 1.6, "fonts": ["Oswald"],
 "items": [{"name": "Vintage Badge", "html": "<div style=...>...</div>"}],
 "grid": [1, 3, 5, 7], "endHead": "Same café. <span class=\"hl\">8 brands.</span>",
 "ctaA": "Save this for<br/>your next rebrand", "ask": "Which one would you pick? Comment the number.",
 "ctaC": "Southerly Coffee is made up.", "theme": "ocean"}
```
- 4 to 10 items. Duration = 0.8 + step*N + 4.7 s.
- Each item `html` fills a **892x498** box. Start with `<div style="position:absolute; inset:0; ...">`.
- Allowed: inline styles, inline `<svg>`, CSS gradients, and any Google Font by family name. List a font in `fonts` if it's used only inside SVG attributes.
- Not allowed (the validator rejects them): `<script>`, `<style>`, `<img>`, `<a>`, `<link>`, `<use>`, `<image>`, `<foreignObject>`, event handlers, `src=` or `href=`, any URL (including an `xmlns="http://..."` attribute; inline `<svg>` doesn't need one), backslashes, `@import`, and `url()` other than `data:image/`.
- Make every item genuinely different and good. It's a design showcase, so give it real typography, real contrast, and one clear idea per style. Text inside an item should be at least 22px.
- There's no custom CSS or JavaScript. Every item gets the same reveal animation, so make it look good still.
- `fonts` takes plain family names only (letters, digits, spaces).
- `grid` picks the 4 most striking item indexes.
- Good subjects: logos, website heroes, business cards, menus, posters, Instagram templates, colour palettes, font pairings, UI styles. All are for ONE made-up business so the comparison is fair.

### story: one continuous animated explainer with a fast voiceover (about 25 to 40 s). Anu's preferred voiced format.
Modelled on the "@youhadmeatllm" reel style:
- a dark stage whose glow follows the mood (warm = problem, good = fixed, cool = explaining);
- a status chip top-left that changes per scene;
- big 1 to 3 word captions;
- no dead air.

Structure:
1. Payoff hook.
2. "Here's how it works."
3. The prompt.
4. A counter or list that proves it.
5. The result.
6. "But the best part?"
7. A second payoff.
8. cta.

```json
{"theme": "ember|volt|solar|glacier", "ask": "What should Claude audit next?",
 "scenes": [
  {"line": "<spoken, one sentence>", "chip": "LEAKING", "mood": "warm|good|cool", "ui": {"type": "hook", "big": "$212/mo", "label": "...", "note": "example"}},
  {"line": "...", "chip": "READING", "mood": "cool", "ui": {"type": "chat", "text": "<the real prompt>"}},
  {"line": "...", "chip": "14 FOUND", "mood": "warm", "ui": {"type": "counter", "to": 14, "label": "...", "note": "example"}},
  {"line": "...", "chip": "4 FLAGGED", "mood": "warm", "ui": {"type": "list", "title": "...", "items": [{"label": "...", "badge": "unused", "tone": "bad|good|neutral"}], "flip": {"badge": "cancel"}}},
  {"line": "...", "chip": "SAVED", "mood": "good", "ui": {"type": "compare", "left": {"label": "Before", "value": "$640"}, "right": {"label": "After", "value": "$428"}}},
  {"line": "But the best part?", "chip": "BONUS", "mood": "warm", "ui": {"type": "big", "text": "But the best <em>part?</em>"}},
  {"line": "Save this, follow for one a day, and tell us ...", "chip": "YOUR TURN", "mood": "good", "ui": {"type": "cta", "save": "Save this for tax time", "pill": "one a day"}}]}
```
Rules:
- 5 to 14 scenes, and the last one must be `cta`.
- `ui.type` options: hook, gauge {from, to, label, prefix, suffix, pctFrom, pctTo}, chat, counter, list, compare, big, cta.
- `chip` is 2 to 16 capital letters, digits or `$ % . + x -`.
- Put `"note": "example"` on any illustrative number, and say "in this example" in the voiceover. Never present
  made-up results as Anu's own.
- The prompt must really work in claude.ai today. Don't claim Claude does things outside the chat (e.g. cancelling
  subscriptions); it drafts and you send.
- One spoken line per scene. Keep lines short and punchy; the voice runs fast (Kokoro bm_george at 1.25, 0.05 s gaps).

### howto: "How to X with Claude in N steps", AI voiceover with captions (about 35 to 50 s)
```json
{"kicker": "A HOW-TO FOR BUSINESS OWNERS", "title": "How to reply<br/>to reviews with<br/><em>Claude</em>",
 "easy": "No <em>stress.</em>", "greeting": "What are we writing today?",
 "ctaTop": "Follow for", "keyword": "DAILY", "ctaSub": "one of these every day",
 "ask": "What should we make next? Tell us below.", "theme": "sage",
 "steps": [{"head": "Open", "accent": "Claude", "ui": {"type": "open"}}, ...],
 "voiceover": {"lines": {"title": "...", "easy": "No stress. Only four steps.", "steps": ["One. Open Claude.", ...],
               "recap": "That's it.", "save": "Save this so you don't forget.", "cta": "Follow for one of these a day."}}}
```
- 3 to 7 steps, with one voiceover line per step that starts "One.", "Two.", and so on.
- `head` is at most 22 chars and `accent` (the italic word) at most 18.
- `theme`: latte, sage, midnight, coral or plum.
- `ask` (required): a comment question on the final card. The voiceover `cta` line should say it too, e.g.
  "Follow for one of these a day, and tell us what to make next."
- `voiceover.voice` defaults to Kokoro `bm_george` (UK male). Leave it unset unless Anu asks for another voice.
- `keyword` is 2 to 8 capital letters, shown big. With auto-DM off, use FOLLOW or DAILY with `ctaTop` "Follow for".
- `ui.type` options:
  - `open`: the Claude window glyph.
  - `type`: {text}, a prompt typed into the chat box (at most 220 chars).
  - `styles`: {cards: 3 of {bg, fg, font, head, label}, pick: 0-2, chip}.
  - `code`: {ask, file, lines: 3 to 10 lines of at most 48 chars}.
  - `phone`: {site}, scrolling site HTML, 332px wide.
  - `edit`: {site, asks: 1 to 3 short requests}. The site should contain an element with `class="hero-img"`; it scales up and the background warms.
  - `drop`: {title, file, url}, drag-and-drop to go live.
  - `canvas`: {style, title, ask?, rec?}, which runs one of our real animations. Styles: Synthwave Sunset, Aurora, Particle Galaxy, Lava Lamp, Topographic Map, Isometric City, Code Rain, Paper Layers, Wireframe Globe, Kinetic Type.
- Steps must be true and doable in claude.ai today. Don't invent features. If unsure, web-search it.

## Safety rules (never break)
- Official APIs only. No logged-in scraping, and no automating the Instagram or TikTok apps.
- If a site blocks automated access, don't work around it.
- One post a day. Never delete or edit past posts.
- Don't touch `.env` or `secrets/`, and never print tokens.
- The kill switch is the `AP\PAUSED` file. Respect it.
