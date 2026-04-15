"""
CSV handler for flashcard data.

Responsibilities:
  - Load a CSV file and validate that Front/Back columns exist.
  - Impute missing Box and NextReviewDate columns with defaults.
  - Save updated card data back to the CSV file.
  - Detect file-lock errors and surface them gracefully.
"""

from __future__ import annotations

import csv
import os
from datetime import date
from typing import Any

REQUIRED_COLUMNS = {"Front", "Back"}
ALL_COLUMNS = ["Front", "Back", "Box", "NextReviewDate"]
DEFAULT_BOX = 1


def load_csv(filepath: str) -> dict[str, Any]:
    """
    Load and validate a CSV flashcard file.

    Returns a dict:
        {
            "success": bool,
            "cards": list[dict],   # each card has Front, Back, Box, NextReviewDate
            "error": str | None
        }
    """
    if not os.path.isfile(filepath):
        return {"success": False, "cards": [], "error": f"File not found: {filepath}"}

    try:
        with open(filepath, "r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames is None:
                return {"success": False, "cards": [], "error": "CSV file is empty."}

            headers = set(reader.fieldnames)

            missing = REQUIRED_COLUMNS - headers
            if missing:
                return {
                    "success": False,
                    "cards": [],
                    "error": f"CSV is missing required columns: {', '.join(sorted(missing))}",
                }

            today_str = date.today().isoformat()
            cards = []
            for i, row in enumerate(reader):
                card = {
                    "index": i,
                    "Front": row.get("Front", "").strip(),
                    "Back": row.get("Back", "").strip(),
                    "Box": _parse_box(row.get("Box")),
                    "NextReviewDate": _parse_date(row.get("NextReviewDate"), today_str),
                }
                cards.append(card)

            return {"success": True, "cards": cards, "error": None}

    except PermissionError:
        return {
            "success": False,
            "cards": [],
            "error": "Cannot read the file — it may be locked by another application (e.g. Excel). Please close it and try again.",
        }
    except Exception as e:
        return {"success": False, "cards": [], "error": f"Error reading CSV: {str(e)}"}


def save_csv(filepath: str, cards: list[dict]) -> dict[str, Any]:
    """
    Save the full list of cards back to the CSV file.

    Returns:
        {"success": bool, "error": str | None}
    """
    try:
        with open(filepath, "w", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=ALL_COLUMNS)
            writer.writeheader()
            for card in cards:
                writer.writerow(
                    {
                        "Front": card.get("Front", ""),
                        "Back": card.get("Back", ""),
                        "Box": card.get("Box", DEFAULT_BOX),
                        "NextReviewDate": card.get("NextReviewDate", date.today().isoformat()),
                    }
                )
        return {"success": True, "error": None}

    except PermissionError:
        return {
            "success": False,
            "error": "Cannot save — the file is locked by another application. Your progress will not be saved until the file is closed.",
        }
    except Exception as e:
        return {"success": False, "error": f"Error saving CSV: {str(e)}"}


def update_card_in_list(cards: list[dict], index: int, new_box: int, new_date: str) -> list[dict]:
    """Update a single card's Box and NextReviewDate in the cards list."""
    for card in cards:
        if card["index"] == index:
            card["Box"] = new_box
            card["NextReviewDate"] = new_date
            break
    return cards


# ── Helpers ────────────────────────────────────────────────────────────────

def _parse_box(value: str | None) -> int:
    """Parse box value, defaulting to 1 if missing or invalid."""
    if value is None or value.strip() == "":
        return DEFAULT_BOX
    try:
        b = int(value)
        return max(1, min(5, b))
    except ValueError:
        return DEFAULT_BOX


def _parse_date(value: str | None, default: str) -> str:
    """Parse a date string, returning default if missing or invalid."""
    if value is None or value.strip() == "":
        return default
    stripped = value.strip()
    # Quick validation: try parsing
    try:
        date.fromisoformat(stripped)
        return stripped
    except ValueError:
        return default
