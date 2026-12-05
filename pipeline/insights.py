"""Pull Instagram stats for our posts at 1, 3 and 7 days old, and summarise what's working into performance.json.

    python -m pipeline.insights
"""
from __future__ import annotations

import datetime as dt
import json
import logging
import statistics
import sys
from typing import Any

import requests

from . import history, tokens
from .common import PERFORMANCE, load_config, write_json

log = logging.getLogger("autopost")
CHECKPOINTS = (1, 3, 7)
METRICS = ["views", "reach", "saved", "shares", "likes", "comments", "total_interactions", "ig_reels_avg_watch_time"]
FALLBACK_METRICS = ["reach", "saved", "shares", "likes", "comments"]


def fetch(media_id: str, cfg: dict[str, Any], tok: dict[str, str]) -> dict[str, float]:
    url = f"https://graph.facebook.com/{cfg['instagram']['graph_version']}/{media_id}/insights"
    for metrics in (METRICS, FALLBACK_METRICS):
        r = requests.get(url, params={"metric": ",".join(metrics), "access_token": tok["ig_token"]}, timeout=30)
        if r.status_code == 200:
            return {m["name"]: (m.get("values") or [{}])[0].get("value", 0) for m in r.json().get("data", [])}
        log.warning("insights %s with %s: %s", media_id, metrics[0], r.text[:200])
    raise RuntimeError(f"insights failed for {media_id}")


def due(record: dict[str, Any], on: dt.date) -> list[str]:
    if not record.get("ig_media_id"):
        return []
    age = (on - dt.date.fromisoformat(record["date"])).days
    have = record.get("stats", {})
    return [f"d{c}" for c in CHECKPOINTS if age >= c and f"d{c}" not in have]


def summarise(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Per-template median views at day 3 (or latest), best and worst topics, and suggested template weights."""
    rows = []
    for r in records:
        stats = r.get("stats", {})
        snap = stats.get("d3") or stats.get("d1") or stats.get("d7")
        if snap and r.get("published"):
            rows.append({"date": r["date"], "template": r["template"], "topic": r["topic"],
                         "views": snap.get("views") or snap.get("reach", 0), "saved": snap.get("saved", 0),
                         "shares": snap.get("shares", 0), "watch_ms": snap.get("ig_reels_avg_watch_time")})
    by_t: dict[str, list[float]] = {}
    for row in rows:
        by_t.setdefault(row["template"], []).append(float(row["views"]))
    med = {t: statistics.median(v) for t, v in by_t.items()}
    overall = statistics.median([float(r["views"]) for r in rows]) if rows else 0
    weights = {t: round(max(0.5, min(2.0, m / overall)), 2) for t, m in med.items()} if overall else {}
    ranked = sorted(rows, key=lambda r: r["views"], reverse=True)
    return {"posts_with_stats": len(rows), "median_views_by_template": med, "suggested_weights": weights,
            "best": ranked[:5], "worst": ranked[-3:] if len(ranked) > 5 else []}


def update(on: dt.date | None = None) -> dict[str, Any]:
    on = on or dt.date.today()
    cfg, tok = load_config(), tokens.current()
    records = history.load()
    fetched = 0
    if tok.get("ig_token"):
        for r in records:
            for cp in due(r, on):
                try:
                    r.setdefault("stats", {})[cp] = fetch(r["ig_media_id"], cfg, tok)
                    fetched += 1
                except Exception as exc:
                    log.warning("insights skipped for %s: %s", r["date"], exc)
                    break
        history.save(records)
    perf = summarise(records)
    write_json(PERFORMANCE, perf)
    return {"fetched": fetched, **{k: perf[k] for k in ("posts_with_stats", "suggested_weights")}}


if __name__ == "__main__":
    print(json.dumps(update()))
    sys.exit(0)
