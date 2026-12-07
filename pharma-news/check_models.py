#!/usr/bin/env python3
"""
Warn when a Gemini model the brief uses is being retired.

Google can keep answering requests for a retired model name using a different model,
and the reply still carries the old name, so the run itself cannot tell. This reads
Google's published deprecation list instead and exits non-zero (so the Heartbeat
workflow fails and GitHub emails you) when the main or a backup model has already been
rerouted, shuts down soon, or is no longer listed.

Usage:   python3 pharma-news/check_models.py
Tune:    GEMINI_MODEL (env) — the main model, if not the default.
         WARN_DAYS (env, default 30) — how far ahead to warn about a shutdown date.

Stdlib only — no pip installs.
"""

import datetime as dt
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "engine"))
from run_digest import model_chain  # noqa: E402

PAGE = "https://ai.google.dev/gemini-api/docs/deprecations.md.txt"


def parse_deprecations(text: str) -> dict:
    """{model name: [(shutdown date cell, replacement cell), ...]} from the page's tables.

    A table row is a run of "* cell" lines (model, release, shutdown, replacement);
    rows are separated by "---"."""
    rows = {}
    for table in re.findall(r"\{% table %\}(.*?)\{% /table %\}", text, re.S):
        for block in re.split(r"(?m)^\s*---\s*$", table):
            cells = [c.strip() for c in re.findall(r"(?m)^\s*\*(?: (.*))?$", block)]
            name = re.match(r"`([^`]+)`", cells[0]) if cells else None
            if name and len(cells) >= 3:
                replacement = cells[3] if len(cells) > 3 else ""
                rows.setdefault(name[1], []).append((cells[2], replacement))
    return rows


def _date(cell: str):
    try:
        return dt.datetime.strptime(cell.strip(), "%B %d, %Y").date()
    except ValueError:
        return None


def problems(rows: dict, models: list, today: dt.date, warn_days: int) -> list:
    """One message per model that needs attention."""
    found = []
    for model in models:
        if model not in rows:
            found.append(f"{model}: not on Google's list - check that it still exists")
            continue
        for shutdown, replacement in rows[model]:
            when = _date(shutdown)
            use = re.match(r"`([^`]+)`", replacement)
            advice = f" Google suggests {use[1]}." if use else ""
            if "route" in replacement.lower() and (when is None or when <= today):
                found.append(f"{model}: Google now answers this name with another model.{advice}")
            elif when and (when - today).days <= warn_days:
                found.append(f"{model}: shutdown date {when}.{advice}")
            else:
                continue
            break
    return found


def fetch_page() -> str:
    req = urllib.request.Request(PAGE, headers={"User-Agent": "pharma-digest/1.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read(2 * 1024 * 1024).decode("utf-8", "replace")


def main() -> int:
    models = model_chain(dict(os.environ), "gemini")
    try:
        rows = parse_deprecations(fetch_page())
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            print(f"ERROR: Google's deprecation page has moved ({e.code}): {PAGE}", file=sys.stderr)
            return 1
        print(f"SKIPPED: could not read Google's deprecation page ({e.code}).")
        return 0
    except OSError as e:
        print(f"SKIPPED: could not read Google's deprecation page ({e}).")
        return 0
    if not rows:
        print(f"ERROR: no model tables found - the page layout may have changed: {PAGE}",
              file=sys.stderr)
        return 1
    found = problems(rows, models, dt.date.today(), int(os.environ.get("WARN_DAYS", "30")))
    if not found:
        print(f"OK: no retirement due for {', '.join(models)}")
        return 0
    for msg in found:
        print(f"ERROR: {msg}", file=sys.stderr)
    print("Change the GEMINI_MODEL repository variable and/or PROVIDERS in engine/run_digest.py.",
          file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
