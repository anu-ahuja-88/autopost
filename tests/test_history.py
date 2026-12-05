import datetime as dt

from pipeline import history


def _rec(date, topic, key, **extra):
    return {"date": date, "topic": topic, "topic_key": key, "published": True, **extra}


def test_zero_days_means_never_repeat():
    recs = [_rec("2025-01-01", "8 logos for a made-up bakery", "logos-fake-bakery")]
    assert history.find_repeat("other words", "logos-fake-bakery", recs, 0, dt.date(2026, 12, 20))
    assert history.find_repeat("8 logos for a made-up bakery!", "new-key", recs, 0, dt.date(2026, 12, 20))


def test_zero_days_still_allows_new_topics():
    recs = [_rec("2025-01-01", "8 logos for a made-up bakery", "logos-fake-bakery")]
    assert history.find_repeat("6 website heroes for a made-up gym", "heroes-fake-gym", recs, 0,
                               dt.date(2026, 12, 20)) is None


def test_save_writes_readable_posted_list(tmp_path, monkeypatch):
    monkeypatch.setattr(history, "HISTORY", tmp_path / "history.json")
    monkeypatch.setattr(history, "POSTED", tmp_path / "POSTED.md")
    history.save([
        _rec("2026-12-04", "8 logo styles for one made-up bakery", "logos-fake-bakery",
             template="listreel", ig_url="https://www.instagram.com/reel/abc/"),
        {"date": "2026-12-05", "topic": "failed one", "topic_key": "x", "published": False},
    ])
    text = (tmp_path / "POSTED.md").read_text(encoding="utf-8")
    assert "8 logo styles for one made-up bakery" in text
    assert "logos-fake-bakery" in text
    assert "https://www.instagram.com/reel/abc/" in text
    assert "failed one" not in text
