"""Turn a validated spec into raw.mp4: scaffold the HyperFrames project, voice it (how-to), build, check, render.

    python -m pipeline.render <runDir>
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from .common import TEMPLATES, read_json, run, setup_logging, write_json

SHARED = TEMPLATES / "shared"


def scaffold(run_dir: Path) -> Path:
    project = run_dir / "project"
    if project.exists():  # clear contents, not the folder itself (a shell or viewer may hold it open on Windows)
        for child in project.iterdir():
            shutil.rmtree(child) if child.is_dir() else child.unlink()
    (project / "assets").mkdir(parents=True)
    shutil.copytree(SHARED / "sfx", project / "assets" / "sfx")
    shutil.copytree(SHARED / "vendor", project / "assets" / "vendor")
    shutil.copy(SHARED / "hyperframes.json", project / "hyperframes.json")
    return project


def build(run_dir: Path, template: str) -> float:
    if template in ("howto", "story"):  # both are voiced; tts.py writes voice.mp3 + timing.json for the engine
        run([sys.executable, str(TEMPLATES / "howto" / "tts.py"), str(run_dir)], timeout=600)
        out = run(["node", str(TEMPLATES / template / "engine.mjs"), str(run_dir)])
    else:
        out = run(["node", str(TEMPLATES / "listreel" / "build.mjs"), str(run_dir)])
    return float(json.loads(out.stdout.strip().splitlines()[-1])["end"])


# Check codes that are false positives for our templates: Fraunces and friends are fetched from Google Fonts at
# render time even though the linter doesn't list them. The agent's frame review still catches a real fallback.
IGNORED_CHECK_CODES = {"font_family_without_font_face"}
ERROR_MARK = "✗"


def failing_lines(output: str, ignore: frozenset[str] | set[str] = IGNORED_CHECK_CODES) -> list[str]:
    """The ✗ (error) lines from `hyperframes check` with their fix hint, minus known false positives."""
    lines = output.splitlines()
    out = []
    for i, line in enumerate(lines):
        text = line.strip()
        if not text.startswith(ERROR_MARK):
            continue
        code = text[1:].strip().split(":", 1)[0].strip()
        if code in ignore:
            continue
        out.append(text)
        if i + 1 < len(lines) and lines[i + 1].strip().startswith(("Try", "Fix")):
            out.append("  " + lines[i + 1].strip())
    return out


def check(project: Path) -> dict:
    """`hyperframes check` must have no errors beyond known false positives (warnings are fine)."""
    res = run(["npx", "hyperframes", "check"], cwd=project, timeout=600, check=False)
    output = res.stdout + res.stderr
    errors = failing_lines(output)
    ok = res.returncode == 0 or (not errors and ERROR_MARK in output)
    report = {"ok": ok, "exit": res.returncode, "errors": errors, "output": output[-6000:]}
    write_json(project.parent / "check.json", report)
    if not ok:
        raise RuntimeError("hyperframes check failed:\n" + ("\n".join(errors) or output[-2000:]))
    return report


def render(run_dir: Path) -> Path:
    spec = read_json(run_dir / "spec.json")
    project = scaffold(run_dir)
    end = build(run_dir, spec["template"])
    check(project)
    raw = run_dir / "raw.mp4"
    run(["npx", "hyperframes", "render", "-q", "delivery", "-o", str(raw)], cwd=project, timeout=1800)
    write_json(run_dir / "render.json", {"end": end, "raw": raw.name})
    return raw


def main(run_dir: str) -> int:
    rd = Path(run_dir)
    setup_logging(rd)
    try:
        raw = render(rd)
    except Exception as exc:  # reported to the agent, which retries or falls back
        print(json.dumps({"ok": False, "error": str(exc)[-3000:]}))
        return 1
    print(json.dumps({"ok": True, "raw": str(raw)}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
