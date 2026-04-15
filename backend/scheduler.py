"""
Leitner spaced-repetition scheduler.

Box transitions:
  - Correct: advance to next box (max 5), schedule review based on interval.
  - Incorrect: reset to box 1, due tomorrow.

Intervals (days after correct answer):
  Box 1 → 2: +1 day
  Box 2 → 3: +1 day
  Box 3 → 4: +3 days
  Box 4 → 5: +7 days
  Box 5 (stay): +14 days
"""

from __future__ import annotations

from datetime import date, timedelta

# Days to add when a card in box N is answered correctly
INTERVALS = {
    1: 1,
    2: 1,
    3: 3,
    4: 7,
    5: 14,
}

MAX_BOX = 5
MIN_BOX = 1


def on_correct(current_box: int, today: date | None = None) -> tuple[int, date]:
    """
    Handle a correct answer.

    Returns:
        (new_box, next_review_date)
    """
    if today is None:
        today = date.today()

    current_box = _clamp_box(current_box)
    interval = INTERVALS[current_box]
    new_box = min(current_box + 1, MAX_BOX)
    next_review = today + timedelta(days=interval)
    return new_box, next_review


def on_incorrect(today: date | None = None) -> tuple[int, date]:
    """
    Handle an incorrect answer.

    Returns:
        (new_box, next_review_date)  — always resets to box 1, due tomorrow.
    """
    if today is None:
        today = date.today()

    next_review = today + timedelta(days=1)
    return MIN_BOX, next_review


def is_due(next_review_date: date, today: date | None = None) -> bool:
    """Check whether a card is due for review."""
    if today is None:
        today = date.today()
    return next_review_date <= today


def _clamp_box(box: int) -> int:
    """Ensure box is within valid range."""
    if box < MIN_BOX:
        return MIN_BOX
    if box > MAX_BOX:
        return MAX_BOX
    return box
