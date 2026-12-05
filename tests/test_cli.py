import json
import datetime as dt

import pytest

import pipeline.__main__ as cli
from pipeline import ideas, common, history


@pytest.fixture()
def sandbox(tmp_path, monkeypatch):
    """Point every state file at a temp folder and stub the network-facing steps."""
    monkeypatch.setattr(history, "HISTORY", tmp_path / "history.json")
    monkeypatch.setattr(history, "POSTED", tmp_path / "POSTED.md")
    monkeypatch.setattr(cli, "BACKLOG", tmp_path / "backlog")
    monkeypatch.setattr(cli, "PAUSED", tmp_path / "PAUSED")
    monkeypatch.setattr(cli, "PERFORMANCE", tmp_path / "performance.json")
    monkeypatch.setattr(cli, "run_dir_for", lambda day=None: tmp_path / "runs" / (day or "d"))
    monkeypatch.setattr(cli.tokens, "refresh", lambda: {"instagram": "not set up", "tiktok": "not set up"})
    monkeypatch.setattr(cli.insights, "update", lambda: {"fetched": 0})
    monkeypatch.setattr(cli.research, "gather", lambda cfg: {"sources": {"youtube": "ok (0)"}, "signals": [], "evergreen_ideas": []})
    monkeypatch.setattr(cli.notify, "send", lambda *a, **k: True)
    monkeypatch.setattr(cli, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(cli, "today", lambda: "2026-12-10")
    cfg = common.load_config()
    cfg["instagram"]["mode"] = "api"  # tests exercise the API path unless they switch to manual themselves
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    return tmp_path


def make_ready(folder, spec):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "final.mp4").write_bytes(b"x")
    common.write_json(folder / "spec.json", spec)
    common.write_json(folder / "qa.json", {"ok": True, "fingerprint": cli.qa.fingerprint(folder)})
    common.write_json(folder / "review.json", {"ok": True})
    common.write_json(folder / "music.json", {"file": "t.mp3", "title": "T"})
    return folder


def test_prepare_writes_context(sandbox, capsys):
    assert cli.main(["prepare", "--day", "2026-12-10"]) == 0
    ctx = json.loads((sandbox / "runs" / "2026-12-10" / "context.json").read_text(encoding="utf-8"))
    assert ctx["template_weights"] == common.load_config()["templates"]["weights"]
    assert json.loads(capsys.readouterr().out)["ok"] is True


def test_prepare_respects_pause_and_daily_limit(sandbox):
    cli.main(["pause", "--reason", "holiday"])
    assert cli.main(["prepare", "--day", "2026-12-10"]) == 3
    cli.main(["resume"])
    history.append({"date": "2026-12-10", "topic": "x", "template": "listreel", "published": True})
    assert cli.main(["prepare", "--day", "2026-12-10"]) == 3


def test_publish_requires_review(sandbox, listreel_spec):
    folder = make_ready(sandbox / "runs" / "r1", listreel_spec)
    (folder / "review.json").unlink()
    assert cli.main(["publish", str(folder), "--day", "2026-12-10"]) == 1


def test_publish_success_records_history(sandbox, listreel_spec, monkeypatch):
    folder = make_ready(sandbox / "runs" / "r1", listreel_spec)
    monkeypatch.setattr(cli.tokens, "current", lambda: {"ig_token": "T", "tiktok_access_token": "A"})
    monkeypatch.setattr(cli.publish_ig, "publish", lambda v, c, cfg, **k: {"ig_media_id": "M", "ig_url": "u"})
    monkeypatch.setattr(cli.publish_tiktok, "publish", lambda v, c, cfg, **k: {"tiktok_publish_id": "P", "tiktok_mode": "inbox"})
    assert cli.main(["publish", str(folder), "--day", "2026-12-10"]) == 0
    rec = history.load()[-1]
    assert rec["published"] and rec["ig_media_id"] == "M" and rec["music"] == "t.mp3"
    assert cli.main(["publish", str(folder), "--day", "2026-12-10"]) == 3  # once a day


def test_prepare_fills_idea_bank_and_context(sandbox, monkeypatch):
    sig = [{"source": "instagram", "account": "a", "caption": "strong reel", "url": "https://x/1", "score": 4.0},
           {"source": "instagram", "account": "a", "caption": "weak reel", "url": "https://x/2", "score": 1.0}]
    monkeypatch.setattr(cli.research, "gather", lambda cfg: {"sources": {}, "signals": sig, "evergreen_ideas": []})
    assert cli.main(["prepare", "--day", "2026-12-10"]) == 0
    ctx = json.loads((sandbox / "runs" / "2026-12-10" / "context.json").read_text(encoding="utf-8"))
    assert ctx["idea_bank"]["new_today"] == 1
    assert [i["url"] for i in ctx["idea_bank"]["open"]] == ["https://x/1"]
    assert ctx["idea_bank"]["webscan_due"] is True


def test_publish_marks_bank_idea_used(sandbox, listreel_spec, monkeypatch):
    idea = ideas.add("a shared reel", "shared", url="https://x/9")
    listreel_spec["source"] = {"type": "bank", "why": "Anu shared it", "idea_id": idea["id"]}
    folder = make_ready(sandbox / "runs" / "r1", listreel_spec)
    monkeypatch.setattr(cli.tokens, "current", lambda: {"ig_token": "T"})
    monkeypatch.setattr(cli.publish_ig, "publish", lambda v, c, cfg, **k: {"ig_media_id": "M", "ig_url": "u"})
    monkeypatch.setattr(cli.publish_tiktok, "publish", lambda v, c, cfg, **k: {"tiktok_publish_id": "P", "tiktok_mode": "inbox"})
    assert cli.main(["publish", str(folder), "--day", "2026-12-10"]) == 0
    assert ideas.open_ideas(10) == []
    assert ideas.load()["ideas"][0]["used_key"] == listreel_spec["topic_key"]


def test_publish_partial_failure_still_logged(sandbox, listreel_spec, monkeypatch):
    folder = make_ready(sandbox / "runs" / "r1", listreel_spec)
    monkeypatch.setattr(cli.tokens, "current", lambda: {"ig_token": "T"})

    def boom(*a, **k):
        raise RuntimeError("graph down")

    monkeypatch.setattr(cli.publish_ig, "publish", boom)
    assert cli.main(["publish", str(folder), "--day", "2026-12-10"]) == 1
    rec = history.load()[-1]
    assert rec["published"] is False and "graph down" in rec["ig_error"]


def test_stock_and_backlog_post(sandbox, listreel_spec, monkeypatch):
    folder = make_ready(sandbox / "runs" / "2026-12-11", listreel_spec)
    assert cli.main(["stock", str(folder)]) == 0
    assert len(cli.backlog_items()) == 1
    # a spare counts as a recent topic, so the same idea can't be made again
    assert any(r.get("spare") for r in cli.records_with_backlog())
    monkeypatch.setattr(cli.tokens, "current", lambda: {"ig_token": "T"})
    monkeypatch.setattr(cli.publish_ig, "publish", lambda v, c, cfg, **k: {"ig_media_id": "M", "ig_url": "u"})
    assert cli.main(["backlog-post", "--day", "2026-12-10"]) == 0
    assert cli.backlog_items() == [] and (sandbox / "backlog" / "_used").exists()


def test_backlog_post_empty(sandbox):
    assert cli.main(["backlog-post", "--day", "2026-12-10"]) == 1


def test_produce_rejects_bad_spec(sandbox, listreel_spec):
    folder = sandbox / "runs" / "r2"
    listreel_spec["caption"] = "Comment LOGO — now"
    common.write_json(folder / "spec.json", listreel_spec)
    assert cli.main(["produce", str(folder)]) == 1


def test_produce_runs_stages(sandbox, listreel_spec, monkeypatch):
    folder = sandbox / "runs" / "r3"
    common.write_json(folder / "spec.json", listreel_spec)
    calls = []
    monkeypatch.setattr(cli.render, "render", lambda rd: calls.append("render"))
    monkeypatch.setattr(cli.music, "mix", lambda rd, cfg: calls.append("music"))
    monkeypatch.setattr(cli.qa, "qa", lambda rd, cfg: {"ok": True, "problems": [], "frames": []})
    assert cli.main(["produce", str(folder)]) == 0
    assert calls == ["render", "music"]

    def fail(rd):
        raise RuntimeError("check failed")

    monkeypatch.setattr(cli.render, "render", fail)
    assert cli.main(["produce", str(folder)]) == 1


def test_status_and_backlog_listing(sandbox, capsys):
    assert cli.main(["status"]) == 0
    assert json.loads(capsys.readouterr().out)["paused"] is False
    assert cli.main(["backlog"]) == 0


def test_find_repeat_ignores_other_days():
    recs = [{"date": "2026-12-01", "topic": "a b c", "topic_key": "k", "published": True}]
    assert history.find_repeat("x y z", "k", recs, 7, dt.date(2026, 12, 5))
    assert history.find_repeat("x y z", "k", recs, 7, dt.date(2026, 12, 20)) is None


def test_publish_refuses_other_days_and_outside_folders(sandbox, listreel_spec, tmp_path):
    folder = make_ready(sandbox / "runs" / "r1", listreel_spec)
    assert cli.main(["publish", str(folder), "--day", "2026-12-11"]) == 1
    with pytest.raises(SystemExit):
        cli.main(["publish", str(tmp_path)])  # not inside runs/ or backlog/
    with pytest.raises(SystemExit):
        cli.main(["prepare", "--day", "../../x"])


def test_publish_blocks_changes_after_qa(sandbox, listreel_spec, monkeypatch):
    folder = make_ready(sandbox / "runs" / "r1", listreel_spec)
    s = json.loads((folder / "spec.json").read_text(encoding="utf-8"))
    s["caption"] = "Made at BNZ"
    common.write_json(folder / "spec.json", s)
    monkeypatch.setattr(cli.tokens, "current", lambda: {"ig_token": "T"})
    assert cli.main(["publish", str(folder), "--day", "2026-12-10"]) == 1
    assert history.load() == []


def test_interrupted_publish_blocks_reposting(sandbox, listreel_spec, monkeypatch):
    folder = make_ready(sandbox / "runs" / "r1", listreel_spec)
    monkeypatch.setattr(cli.tokens, "current", lambda: {"ig_token": "T"})

    def die(*a, **k):
        raise KeyboardInterrupt  # e.g. the task was killed mid-upload

    monkeypatch.setattr(cli.publish_ig, "publish", die)
    with pytest.raises(KeyboardInterrupt):
        cli.main(["publish", str(folder), "--day", "2026-12-10"])
    assert history.load()[-1]["status"] == "publishing"
    assert cli.main(["publish", str(folder), "--day", "2026-12-10"]) == 3


def test_cover_ms_listreel_waits_for_first_item(listreel_spec, tmp_path):
    listreel_spec["listreel"]["step"] = 1.6
    assert cli.cover_ms(tmp_path, listreel_spec) == 2000  # 0.8 s intro + 0.75 of the first item's step


def test_cover_ms_howto_uses_title_card(tmp_path):
    common.write_json(tmp_path / "timing.json", {"segments": [{"id": "title", "start": 0, "end": 3.1}]})
    assert cli.cover_ms(tmp_path, {"template": "howto"}) == 2800
    common.write_json(tmp_path / "timing.json", {"segments": [{"id": "title", "start": 0, "end": 0.6}]})
    assert cli.cover_ms(tmp_path, {"template": "howto"}) == 900  # never before the title has faded in


def test_cover_ms_story_uses_hook_payoff(tmp_path):
    common.write_json(tmp_path / "timing.json", {"segments": [{"id": "s0", "start": 0, "end": 2.0}]})
    assert cli.cover_ms(tmp_path, {"template": "story"}) == 1600


def test_instagram_manual_mode_skips_api_and_emails_video(sandbox, listreel_spec, monkeypatch):
    folder = make_ready(sandbox / "runs" / "r1", listreel_spec)
    cfg = common.load_config()
    cfg["instagram"]["mode"] = "manual"
    monkeypatch.setattr(cli, "load_config", lambda: cfg)
    monkeypatch.setattr(cli.tokens, "current", lambda: {"ig_token": "T", "tiktok_access_token": "A"})
    called = {"ig": False}
    monkeypatch.setattr(cli.publish_ig, "publish", lambda *a, **k: called.update(ig=True) or {"ig_media_id": "M"})
    monkeypatch.setattr(cli.publish_tiktok, "publish", lambda v, c, cfg, **k: {"tiktok_publish_id": "P", "tiktok_mode": "inbox"})
    sent = {}
    monkeypatch.setattr(cli.notify, "send", lambda subj, body, cfg=None, attachments=(): sent.update(body=body, att=list(attachments)) or True)
    assert cli.main(["publish", str(folder), "--day", "2026-12-10"]) == 0
    rec = history.load()[-1]
    assert called["ig"] is False and rec["ig_mode"] == "manual" and rec["published"]
    assert "post it yourself" in sent["body"] and sent["att"][0].name == "final.mp4"
