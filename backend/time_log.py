"""
Time log — how long each deck took, per iteration.

An iteration is one completed study run over a deck. Only time the app window
was actually in the foreground is counted; the frontend measures that and hands
the total here.

The log is a single JSON file kept outside the deck folders, so study folders
stay clean and portable:

    {
      "<absolute deck path>": {
        "iterations": [
          {"date": "2026-07-27", "box": 3, "cards": 12, "activeSeconds": 245}
        ]
      }
    }
"""

from __future__ import annotations

import json
import os
from datetime import date
from typing import Any

APP_DIR_NAME = "FlashCard"
LOG_FILE_NAME = "time_log.json"


def default_log_path() -> str:
    """Return the per-user log location, outside any deck folder."""
    base = os.environ.get("APPDATA") or os.environ.get("XDG_DATA_HOME")
    if not base:
        base = os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(base, APP_DIR_NAME, LOG_FILE_NAME)


def read_log(log_file: str | None = None) -> dict[str, Any]:
    """Load the whole log. A missing or corrupt log reads as empty."""
    path = log_file or default_log_path()
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def record_iteration(
    deck_path: str,
    active_seconds: float,
    cards: int,
    box: int,
    log_file: str | None = None,
    today: str | None = None,
) -> dict[str, Any]:
    """
    Append one completed run for a deck.

    Args:
        deck_path: Path of the deck that was studied.
        active_seconds: Foreground-only time spent on the run.
        cards: How many cards were reviewed.
        box: Which Leitner box was studied.
        log_file: Override the log location (used by tests).
        today: Override the recorded date (used by tests).

    Returns:
        {"success", "iteration", "activeSeconds", "previousSeconds", "error"}
        where iteration is this run's 1-based number for the deck.
    """
    path = log_file or default_log_path()
    log = read_log(path)
    key = _key(deck_path)

    entry = log.get(key)
    if not isinstance(entry, dict):
        entry = {}
    runs = entry.get("iterations")
    if not isinstance(runs, list):
        runs = []

    previous = runs[-1].get("activeSeconds") if runs else None
    seconds = _clean_seconds(active_seconds)

    runs.append({
        "date": today or date.today().isoformat(),
        "box": box,
        "cards": cards,
        "activeSeconds": seconds,
    })
    entry["iterations"] = runs
    entry["name"] = os.path.basename(deck_path)
    log[key] = entry

    save = _write_log(path, log)

    return {
        "success": save["success"],
        "iteration": len(runs),
        "activeSeconds": seconds,
        "previousSeconds": previous,
        "error": save["error"],
    }


def deck_history(deck_path: str, log_file: str | None = None) -> dict[str, Any]:
    """Return one deck's recorded iterations plus totals for the UI."""
    runs = _runs_for(read_log(log_file), _key(deck_path))
    return _summarize(runs)


def folder_history(folder: str, log_file: str | None = None) -> dict[str, dict[str, Any]]:
    """
    Return per-deck history for one folder only, keyed by filename.

    Used by the deck checklist, which lists decks by name rather than path.
    """
    log = read_log(log_file)
    folder_key = _key(folder)
    history = {}

    for key in log:
        if _key(os.path.dirname(key)) != folder_key:
            continue
        history[os.path.basename(key)] = _summarize(_runs_for(log, key))

    return history


# ── Helpers ────────────────────────────────────────────────────────────────

def _summarize(runs: list[dict]) -> dict[str, Any]:
    """Fold a deck's iteration list into the totals the UI shows."""
    times = [_clean_seconds(r.get("activeSeconds", 0)) for r in runs]
    return {
        "iterations": runs,
        "count": len(runs),
        "totalSeconds": sum(times),
        "lastSeconds": times[-1] if times else None,
        "bestSeconds": min(times) if times else None,
    }


def _runs_for(log: dict, key: str) -> list[dict]:
    """Pull one deck's iteration list out of the log, tolerating bad shapes."""
    entry = log.get(key)
    if not isinstance(entry, dict):
        return []
    runs = entry.get("iterations")
    return [r for r in runs if isinstance(r, dict)] if isinstance(runs, list) else []


def _write_log(path: str, log: dict) -> dict[str, Any]:
    """Persist the log, creating its directory if needed."""
    try:
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(log, f, indent=2)
        return {"success": True, "error": None}
    except OSError as e:
        return {"success": False, "error": f"Could not save the time log: {e}"}


def _clean_seconds(value: Any) -> int:
    """Coerce a duration to a non-negative whole number of seconds."""
    try:
        return max(0, int(round(float(value))))
    except (TypeError, ValueError):
        return 0


def _key(path: str) -> str:
    """Normalize a path so the same deck always maps to one log entry."""
    return os.path.normcase(os.path.abspath(path))
