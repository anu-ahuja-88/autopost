"""Gather what's working right now into signals.json. Each source is optional; failures are logged, not fatal.

    python -m pipeline.research <runDir>

Sources: YouTube Shorts search (yt-dlp, no login; score = views / channel followers) and, once the Meta token
exists, Instagram Business Discovery (creator watchlist) and hashtag top media (score = likes / that account's or
hashtag's median). Reddit blocks scripted access, so the agent covers it with ordinary web search instead.
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import statistics
import subprocess
import sys
import urllib.parse
from pathlib import Path
from typing import Any, Callable

import requests

from . import tokens
from .common import load_config, redact, setup_logging, write_json

log = logging.getLogger("autopost")
UA = {"User-Agent": "alchemistai-autopost/1.0 (research; contact via instagram)"}
TIMEOUT = 20
SHORTS_FILTER = "EgIQCQ%253D%253D"  # YouTube search filter: type = Shorts


def _short(text: str | None, n: int = 280) -> str:
    return " ".join((text or "").split())[:n]


def outlier_scores(items: list[dict[str, Any]], metric: str, group: str | None = None) -> list[dict[str, Any]]:
    """Add score = metric / median(metric in its group). Items without the metric are dropped."""
    items = [i for i in items if isinstance(i.get(metric), (int, float))]
    groups: dict[str, list[float]] = {}
    for i in items:
        groups.setdefault(i.get(group, "") if group else "", []).append(float(i[metric]))
    out = []
    for i in items:
        med = statistics.median(groups[i.get(group, "") if group else ""]) or 1.0
        out.append({**i, "score": round(float(i[metric]) / med, 2)})
    return out


def _ytdlp_json(args: list[str], timeout: int) -> list[dict[str, Any]]:
    res = subprocess.run(["yt-dlp", "--no-warnings", "--dump-json", *args], capture_output=True, text=True,
                         encoding="utf-8", errors="replace", timeout=timeout)
    out = []
    for line in res.stdout.splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return out


def score_videos(full: list[dict[str, Any]], ids: dict[str, str], max_age_days: int, on: dt.date) -> list[dict[str, Any]]:
    out = []
    for v in full:
        up = v.get("upload_date")
        if not up or not v.get("view_count"):
            continue
        age = (on - dt.date(int(up[:4]), int(up[4:6]), int(up[6:8]))).days
        if age > max_age_days:
            continue
        followers = max(int(v.get("channel_follower_count") or 0), 1000)
        out.append({"source": "youtube", "query": ids.get(v["id"], ""), "title": _short(v.get("title")),
                    "channel": v.get("channel"), "views": v["view_count"], "followers": v.get("channel_follower_count"),
                    "age_days": age, "score": round(v["view_count"] / followers, 2),
                    "url": f"https://www.youtube.com/shorts/{v['id']}"})
    return out


def youtube(queries: list[str], per_query: int = 6, max_age_days: int = 365, on: dt.date | None = None) -> list[dict[str, Any]]:
    """Short (<= 90 s) recent videos per query, scored by views relative to the channel's follower count."""
    ids: dict[str, str] = {}
    for q in queries:
        url = f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(q)}&sp={SHORTS_FILTER}"
        flat = _ytdlp_json(["--flat-playlist", "--playlist-end", "20", url], timeout=120)
        shorts = [v["id"] for v in flat if v.get("id") and 0 < (v.get("duration") or 999) <= 90]
        for vid in shorts[:per_query]:
            ids.setdefault(vid, q)
    if not ids:
        return []
    full = _ytdlp_json(["--skip-download", *[f"https://www.youtube.com/watch?v={i}" for i in ids]], timeout=900)
    return score_videos(full, ids, max_age_days, on or dt.date.today())


def _graph(path: str, params: dict[str, Any], cfg: dict[str, Any], tok: dict[str, str]) -> dict[str, Any]:
    r = requests.get(f"https://graph.facebook.com/{cfg['instagram']['graph_version']}/{path}",
                     params={**params, "access_token": tok["ig_token"]}, timeout=TIMEOUT)
    if r.status_code != 200:
        raise RuntimeError(redact(f"graph {path}: {r.status_code} {r.text[:300]}"))
    return r.json()


def instagram_watchlist(cfg: dict[str, Any], tok: dict[str, str]) -> list[dict[str, Any]]:
    out = []
    fields = "media.limit(15){caption,like_count,comments_count,media_product_type,permalink,timestamp}"
    for user in cfg["research"]["instagram_watchlist"]:
        try:
            bd = _graph(tok["ig_user_id"], {"fields": f"business_discovery.username({user}){{followers_count,{fields}}}"},
                        cfg, tok)["business_discovery"]
        except Exception as exc:
            log.warning("watchlist %s skipped: %s", user, exc)
            continue
        for m in bd.get("media", {}).get("data", []):
            out.append({"source": "instagram", "account": user, "type": m.get("media_product_type"),
                        "caption": _short(m.get("caption")), "likes": m.get("like_count"), "comments": m.get("comments_count"),
                        "url": m.get("permalink"), "date": (m.get("timestamp") or "")[:10]})
    return outlier_scores(out, "likes", group="account")


def instagram_hashtags(cfg: dict[str, Any], tok: dict[str, str]) -> list[dict[str, Any]]:
    out = []
    for tag in cfg["research"]["instagram_hashtags"]:
        try:
            hid = _graph("ig_hashtag_search", {"user_id": tok["ig_user_id"], "q": tag}, cfg, tok)["data"][0]["id"]
            media = _graph(f"{hid}/top_media", {"user_id": tok["ig_user_id"], "limit": 25,
                                                "fields": "caption,like_count,comments_count,media_type,permalink"}, cfg, tok)
        except Exception as exc:
            log.warning("hashtag #%s skipped: %s", tag, exc)
            continue
        for m in media.get("data", []):
            out.append({"source": "instagram_hashtag", "hashtag": tag, "type": m.get("media_type"),
                        "caption": _short(m.get("caption")), "likes": m.get("like_count"),
                        "comments": m.get("comments_count"), "url": m.get("permalink")})
    return outlier_scores(out, "likes", group="hashtag")


def gather(cfg: dict[str, Any]) -> dict[str, Any]:
    tok = tokens.current()
    sources: dict[str, Callable[[], list[dict[str, Any]]]] = {
        "youtube": lambda: youtube(cfg["research"]["youtube_queries"]),
    }
    if tok.get("ig_token") and tok.get("ig_user_id"):
        sources["instagram"] = lambda: instagram_watchlist(cfg, tok)
        sources["instagram_hashtag"] = lambda: instagram_hashtags(cfg, tok)
    status, items = {}, []
    for name, fn in sources.items():
        try:
            got = fn()
            items += got
            status[name] = f"ok ({len(got)})"
        except Exception as exc:
            status[name] = f"failed: {redact(exc)[:200]}"
            log.warning("research source %s failed: %s", name, exc)
    items.sort(key=lambda i: i["score"], reverse=True)
    return {"sources": status, "signals": items[: cfg["research"]["max_signals"]],
            "evergreen_ideas": cfg.get("evergreen_ideas", [])}


def main(run_dir: str) -> int:
    rd = Path(run_dir)
    setup_logging(rd)
    data = gather(load_config())
    write_json(rd / "signals.json", data)
    print(json.dumps({"sources": data["sources"], "signals": len(data["signals"])}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
