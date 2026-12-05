"""Automated QA on final.mp4 plus 6 sample frames for the agent's visual review.

    python -m pipeline.qa <runDir>   -> qa.json {"ok": bool, "problems": [...], "frames": [...]}
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import Any

from .common import ffprobe_json, load_config, read_json, run, setup_logging, sha256, write_json
from .lint import check_caption

FRAMES = 6


def stream_problems(probe: dict[str, Any], rules: dict[str, Any]) -> list[str]:
    problems = []
    duration = float(probe["format"]["duration"])
    if not rules["min_seconds"] <= duration <= rules["max_seconds"]:
        problems.append(f"video: {duration:.1f}s, outside {rules['min_seconds']}-{rules['max_seconds']}s")
    video = [s for s in probe["streams"] if s["codec_type"] == "video"]
    if not video:
        problems.append("video: no video stream")
    elif (video[0].get("width"), video[0].get("height")) != (1080, 1920):
        problems.append(f"video: {video[0].get('width')}x{video[0].get('height')}, expected 1080x1920")
    if not any(s["codec_type"] == "audio" for s in probe["streams"]):
        problems.append("video: no audio stream")
    return problems


def loudness_problems(final: Path) -> list[str]:
    res = run(["ffmpeg", "-hide_banner", "-i", str(final), "-af", "volumedetect", "-vn", "-f", "null", "-"])
    m = re.search(r"max_volume:\s*(-?[\d.]+) dB", res.stderr)
    if not m:
        return ["audio: could not measure volume"]
    peak = float(m.group(1))
    return [f"audio: peak {peak} dB, effectively silent"] if peak < -30 else []


def sample_frames(final: Path, duration: float, out_dir: Path) -> list[str]:
    out_dir.mkdir(exist_ok=True)
    paths = []
    for i in range(FRAMES):
        t = duration * (i + 0.5) / FRAMES
        p = out_dir / f"f{i}_{t:05.1f}s.jpg"
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", str(final), "-frames:v", "1", "-vf", "scale=540:-1",
             "-q:v", "3", str(p)])
        paths.append(str(p))
    return paths


def qa(run_dir: Path, config: dict[str, Any]) -> dict[str, Any]:
    final = run_dir / "final.mp4"
    if not final.exists():
        return {"ok": False, "problems": ["final.mp4 missing"], "frames": []}
    rules = config["rules"]
    probe = ffprobe_json(final)
    spec = read_json(run_dir / "spec.json")
    problems = stream_problems(probe, rules) + loudness_problems(final) + check_caption(spec["caption"], rules)
    frames = sample_frames(final, float(probe["format"]["duration"]), run_dir / "frames")
    return {"ok": not problems, "problems": problems, "frames": frames,
            "duration": round(float(probe["format"]["duration"]), 2), "fingerprint": fingerprint(run_dir)}


def fingerprint(folder: Path) -> dict[str, str]:
    """Hashes of what QA approved; publish refuses if either file changed afterwards."""
    return {"spec.json": sha256(folder / "spec.json"), "final.mp4": sha256(folder / "final.mp4")}


def main(run_dir: str) -> int:
    rd = Path(run_dir)
    setup_logging(rd)
    result = qa(rd, load_config())
    write_json(rd / "qa.json", result)
    print(json.dumps(result, indent=2))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
