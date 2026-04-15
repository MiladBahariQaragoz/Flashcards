"""
Unit tests for the CSV handler.
"""

import csv
import os
import tempfile
import pytest
from datetime import date

from backend.csv_handler import load_csv, save_csv, update_card_in_list


@pytest.fixture
def tmp_dir(tmp_path):
    """Provide a temporary directory for test CSV files."""
    return tmp_path


def _write_csv(path, rows, fieldnames=None):
    """Helper to write a CSV file."""
    if fieldnames is None and rows:
        fieldnames = list(rows[0].keys())
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


class TestLoadCSV:
    """Tests for the load_csv() function."""

    def test_load_valid_csv_with_all_columns(self, tmp_dir):
        path = str(tmp_dir / "test.csv")
        _write_csv(path, [
            {"Front": "What is 2+2?", "Back": "4", "Box": "2", "NextReviewDate": "2026-04-15"},
            {"Front": "What is 3*3?", "Back": "9", "Box": "1", "NextReviewDate": "2026-04-14"},
        ])

        result = load_csv(path)
        assert result["success"] is True
        assert len(result["cards"]) == 2
        assert result["cards"][0]["Front"] == "What is 2+2?"
        assert result["cards"][0]["Box"] == 2
        assert result["cards"][1]["NextReviewDate"] == "2026-04-14"

    def test_imputes_missing_box_column(self, tmp_dir):
        path = str(tmp_dir / "test.csv")
        _write_csv(path, [
            {"Front": "Q1", "Back": "A1"},
        ], fieldnames=["Front", "Back"])

        result = load_csv(path)
        assert result["success"] is True
        assert result["cards"][0]["Box"] == 1  # default

    def test_imputes_missing_date_column(self, tmp_dir):
        path = str(tmp_dir / "test.csv")
        _write_csv(path, [
            {"Front": "Q1", "Back": "A1"},
        ], fieldnames=["Front", "Back"])

        result = load_csv(path)
        assert result["success"] is True
        assert result["cards"][0]["NextReviewDate"] == date.today().isoformat()

    def test_error_on_missing_front_column(self, tmp_dir):
        path = str(tmp_dir / "test.csv")
        _write_csv(path, [
            {"Back": "A1", "Box": "1"},
        ], fieldnames=["Back", "Box"])

        result = load_csv(path)
        assert result["success"] is False
        assert "Front" in result["error"]

    def test_error_on_missing_back_column(self, tmp_dir):
        path = str(tmp_dir / "test.csv")
        _write_csv(path, [
            {"Front": "Q1", "Box": "1"},
        ], fieldnames=["Front", "Box"])

        result = load_csv(path)
        assert result["success"] is False
        assert "Back" in result["error"]

    def test_error_on_nonexistent_file(self):
        result = load_csv("/nonexistent/path/file.csv")
        assert result["success"] is False
        assert "not found" in result["error"]

    def test_invalid_box_defaults_to_1(self, tmp_dir):
        path = str(tmp_dir / "test.csv")
        _write_csv(path, [
            {"Front": "Q1", "Back": "A1", "Box": "abc", "NextReviewDate": "2026-04-15"},
        ])

        result = load_csv(path)
        assert result["success"] is True
        assert result["cards"][0]["Box"] == 1

    def test_box_clamped_to_valid_range(self, tmp_dir):
        path = str(tmp_dir / "test.csv")
        _write_csv(path, [
            {"Front": "Q1", "Back": "A1", "Box": "10", "NextReviewDate": "2026-04-15"},
        ])

        result = load_csv(path)
        assert result["cards"][0]["Box"] == 5  # clamped

    def test_invalid_date_defaults_to_today(self, tmp_dir):
        path = str(tmp_dir / "test.csv")
        _write_csv(path, [
            {"Front": "Q1", "Back": "A1", "Box": "1", "NextReviewDate": "not-a-date"},
        ])

        result = load_csv(path)
        assert result["cards"][0]["NextReviewDate"] == date.today().isoformat()

    def test_card_index_is_assigned(self, tmp_dir):
        path = str(tmp_dir / "test.csv")
        _write_csv(path, [
            {"Front": "Q1", "Back": "A1"},
            {"Front": "Q2", "Back": "A2"},
            {"Front": "Q3", "Back": "A3"},
        ], fieldnames=["Front", "Back"])

        result = load_csv(path)
        assert result["cards"][0]["index"] == 0
        assert result["cards"][1]["index"] == 1
        assert result["cards"][2]["index"] == 2


class TestSaveCSV:
    """Tests for the save_csv() function."""

    def test_save_and_reload(self, tmp_dir):
        path = str(tmp_dir / "test.csv")
        cards = [
            {"Front": "Q1", "Back": "A1", "Box": 2, "NextReviewDate": "2026-04-16"},
            {"Front": "Q2", "Back": "A2", "Box": 1, "NextReviewDate": "2026-04-15"},
        ]

        result = save_csv(path, cards)
        assert result["success"] is True

        # Reload and verify
        loaded = load_csv(path)
        assert loaded["success"] is True
        assert len(loaded["cards"]) == 2
        assert loaded["cards"][0]["Front"] == "Q1"
        assert loaded["cards"][0]["Box"] == 2

    def test_save_to_invalid_path(self):
        result = save_csv("/nonexistent/dir/file.csv", [])
        assert result["success"] is False


class TestUpdateCardInList:
    """Tests for update_card_in_list()."""

    def test_updates_correct_card(self):
        cards = [
            {"index": 0, "Front": "Q1", "Back": "A1", "Box": 1, "NextReviewDate": "2026-04-15"},
            {"index": 1, "Front": "Q2", "Back": "A2", "Box": 1, "NextReviewDate": "2026-04-15"},
        ]

        updated = update_card_in_list(cards, 1, 3, "2026-04-18")
        assert updated[1]["Box"] == 3
        assert updated[1]["NextReviewDate"] == "2026-04-18"
        # First card untouched
        assert updated[0]["Box"] == 1
