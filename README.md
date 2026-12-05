# AlchemistAI autopost

This posts one faceless video a day to Instagram and TikTok without Anu or Patrick doing anything. It finds an idea,
builds a list reel or a how-to reel from our templates, adds CC0 music, checks it, writes the caption, posts, and
learns from each post's stats. Anu and Patrick only film the videos that need them on camera.

## How a day runs
Task Scheduler runs `run-hidden.vbs`, which runs `run.cmd`, which runs `claude -p "/autopost run"`. The agent follows `~/.claude/skills/autopost/SKILL.md`:

1. `python -m pipeline prepare` runs four steps:
   - kill-switch and once-a-day check;
   - token refresh;
   - Instagram stats for older posts;
   - research.
   The output goes to `runs/<day>/context.json` and `runs/<day>/signals.json`.
2. Claude picks one idea and writes `runs/<day>/spec.json`.
3. `python -m pipeline produce <run>` validates the spec, renders it with HyperFrames, mixes the music, then runs automated QA and pulls 6 frames.
4. Claude reviews the frames and writes `review.json`.
5. `python -m pipeline publish <run>` posts to Instagram and to the TikTok inbox (direct once audited), then logs `history.json` and emails Anu.

If today's video can't pass after two fixes, `python -m pipeline backlog-post` posts the oldest spare from `backlog/`.

## Folders
| Path | What |
|---|---|
| `config.yaml` | Post time, rules (banned words, no-repeat days), research sources, music levels, TikTok mode, evergreen ideas |
| `pipeline/` | The Python steps. Run `python -m pipeline --help` |
| `templates/listreel/` | The "N styles of X" reel (from the hands-free-week engine) |
| `templates/howto/` | The "How to X with Claude in N steps" reel and its edge-tts voiceover (from the how-to series) |
| `templates/shared/` | GSAP, sfx, the 10 canvas animation styles |
| `music/` | CC0 tracks. Only files listed in `licences.json` are used |
| `runs/<day>/` | Everything for one day: spec, render, frames, logs |
| `backlog/` | Finished spare videos (`/autopost dry-run` or `stock N` makes them) |
| `history.json`, `performance.json` | What went out, its stats, and what's working |
| `secrets/`, `.env` | Tokens and app keys. These are gitignored, and Claude's permissions block reading them |

## Day to day
- `python -m pipeline status`: paused?, tokens connected?, last post, spares left.
- `python -m pipeline pause --reason "..."` / `resume`.
- `/autopost report`: what's working over the last 2 weeks.
- `/autopost stock 5`: build 5 spares, e.g. before a trip.
- `python -m pipeline.schedule status | install | remove | run-now`.

## Rules the pipeline enforces
- No em dashes, no hype words, no BNZ, finance or journal terms, and at most 3 hashtags.
- No "Comment X" calls to action until auto-DM exists.
- Topics don't repeat within 7 days, and spares count as recent.
- Every string in the spec is checked. Raw-HTML fields use an allowlist with no scripts, styles, images, links or URLs. Style-attribute fields must be plain tokens. There is no free-form CSS or JS.
- `hyperframes check` must pass. `font_family_without_font_face` is ignored because the fonts do load.
- Video must be 12 to 60 s at 1080x1920, with audio. Loudness is normalised to -14 LUFS.

## Tests
`python -m pytest -q --cov=pipeline tests` runs 62 tests at about 84% coverage. They include real ffmpeg runs on a generated clip.

## Setup
See [SETUP.md](SETUP.md) for connecting Instagram and TikTok and switching on the schedule.

## Working on this together (Anu + Patrick)
- **Only one machine runs the daily schedule.** Right now that's Anu's PC. Post history (`history.json`) lives only on
  that machine and isn't in git, so a second scheduler would not know what's already been posted and could double-post.
  Develop and dry-run anywhere (`/autopost dry-run`), but publish from one place.
- **Secrets aren't in the repo.** `.env` (app keys, email) and `secrets/` (tokens) are git-ignored. To post from
  another machine you need them, and they're shared privately, never in git, chat or issues.
- **Setup on a new machine:**
  - `pip install -r` the packages in `SETUP.md`, then `npm i -g hyperframes` (or `npx` it) and install ffmpeg.
  - The voice model files (`models/`) are downloaded separately; `SETUP.md` has the links.
- **The Claude skill** is in `.claude/skills/autopost/SKILL.md`, and Claude Code loads it when you open this folder.
  Its "Home" path points at Anu's PC, so change it to your clone's path.
- **Voiced videos (howto, story) are paused** until we pick a better AI voice. List reels only for now.
