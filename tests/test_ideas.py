import datetime as dt
import json

import pytest

from pipeline import ideas

D = dt.date(2026, 12, 10)


@pytest.fixture(autouse=True)
def bank(tmp_path, monkeypatch):
    monkeypatch.setattr(ideas, "IDEAS", tmp_path / "ideas.json")
    return tmp_path / "ideas.json"


def test_add_assigns_ids_and_dedupes_by_url():
    a = ideas.add("10 animation styles", "shared", url="https://www.instagram.com/reel/AAA/?igsh=x", on=D)
    b = ideas.add("same reel again", "shared", url="https://www.instagram.com/reel/AAA/", on=D)
    c = ideas.add("another", "shared", url="https://www.instagram.com/reel/BBB/", on=D)
    assert a["id"] == "i0001" and b["id"] == "i0001" and c["id"] == "i0002"
    assert len(ideas.load()["ideas"]) == 2


def test_add_without_url_dedupes_by_title():
    ideas.add("Logos for a fake gym", "webscan", on=D)
    ideas.add("logos for a FAKE gym!", "webscan", on=D)
    assert len(ideas.load()["ideas"]) == 1


def test_merge_signals_keeps_only_strong_ones():
    signals = [
        {"source": "instagram", "account": "a", "caption": "strong", "url": "u1", "score": 3.0},
        {"source": "instagram", "account": "a", "caption": "weak", "url": "u2", "score": 1.1},
        {"source": "youtube", "title": "yt strong", "url": "u3", "score": 5.0},
        {"source": "instagram_hashtag", "caption": "ignored source", "url": "u4", "score": 9.0},
    ]
    added = ideas.merge_signals(signals, {"instagram": 1.5, "youtube": 2.0}, limit=10, on=D)
    assert added == 2
    assert {i["url"] for i in ideas.load()["ideas"]} == {"u1", "u3"}
    assert ideas.merge_signals(signals, {"instagram": 1.5, "youtube": 2.0}, limit=10, on=D) == 0


def test_open_ideas_puts_shared_first_then_score():
    ideas.add("low", "instagram", url="u1", score=2.0, on=D)
    ideas.add("high", "youtube", url="u2", score=9.0, on=D)
    ideas.add("mine", "shared", url="u3", on=D)
    assert [i["title"] for i in ideas.open_ideas(10)] == ["mine", "high", "low"]


def test_mark_used_and_skip_remove_from_open():
    a = ideas.add("one", "shared", url="u1", on=D)
    b = ideas.add("two", "shared", url="u2", on=D)
    ideas.mark_used(a["id"], "topic-key", on=D)
    ideas.skip(b["id"])
    assert ideas.open_ideas(10) == []
    used = next(i for i in ideas.load()["ideas"] if i["id"] == a["id"])
    assert used["status"] == "used" and used["used_key"] == "topic-key" and used["used_on"] == D.isoformat()


def test_mark_used_unknown_id_is_ignored():
    ideas.mark_used("i9999", "k", on=D)
    assert ideas.load()["ideas"] == []


def test_webscan_due_every_seven_days():
    assert ideas.webscan_due(D, every_days=7) is True
    ideas.mark_scanned(on=D)
    assert ideas.webscan_due(D + dt.timedelta(days=6), every_days=7) is False
    assert ideas.webscan_due(D + dt.timedelta(days=7), every_days=7) is True


def test_cli_add_and_list(capsys):
    assert ideas.main(["add", "https://www.instagram.com/reel/CCC/", "--note", "great hook"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["idea"]["source"] == "shared" and out["idea"]["note"] == "great hook"
    assert ideas.main(["list"]) == 0
    assert json.loads(capsys.readouterr().out)["open"][0]["url"] == "https://www.instagram.com/reel/CCC/"
