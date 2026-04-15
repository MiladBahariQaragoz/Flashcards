"""
Unit tests for the Leitner spaced-repetition scheduler.
"""

import pytest
from datetime import date, timedelta
from backend.scheduler import on_correct, on_incorrect, is_due, _clamp_box


class TestOnCorrect:
    """Tests for the on_correct() function."""

    def test_box1_advances_to_box2_plus_1_day(self):
        today = date(2026, 4, 15)
        new_box, next_review = on_correct(1, today)
        assert new_box == 2
        assert next_review == date(2026, 4, 16)

    def test_box2_advances_to_box3_plus_1_day(self):
        today = date(2026, 4, 15)
        new_box, next_review = on_correct(2, today)
        assert new_box == 3
        assert next_review == date(2026, 4, 16)

    def test_box3_advances_to_box4_plus_3_days(self):
        today = date(2026, 4, 15)
        new_box, next_review = on_correct(3, today)
        assert new_box == 4
        assert next_review == date(2026, 4, 18)

    def test_box4_advances_to_box5_plus_7_days(self):
        today = date(2026, 4, 15)
        new_box, next_review = on_correct(4, today)
        assert new_box == 5
        assert next_review == date(2026, 4, 22)

    def test_box5_stays_at_box5_plus_14_days(self):
        today = date(2026, 4, 15)
        new_box, next_review = on_correct(5, today)
        assert new_box == 5
        assert next_review == date(2026, 4, 29)

    def test_invalid_box_below_min_is_clamped(self):
        today = date(2026, 4, 15)
        new_box, next_review = on_correct(0, today)
        assert new_box == 2  # clamped to 1, then advanced
        assert next_review == date(2026, 4, 16)

    def test_invalid_box_above_max_is_clamped(self):
        today = date(2026, 4, 15)
        new_box, next_review = on_correct(10, today)
        assert new_box == 5  # clamped to 5, stays
        assert next_review == date(2026, 4, 29)


class TestOnIncorrect:
    """Tests for the on_incorrect() function."""

    def test_resets_to_box1_due_tomorrow(self):
        today = date(2026, 4, 15)
        new_box, next_review = on_incorrect(today)
        assert new_box == 1
        assert next_review == date(2026, 4, 16)

    def test_works_at_month_boundary(self):
        today = date(2026, 4, 30)
        new_box, next_review = on_incorrect(today)
        assert new_box == 1
        assert next_review == date(2026, 5, 1)


class TestIsDue:
    """Tests for the is_due() function."""

    def test_card_due_today(self):
        today = date(2026, 4, 15)
        assert is_due(date(2026, 4, 15), today) is True

    def test_card_overdue(self):
        today = date(2026, 4, 15)
        assert is_due(date(2026, 4, 10), today) is True

    def test_card_not_yet_due(self):
        today = date(2026, 4, 15)
        assert is_due(date(2026, 4, 20), today) is False


class TestClampBox:
    """Tests for the _clamp_box() helper."""

    def test_clamp_below_min(self):
        assert _clamp_box(0) == 1
        assert _clamp_box(-5) == 1

    def test_clamp_above_max(self):
        assert _clamp_box(6) == 5
        assert _clamp_box(100) == 5

    def test_valid_values_unchanged(self):
        for box in range(1, 6):
            assert _clamp_box(box) == box
