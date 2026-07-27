"""
Deck index — folder-level view of every flashcard CSV sitting next to the open deck.

Feeds the deck checklist: a deck is considered "done" once more than 70% of its
cards have graduated out of Box 1, i.e. sit in Box 2 or higher.
"""

from __future__ import annotations

import glob
import os
from typing import Any

from backend.csv_handler import load_csv

# A card has left the "still learning" pile once it reaches this box.
MASTERED_BOX = 2
# Share of mastered cards a deck must exceed to count as done.
DONE_THRESHOLD = 0.7

BOX_LEVELS = (1, 2, 3, 4, 5)


def box_tally(cards: list[dict]) -> dict[int, int]:
    """Count how many cards sit in each Leitner box."""
    tally = {box: 0 for box in BOX_LEVELS}
    for card in cards:
        box = card.get("Box")
        if box in tally:
            tally[box] += 1
    return tally


def deck_stats(cards: list[dict]) -> dict[str, Any]:
    """
    Summarize one deck's mastery.

    Returns total cards, how many are in Box 2+, that share as a ratio, and
    whether the deck exceeds the done threshold.
    """
    total = len(cards)
    mastered = sum(1 for card in cards if card.get("Box", 1) >= MASTERED_BOX)
    ratio = mastered / total if total else 0.0

    return {
        "total": total,
        "mastered": mastered,
        "ratio": ratio,
        "done": total > 0 and ratio > DONE_THRESHOLD,
    }


def scan_folder(
    folder: str,
    active_path: str | None = None,
    active_cards: list[dict] | None = None,
) -> list[dict[str, Any]]:
    """
    Read every valid flashcard CSV in a folder and summarize each one.

    Args:
        folder: Directory to scan.
        active_path: Path of the deck currently open, flagged with isActive.
        active_cards: In-memory cards for the active deck. Used instead of
            re-reading it from disk so unsaved box changes show immediately.

    Returns:
        One entry per readable CSV, sorted by filename. Unreadable files and
        files missing the Front/Back columns are skipped.
    """
    try:
        paths = glob.glob(os.path.join(folder, "*.csv"))
    except OSError:
        return []

    active_key = _key(active_path) if active_path else None
    entries = []

    for path in sorted(paths, key=lambda p: os.path.basename(p).casefold()):
        is_active = active_key is not None and _key(path) == active_key

        if is_active and active_cards is not None:
            cards = active_cards
        else:
            data = load_csv(path)
            if not data["success"]:
                continue
            cards = data["cards"]

        stats = deck_stats(cards)
        entries.append({
            "path": path,
            "name": os.path.basename(path),
            "boxes": box_tally(cards),
            "isActive": is_active,
            **stats,
        })

    return entries


def _key(path: str) -> str:
    """Normalize a path for case-insensitive comparison across platforms."""
    return os.path.normcase(os.path.abspath(path))
