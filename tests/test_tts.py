import importlib.util
from pathlib import Path

import numpy as np

SPEC = importlib.util.spec_from_file_location("tts", Path(__file__).resolve().parent.parent / "templates" / "howto" / "tts.py")
tts = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tts)


def test_estimate_words_covers_span_in_order():
    words = tts.estimate_words("One. Open Claude.", 0.0, 1.5)
    assert [w["text"] for w in words] == ["One.", "Open", "Claude."]
    assert words[0]["start"] == 0.0
    assert abs(words[-1]["end"] - 1.5) < 1e-6
    assert all(a["end"] <= b["start"] + 1e-9 for a, b in zip(words, words[1:]))


def test_estimate_words_longer_words_get_more_time():
    w = tts.estimate_words("a extraordinarily", 0.0, 2.0)
    assert (w[1]["end"] - w[1]["start"]) > (w[0]["end"] - w[0]["start"])


def test_voiced_span_ignores_silence():
    sr = 1000
    audio = np.concatenate([np.zeros(200), 0.5 * np.ones(600), np.zeros(200)]).astype(np.float32)
    start, end = tts.voiced_span(audio, sr)
    assert 0.18 <= start <= 0.21 and 0.79 <= end <= 0.82


def test_engine_defaults_to_kokoro_and_edge_names_use_edge():
    assert tts.engine_for("bm_george") == "kokoro"
    assert tts.engine_for("en-NZ-MitchellNeural") == "edge"


def test_story_segments_one_per_scene():
    spec = {"template": "story", "story": {"scenes": [{"line": "One."}, {"line": "Two."}], "ask": "?"}}
    cfg = tts.segments_from_spec(spec)
    assert [s["id"] for s in cfg["segments"]] == ["s0", "s1"]
    assert cfg["voice"] == "bm_george" and cfg["speed"] == tts.DEFAULT_SPEED
