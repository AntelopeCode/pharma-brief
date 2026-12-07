#!/usr/bin/env python3
"""
Set the automatic start time + timezone for the cloud digest.

Updates `pharma-news/config.json` and the schedule in `.github/workflows/pharma-digest.yml`.
GitHub reads the cron lines in the given timezone and handles daylight saving itself.

Three attempts are scheduled: the chosen time, then 90 and 180 minutes later. The first one
that runs makes the day's brief; the others see it exists and do nothing. This covers a
failed run (model outage) and a start that GitHub delays or drops.

Usage:
    python3 pharma-news/set_schedule.py "02:17" "Europe/Rome"

Stdlib only — no pip installs. The caller (Command Centre) commits + pushes the
changes so the cloud schedule actually updates.
"""

import re
import sys
import json
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "pharma-news" / "config.json"
WORKFLOW = ROOT / ".github" / "workflows" / "pharma-digest.yml"
BACKUP_OFFSETS = (0, 90, 180)          # minutes after the chosen time
LATEST_START = 20 * 60 + 59            # so every attempt falls on the same day


def attempt_times(hour: int, minute: int) -> list:
    """(hour, minute) of each scheduled attempt."""
    return [divmod(hour * 60 + minute + off, 60) for off in BACKUP_OFFSETS]


def rewrite_workflow(wf: str, hour: int, minute: int, tz: str) -> str:
    """Replace the cron entries and the TZ the job runs in. Raises ValueError if the
    workflow doesn't have the expected blocks."""
    block = "".join(f'    - cron: "{m} {h} * * *"\n      timezone: "{tz}"\n'
                    for h, m in attempt_times(hour, minute))
    wf, n_cron = re.subn(r"(?m)(^  schedule:\n(?:^    #.*\n)*)(?:^    - cron:.*\n(?:^      timezone:.*\n)?)+",
                         lambda mm: mm.group(1) + block, wf)
    wf, n_tz = re.subn(r"(?m)^(  TZ: ).*$", lambda mm: f'{mm.group(1)}"{tz}"', wf)
    if n_cron != 1 or n_tz != 1:
        raise ValueError("could not find the schedule / TZ block in the workflow")
    return wf


def main() -> int:
    if len(sys.argv) < 3:
        print('Usage: set_schedule.py "HH:MM" "IANA/Timezone"', file=sys.stderr)
        return 2
    tstr, tz = sys.argv[1].strip(), sys.argv[2].strip()
    m = re.match(r"^(\d{1,2}):(\d{2})$", tstr)
    if not m:
        print(f"ERROR: bad time '{tstr}' — use 24h HH:MM (e.g. 02:17)", file=sys.stderr)
        return 2
    H, M = int(m.group(1)), int(m.group(2))
    if not (0 <= H < 24 and 0 <= M < 60) or H * 60 + M > LATEST_START:
        print("ERROR: time out of range (use 00:00 to 20:59)", file=sys.stderr)
        return 2
    try:
        ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError):
        print(f"ERROR: unknown timezone '{tz}' (use an IANA name, e.g. Europe/Rome)", file=sys.stderr)
        return 2

    try:
        wf = rewrite_workflow(WORKFLOW.read_text(encoding="utf-8"), H, M, tz)
    except (OSError, ValueError) as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    WORKFLOW.write_text(wf, encoding="utf-8")

    # Update config.json, preserving any other keys (audio, etc.).
    cfg = {}
    if CONFIG.exists():
        try:
            cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
        except ValueError:
            cfg = {}
    cfg.pop("cron_utc", None)
    cfg["delivery_time"] = f"{H:02d}:{M:02d}"
    cfg["target_timezone"] = tz
    times = ", ".join(f"{h:02d}:{mm:02d}" for h, mm in attempt_times(H, M))
    cfg["note"] = (f"Cloud attempts at {times} {tz} (the first that runs makes the brief). GitHub "
                   "often starts scheduled runs hours late. Change with set_schedule.py or the "
                   "Command Centre; daylight saving is handled by GitHub.")
    CONFIG.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")

    print(f"Schedule set: {times} {tz}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
