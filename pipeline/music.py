"""Mix a licensed music bed under raw.mp4 -> final.mp4. Under a voiceover the music is side-chain ducked.

    python -m pipeline.music <runDir>
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from . import history
from .common import MUSIC, ffprobe_json, load_config, read_json, run, setup_logging, write_json


def library() -> list[dict[str, Any]]:
    """Tracks listed in music/licences.json whose files exist."""
    lic = read_json(MUSIC / "licences.json", {"tracks": []})
    return [t for t in lic["tracks"] if (MUSIC / t["file"]).exists()]


def pick_track(tracks: list[dict[str, Any]], recent: list[str], seed: str) -> dict[str, Any]:
    if not tracks:
        raise RuntimeError("music/licences.json lists no available tracks")
    fresh = [t for t in tracks if t["file"] not in recent] or tracks
    i = int(hashlib.sha256(seed.encode()).hexdigest(), 16) % len(fresh)
    return fresh[i]


def start_offset(track_seconds: float, video_seconds: float, seed: str) -> float:
    room = max(0.0, min(20.0, track_seconds - video_seconds - 1.0))
    return round((int(hashlib.sha256(seed.encode()).hexdigest()[:8], 16) % 1000) / 1000 * room, 2)


def filter_graph(duration: float, offset: float, volume: float, voice: bool) -> str:
    fade_out = max(0.0, duration - 1.5)
    bed = (f"[1:a]atrim=start={offset},asetpts=PTS-STARTPTS,volume={volume},"
           f"afade=t=in:d=0.6,afade=t=out:st={fade_out:.2f}:d=1.5[m]")
    if voice:
        return (f"{bed};[0:a]asplit=2[v1][v2];[m][v2]sidechaincompress=threshold=0.04:ratio=8:attack=15:release=350[md];"
                f"[v1][md]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5[a]")
    return f"{bed};[0:a][m]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5[a]"


def mix(run_dir: Path, config: dict[str, Any]) -> dict[str, Any]:
    spec = read_json(run_dir / "spec.json")
    raw = run_dir / "raw.mp4"
    probe = ffprobe_json(raw)
    duration = float(probe["format"]["duration"])
    if not any(s["codec_type"] == "audio" for s in probe["streams"]):
        raise RuntimeError("raw.mp4 has no audio stream (expected sfx or voice)")
    cfg = config["music"]
    track = pick_track(library(), history.recent_tracks(history.load(), cfg["avoid_last"]), run_dir.name)
    track_path = MUSIC / track["file"]
    track_seconds = float(ffprobe_json(track_path)["format"]["duration"])
    voice = spec["template"] in ("howto", "story")
    offset = start_offset(track_seconds, duration, run_dir.name)
    graph = filter_graph(duration, offset, cfg["voice_bed_volume"] if voice else cfg["solo_volume"], voice)
    final = run_dir / "final.mp4"
    run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-i", str(track_path), "-filter_complex", graph,
         "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
         "-movflags", "+faststart", str(final)], timeout=600)
    info = {"file": track["file"], "title": track["title"], "licence": track["licence"], "offset": offset}
    write_json(run_dir / "music.json", info)
    return info


def main(run_dir: str) -> int:
    rd = Path(run_dir)
    setup_logging(rd)
    try:
        info = mix(rd, load_config())
    except Exception as exc:
        print(json.dumps({"ok": False, "error": str(exc)[-3000:]}))
        return 1
    print(json.dumps({"ok": True, **info}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
