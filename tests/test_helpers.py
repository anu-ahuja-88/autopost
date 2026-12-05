import datetime as dt
from unittest.mock import MagicMock

import pytest

from pipeline import notify, qa, render, research, schedule, tokens


def test_failing_lines_ignores_known_false_positive():
    out = ("  ✗ font_family_without_font_face: Font family used without @font-face: fraunces\n"
           "  ✗ contrast: \"021\" 2.84:1 (need 3:1)\n"
           "    Try rgb(76,76,76); source index.html\n")
    assert render.failing_lines(out) == ['✗ contrast: "021" 2.84:1 (need 3:1)', "  Try rgb(76,76,76); source index.html"]


def test_check_passes_when_only_ignored_errors(monkeypatch, tmp_path):
    res = MagicMock(returncode=1, stdout="✗ font_family_without_font_face: x\n", stderr="")
    monkeypatch.setattr(render, "run", lambda *a, **k: res)
    assert render.check(tmp_path)["ok"] is True
    res.stdout = "✗ contrast: bad\n"
    with pytest.raises(RuntimeError, match="contrast"):
        render.check(tmp_path)


def test_stream_problems(config):
    rules = config["rules"]
    good = {"format": {"duration": "20"}, "streams": [{"codec_type": "video", "width": 1080, "height": 1920},
                                                      {"codec_type": "audio"}]}
    assert qa.stream_problems(good, rules) == []
    bad = {"format": {"duration": "90"}, "streams": [{"codec_type": "video", "width": 720, "height": 1280}]}
    probs = qa.stream_problems(bad, rules)
    assert len(probs) == 3


def test_score_videos_filters_age_and_scores():
    on = dt.date(2026, 12, 3)
    full = [{"id": "a", "upload_date": "20261120", "view_count": 50000, "channel_follower_count": 10000, "title": "A"},
            {"id": "b", "upload_date": "20240101", "view_count": 9e6, "channel_follower_count": 10, "title": "old"},
            {"id": "c", "upload_date": "20261101", "view_count": 5000, "channel_follower_count": None, "title": "tiny"},
            {"id": "d", "title": "no data"}]
    got = {v["url"][-1]: v for v in research.score_videos(full, {"a": "q"}, 365, on)}
    assert set(got) == {"a", "c"}
    assert got["a"]["score"] == 5.0 and got["c"]["score"] == 5.0  # followers floor of 1000


def test_install_script_validates_time():
    assert "WakeToRun" in schedule.install_script("17:30")
    with pytest.raises(ValueError):
        schedule.install_script("5pm")


def test_notify_disabled_and_failure_is_swallowed(config, monkeypatch):
    assert notify.send("s", "b", {**config, "notify": {**config["notify"], "enabled": False}}) is False
    monkeypatch.setattr(notify, "_creds", lambda cfg: (_ for _ in ()).throw(RuntimeError("no creds")))
    assert notify.send("s", "b", config) is False


def test_tokens_refresh_reports_not_set_up(monkeypatch, tmp_path):
    monkeypatch.setattr(tokens, "TOKENS", tmp_path / "tokens.json")
    assert tokens.refresh() == {"instagram": "not set up", "tiktok": "not set up"}


def test_tiktok_refresh_saves_new_tokens(monkeypatch, tmp_path):
    monkeypatch.setattr(tokens, "TOKENS", tmp_path / "tokens.json")
    tokens._save(tiktok_refresh_token="R1")
    monkeypatch.setattr(tokens, "load_env", lambda: {"TIKTOK_CLIENT_KEY": "k", "TIKTOK_CLIENT_SECRET": "s"})
    resp = MagicMock(status_code=200)
    resp.json.return_value = {"access_token": "A2", "refresh_token": "R2", "expires_in": 86400, "open_id": "o"}
    post = MagicMock(return_value=resp)
    monkeypatch.setattr(tokens.requests, "post", post)
    assert tokens.refresh_tiktok() == "ok (refreshed)"
    assert tokens.current()["tiktok_refresh_token"] == "R2"
    assert post.call_args.kwargs["data"]["grant_type"] == "refresh_token"


def test_setup_ig_picks_linked_page(monkeypatch, tmp_path):
    monkeypatch.setattr(tokens, "TOKENS", tmp_path / "tokens.json")
    monkeypatch.setattr(tokens, "load_env", lambda: {"FB_APP_ID": "1", "FB_APP_SECRET": "2"})
    answers = iter([{"access_token": "LL"},
                    {"data": [{"name": "Other", "access_token": "x"},
                              {"name": "AlchemistAI", "access_token": "PAGE",
                               "instagram_business_account": {"id": "17841", "username": "alchem1stai"}}]}])
    monkeypatch.setattr(tokens, "_get", lambda url, params: next(answers))
    assert tokens.setup_ig("short") == {"page": "AlchemistAI", "instagram": "alchem1stai"}
    assert tokens.current()["ig_token"] == "PAGE" and tokens.current()["ig_user_id"] == "17841"


def test_setup_ig_needs_app_keys(monkeypatch):
    monkeypatch.setattr(tokens, "load_env", lambda: {})
    with pytest.raises(RuntimeError, match="FB_APP_ID"):
        tokens.setup_ig("short")


def test_redact_strips_tokens():
    from pipeline.common import redact
    msg = ("HTTPSConnectionPool: /v24.0/1?fields=x&access_token=EAAB1234567890abcdefghijklmnop "
           "Authorization: Bearer act.ABCDEFGHIJKLMNOPQRSTUVWX status_code=FINISHED")
    out = redact(msg)
    assert "EAAB" not in out and "act.ABC" not in out and "status_code=FINISHED" in out


def test_inside_and_valid_day(tmp_path):
    from pipeline.common import inside, valid_day
    (tmp_path / "runs" / "a").mkdir(parents=True)
    assert inside(tmp_path / "runs" / "a", tmp_path / "runs")
    with pytest.raises(ValueError):
        inside(tmp_path / "runs" / ".." / "x", tmp_path / "runs")
    with pytest.raises(ValueError):
        valid_day("../2026")


def test_notify_attaches_files(monkeypatch, tmp_path):
    from pipeline import notify
    f = tmp_path / "final.mp4"
    f.write_bytes(b"\x00" * 10)
    sent = {}

    class FakeSMTP:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def login(self, u, p): pass
        def send_message(self, msg): sent["msg"] = msg

    monkeypatch.setattr(notify, "_creds", lambda cfg: ("me@example.com", "pw"))
    monkeypatch.setattr(notify.smtplib, "SMTP_SSL", FakeSMTP)
    assert notify.send("s", "b", {"notify": {"enabled": True, "to": []}}, attachments=[f])
    names = [p.get_filename() for p in sent["msg"].iter_attachments()]
    assert names == ["final.mp4"]
