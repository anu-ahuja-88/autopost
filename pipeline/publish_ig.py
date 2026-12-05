"""Publish final.mp4 as an Instagram Reel via the Graph API resumable upload (no public hosting needed).

Flow: create a REELS container with upload_type=resumable -> POST the bytes to rupload.facebook.com ->
poll the container until FINISHED -> media_publish -> fetch the permalink.
"""
from __future__ import annotations

import logging
import time
from pathlib import Path
from typing import Any

import requests

from . import tokens

log = logging.getLogger("autopost")
TIMEOUT = 60
POLL_EVERY = 10
POLL_LIMIT = 60  # 10 minutes


class InstagramError(RuntimeError):
    pass


def _check(r: requests.Response, what: str) -> dict[str, Any]:
    try:
        body = r.json()
    except ValueError:
        body = {}
    if r.status_code != 200 or "error" in body:
        msg = body.get("error", {}).get("message") if isinstance(body.get("error"), dict) else body.get("error")
        raise InstagramError(f"{what}: HTTP {r.status_code} {msg or r.text[:300]}")
    return body


def publish(video: Path, caption: str, cfg: dict[str, Any], session: requests.Session | None = None,
            sleep=time.sleep, cover_ms: int | None = None) -> dict[str, str]:
    tok = tokens.current()
    if not tok.get("ig_token") or not tok.get("ig_user_id"):
        raise InstagramError("Instagram is not set up (run: python -m pipeline.tokens setup-ig <token>)")
    s = session or requests.Session()
    graph = f"https://graph.facebook.com/{cfg['instagram']['graph_version']}"
    params: dict[str, Any] = {"media_type": "REELS", "upload_type": "resumable", "caption": caption,
                              "share_to_feed": str(cfg["instagram"].get("share_to_feed", True)).lower(),
                              "access_token": tok["ig_token"]}
    if cfg["rules"].get("ai_label"):
        params["is_ai_generated"] = "true"
    if cover_ms is not None:
        params["thumb_offset"] = str(cover_ms)  # cover frame; without it Instagram uses the (dark) first frame
    container = _check(s.post(f"{graph}/{tok['ig_user_id']}/media", data=params, timeout=TIMEOUT), "create container")
    cid, upload_uri = container["id"], container["uri"]
    log.info("ig container %s", cid)

    data = video.read_bytes()
    _check(s.post(upload_uri, data=data, timeout=600, headers={
        "Authorization": f"OAuth {tok['ig_token']}", "offset": "0", "file_size": str(len(data))}), "upload")

    for _ in range(POLL_LIMIT):
        st = _check(s.get(f"{graph}/{cid}", params={"fields": "status_code,status", "access_token": tok["ig_token"]},
                          timeout=TIMEOUT), "status")
        code = st.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise InstagramError(f"processing {code}: {st.get('status')}")
        sleep(POLL_EVERY)
    else:
        raise InstagramError("processing did not finish within 10 minutes")

    media_id = _check(s.post(f"{graph}/{tok['ig_user_id']}/media_publish",
                             data={"creation_id": cid, "access_token": tok["ig_token"]}, timeout=TIMEOUT), "publish")["id"]
    try:  # the reel is live by now; never lose its id over a failed permalink lookup
        link = _check(s.get(f"{graph}/{media_id}", params={"fields": "permalink", "access_token": tok["ig_token"]},
                            timeout=TIMEOUT), "permalink").get("permalink", "")
    except Exception as exc:
        log.warning("permalink lookup failed for %s: %s", media_id, exc)
        link = ""
    return {"ig_media_id": media_id, "ig_url": link}
