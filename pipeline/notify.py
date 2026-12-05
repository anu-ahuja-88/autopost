"""Email Anu (and anyone in config notify.to) what happened today. Reuses the /gn Gmail app password.

    python -m pipeline.notify <subject> <body-file>
"""
from __future__ import annotations

import logging
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path
from typing import Any, Sequence

from dotenv import dotenv_values

from .common import ROOT, load_config

log = logging.getLogger("autopost")


def _creds(cfg: dict[str, Any]) -> tuple[str, str]:
    env = dotenv_values((ROOT / cfg["notify"]["env_file"]).resolve())
    user, pw = env.get("GMAIL_USER"), env.get("GMAIL_APP_PASSWORD")
    if not user or not pw:
        raise RuntimeError("GMAIL_USER / GMAIL_APP_PASSWORD not found in notify.env_file")
    return user, pw


MAX_ATTACH_BYTES = 20 * 1024 * 1024  # Gmail's limit is 25 MB including encoding overhead


def send(subject: str, body: str, cfg: dict[str, Any] | None = None, attachments: Sequence[Path] = ()) -> bool:
    cfg = cfg or load_config()
    if not cfg["notify"].get("enabled"):
        return False
    try:
        user, pw = _creds(cfg)
        msg = EmailMessage()
        msg["Subject"], msg["From"] = subject, f"AlchemistAI autopost <{user}>"
        msg["To"] = ", ".join([user, *cfg["notify"].get("to", [])])
        msg.set_content(body)
        for f in attachments:
            if f.exists() and f.stat().st_size <= MAX_ATTACH_BYTES:
                msg.add_attachment(f.read_bytes(), maintype="video" if f.suffix == ".mp4" else "application",
                                   subtype="mp4" if f.suffix == ".mp4" else "octet-stream", filename=f.name)
            else:
                log.warning("not attaching %s (missing or over %d MB)", f.name, MAX_ATTACH_BYTES // 2**20)
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=180 if attachments else 30) as s:  # a 6 MB video takes ~50 s
            s.login(user, pw)
            s.send_message(msg)
        return True
    except Exception as exc:  # a failed email must never fail the post
        log.warning("notify failed: %s", exc)
        return False


if __name__ == "__main__":
    ok = send(sys.argv[1], Path(sys.argv[2]).read_text(encoding="utf-8"))
    print("sent" if ok else "not sent")
    sys.exit(0 if ok else 1)
