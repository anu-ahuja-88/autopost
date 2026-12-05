"""Voice a how-to script one segment at a time so every scene starts on a known beat.

    python tts.py <runDir>   ->  <runDir>/project/assets/voice.mp3 + <runDir>/timing.json
Reads <runDir>/spec.json -> howto.voiceover:
    {"voice": "bm_george", "speed": 1.05,
     "lines": {"title": "...", "easy": "...", "steps": ["One. ...", ...], "recap": "...", "save": "...", "cta": "..."}}

Engines:
- kokoro (default): free, local, natural-sounding. Model files live in autopost/models/ (see SETUP.md). It gives no
  word timings, so caption timings are estimated from each word's length across the voiced part of the clip.
- edge: Microsoft's online voice (any voice name ending in "Neural"). Used when asked for, or as a fallback when
  Kokoro isn't installed or fails, so an unattended run still produces a video.
"""
from __future__ import annotations

import asyncio
import json
import logging
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np

GAP_S = 0.05  # pause between lines; kept tight for retention (was 0.22)
ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "models" / "kokoro-v1.0.onnx"
VOICES = ROOT / "models" / "voices-v1.0.bin"
DEFAULT_VOICE = "bm_george"
DEFAULT_SPEED = 1.25  # brisk short-form pace (was 1.05, which felt slow)
EDGE_FALLBACK = "en-NZ-MitchellNeural"
SILENCE = 0.02  # amplitude below this counts as silence when finding where speech starts and stops

log = logging.getLogger("tts")


def engine_for(voice: str) -> str:
    return "edge" if voice.endswith("Neural") else "kokoro"


def kokoro_lang(voice: str) -> str:
    return "en-gb" if voice[:1] == "b" else "en-us"


def estimate_words(text: str, start: float, end: float) -> list[dict[str, Any]]:
    """Spread the words of `text` over [start, end], giving each a share proportional to its length.

    Punctuation adds a little weight because speakers pause after it.
    """
    tokens = text.split()
    weights = [len(re.sub(r"[^\w]", "", t)) + 1 + (2 if re.search(r"[.,!?;:]$", t) else 0) for t in tokens]
    total = sum(weights) or 1
    span = max(end - start, 0.0)
    words, t = [], start
    for tok, w in zip(tokens, weights):
        d = span * w / total
        words.append({"text": tok, "start": round(t, 3), "end": round(t + d, 3)})
        t += d
    if words:
        words[-1]["end"] = round(end, 3)
    return words


def voiced_span(audio: np.ndarray, sr: int) -> tuple[float, float]:
    """Seconds where speech starts and ends (first and last sample above the silence threshold)."""
    loud = np.flatnonzero(np.abs(audio) > SILENCE)
    if loud.size == 0:
        return 0.0, len(audio) / sr
    return loud[0] / sr, (loud[-1] + 1) / sr


_kokoro = None


def speak_kokoro(text: str, voice: str, speed: float, out: Path) -> list[dict[str, Any]]:
    global _kokoro
    import soundfile as sf
    from kokoro_onnx import Kokoro

    if _kokoro is None:
        _kokoro = Kokoro(str(MODEL), str(VOICES))
    audio, sr = _kokoro.create(text, voice=voice, speed=speed, lang=kokoro_lang(voice))
    a, b = voiced_span(audio, sr)
    pad = 0.03  # keep a breath so consonants aren't clipped, drop the dead air around the line
    lo, hi = max(int((a - pad) * sr), 0), min(int((b + pad) * sr), len(audio))
    sf.write(str(out), audio[lo:hi], sr)
    return estimate_words(text, a - lo / sr, b - lo / sr)


async def speak_edge(text: str, voice: str, rate: str, out: Path) -> list[dict[str, Any]]:
    import edge_tts

    words: list[dict[str, Any]] = []
    com = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    with out.open("wb") as fh:
        async for chunk in com.stream():
            if chunk["type"] == "audio":
                fh.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 1e7
                words.append({"text": chunk["text"], "start": round(start, 3), "end": round(start + chunk["duration"] / 1e7, 3)})
    return words


def duration(p: Path) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                                capture_output=True, text=True, check=True).stdout)


def segments_from_spec(spec: dict) -> dict:
    if "story" in spec:  # one voiced line per scene; the engine maps segment k to scene k
        st = spec["story"]
        return {"voice": st.get("voice", DEFAULT_VOICE), "speed": float(st.get("speed", DEFAULT_SPEED)), "rate": "+10%",
                "segments": [{"id": f"s{i}", "text": sc["line"]} for i, sc in enumerate(st["scenes"])]}
    vo = spec["howto"]["voiceover"]
    lines = vo["lines"]
    segs = [{"id": "title", "text": lines["title"]}, {"id": "easy", "text": lines["easy"]}]
    segs += [{"id": f"s{i + 1}", "text": t} for i, t in enumerate(lines["steps"])]
    segs += [{"id": k, "text": lines[k]} for k in ("recap", "save", "cta")]
    return {"voice": vo.get("voice", DEFAULT_VOICE), "speed": float(vo.get("speed", DEFAULT_SPEED)),
            "rate": vo.get("rate", "+2%"), "segments": segs}


def speak(text: str, cfg: dict, work: Path, i: int) -> tuple[Path, list[dict[str, Any]]]:
    """Voice one segment with the configured engine, falling back to Edge if Kokoro is unavailable."""
    voice = cfg["voice"]
    if engine_for(voice) == "kokoro":
        try:
            out = work / f"{i:02d}.raw.wav"
            return out, speak_kokoro(text, voice, cfg["speed"], out)
        except Exception as exc:  # noqa: BLE001 - any failure here should fall back, not stop the run
            log.warning("kokoro failed (%s); falling back to %s", exc, EDGE_FALLBACK)
            cfg["voice"] = voice = EDGE_FALLBACK
    out = work / f"{i:02d}.mp3"
    return out, asyncio.run(speak_edge(text, voice, cfg.get("rate", "+0%"), out))


def main(run_dir: str) -> None:
    root = Path(run_dir)
    cfg = segments_from_spec(json.loads((root / "spec.json").read_text(encoding="utf-8")))
    work = root / "tts"
    work.mkdir(exist_ok=True)
    segs, t, parts = [], 0.0, []
    for i, seg in enumerate(cfg["segments"]):
        src, words = speak(seg["text"], cfg, work, i)
        if not words:
            raise RuntimeError(f"TTS returned no words for segment {seg['id']!r}")
        d = min(duration(src), words[-1]["end"] + 0.12)
        wav = work / f"{i:02d}.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-t", f"{d:.3f}", "-ar", "24000", "-ac", "1", str(wav)], check=True)
        segs.append({"id": seg["id"], "start": round(t, 3), "end": round(t + d, 3),
                     "words": [{**w, "start": round(w["start"] + t, 3), "end": round(w["end"] + t, 3)} for w in words]})
        parts.append(wav)
        t += d + GAP_S
    lst = work / "list.txt"
    sil = work / "gap.wav"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", str(GAP_S), str(sil)], check=True)
    lst.write_text("".join(f"file '{p.name}'\nfile 'gap.wav'\n" for p in parts), encoding="utf-8")
    out = root / "project" / "assets" / "voice.mp3"
    out.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-af", "loudnorm=I=-15:TP=-1.5",
                    "-ar", "44100", "-b:a", "160k", str(out)], check=True)
    (root / "timing.json").write_text(json.dumps({"total": round(t, 3), "segments": segs}, indent=1), encoding="utf-8")
    print(json.dumps({"total": round(t, 3), "segments": len(segs), "voice": cfg["voice"]}))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    main(sys.argv[1])
