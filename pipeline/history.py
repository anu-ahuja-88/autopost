"""Post history: what went out, when, and whether a new topic repeats a recent one."""
from __future__ import annotations

import datetime as dt
import re
from typing import Any

from .common import HISTORY, ROOT, read_json, write_json

POSTED = ROOT / "POSTED.md"

STOP = {"a", "an", "the", "for", "with", "to", "of", "and", "in", "on", "one", "your", "you", "how", "claude", "each", "ai"}
SIMILAR = 0.6


def load() -> list[dict[str, Any]]:
    return read_json(HISTORY, [])


def save(records: list[dict[str, Any]]) -> None:
    write_json(HISTORY, records)
    POSTED.write_text(posted_list(records), encoding="utf-8")


def posted_list(records: list[dict[str, Any]]) -> str:
    """Every published post, newest first, as a Markdown table people can read (history.json stays the source)."""
    rows = [f"| {r['date']} | {r.get('template', '')} | {r.get('topic', '')} | `{r.get('topic_key', '')}` | "
            f"{r.get('ig_url') or ''} |" for r in reversed(records) if r.get("published")]
    head = ["# Everything AlchemistAI autopost has published", "",
            "Generated from history.json on every save. Topic keys here are never reused.", "",
            "| Date | Template | Topic | Key | Instagram |", "|---|---|---|---|---|"]
    return "\n".join([*head, *rows]) + "\n"


def append(record: dict[str, Any]) -> list[dict[str, Any]]:
    records = [*load(), record]
    save(records)
    return records


def update(record_id: str, **fields: Any) -> None:
    save([{**r, **fields} if r.get("id") == record_id else r for r in load()])


def _tokens(topic: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", topic.lower()) if w not in STOP and not w.isdigit()}


def similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    return len(ta & tb) / len(ta | tb) if ta and tb else 0.0


def find_repeat(topic: str, topic_key: str, records: list[dict[str, Any]], days: int,
                on: dt.date | None = None) -> dict[str, Any] | None:
    """The most recent post within `days` (0 = ever) that shares the topic key or is too similar, else None."""
    on = on or dt.date.today()
    for r in reversed(records):
        if not r.get("published"):
            continue
        age = (on - dt.date.fromisoformat(r["date"])).days
        if days > 0 and age > days:
            continue
        if r.get("topic_key") == topic_key or similarity(topic, r.get("topic", "")) >= SIMILAR:
            return r
    return None


def recent_tracks(records: list[dict[str, Any]], n: int) -> list[str]:
    return [r["music"] for r in records if r.get("published") and r.get("music")][-n:]
