"""Access tokens for Instagram (Meta Graph API) and TikTok. Stored in secrets/tokens.json, never printed.

One-time setup:
    python -m pipeline.tokens setup-ig <short-lived user token from Graph API Explorer>
    python -m pipeline.tokens tiktok-url                 # prints the URL to authorise our TikTok account
    python -m pipeline.tokens setup-tiktok <code>        # the ?code= value TikTok redirects back with
Daily:
    python -m pipeline.tokens refresh                    # checks IG, refreshes TikTok; prints status only

Instagram: the short-lived user token is exchanged for a long-lived one, then for the Facebook Page's token,
which does not expire while the user keeps their role on the Page. TikTok: access tokens last 24 h and are
refreshed from the refresh token (valid 365 days) on every run.
"""
from __future__ import annotations

import json
import secrets as pysecrets
import sys
import time
import urllib.parse
from typing import Any

import requests

from .common import SECRETS, load_config, load_env, read_json, redact, write_json

TOKENS = SECRETS / "tokens.json"
TIKTOK_TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
TIMEOUT = 30


def current() -> dict[str, Any]:
    return read_json(TOKENS, {})


def _save(**fields: Any) -> dict[str, Any]:
    data = {**current(), **fields}
    write_json(TOKENS, data)
    return data


def _graph_url(path: str) -> str:
    return f"https://graph.facebook.com/{load_config()['instagram']['graph_version']}/{path}"


def _get(url: str, params: dict[str, Any]) -> dict[str, Any]:
    r = requests.get(url, params=params, timeout=TIMEOUT)
    body = r.json() if r.headers.get("content-type", "").startswith(("application/json", "text/javascript")) else {}
    if r.status_code != 200:
        msg = body.get("error", {}).get("message", r.text[:200]) if isinstance(body, dict) else r.text[:200]
        raise RuntimeError(f"Graph API {r.status_code}: {msg}")
    return body


def setup_ig(short_token: str) -> dict[str, str]:
    env = load_env()
    for k in ("FB_APP_ID", "FB_APP_SECRET"):
        if not env.get(k):
            raise RuntimeError(f"{k} missing from autopost/.env")
    long_lived = _get(_graph_url("oauth/access_token"), {
        "grant_type": "fb_exchange_token", "client_id": env["FB_APP_ID"], "client_secret": env["FB_APP_SECRET"],
        "fb_exchange_token": short_token})["access_token"]
    pages = _get(_graph_url("me/accounts"), {"fields": "name,access_token,instagram_business_account{id,username}",
                                              "access_token": long_lived}).get("data", [])
    linked = [p for p in pages if p.get("instagram_business_account")]
    want = load_config()["accounts"]["instagram_username"]
    page = next((p for p in linked if p["instagram_business_account"].get("username") == want), linked[0] if linked else None)
    if page is None:
        raise RuntimeError("No Facebook Page with a linked Instagram professional account was found for this login")
    ig = page["instagram_business_account"]
    _save(ig_token=page["access_token"], ig_user_id=ig["id"], ig_username=ig.get("username"), fb_page=page["name"],
          ig_set_at=int(time.time()))
    return {"page": page["name"], "instagram": ig.get("username", ig["id"])}


def check_ig() -> str:
    tok = current()
    if not tok.get("ig_token"):
        return "not set up"
    me = _get(_graph_url(tok["ig_user_id"]), {"fields": "username", "access_token": tok["ig_token"]})
    return f"ok (@{me.get('username')})"


def tiktok_url() -> str:
    env = load_env()
    state = pysecrets.token_urlsafe(16)
    _save(tiktok_state=state)
    q = {"client_key": env["TIKTOK_CLIENT_KEY"], "scope": "user.info.basic,video.upload,video.publish",
         "response_type": "code", "redirect_uri": env["TIKTOK_REDIRECT_URI"], "state": state}
    return "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode(q)


def _tiktok_token(form: dict[str, str]) -> dict[str, Any]:
    env = load_env()
    r = requests.post(TIKTOK_TOKEN_URL, data={"client_key": env["TIKTOK_CLIENT_KEY"],
                                              "client_secret": env["TIKTOK_CLIENT_SECRET"], **form},
                      headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=TIMEOUT)
    body = r.json()
    if r.status_code != 200 or "access_token" not in body:
        raise RuntimeError(f"TikTok token {r.status_code}: {body.get('error_description') or body.get('error')}")
    return _save(tiktok_access_token=body["access_token"], tiktok_refresh_token=body["refresh_token"],
                 tiktok_expires_at=int(time.time()) + int(body.get("expires_in", 86400)), tiktok_open_id=body.get("open_id"),
                 tiktok_scope=body.get("scope"))


def setup_tiktok(code: str) -> str:
    _tiktok_token({"grant_type": "authorization_code", "code": urllib.parse.unquote(code),
                   "redirect_uri": load_env()["TIKTOK_REDIRECT_URI"]})
    return "ok"


def refresh_tiktok() -> str:
    tok = current()
    if not tok.get("tiktok_refresh_token"):
        return "not set up"
    _tiktok_token({"grant_type": "refresh_token", "refresh_token": tok["tiktok_refresh_token"]})
    return "ok (refreshed)"


def refresh() -> dict[str, str]:
    status = {}
    for name, fn in (("instagram", check_ig), ("tiktok", refresh_tiktok)):
        try:
            status[name] = fn()
        except Exception as exc:
            status[name] = f"failed: {redact(exc)[:200]}"
    return status


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "refresh"
    if cmd == "setup-ig":
        print(json.dumps(setup_ig(argv[1])))
    elif cmd == "tiktok-url":
        print(tiktok_url())
    elif cmd == "setup-tiktok":
        print(json.dumps({"tiktok": setup_tiktok(argv[1])}))
    elif cmd == "refresh":
        status = refresh()
        print(json.dumps(status))
        return 0 if not any(v.startswith("failed") for v in status.values()) else 1
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
