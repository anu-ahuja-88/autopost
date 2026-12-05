"""AlchemistAI autopost CLI. The /autopost skill drives these; each prints one JSON object.

    python -m pipeline prepare [--day YYYY-MM-DD]   pause check, tokens, insights, research -> runs/<day>/context.json
    python -m pipeline produce <runDir>             validate spec -> render -> music -> automated QA
    python -m pipeline publish <runDir>             needs qa.json ok + review.json ok; posts to IG + TikTok, logs, emails
    python -m pipeline stock <runDir>               keep a finished video in backlog/ instead of posting it
    python -m pipeline backlog                      list spare videos;  backlog-post: publish the oldest one today
    python -m pipeline pause | resume | status
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import shutil
import sys
from pathlib import Path
from typing import Any

from . import history, ideas, insights, music, notify, publish_ig, publish_tiktok, qa, render, research, spec, tokens
from .common import (BACKLOG, PAUSED, PERFORMANCE, RUNS, close_log_files, inside, load_config, read_json, redact, run_dir_for,
                     setup_logging, today, valid_day, write_json)
from .lint import check_caption, check_text


def out(obj: dict[str, Any], code: int = 0) -> int:
    print(json.dumps(obj, indent=2, ensure_ascii=False))
    return code


def backlog_items() -> list[Path]:
    return sorted(p for p in BACKLOG.iterdir() if p.is_dir() and not p.name.startswith("_") and (p / "final.mp4").exists()) \
        if BACKLOG.exists() else []


def records_with_backlog() -> list[dict[str, Any]]:
    """History plus spare videos, so a new idea can't duplicate one already sitting in the backlog."""
    spares = []
    for p in backlog_items():
        s = read_json(p / "spec.json", {})
        spares.append({"date": today(), "template": s.get("template", "?"), "topic": s.get("topic", ""),
                       "topic_key": s.get("topic_key"), "published": True, "spare": True})
    return [*history.load(), *spares]


def posted_today(day: str) -> dict[str, Any] | None:
    """A post (or an interrupted attempt, status 'publishing') already made today. Interrupted attempts block
    further posts until a human checks Instagram/TikTok, because the post may have gone out."""
    return next((r for r in history.load() if r.get("date") == day and (r.get("published") or r.get("status") == "publishing")), None)


def cmd_prepare(day: str) -> int:
    if PAUSED.exists():
        return out({"ok": False, "stop": "paused", "detail": PAUSED.read_text(encoding="utf-8").strip()}, 3)
    if (done := posted_today(day)):
        return out({"ok": False, "stop": "already posted today", "topic": done["topic"]}, 3)
    rd = run_dir_for(day)
    setup_logging(rd)
    cfg = load_config()
    tok_status = tokens.refresh()
    ins = insights.update()
    sig = research.gather(cfg)
    write_json(rd / "signals.json", sig)
    icfg = cfg["ideas"]
    new_ideas = ideas.merge_signals(sig["signals"], icfg["min_score"], icfg["max_new_per_day"], dt.date.fromisoformat(day))
    perf = read_json(PERFORMANCE, {})
    weights = {t: round(w * perf.get("suggested_weights", {}).get(t, 1.0), 2) for t, w in cfg["templates"]["weights"].items()}
    # Every topic ever posted or stocked: repeats are never allowed (rules.no_repeat_days = 0).
    recent = [{"date": r["date"], "template": r.get("template"), "topic": r.get("topic"), "topic_key": r.get("topic_key"),
               "theme": r.get("theme"),
               **({"spare": True} if r.get("spare") else {})} for r in records_with_backlog() if r.get("published")]
    ctx = {"run_dir": str(rd), "day": day, "tokens": tok_status, "insights": ins, "research": sig["sources"],
           "template_weights": weights, "recent_topics": recent,
           "idea_bank": {"new_today": new_ideas, "open": ideas.open_ideas(icfg["show"]),
                         "webscan_due": ideas.webscan_due(dt.date.fromisoformat(day), icfg["webscan_every_days"])}, "backlog": len(backlog_items()),
           "performance": {k: perf.get(k) for k in ("median_views_by_template", "best", "worst")}}
    write_json(rd / "context.json", ctx)
    return out({"ok": True, **ctx})


def cmd_produce(run_dir: Path) -> int:
    setup_logging(run_dir)
    cfg = load_config()
    s = read_json(run_dir / "spec.json")
    if s is None:
        return out({"ok": False, "stage": "spec", "problems": ["spec.json not found"]}, 1)
    problems = spec.validate(s, cfg, records_with_backlog())
    if problems:
        return out({"ok": False, "stage": "spec", "problems": problems}, 1)
    for stage, fn in (("render", lambda: render.render(run_dir)), ("music", lambda: music.mix(run_dir, cfg))):
        try:
            fn()
        except Exception as exc:
            return out({"ok": False, "stage": stage, "error": redact(exc)[-3000:]}, 1)
    result = qa.qa(run_dir, cfg)
    write_json(run_dir / "qa.json", result)
    return out({"stage": "qa", **result}, 0 if result["ok"] else 1)


def _ready(folder: Path, rules: dict[str, Any]) -> list[str]:
    """Final gate: QA and review passed, nothing changed since QA, and the caption still passes the rules."""
    if not (folder / "final.mp4").exists() or not (folder / "spec.json").exists():
        return ["final.mp4 or spec.json missing"]
    qa_result = read_json(folder / "qa.json", {})
    problems = []
    if not qa_result.get("ok"):
        problems.append("automated QA has not passed")
    elif qa_result.get("fingerprint") != qa.fingerprint(folder):
        problems.append("spec.json or final.mp4 changed after QA; run produce again")
    if not read_json(folder / "review.json", {}).get("ok"):
        problems.append("visual review (review.json) has not passed")
    s = read_json(folder / "spec.json")
    problems += check_caption(s["caption"], rules) + check_text(s["topic"], rules, "topic")
    return problems


def _email(day: str, s: dict[str, Any], rec: dict[str, Any], cfg: dict[str, Any]) -> None:
    ok = rec["published"]
    if rec.get("ig_mode") == "manual":
        ig = ("post it yourself: save the attached final.mp4, post it as a Reel in the Instagram app, add a trending sound "
              f"(keep the original audio low), set the cover around {rec.get('cover_ms', 2000) / 1000:.1f}s, paste the caption below.")
    else:
        ig = rec.get("ig_url") or rec.get("ig_error", "not set up")
    lines = [f"Topic: {s['topic']} ({s['template']})", f"Instagram: {ig}"]
    if rec.get("tiktok_mode") == "inbox":
        lines.append("TikTok: draft is in your TikTok inbox. Open TikTok, tap the notification, paste the caption below, Post.")
    elif rec.get("tiktok_publish_id"):
        lines.append("TikTok: posted.")
    else:
        lines.append(f"TikTok: {rec.get('tiktok_error', 'not set up')}")
    lines += ["", "Caption:", s["caption"], "", f"Music: {rec.get('music_title', '?')} (CC0)", "",
              "Pause tomorrow's post: create an empty file named PAUSED in Projects/alchemist-ai/autopost/"]
    attach = [Path(rec["run"]) / "final.mp4"] if rec.get("ig_mode") == "manual" else []
    notify.send(f"AlchemistAI {'posted' if ok else 'FAILED to post'} {day}: {s['topic']}", "\n".join(lines), cfg,
                attachments=attach)


def cover_ms(folder: Path, s: dict[str, Any]) -> int:
    """The moment to use as the reel's cover: content fully on screen (frame 0 is mid fade-in, so it looks empty)."""
    if s["template"] == "listreel":
        return round((0.8 + s["listreel"].get("step", 1.5) * 0.75) * 1000)  # intro, then the first item has settled
    segs = read_json(folder / "timing.json")["segments"]
    if s["template"] == "story":  # the hook scene, once its payoff has popped in
        return round(max(segs[0]["start"] + (segs[0]["end"] - segs[0]["start"]) * 0.8, 0.9) * 1000)
    title = next(seg for seg in segs if seg["id"] == "title")
    return round(max(title["end"] - 0.3, 0.9) * 1000)  # the title card, after its 0.5 s rise-in


def cmd_publish(folder: Path, day: str) -> int:
    setup_logging(folder)
    cfg = load_config()
    if PAUSED.exists():
        return out({"ok": False, "stop": "paused"}, 3)
    if day != today():
        return out({"ok": False, "problems": [f"publish only runs for today ({today()}), not {day}"]}, 1)
    if (done := posted_today(day)):
        return out({"ok": False, "stop": "already posted today", "topic": done["topic"], "status": done.get("status")}, 3)
    if (problems := _ready(folder, cfg["rules"])):
        return out({"ok": False, "problems": problems}, 1)
    s = read_json(folder / "spec.json")
    mus = read_json(folder / "music.json", {})
    video = folder / "final.mp4"
    cover = cover_ms(folder, s)
    rec: dict[str, Any] = {"id": f"{day}-{s['topic_key']}-{dt.datetime.now():%H%M%S}", "date": day, "run": str(folder),
                           "template": s["template"], "topic": s["topic"], "topic_key": s["topic_key"],
                           "theme": s[s["template"]].get("theme"), "cover_ms": cover,
                           "caption": s["caption"], "music": mus.get("file"), "music_title": mus.get("title"),
                           "published": False, "status": "publishing"}
    history.append(rec)  # provisional: if we die mid-post, the next run won't post again blindly
    tok = tokens.current()
    ig_manual = cfg["instagram"].get("mode", "api") == "manual"
    if ig_manual:  # Anu posts in the Instagram app (trending audio, in-app reach); the email carries the video
        rec["ig_mode"] = "manual"
    elif tok.get("ig_token"):
        try:
            rec.update(publish_ig.publish(video, s["caption"], cfg, cover_ms=cover))
        except Exception as exc:
            rec["ig_error"] = redact(exc)[:500]
    if tok.get("tiktok_access_token"):
        try:
            rec.update(publish_tiktok.publish(video, s["caption"], cfg, cover_ms=cover))
        except Exception as exc:
            rec["tiktok_error"] = redact(exc)[:500]
    rec["published"] = bool(rec.get("ig_media_id") or rec.get("tiktok_publish_id") or ig_manual)
    rec["status"] = "published" if rec["published"] else "failed"
    history.update(rec["id"], **rec)
    if rec["published"] and (idea_id := s.get("source", {}).get("idea_id")):
        ideas.mark_used(idea_id, s["topic_key"], dt.date.fromisoformat(day))
    _email(day, s, rec, cfg)
    return out({"ok": rec["published"], **{k: v for k, v in rec.items() if k != "caption"}}, 0 if rec["published"] else 1)


def cmd_stock(folder: Path) -> int:
    if (problems := _ready(folder, load_config()["rules"])):
        return out({"ok": False, "problems": problems}, 1)
    s = read_json(folder / "spec.json")
    dest = BACKLOG / f"{folder.name}-{s['topic_key']}"
    dest.mkdir(parents=True, exist_ok=True)
    for name in ("final.mp4", "spec.json", "music.json", "qa.json", "review.json"):
        if (folder / name).exists():
            shutil.copy2(folder / name, dest / name)
    if (folder / "frames").exists():
        shutil.copytree(folder / "frames", dest / "frames", dirs_exist_ok=True)
    return out({"ok": True, "stocked": str(dest), "backlog": len(backlog_items())})


def cmd_backlog_post(day: str) -> int:
    recs = history.load()
    days = load_config()["rules"]["no_repeat_days"]
    for item in backlog_items():
        s = read_json(item / "spec.json")
        if history.find_repeat(s["topic"], s["topic_key"], recs, days, dt.date.fromisoformat(day)):
            continue
        code = cmd_publish(item, day)
        if code == 0:
            close_log_files()
            used = BACKLOG / "_used"
            used.mkdir(exist_ok=True)
            shutil.move(str(item), str(used / item.name))
        return code
    notify.send(f"AlchemistAI skipped {day}", "Today's video failed QA and the backlog has nothing usable. Nothing was posted.")
    return out({"ok": False, "stop": "backlog empty"}, 1)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="python -m pipeline")
    ap.add_argument("cmd", choices=["prepare", "produce", "publish", "stock", "backlog", "backlog-post", "pause", "resume", "status"])
    ap.add_argument("folder", nargs="?")
    ap.add_argument("--day", type=valid_day, default=today())
    ap.add_argument("--reason", default="paused by hand")
    a = ap.parse_args(argv)
    if a.cmd in ("produce", "publish", "stock") and not a.folder:
        ap.error(f"{a.cmd} needs a run folder")
    try:
        folder = inside(Path(a.folder), RUNS, BACKLOG) if a.folder else None
    except ValueError as exc:
        ap.error(str(exc))
    if a.cmd == "prepare":
        return cmd_prepare(a.day)
    if a.cmd == "produce":
        return cmd_produce(folder)
    if a.cmd == "publish":
        return cmd_publish(folder, a.day)
    if a.cmd == "stock":
        return cmd_stock(folder)
    if a.cmd == "backlog":
        return out({"backlog": [{"folder": p.name, "topic": read_json(p / "spec.json", {}).get("topic")} for p in backlog_items()]})
    if a.cmd == "backlog-post":
        return cmd_backlog_post(a.day)
    if a.cmd == "pause":
        PAUSED.write_text(a.reason, encoding="utf-8")
        return out({"ok": True, "paused": True})
    if a.cmd == "resume":
        PAUSED.unlink(missing_ok=True)
        return out({"ok": True, "paused": False})
    recs = history.load()
    return out({"paused": PAUSED.exists(), "tokens": {k: bool(v) for k, v in tokens.current().items() if k.endswith("token")},
                "posts": len([r for r in recs if r.get("published")]), "last": recs[-1] if recs else None,
                "backlog": len(backlog_items())})


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
