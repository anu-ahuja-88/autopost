"""Send final.mp4 to TikTok via the Content Posting API.

mode "inbox":  the video lands in the TikTok app as a draft notification; someone taps Post (works before audit).
mode "direct": posts publicly with the caption (only once TikTok has audited the app; before that it's private).
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import requests

from . import tokens

log = logging.getLogger("autopost")
API = "https://open.tiktokapis.com/v2/post/publish"
MAX_SINGLE_CHUNK = 64 * 1024 * 1024
TIMEOUT = 60


class TikTokError(RuntimeError):
    pass


def _post(s: requests.Session, url: str, token: str, body: dict[str, Any]) -> dict[str, Any]:
    r = s.post(url, json=body, timeout=TIMEOUT,
               headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"})
    try:
        payload = r.json()
    except ValueError:
        payload = {}
    err = payload.get("error", {})
    if r.status_code != 200 or err.get("code") not in (None, "ok"):
        raise TikTokError(f"{url.rsplit('/publish/', 1)[-1]}: HTTP {r.status_code} {err.get('code')} {err.get('message', r.text[:200])}")
    return payload.get("data", {})


def source_info(size: int) -> dict[str, Any]:
    if size > MAX_SINGLE_CHUNK:
        raise TikTokError(f"video is {size / 1e6:.0f} MB; chunked upload over 64 MB isn't supported here")
    return {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size, "total_chunk_count": 1}


def choose_privacy(options: list[str], wanted: str) -> str:
    if wanted in options:
        return wanted
    if not options:
        raise TikTokError("creator_info returned no privacy options")
    return options[0]


def publish(video: Path, caption: str, cfg: dict[str, Any], session: requests.Session | None = None,
            cover_ms: int | None = None) -> dict[str, str]:
    tok = tokens.current()
    if not tok.get("tiktok_access_token"):
        raise TikTokError("TikTok is not set up (python -m pipeline.tokens tiktok-url, then setup-tiktok <code>)")
    s = session or requests.Session()
    token, mode = tok["tiktok_access_token"], cfg["tiktok"]["mode"]
    data = video.read_bytes()
    if mode == "direct":
        info = _post(s, f"{API}/creator_info/query/", token, {})
        body = {"post_info": {"title": caption[:2200], "privacy_level": choose_privacy(
                    info.get("privacy_level_options", []), cfg["tiktok"]["privacy_level"]),
                    "disable_duet": False, "disable_comment": False, "disable_stitch": False,
                    "is_aigc": bool(cfg["rules"].get("ai_label")),
                    **({"video_cover_timestamp_ms": cover_ms} if cover_ms is not None else {})},
                "source_info": source_info(len(data))}
        init = _post(s, f"{API}/video/init/", token, body)
    else:
        init = _post(s, f"{API}/inbox/video/init/", token, {"source_info": source_info(len(data))})
    r = s.put(init["upload_url"], data=data, timeout=600, headers={
        "Content-Type": "video/mp4", "Content-Length": str(len(data)), "Content-Range": f"bytes 0-{len(data) - 1}/{len(data)}"})
    if r.status_code not in (200, 201):
        raise TikTokError(f"upload: HTTP {r.status_code} {r.text[:200]}")
    log.info("tiktok %s publish_id %s", mode, init["publish_id"])
    return {"tiktok_publish_id": init["publish_id"], "tiktok_mode": mode}
