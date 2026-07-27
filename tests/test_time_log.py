"""
Unit tests for the time log — active study time per deck, per iteration.
"""

import json
import os

from backend.time_log import (
    deck_history,
    default_log_path,
    folder_history,
    read_log,
    record_iteration,
)


class TestRecordIteration:
    def test_first_recorded_run_is_iteration_one(self, tmp_path):
        log = str(tmp_path / "time_log.json")
        deck = str(tmp_path / "algebra.csv")

        result = record_iteration(deck, 245.4, cards=12, box=3, log_file=log)

        assert result["success"] is True
        assert result["iteration"] == 1
        assert result["activeSeconds"] == 245

    def test_second_run_increments_the_iteration_number(self, tmp_path):
        log = str(tmp_path / "time_log.json")
        deck = str(tmp_path / "algebra.csv")
        record_iteration(deck, 200, cards=12, box=3, log_file=log)

        result = record_iteration(deck, 150, cards=12, box=3, log_file=log)

        assert result["iteration"] == 2

    def test_reports_the_previous_run_for_comparison(self, tmp_path):
        log = str(tmp_path / "time_log.json")
        deck = str(tmp_path / "algebra.csv")
        record_iteration(deck, 200, cards=12, box=3, log_file=log)

        result = record_iteration(deck, 150, cards=12, box=3, log_file=log)

        assert result["previousSeconds"] == 200

    def test_first_run_has_no_previous_time(self, tmp_path):
        log = str(tmp_path / "time_log.json")

        result = record_iteration(str(tmp_path / "algebra.csv"), 90, cards=4, box=1, log_file=log)

        assert result["previousSeconds"] is None

    def test_stores_box_card_count_and_date(self, tmp_path):
        log = str(tmp_path / "time_log.json")
        deck = str(tmp_path / "algebra.csv")

        record_iteration(deck, 90, cards=7, box=4, log_file=log, today="2026-07-27")
        entry = deck_history(deck, log_file=log)["iterations"][0]

        assert entry["box"] == 4
        assert entry["cards"] == 7
        assert entry["date"] == "2026-07-27"

    def test_decks_are_tracked_independently(self, tmp_path):
        log = str(tmp_path / "time_log.json")
        record_iteration(str(tmp_path / "algebra.csv"), 200, cards=5, box=1, log_file=log)

        result = record_iteration(str(tmp_path / "vectors.csv"), 60, cards=5, box=1, log_file=log)

        assert result["iteration"] == 1

    def test_negative_time_is_clamped_to_zero(self, tmp_path):
        log = str(tmp_path / "time_log.json")

        result = record_iteration(str(tmp_path / "a.csv"), -40, cards=1, box=1, log_file=log)

        assert result["activeSeconds"] == 0

    def test_creates_the_log_directory_when_missing(self, tmp_path):
        log = str(tmp_path / "nested" / "dir" / "time_log.json")

        result = record_iteration(str(tmp_path / "a.csv"), 30, cards=1, box=1, log_file=log)

        assert result["success"] is True
        assert os.path.isfile(log)

    def test_relative_and_absolute_deck_paths_share_one_history(self, tmp_path, monkeypatch):
        log = str(tmp_path / "time_log.json")
        (tmp_path / "algebra.csv").write_text("Front,Back\n", encoding="utf-8")
        monkeypatch.chdir(tmp_path)
        record_iteration(str(tmp_path / "algebra.csv"), 100, cards=3, box=1, log_file=log)

        result = record_iteration("algebra.csv", 50, cards=3, box=1, log_file=log)

        assert result["iteration"] == 2


class TestDeckHistory:
    def test_unknown_deck_has_no_iterations(self, tmp_path):
        log = str(tmp_path / "time_log.json")

        history = deck_history(str(tmp_path / "never-studied.csv"), log_file=log)

        assert history["count"] == 0
        assert history["lastSeconds"] is None
        assert history["totalSeconds"] == 0

    def test_sums_active_time_across_iterations(self, tmp_path):
        log = str(tmp_path / "time_log.json")
        deck = str(tmp_path / "algebra.csv")
        record_iteration(deck, 200, cards=5, box=1, log_file=log)
        record_iteration(deck, 130, cards=5, box=2, log_file=log)

        history = deck_history(deck, log_file=log)

        assert history["count"] == 2
        assert history["totalSeconds"] == 330
        assert history["lastSeconds"] == 130

    def test_reports_the_fastest_iteration(self, tmp_path):
        log = str(tmp_path / "time_log.json")
        deck = str(tmp_path / "algebra.csv")
        record_iteration(deck, 200, cards=5, box=1, log_file=log)
        record_iteration(deck, 130, cards=5, box=2, log_file=log)
        record_iteration(deck, 180, cards=5, box=3, log_file=log)

        assert deck_history(deck, log_file=log)["bestSeconds"] == 130


class TestFolderHistory:
    def test_keys_history_by_filename_for_one_folder(self, tmp_path):
        log = str(tmp_path / "time_log.json")
        record_iteration(str(tmp_path / "algebra.csv"), 200, cards=5, box=1, log_file=log)
        record_iteration(str(tmp_path / "vectors.csv"), 60, cards=5, box=1, log_file=log)

        history = folder_history(str(tmp_path), log_file=log)

        assert history["algebra.csv"]["totalSeconds"] == 200
        assert history["vectors.csv"]["totalSeconds"] == 60

    def test_excludes_decks_from_other_folders(self, tmp_path):
        log = str(tmp_path / "time_log.json")
        other = tmp_path / "other"
        other.mkdir()
        record_iteration(str(tmp_path / "algebra.csv"), 200, cards=5, box=1, log_file=log)
        record_iteration(str(other / "vectors.csv"), 60, cards=5, box=1, log_file=log)

        history = folder_history(str(tmp_path), log_file=log)

        assert list(history) == ["algebra.csv"]


class TestCorruptLog:
    def test_unreadable_log_is_treated_as_empty(self, tmp_path):
        log = str(tmp_path / "time_log.json")
        with open(log, "w", encoding="utf-8") as f:
            f.write("{not json at all")

        assert read_log(log) == {}

    def test_recording_over_a_corrupt_log_still_works(self, tmp_path):
        log = str(tmp_path / "time_log.json")
        with open(log, "w", encoding="utf-8") as f:
            f.write("{not json at all")

        result = record_iteration(str(tmp_path / "a.csv"), 30, cards=1, box=1, log_file=log)

        assert result["iteration"] == 1
        with open(log, "r", encoding="utf-8") as f:
            assert isinstance(json.load(f), dict)


class TestDefaultLogPath:
    def test_default_log_path_is_absolute_json_file(self):
        path = default_log_path()

        assert os.path.isabs(path)
        assert path.endswith(".json")
