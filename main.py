"""
Offline Math Flashcard App — Entry Point

Launches a pywebview native desktop window serving the frontend.
Exposes a Python API to the JavaScript frontend for all file I/O and scheduling.
"""

import json
import os
import sys
import webview
from datetime import date

# Ensure project root is importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.csv_handler import load_csv, save_csv, update_card_in_list
from backend.scheduler import on_correct, on_incorrect, is_due


class FlashcardAPI:
    """
    API exposed to the JS frontend via window.pywebview.api.
    All methods return JSON-serializable dicts.
    """

    def __init__(self):
        self._filepath = None
        self._cards = []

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

        return json.dumps({
            "success": True,
            "totalCards": len(self._cards),
            "error": None,
        })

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


def main():
    api = FlashcardAPI()

    frontend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")
    index_path = os.path.join(frontend_dir, "index.html")

    window = webview.create_window(
        title="FlashCard — Offline Math Study",
        url=index_path,
        js_api=api,
        width=960,
        height=700,
        min_size=(600, 500),
    )

    webview.start(debug=False)


if __name__ == "__main__":
    main()
