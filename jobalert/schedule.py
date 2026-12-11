"""The Windows scheduled task that runs the check in the background.

    py -m jobalert schedule install [--every 720] [--first 09:00]   # default: 9 AM and 9 PM
    py -m jobalert schedule status | pause | resume | remove
"""

import json
import re
import subprocess
import sys
from pathlib import Path

from jobalert import paths

TASK_NAME = "BD Tech Job Alert"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def program(windowless=False):
    """The command that runs this program: the installed app itself, or Python with -m jobalert.
    windowless uses pythonw, so a scheduled check doesn't flash a console window."""
    if paths.INSTALLED:  # the app itself; it has no console window
        return [sys.executable]
    exe = Path(sys.executable)
    if windowless and (exe.parent / "pythonw.exe").exists():
        exe = exe.parent / "pythonw.exe"
    return [str(exe), "-m", "jobalert"]


def _ps(script):
    proc = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                           "-Command", script], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", creationflags=NO_WINDOW)
    if proc.returncode:
        raise RuntimeError(proc.stderr.strip() or proc.stdout.strip() or "PowerShell failed")
    return proc.stdout.strip()


def _quote(s):
    return "'" + str(s).replace("'", "''") + "'"


def install(every_minutes=720, first_run="09:00"):
    """Create or replace the task: every `every_minutes`, from `first_run` today (moved on by whole
    intervals until it is in the future). A run that is still going when the next is due is skipped."""
    if not 5 <= every_minutes <= 1440:
        raise ValueError("Check every 5 to 1440 minutes")
    if not re.fullmatch(r"\d{1,2}:\d{2}", first_run):
        raise ValueError("First run must be a time such as 09:00")
    exe, *args = program(windowless=True)
    folder = Path(exe).parent if paths.INSTALLED else paths.CODE_DIR
    args = " ".join(f'"{a}"' if " " in a else a for a in [*args, "check"])
    _ps(f"""
$start = [datetime]::Today.Add([timespan]::Parse('{first_run}'))
while ($start -lt (Get-Date)) {{ $start = $start.AddMinutes({every_minutes}) }}
$action = New-ScheduledTaskAction -Execute {_quote(exe)} -Argument {_quote(args)} -WorkingDirectory {_quote(folder)}
$trigger = New-ScheduledTaskTrigger -Once -At $start -RepetitionInterval (New-TimeSpan -Minutes {every_minutes})
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
  -ExecutionTimeLimit (New-TimeSpan -Hours 2) -MultipleInstances IgnoreNew
Register-ScheduledTask -TaskName '{TASK_NAME}' -Action $action -Trigger $trigger -Settings $settings `
  -Description 'Checks job sites for new tech jobs in Bangladesh' -Force | Out-Null""")
    return status()


def pause():
    _ps(f"Disable-ScheduledTask -TaskName '{TASK_NAME}' | Out-Null")
    return status()


def resume():
    _ps(f"Enable-ScheduledTask -TaskName '{TASK_NAME}' | Out-Null")
    return status()


def remove():
    _ps(f"Unregister-ScheduledTask -TaskName '{TASK_NAME}' -Confirm:$false -ErrorAction SilentlyContinue")
    return status()


def status():
    """{state, interval_minutes, last_run, next_run, last_result}, or None when there is no task."""
    out = _ps(f"""
$t = Get-ScheduledTask -TaskName '{TASK_NAME}' -ErrorAction SilentlyContinue
if (-not $t) {{ 'null'; exit }}
$i = $t | Get-ScheduledTaskInfo
$fmt = {{ param($d) if ($d -and $d.Year -gt 2000) {{ $d.ToString('s') }} else {{ $null }} }}
[pscustomobject]@{{
  state = "$($t.State)"
  interval = $t.Triggers[0].Repetition.Interval
  last_run = & $fmt $i.LastRunTime
  next_run = & $fmt $i.NextRunTime
  last_result = $i.LastTaskResult
}} | ConvertTo-Json -Compress""")
    info = json.loads(out or "null")
    if info:
        m = re.fullmatch(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?", info.get("interval") or "")
        info["interval_minutes"] = (int(m[1] or 0) * 1440 + int(m[2] or 0) * 60 + int(m[3] or 0)) if m else None
    return info
