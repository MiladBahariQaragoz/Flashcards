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
from backend.deck_index import BOX_LEVELS, box_tally, deck_stats, scan_folder
from backend.scheduler import on_correct, on_incorrect, is_due
from backend.time_log import deck_history, folder_history, record_iteration
from backend.window_focus import is_app_foreground as window_is_foreground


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
        # Cached per-deck summary of every CSV in the open deck's folder, so the
        # mastery bars and the deck checklist stay live without re-reading the
        # siblings on every answer. Rebuilt whenever a new file is loaded.
        self._folder_files = []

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

    def open_deck_path(self, filepath: str):
        """
        Load a specific deck by path — used when switching decks from the
        folder checklist instead of the file dialog.
        """
        if not isinstance(filepath, str) or not filepath:
            return json.dumps({"success": False, "error": "No file selected."})
        return self._load_file(filepath)

    def _load_file(self, filepath: str) -> str:
        """Internal: load and validate a CSV file."""
        data = load_csv(filepath)

        if not data["success"]:
            return json.dumps(data)

        self._filepath = filepath
        self._cards = data["cards"]
        self._folder_files = scan_folder(
            os.path.dirname(os.path.abspath(filepath)),
            active_path=filepath,
            active_cards=self._cards,
        )

        return json.dumps({
            "success": True,
            "totalCards": len(self._cards),
            "fileName": os.path.basename(filepath),
            "folderName": os.path.basename(os.path.dirname(os.path.abspath(filepath))),
            "filePath": filepath,
            "error": None,
        })

    def _live_folder_files(self) -> list:
        """
        Return the cached folder summary with the active deck recomputed from
        memory, so its mastery reflects answers given in this session.
        """
        files = []
        found_active = False

        for entry in self._folder_files:
            if not entry.get("isActive"):
                files.append(entry)
                continue
            found_active = True
            files.append({**entry, "boxes": box_tally(self._cards), **deck_stats(self._cards)})

        if not found_active and self._filepath:
            files.insert(0, {
                "path": self._filepath,
                "name": os.path.basename(self._filepath),
                "boxes": box_tally(self._cards),
                "isActive": True,
                **deck_stats(self._cards),
            })

        return files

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
        (live from memory) and one for the whole folder. Each bar shades
        Box 1 (dark) → Box 5 (green).
        """
        deck_boxes = box_tally(self._cards)

        folder_boxes = {box: 0 for box in BOX_LEVELS}
        for entry in self._live_folder_files():
            for box, n in entry["boxes"].items():
                folder_boxes[box] += n

        return json.dumps({
            "success": True,
            "boxes": folder_boxes,
            "total": sum(folder_boxes.values()),
            "files": max(1, len(self._folder_files)),
            "deckBoxes": deck_boxes,
            "deckTotal": sum(deck_boxes.values()),
            "fileName": os.path.basename(self._filepath) if self._filepath else "",
        })

    # ── Folder checklist ───────────────────────────────────────────────

    def get_deck_files(self):
        """
        Return every deck in the open deck's folder for the checklist: mastery
        share, done state (more than 70% of cards in Box 2 or higher), and the
        recorded study time so far.
        """
        if not self._filepath:
            return json.dumps({"success": True, "files": [], "doneCount": 0, "total": 0})

        folder = os.path.dirname(os.path.abspath(self._filepath))
        times = folder_history(folder)

        files = []
        for entry in self._live_folder_files():
            time_info = times.get(entry["name"], {})
            files.append({
                "name": entry["name"],
                "path": entry["path"],
                "isActive": entry["isActive"],
                "total": entry["total"],
                "mastered": entry["mastered"],
                "percent": round(entry["ratio"] * 100),
                "done": entry["done"],
                "runs": time_info.get("count", 0),
                "lastSeconds": time_info.get("lastSeconds"),
                "totalSeconds": time_info.get("totalSeconds", 0),
            })

        return json.dumps({
            "success": True,
            "files": files,
            "doneCount": sum(1 for f in files if f["done"]),
            "total": len(files),
            "folderName": os.path.basename(folder),
        })

    # ── Time tracking ──────────────────────────────────────────────────

    def record_study_time(self, active_seconds, cards: int, box: int):
        """
        Store the foreground-only time spent on one completed run of the open
        deck. The frontend measures the time, pausing whenever the window is
        minimized or another window has focus.
        """
        if not self._filepath:
            return json.dumps({"success": False, "error": "No deck is open."})

        result = record_iteration(self._filepath, active_seconds, cards=cards, box=box)
        result["history"] = deck_history(self._filepath)
        return json.dumps(result)

    def is_app_foreground(self):
        """
        Report whether this app's window is the one the user is looking at.

        The embedded browser control cannot answer this reliably, so the time
        tracker polls the operating system through here. "supported" is false on
        platforms that cannot answer, and the frontend then falls back to its
        own in-page focus signals.
        """
        state = window_is_foreground()
        return json.dumps({"supported": state is not None, "foreground": state is True})

    def get_deck_time(self):
        """Return the recorded iterations and totals for the open deck."""
        if not self._filepath:
            return json.dumps({"count": 0, "totalSeconds": 0, "lastSeconds": None, "bestSeconds": None, "iterations": []})
        return json.dumps(deck_history(self._filepath))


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

    webview.start(debug=False)


if __name__ == "__main__":
    main()
