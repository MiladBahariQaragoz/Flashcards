"""
Offline Math Flashcard App — Entry Point

Launches a pywebview native desktop window serving the frontend.
Exposes a Python API to the JavaScript frontend for all file I/O and scheduling.
"""

import glob
import json
import os
import sys
import webview
from datetime import date

# Ensure project root is importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.csv_handler import load_csv, save_csv, update_card_in_list
from backend.scheduler import on_correct, on_incorrect, is_due


def _resource_path(relative_path: str) -> str:
    """Return an absolute resource path for dev and frozen (PyInstaller) modes."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        base_dir = sys._MEIPASS
    else:
        base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, relative_path)


class FlashcardAPI:
    """
    API exposed to the JS frontend via window.pywebview.api.
    All methods return JSON-serializable dicts.
    """

    def __init__(self):
        self._filepath = None
        self._cards = []
        # Cached box tally of every *other* CSV in the deck's folder, so the
        # folder-wide mastery bar stays live without re-reading siblings on
        # every answer. Rebuilt whenever a new file is loaded.
        self._sibling_boxes = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        self._folder_file_count = 0

    # ── File Operations ────────────────────────────────────────────────

    def pick_file(self):
        """Open a native file dialog and load the selected CSV."""
        result = webview.windows[0].create_file_dialog(
            webview.OPEN_DIALOG,
            file_types=("CSV Files (*.csv)",),
        )

        if not result or len(result) == 0:
            return json.dumps({"success": False, "error": "No file selected."})

        filepath = result[0]
        return self._load_file(filepath)

    def _load_file(self, filepath: str) -> str:
        """Internal: load and validate a CSV file."""
        data = load_csv(filepath)

        if not data["success"]:
            return json.dumps(data)

        self._filepath = filepath
        self._cards = data["cards"]
        self._scan_siblings()

        return json.dumps({
            "success": True,
            "totalCards": len(self._cards),
            "error": None,
        })

    def _scan_siblings(self):
        """
        Tally box levels across every *other* CSV in the same folder as the
        loaded deck, caching the result. Used by the folder-wide mastery bar.
        Sibling files are read with the same loader as the active deck, so
        column imputation and box parsing behave identically.
        """
        self._sibling_boxes = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        self._folder_file_count = 1  # the active deck counts too

        folder = os.path.dirname(self._filepath)
        try:
            paths = glob.glob(os.path.join(folder, "*.csv"))
        except OSError:
            return

        current = os.path.normcase(os.path.abspath(self._filepath))
        for path in paths:
            if os.path.normcase(os.path.abspath(path)) == current:
                continue
            data = load_csv(path)
            if not data["success"]:
                continue
            self._folder_file_count += 1
            for card in data["cards"]:
                box = card["Box"]
                if box in self._sibling_boxes:
                    self._sibling_boxes[box] += 1

    # ── Study Session ──────────────────────────────────────────────────

    def get_due_cards(self):
        """Return all cards that are due for review today."""
        today = date.today()
        due = []

        for card in self._cards:
            review_date = date.fromisoformat(card["NextReviewDate"])
            if is_due(review_date, today):
                due.append(card)

        return json.dumps({"cards": due, "count": len(due)})

    def get_cards_by_box(self, box: int):
        """
        Return all cards currently in the selected Leitner box.

        Args:
            box: Box number (1-5)
        """
        if not isinstance(box, int) or box < 1 or box > 5:
            return json.dumps({"success": False, "cards": [], "count": 0, "error": "Invalid box. Please select a box from 1 to 5."})

        cards = [card for card in self._cards if card["Box"] == box]
        return json.dumps({"success": True, "cards": cards, "count": len(cards), "box": box, "error": None})

    def answer_card(self, card_index: int, correct: bool):
        """
        Process an answer for a card.

        Args:
            card_index: The index of the card in the cards list.
            correct: True if the user answered correctly.

        Returns:
            JSON with updated card info and save status.
        """
        today = date.today()

        # Find the card
        card = None
        for c in self._cards:
            if c["index"] == card_index:
                card = c
                break

        if card is None:
            return json.dumps({"success": False, "error": f"Card {card_index} not found."})

        current_box = card["Box"]

        if correct:
            new_box, next_review = on_correct(current_box, today)
        else:
            new_box, next_review = on_incorrect(today)

        next_review_str = next_review.isoformat()

        # Update in memory
        self._cards = update_card_in_list(self._cards, card_index, new_box, next_review_str)

        # Persist to CSV immediately
        save_result = save_csv(self._filepath, self._cards)

        return json.dumps({
            "success": True,
            "newBox": new_box,
            "nextReviewDate": next_review_str,
            "saveError": save_result.get("error"),
        })

    def get_stats(self):
        """Return summary statistics for the current deck."""
        if not self._cards:
            return json.dumps({"total": 0, "due": 0, "boxes": {}})

        today = date.today()
        due_count = 0
        box_counts = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}

        for card in self._cards:
            review_date = date.fromisoformat(card["NextReviewDate"])
            if is_due(review_date, today):
                due_count += 1
            box_counts[card["Box"]] = box_counts.get(card["Box"], 0) + 1

        return json.dumps({
            "total": len(self._cards),
            "due": due_count,
            "boxes": box_counts,
        })

    def get_folder_progress(self):
        """
        Return box distributions for the mastery bars: one for the active deck
        (live from memory) and one for the whole folder (active deck plus the
        cached sibling tally). Each bar shades Box 1 (dark) → Box 5 (green).
        """
        deck_boxes = {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}
        for card in self._cards:
            box = card["Box"]
            if box in deck_boxes:
                deck_boxes[box] += 1

        folder_boxes = dict(self._sibling_boxes)
        for box, n in deck_boxes.items():
            folder_boxes[box] += n

        return json.dumps({
            "success": True,
            "boxes": folder_boxes,
            "total": sum(folder_boxes.values()),
            "files": self._folder_file_count,
            "deckBoxes": deck_boxes,
            "deckTotal": sum(deck_boxes.values()),
        })


def main():
    api = FlashcardAPI()

    index_path = _resource_path(os.path.join("frontend", "index.html"))

    window = webview.create_window(
        title="FlashCard — Offline Math Study",
        url=index_path,
        js_api=api,
        width=960,
        height=700,
        min_size=(600, 500),
    )

    # When frozen (PyInstaller), pin the Qt/WebEngine backend so the bundle is
    # self-contained. In dev, let pywebview auto-detect the available backend.
    gui = "qt" if getattr(sys, "frozen", False) else None
    webview.start(gui=gui, debug=False)


if __name__ == "__main__":
    main()
