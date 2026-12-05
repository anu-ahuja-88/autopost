"""The idea bank: every reel idea worth keeping, from research, from Anu, and from the weekly web scan.

    python -m pipeline.ideas list                         open ideas, best first
    python -m pipeline.ideas add <url or text> [--note "why it's good"] [--source shared|webscan]
    python -m pipeline.ideas skip <id>                    drop an idea we won't use
    python -m pipeline.ideas scanned                      record that the weekly web scan is done

Stored in ideas.json as {"last_webscan": "YYYY-MM-DD" | null, "ideas": [...]}. Ideas Anu shares rank first, then
by research score. Publishing a spec whose source.idea_id is set marks that idea used, so it never comes back.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
from typing import Any

from .common import ROOT, read_json, write_json

IDEAS = ROOT / "ideas.json"
SOURCES = ("shared", "webscan", "instagram", "youtube", "evergreen")
RESEARCH_SOURCES = ("instagram", "youtube")


def load() -> dict[str, Any]:
    data = read_json(IDEAS, None) or {}
    return {"last_webscan": data.get("last_webscan"), "ideas": data.get("ideas", [])}


def _save(data: dict[str, Any]) -> None:
    write_json(IDEAS, data)


def _norm_url(url: str) -> str:
    return url.split("?")[0].rstrip("/").lower()


def _norm_title(title: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", title.lower()))


def _find(items: list[dict[str, Any]], title: str, url: str | None) -> dict[str, Any] | None:
    for i in items:
        if url and i.get("url") and _norm_url(i["url"]) == _norm_url(url):
            return i
        if not url and not i.get("url") and _norm_title(i["title"]) == _norm_title(title):
            return i
    return None


def add(title: str, source: str, url: str | None = None, note: str = "", score: float | None = None,
        account: str | None = None, on: dt.date | None = None) -> dict[str, Any]:
    """Add an idea, or return the existing one if it's already in the bank."""
    if source not in SOURCES:
        raise ValueError(f"source must be one of {SOURCES}")
    data = load()
    if (found := _find(data["ideas"], title, url)):
        return found
    rec = {"id": f"i{len(data['ideas']) + 1:04d}", "added": (on or dt.date.today()).isoformat(), "source": source,
           "title": title.strip()[:280], "url": url, "note": note.strip()[:500], "score": score, "account": account,
           "status": "new", "used_on": None, "used_key": None}
    _save({**data, "ideas": [*data["ideas"], rec]})
    return rec


def merge_signals(signals: list[dict[str, Any]], min_score: dict[str, float], limit: int,
                  on: dt.date | None = None) -> int:
    """Copy the strongest research signals into the bank. Returns how many were new."""
    strong = [s for s in signals if s.get("source") in RESEARCH_SOURCES and s.get("url")
              and (s.get("score") or 0) >= min_score.get(s["source"], float("inf"))]
    strong.sort(key=lambda s: s["score"], reverse=True)
    before = len(load()["ideas"])
    for s in strong[:limit]:
        add(s.get("title") or s.get("caption") or s["url"], s["source"], url=s["url"], score=s["score"],
            account=s.get("account") or s.get("channel"), on=on)
    return len(load()["ideas"]) - before


def open_ideas(limit: int) -> list[dict[str, Any]]:
    """Unused ideas: Anu's shared picks first, then the highest research score, then the newest."""
    live = [i for i in load()["ideas"] if i["status"] == "new"]
    live.sort(key=lambda i: (i["source"] != "shared", -(i.get("score") or 0), i["added"]), reverse=False)
    return live[:limit]


def _set(idea_id: str, **fields: Any) -> None:
    data = load()
    _save({**data, "ideas": [{**i, **fields} if i["id"] == idea_id else i for i in data["ideas"]]})


def mark_used(idea_id: str, topic_key: str, on: dt.date | None = None) -> None:
    _set(idea_id, status="used", used_key=topic_key, used_on=(on or dt.date.today()).isoformat())


def skip(idea_id: str) -> None:
    _set(idea_id, status="skipped")


def mark_scanned(on: dt.date | None = None) -> None:
    _save({**load(), "last_webscan": (on or dt.date.today()).isoformat()})


def webscan_due(on: dt.date, every_days: int) -> bool:
    last = load()["last_webscan"]
    return last is None or (on - dt.date.fromisoformat(last)).days >= every_days


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m pipeline.ideas")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    a = sub.add_parser("add")
    a.add_argument("what", help="a reel URL or a plain-text idea")
    a.add_argument("--note", default="")
    a.add_argument("--source", choices=["shared", "webscan"], default="shared")
    s = sub.add_parser("skip")
    s.add_argument("id")
    sub.add_parser("scanned")
    args = ap.parse_args(argv)
    if args.cmd == "list":
        print(json.dumps({"open": open_ideas(50), "last_webscan": load()["last_webscan"]}, ensure_ascii=False, indent=1))
    elif args.cmd == "add":
        is_url = args.what.startswith(("http://", "https://"))
        rec = add(args.note or args.what if is_url else args.what, args.source,
                  url=args.what if is_url else None, note=args.note)
        print(json.dumps({"ok": True, "idea": rec}, ensure_ascii=False))
    elif args.cmd == "skip":
        skip(args.id)
        print(json.dumps({"ok": True, "skipped": args.id}))
    else:
        mark_scanned()
        print(json.dumps({"ok": True, "last_webscan": load()["last_webscan"]}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
