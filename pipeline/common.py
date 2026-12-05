"""Shared paths, config, run folders and small helpers for the autopost pipeline."""
from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging
import os
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import yaml
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent.parent
TEMPLATES = ROOT / "templates"
RUNS = ROOT / "runs"
BACKLOG = ROOT / "backlog"
MUSIC = ROOT / "music"
SECRETS = ROOT / "secrets"
HISTORY = ROOT / "history.json"
PERFORMANCE = ROOT / "performance.json"
PAUSED = ROOT / "PAUSED"

log = logging.getLogger("autopost")


_SECRET_PATTERNS = [
    re.compile(r"\b(access_token|client_secret|refresh_token|fb_exchange_token|code)=[^&\s\"']+", re.IGNORECASE),
    re.compile(r"\b(EAA[A-Za-z0-9]{20,}|act\.[A-Za-z0-9!*._-]{20,}|rft\.[A-Za-z0-9!*._-]{20,})"),
    re.compile(r"((?:Bearer|OAuth)\s+)[A-Za-z0-9!*._-]{20,}"),
]


def redact(text: object) -> str:
    """Strip tokens from anything that might be logged, printed, emailed or saved (URLs in exceptions carry them)."""
    s = str(text)
    s = _SECRET_PATTERNS[0].sub(lambda m: f"{m.group(1)}=[redacted]", s)
    s = _SECRET_PATTERNS[1].sub("[redacted]", s)
    return _SECRET_PATTERNS[2].sub(lambda m: f"{m.group(1)}[redacted]", s)


class _RedactFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.msg, record.args = redact(record.getMessage()), ()
        return True


def setup_logging(run_dir: Path | None = None) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if run_dir is not None:
        run_dir.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(run_dir / "pipeline.log", encoding="utf-8"))
    for h in handlers:
        h.addFilter(_RedactFilter())
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=handlers, force=True)


def valid_day(day: str) -> str:
    """A real YYYY-MM-DD date (also stops `--day ../..` from escaping runs/)."""
    return dt.date.fromisoformat(day).isoformat()


def inside(folder: Path, *roots: Path) -> Path:
    """Resolve folder and require it to live under one of roots."""
    f = folder.resolve()
    if not any(f.is_relative_to(r.resolve()) and f != r.resolve() for r in roots):
        raise ValueError(f"{folder} is not inside {' or '.join(str(r) for r in roots)}")
    return f


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def close_log_files() -> None:
    """Release run log files so their folder can be moved or deleted (Windows locks open files)."""
    root = logging.getLogger()
    for h in [h for h in root.handlers if isinstance(h, logging.FileHandler)]:
        h.close()
        root.removeHandler(h)


def load_config(path: Path | None = None) -> dict[str, Any]:
    return yaml.safe_load((path or ROOT / "config.yaml").read_text(encoding="utf-8"))


def load_env() -> dict[str, str]:
    """App keys from autopost/.env, overlaid by process env. Values are never logged."""
    env = {k: v for k, v in dotenv_values(ROOT / ".env").items() if v}
    env.update({k: v for k, v in os.environ.items() if k.startswith(("IG_", "FB_", "TIKTOK_"))})
    return env


def read_json(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def today() -> str:
    return dt.date.today().isoformat()


def run_dir_for(day: str | None = None) -> Path:
    return RUNS / valid_day(day or today())


def _kill_tree(pid: int) -> None:
    if os.name == "nt":
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(pid)], capture_output=True)
    else:
        os.kill(pid, 9)


def run(cmd: list[str], cwd: Path | None = None, timeout: int = 900, check: bool = True) -> subprocess.CompletedProcess[str]:
    """Run a command and return its output; raise on failure unless check=False.

    Output goes to temp files, not pipes: `npx hyperframes` leaves helper processes holding inherited pipes open,
    which makes reading a pipe wait forever. On timeout the whole process tree is killed.
    """
    log.info("$ %s", " ".join(cmd))
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=out, stderr=err, stdin=subprocess.DEVNULL,
                                shell=os.name == "nt" and cmd[0] in ("npx", "npm"))
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_tree(proc.pid)
            raise RuntimeError(f"{cmd[0]} timed out after {timeout}s") from None
        out.seek(0)
        err.seek(0)
        res = subprocess.CompletedProcess(cmd, code, out.read().decode("utf-8", "replace"),
                                          err.read().decode("utf-8", "replace"))
    if check and code != 0:
        raise RuntimeError(f"{cmd[0]} failed ({code}):\n{res.stdout[-2000:]}\n{res.stderr[-2000:]}")
    return res


def ffprobe_json(path: Path) -> dict[str, Any]:
    res = run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height",
               "-of", "json", str(path)])
    return json.loads(res.stdout)
