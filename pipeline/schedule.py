"""Windows Task Scheduler job for the daily post.

    python -m pipeline.schedule install     create/update "AlchemistAI autopost" at config schedule.post_time
    python -m pipeline.schedule remove
    python -m pipeline.schedule status
    python -m pipeline.schedule run-now     start the scheduled job immediately (same as the daily trigger)

The job wakes the PC from sleep, runs late if the start time was missed, and runs hidden (run-hidden.vbs).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys

from .common import ROOT, load_config

TASK = "AlchemistAI autopost"


def _ps(script: str) -> str:
    res = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                         capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    if res.returncode != 0:
        raise RuntimeError(res.stderr.strip()[-800:])
    return res.stdout.strip()


def install_script(post_time: str) -> str:
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", post_time):
        raise ValueError(f"schedule.post_time must be HH:MM, got {post_time!r}")
    vbs = str(ROOT / "run-hidden.vbs")
    return (f"$a = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument '\"{vbs}\"' -WorkingDirectory '{ROOT}';"
            f"$t = New-ScheduledTaskTrigger -Daily -At '{post_time}';"
            "$s = New-ScheduledTaskSettingsSet -WakeToRun -StartWhenAvailable -AllowStartIfOnBatteries "
            "-DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 2) -MultipleInstances IgnoreNew;"
            f"Register-ScheduledTask -TaskName '{TASK}' -Action $a -Trigger $t -Settings $s "
            "-Description 'AlchemistAI: build and post one faceless video a day (Projects/alchemist-ai/autopost)' -Force | Out-Null;"
            "'installed'")


def main(argv: list[str]) -> int:
    cmd = argv[0] if argv else "status"
    if cmd == "install":
        print(_ps(install_script(load_config()["schedule"]["post_time"])))
    elif cmd == "remove":
        print(_ps(f"Unregister-ScheduledTask -TaskName '{TASK}' -Confirm:$false; 'removed'"))
    elif cmd == "run-now":
        print(_ps(f"Start-ScheduledTask -TaskName '{TASK}'; 'started'"))
    elif cmd == "status":
        out = _ps(f"$t = Get-ScheduledTask -TaskName '{TASK}' -ErrorAction SilentlyContinue;"
                  "if ($t) { $i = $t | Get-ScheduledTaskInfo; "
                  "@{state=\"$($t.State)\"; next=\"$($i.NextRunTime)\"; last=\"$($i.LastRunTime)\"; result=$i.LastTaskResult} | ConvertTo-Json }"
                  " else { '{\"installed\": false}' }")
        print(json.dumps(json.loads(out)))
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
