import datetime as dt

from pipeline import insights, music, research


def test_pick_track_avoids_recent_and_is_deterministic():
    tracks = [{"file": f"t{i}.mp3"} for i in range(4)]
    a = music.pick_track(tracks, ["t0.mp3", "t1.mp3"], "2026-12-03")
    assert a["file"] in ("t2.mp3", "t3.mp3")
    assert a == music.pick_track(tracks, ["t0.mp3", "t1.mp3"], "2026-12-03")
    assert music.pick_track(tracks, [t["file"] for t in tracks], "x") in tracks


def test_start_offset_bounds():
    assert music.start_offset(30, 40, "a") == 0
    off = music.start_offset(200, 40, "a")
    assert 0 <= off <= 20


def test_filter_graph_ducks_only_with_voice():
    assert "sidechaincompress" in music.filter_graph(40, 2, 0.1, voice=True)
    assert "sidechaincompress" not in music.filter_graph(40, 2, 0.5, voice=False)


def test_library_lists_real_files():
    lib = music.library()
    assert lib and all(t["licence"].startswith("CC0") for t in lib)


def test_outlier_scores_by_group():
    items = [{"g": "a", "v": 10}, {"g": "a", "v": 30}, {"g": "a", "v": 20}, {"g": "b", "v": 1000}, {"g": "b", "v": None}]
    scored = research.outlier_scores(items, "v", group="g")
    assert len(scored) == 4
    assert {i["v"]: i["score"] for i in scored if i["g"] == "a"} == {10: 0.5, 30: 1.5, 20: 1.0}


def test_insights_due_checkpoints():
    on = dt.date(2026, 12, 10)
    rec = {"date": "2026-12-06", "ig_media_id": "1", "stats": {"d1": {}}}
    assert insights.due(rec, on) == ["d3"]
    assert insights.due({"date": "2026-12-06"}, on) == []


def test_summarise_weights():
    recs = [{"date": f"2026-12-0{i}", "template": t, "topic": f"t{i}", "published": True, "stats": {"d3": {"views": v}}}
            for i, (t, v) in enumerate([("listreel", 2000), ("listreel", 3000), ("howto", 500), ("howto", 700)], 1)]
    s = insights.summarise(recs)
    assert s["posts_with_stats"] == 4
    assert s["suggested_weights"]["listreel"] > 1 > s["suggested_weights"]["howto"]
