"""Integration tests on a real (tiny) video with ffmpeg, plus mocked network sources."""
import datetime as dt
import json
import subprocess
from unittest.mock import MagicMock

import pytest

from pipeline import common, history, insights, music, qa, render, research


@pytest.fixture()
def run_dir(tmp_path, monkeypatch, listreel_spec):
    """A run folder holding a 14 s 1080x1920 clip with a tone, like a rendered raw.mp4."""
    monkeypatch.setattr(history, "HISTORY", tmp_path / "history.json")
    rd = tmp_path / "2026-12-20"
    rd.mkdir()
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0x223344:s=1080x1920:r=30:d=14",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=14", "-shortest", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-c:a", "aac", str(rd / "raw.mp4")], check=True)
    common.write_json(rd / "spec.json", listreel_spec)
    return rd


def test_mix_then_qa_on_real_video(run_dir, config):
    info = music.mix(run_dir, config)
    assert info["licence"].startswith("CC0") and (run_dir / "final.mp4").exists()
    result = qa.qa(run_dir, config)
    assert result["ok"], result["problems"]
    assert len(result["frames"]) == qa.FRAMES and 13.5 < result["duration"] < 14.5


def test_qa_flags_missing_final(run_dir, config):
    assert qa.qa(run_dir, config)["problems"] == ["final.mp4 missing"]


def test_mix_needs_audio(run_dir, config):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(run_dir / "raw.mp4"), "-an", "-c:v", "copy",
                    str(run_dir / "silent.mp4")], check=True)
    (run_dir / "silent.mp4").replace(run_dir / "raw.mp4")
    with pytest.raises(RuntimeError, match="no audio"):
        music.mix(run_dir, config)


def test_run_raises_and_times_out(tmp_path):
    with pytest.raises(RuntimeError, match="failed"):
        common.run(["ffprobe", "-v", "error", str(tmp_path / "missing.mp4")])
    assert common.run(["ffprobe", "-v", "error", str(tmp_path / "missing.mp4")], check=False).returncode != 0
    with pytest.raises(RuntimeError, match="timed out"):
        common.run(["python", "-c", "import time; time.sleep(5)"], timeout=1)


def test_scaffold_and_build(monkeypatch, tmp_path, listreel_spec):
    rd = tmp_path / "r"
    rd.mkdir()
    common.write_json(rd / "spec.json", listreel_spec)
    project = render.scaffold(rd)
    assert (project / "assets" / "vendor" / "gsap.min.js").exists() and (project / "hyperframes.json").exists()
    end = render.build(rd, "listreel")  # real node build, no render
    assert 18 < end < 19 and "Style 0" in (project / "index.html").read_text(encoding="utf-8")
    render.scaffold(rd)  # re-scaffold clears old contents without deleting the folder
    assert not (project / "index.html").exists()


def test_render_orchestration(monkeypatch, tmp_path, listreel_spec):
    rd = tmp_path / "r"
    rd.mkdir()
    common.write_json(rd / "spec.json", listreel_spec)
    calls = []
    monkeypatch.setattr(render, "build", lambda r, t: calls.append(("build", t)) or 15.0)
    monkeypatch.setattr(render, "check", lambda p: calls.append(("check",)))
    monkeypatch.setattr(render, "run", lambda cmd, **k: calls.append(("render", cmd[2])))
    assert render.render(rd) == rd / "raw.mp4"
    assert [c[0] for c in calls] == ["build", "check", "render"]
    assert json.loads((rd / "render.json").read_text())["end"] == 15.0


def test_youtube_source(monkeypatch):
    flat = [{"id": "a", "duration": 30}, {"id": "b", "duration": 600}]
    full = [{"id": "a", "upload_date": dt.date.today().strftime("%Y%m%d"), "view_count": 20000,
             "channel_follower_count": 2000, "title": "t"}]
    calls = iter([flat, full])
    monkeypatch.setattr(research, "_ytdlp_json", lambda args, timeout: next(calls))
    got = research.youtube(["q"])
    assert len(got) == 1 and got[0]["score"] == 10.0


def test_instagram_sources_and_gather(monkeypatch, config):
    tok = {"ig_token": "T", "ig_user_id": "U"}

    def graph(path, params, cfg, t):
        if path == "U" and "business_discovery" in params["fields"]:
            return {"business_discovery": {"media": {"data": [
                {"caption": "a", "like_count": 100, "permalink": "p1"}, {"caption": "b", "like_count": 900, "permalink": "p2"}]}}}
        if path == "ig_hashtag_search":
            return {"data": [{"id": "H"}]}
        return {"data": [{"caption": "h", "like_count": 50, "permalink": "p3"}]}

    monkeypatch.setattr(research, "_graph", graph)
    assert max(i["score"] for i in research.instagram_watchlist(config, tok)) == 1.8
    config["research"]["instagram_hashtags"] = ["claudeai"]  # live config has hashtags off until Meta review
    assert research.instagram_hashtags(config, tok)[0]["hashtag"] == "claudeai"
    monkeypatch.setattr(research.tokens, "current", lambda: tok)
    monkeypatch.setattr(research, "youtube", lambda q: (_ for _ in ()).throw(RuntimeError("yt down")))
    out = research.gather(config)
    assert out["sources"]["youtube"].startswith("failed") and out["sources"]["instagram"].startswith("ok")
    assert out["signals"][0]["score"] >= out["signals"][-1]["score"]


def test_insights_update_fetches_due_checkpoints(monkeypatch, tmp_path):
    monkeypatch.setattr(history, "HISTORY", tmp_path / "h.json")
    monkeypatch.setattr(insights, "PERFORMANCE", tmp_path / "p.json")
    history.save([{"date": "2026-12-01", "template": "listreel", "topic": "t", "published": True, "ig_media_id": "M"}])
    monkeypatch.setattr(insights.tokens, "current", lambda: {"ig_token": "T"})
    resp = MagicMock(status_code=200)
    resp.json.return_value = {"data": [{"name": "views", "values": [{"value": 1234}]}, {"name": "saved", "values": [{"value": 9}]}]}
    monkeypatch.setattr(insights.requests, "get", MagicMock(return_value=resp))
    out = insights.update(on=dt.date(2026, 12, 10))
    assert out["fetched"] == 3 and history.load()[0]["stats"]["d7"]["views"] == 1234
    assert out["posts_with_stats"] == 1
