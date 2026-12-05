# Connecting Instagram and TikTok

You do this once. It takes about 20 minutes per platform. Claude never types passwords: you click, Claude does the rest.
Tell Claude "/autopost setup-ig" or "/autopost setup-tiktok" and it walks you through these steps.

## Instagram (free, about 20 min)

1. **Make sure @alchem1stai is a professional account.**
   In the app: Settings > Account type and tools > Switch to professional account. Creator or Business both work.
2. **Link it to a Facebook Page.**
   Business Discovery (reading other creators) and hashtag research only work through a Page.
   - If AlchemistAI has no Facebook Page yet, create one at facebook.com/pages/create. The name "AlchemistAI" is fine.
   - In Instagram: Settings > Accounts Center > Accounts > Add accounts, then connect the Page.
3. **Create the Meta app.**
   - Go to developers.facebook.com and log in with the Facebook account that admins the Page.
   - My Apps > Create app. Choose "Other", then type "Business", and name it "AlchemistAI autopost".
   - Add these products: **Instagram** (Instagram API with Facebook Login) and **Facebook Login for Business**.
   - The app can stay in **Development** mode. It only posts to our own account, so no App Review is needed.
4. **Copy two keys into `autopost/.env`.**
   - App settings > Basic > App ID and App Secret.
   - Copy `.env.example` to `.env` and paste them in as `FB_APP_ID` and `FB_APP_SECRET`.
5. **Get a token.**
   - Open Tools > Graph API Explorer, and pick the AlchemistAI autopost app.
   - Under User or Page, choose "Get User Access Token" and tick: `instagram_basic`, `instagram_content_publish`,
     `instagram_manage_insights`, `instagram_manage_comments`, `pages_show_list`, `pages_read_engagement`,
     `business_management`.
   - Click Generate, approve the popup, then copy the token.
6. **Hand it over.** Run `python -m pipeline.tokens setup-ig <paste token>` in `autopost/`. It swaps the
   1-hour token for a Page token that doesn't expire, and finds the Instagram account id.
   Check it with `python -m pipeline status`.

## TikTok (free, about 20 min, plus TikTok's review time)

1. **Developer account.** Go to developers.tiktok.com, log in, then Manage apps > Connect an app. Name it "AlchemistAI autopost".
2. **App details.**
   - Icon: the AlchemistAI logo.
   - Category: Entertainment.
   - Terms and privacy URLs: `tiktok-site/`, deployed at https://alchemistai-autopost.vercel.app (`vercel deploy --prod` from that folder).
   - TikTok makes you verify the URL prefix (URL properties): it gives a signature `.txt` file, which goes in `tiktok-site/` and is redeployed.
   - Platform: Web, with the same site's URL.
   - Production won't save until it has an icon (`assets/tiktok-icon-1024.png`) **and** a demo video, so configure the **Sandbox** first. It has its own keys.
3. **Products.** Add **Login Kit** and **Content Posting API**.
   - Scopes: `user.info.basic`, `video.upload`, `video.publish`.
   - Redirect URI: `https://<the site>/callback.html`.
4. **Copy keys into `autopost/.env`.** Add `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, and `TIKTOK_REDIRECT_URI` (the callback URL above).
5. **Sandbox.**
   - In the app, open Sandbox, add our TikTok account as a target user, then save.
   - Run `python -m pipeline.tokens tiktok-url`, open the link, log in as the AlchemistAI TikTok account and approve.
   - The callback page shows a code. Run `python -m pipeline.tokens setup-tiktok <code>`.
6. **Until the audit passes**, `config.yaml` keeps `tiktok.mode: inbox`. Each day's video arrives as a TikTok notification:
   tap it, paste the caption from the email, and post. It takes about 10 seconds.
7. **Audit.**
   - Submit the app for review, with Content Posting API Direct Post. Claude records a short demo video of the pipeline for it.
   - When TikTok approves it, set `tiktok.mode: direct` and it's fully hands-free.

## Then switch it on
- Do the first real post together: `/autopost run` with someone watching.
- Then run `python -m pipeline.schedule install`. It runs daily at `schedule.post_time` (config.yaml) and wakes the PC from sleep.
- To pause, run `python -m pipeline pause --reason "holiday"`, or just create a file named `PAUSED` in this folder.
  To resume, run `python -m pipeline resume`.

## Voice (how-to videos)
- The voiceover uses **Kokoro**, a free voice that runs locally, through `kokoro-onnx`. The default voice is `bm_george` (UK male).
- Setup:
  - `pip install kokoro-onnx==0.6.1 soundfile`
  - Put `kokoro-v1.0.onnx` (310 MB) and `voices-v1.0.bin` (27 MB) in `models/`. Both come from the GitHub release
    `thewh1teagle/kokoro-onnx` > `model-files-v1.0`. `models/` is git-ignored.
- If Kokoro is missing or fails, `tts.py` falls back to the Edge voice (`en-NZ-MitchellNeural`), so a run still posts.
- To change the voice for one video, set `howto.voiceover.voice` (and optionally `speed`, 0.8 to 1.3) in its spec.

## Ideas
- `ideas.json` is the idea bank, and `POSTED.md` lists every post (topics are never repeated).
- Share a reel with `python -m pipeline.ideas add <link> --note "why"`, or paste the link to Claude.
- The creator watchlist is in `config.yaml` under `research.instagram_watchlist`. It only takes public business or creator accounts that show likes.
