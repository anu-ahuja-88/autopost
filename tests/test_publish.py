from unittest.mock import MagicMock

import pytest

from pipeline import publish_ig, publish_tiktok


def resp(status=200, body=None):
    r = MagicMock()
    r.status_code = status
    r.json.return_value = body or {}
    r.text = str(body)
    return r


@pytest.fixture()
def video(tmp_path):
    p = tmp_path / "final.mp4"
    p.write_bytes(b"\x00" * 1234)
    return p


def test_ig_resumable_flow(monkeypatch, video, config):
    monkeypatch.setattr(publish_ig.tokens, "current", lambda: {"ig_token": "T", "ig_user_id": "U"})
    s = MagicMock()
    s.post.side_effect = [resp(body={"id": "C1", "uri": "https://rupload.facebook.com/ig-api-upload/v24.0/C1"}),
                          resp(body={"success": True}), resp(body={"id": "M1"})]
    s.get.side_effect = [resp(body={"status_code": "IN_PROGRESS"}), resp(body={"status_code": "FINISHED"}),
                         resp(body={"permalink": "https://www.instagram.com/reel/abc/"})]
    out = publish_ig.publish(video, "cap", config, session=s, sleep=lambda _: None)
    assert out == {"ig_media_id": "M1", "ig_url": "https://www.instagram.com/reel/abc/"}
    create = s.post.call_args_list[0]
    assert create.kwargs["data"]["media_type"] == "REELS" and create.kwargs["data"]["upload_type"] == "resumable"
    upload = s.post.call_args_list[1]
    assert upload.kwargs["headers"]["file_size"] == "1234" and upload.kwargs["headers"]["Authorization"] == "OAuth T"
    assert s.post.call_args_list[2].kwargs["data"]["creation_id"] == "C1"


def test_ig_processing_error(monkeypatch, video, config):
    monkeypatch.setattr(publish_ig.tokens, "current", lambda: {"ig_token": "T", "ig_user_id": "U"})
    s = MagicMock()
    s.post.side_effect = [resp(body={"id": "C1", "uri": "u"}), resp(body={"success": True})]
    s.get.return_value = resp(body={"status_code": "ERROR", "status": "bad codec"})
    with pytest.raises(publish_ig.InstagramError, match="bad codec"):
        publish_ig.publish(video, "cap", config, session=s, sleep=lambda _: None)


def test_ig_not_set_up(monkeypatch, video, config):
    monkeypatch.setattr(publish_ig.tokens, "current", lambda: {})
    with pytest.raises(publish_ig.InstagramError, match="not set up"):
        publish_ig.publish(video, "cap", config)


def test_tiktok_inbox(monkeypatch, video, config):
    monkeypatch.setattr(publish_tiktok.tokens, "current", lambda: {"tiktok_access_token": "A"})
    s = MagicMock()
    s.post.return_value = resp(body={"data": {"publish_id": "P1", "upload_url": "https://up"}, "error": {"code": "ok"}})
    s.put.return_value = resp(201)
    out = publish_tiktok.publish(video, "cap", {**config, "tiktok": {"mode": "inbox", "privacy_level": "PUBLIC_TO_EVERYONE"}}, session=s)
    assert out == {"tiktok_publish_id": "P1", "tiktok_mode": "inbox"}
    assert s.post.call_args.args[0].endswith("/inbox/video/init/")
    assert s.put.call_args.kwargs["headers"]["Content-Range"] == "bytes 0-1233/1234"


def test_tiktok_direct_uses_allowed_privacy(monkeypatch, video, config):
    monkeypatch.setattr(publish_tiktok.tokens, "current", lambda: {"tiktok_access_token": "A"})
    s = MagicMock()
    s.post.side_effect = [resp(body={"data": {"privacy_level_options": ["SELF_ONLY"]}, "error": {"code": "ok"}}),
                          resp(body={"data": {"publish_id": "P2", "upload_url": "https://up"}, "error": {"code": "ok"}})]
    s.put.return_value = resp(200)
    publish_tiktok.publish(video, "cap", {**config, "tiktok": {"mode": "direct", "privacy_level": "PUBLIC_TO_EVERYONE"}}, session=s)
    assert s.post.call_args_list[1].kwargs["json"]["post_info"]["privacy_level"] == "SELF_ONLY"


def test_tiktok_api_error(monkeypatch, video, config):
    monkeypatch.setattr(publish_tiktok.tokens, "current", lambda: {"tiktok_access_token": "A"})
    s = MagicMock()
    s.post.return_value = resp(403, {"error": {"code": "unaudited_client_can_only_post_to_private_accounts", "message": "x"}})
    with pytest.raises(publish_tiktok.TikTokError, match="unaudited"):
        publish_tiktok.publish(video, "cap", config, session=s)


def test_tiktok_rejects_huge_files():
    with pytest.raises(publish_tiktok.TikTokError):
        publish_tiktok.source_info(65 * 1024 * 1024)


def test_ig_sets_cover_frame(monkeypatch, video, config):
    monkeypatch.setattr(publish_ig.tokens, "current", lambda: {"ig_token": "T", "ig_user_id": "U"})
    s = MagicMock()
    s.post.side_effect = [resp(body={"id": "C1", "uri": "https://up/C1"}), resp(body={"success": True}), resp(body={"id": "M1"})]
    s.get.side_effect = [resp(body={"status_code": "FINISHED"}), resp(body={"permalink": "https://x/"})]
    publish_ig.publish(video, "cap", config, session=s, sleep=lambda _: None, cover_ms=2000)
    assert s.post.call_args_list[0].kwargs["data"]["thumb_offset"] == "2000"


def test_tiktok_direct_sets_cover_timestamp(monkeypatch, video, config):
    monkeypatch.setattr(publish_tiktok.tokens, "current", lambda: {"tiktok_access_token": "A"})
    s = MagicMock()
    s.post.side_effect = [resp(body={"data": {"privacy_level_options": ["SELF_ONLY"]}, "error": {"code": "ok"}}),
                          resp(body={"data": {"publish_id": "P2", "upload_url": "https://up"}, "error": {"code": "ok"}})]
    s.put.return_value = resp(200)
    publish_tiktok.publish(video, "cap", {**config, "tiktok": {"mode": "direct", "privacy_level": "SELF_ONLY"}},
                           session=s, cover_ms=1500)
    assert s.post.call_args_list[1].kwargs["json"]["post_info"]["video_cover_timestamp_ms"] == 1500
