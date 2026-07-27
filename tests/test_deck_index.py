"""
Unit tests for the deck index — per-file mastery stats used by the deck checklist.
"""

import csv

from backend.deck_index import box_tally, deck_stats, scan_folder


def _write_csv(path, rows, fieldnames=None):
    """Helper to write a CSV file."""
    if fieldnames is None:
        fieldnames = ["Front", "Back", "Box", "NextReviewDate"]
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _cards(*boxes):
    """Build a minimal card list with the given box levels."""
    return [{"index": i, "Front": "q", "Back": "a", "Box": b, "NextReviewDate": "2026-07-27"}
            for i, b in enumerate(boxes)]


def _deck_rows(*boxes):
    """Build CSV rows with the given box levels."""
    return [{"Front": f"q{i}", "Back": f"a{i}", "Box": b, "NextReviewDate": "2026-07-27"}
            for i, b in enumerate(boxes)]


class TestDeckStats:
    """A deck counts as done when more than 70% of its cards sit in Box 2 or higher."""

    def test_counts_cards_in_box_two_or_higher_as_mastered(self):
        stats = deck_stats(_cards(1, 1, 2, 3, 5))
        assert stats["mastered"] == 3
        assert stats["total"] == 5

    def test_eight_of_ten_mastered_is_done(self):
        stats = deck_stats(_cards(2, 2, 2, 2, 2, 3, 4, 5, 1, 1))
        assert stats["done"] is True

    def test_exactly_seventy_percent_is_not_done(self):
        stats = deck_stats(_cards(2, 2, 2, 2, 2, 2, 2, 1, 1, 1))
        assert stats["ratio"] == 0.7
        assert stats["done"] is False

    def test_seventy_one_percent_is_done(self):
        # 5 of 7 mastered = 71.4%
        stats = deck_stats(_cards(2, 2, 3, 4, 5, 1, 1))
        assert stats["done"] is True

    def test_empty_deck_is_not_done(self):
        stats = deck_stats([])
        assert stats["total"] == 0
        assert stats["ratio"] == 0.0
        assert stats["done"] is False


class TestBoxTally:
    def test_tallies_every_box_level(self):
        assert box_tally(_cards(1, 1, 3, 5, 5)) == {1: 2, 2: 0, 3: 1, 4: 0, 5: 2}

    def test_empty_deck_tallies_zeros(self):
        assert box_tally([]) == {1: 0, 2: 0, 3: 0, 4: 0, 5: 0}


class TestScanFolder:
    def test_lists_every_csv_in_the_folder_sorted_by_name(self, tmp_path):
        _write_csv(str(tmp_path / "vectors.csv"), _deck_rows(1))
        _write_csv(str(tmp_path / "algebra.csv"), _deck_rows(1))

        files = scan_folder(str(tmp_path))

        assert [f["name"] for f in files] == ["algebra.csv", "vectors.csv"]

    def test_marks_a_mastered_deck_as_done(self, tmp_path):
        _write_csv(str(tmp_path / "done.csv"), _deck_rows(3, 3, 3, 1))
        _write_csv(str(tmp_path / "fresh.csv"), _deck_rows(1, 1, 1, 1))

        by_name = {f["name"]: f for f in scan_folder(str(tmp_path))}

        assert by_name["done.csv"]["done"] is True
        assert by_name["fresh.csv"]["done"] is False

    def test_ignores_non_csv_files(self, tmp_path):
        _write_csv(str(tmp_path / "deck.csv"), _deck_rows(1))
        (tmp_path / "notes.txt").write_text("not a deck", encoding="utf-8")

        files = scan_folder(str(tmp_path))

        assert [f["name"] for f in files] == ["deck.csv"]

    def test_skips_files_without_front_back_headers(self, tmp_path):
        _write_csv(str(tmp_path / "deck.csv"), _deck_rows(1))
        _write_csv(str(tmp_path / "broken.csv"), [{"Question": "q"}], fieldnames=["Question"])

        files = scan_folder(str(tmp_path))

        assert [f["name"] for f in files] == ["deck.csv"]

    def test_flags_the_active_deck(self, tmp_path):
        active = str(tmp_path / "active.csv")
        _write_csv(active, _deck_rows(1))
        _write_csv(str(tmp_path / "other.csv"), _deck_rows(1))

        by_name = {f["name"]: f for f in scan_folder(str(tmp_path), active_path=active)}

        assert by_name["active.csv"]["isActive"] is True
        assert by_name["other.csv"]["isActive"] is False

    def test_uses_in_memory_cards_for_the_active_deck(self, tmp_path):
        """Unsaved box changes must show up without re-reading the file."""
        active = str(tmp_path / "active.csv")
        _write_csv(active, _deck_rows(1, 1, 1, 1))

        files = scan_folder(str(tmp_path), active_path=active, active_cards=_cards(4, 4, 4, 1))
        entry = files[0]

        assert entry["mastered"] == 3
        assert entry["done"] is True

    def test_returns_box_tally_per_file(self, tmp_path):
        _write_csv(str(tmp_path / "deck.csv"), _deck_rows(1, 2, 2))

        entry = scan_folder(str(tmp_path))[0]

        assert entry["boxes"] == {1: 1, 2: 2, 3: 0, 4: 0, 5: 0}
        assert entry["total"] == 3

    def test_missing_folder_returns_empty_list(self, tmp_path):
        assert scan_folder(str(tmp_path / "nope")) == []
