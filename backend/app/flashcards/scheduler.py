"""Simplified SM-2: the next state of a card after a grade."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

Grade = Literal["again", "hard", "good", "easy"]
MIN_EASE = 1.3
AGAIN_DELAY = timedelta(minutes=10)


@dataclass(frozen=True)
class Review:
    interval_days: int
    ease: float
    reps: int
    due_at: datetime


def _round(x: float) -> int:
    return int(x + 0.5)  # half up, so 7.5 is always 8


def review(
    interval_days: int, ease: float, reps: int, grade: Grade, now: datetime
) -> Review:
    if grade == "again":
        return Review(0, max(MIN_EASE, round(ease - 0.2, 2)), 0, now + AGAIN_DELAY)
    if grade == "hard":
        days = max(1, _round(interval_days * 1.2))
        ease = max(MIN_EASE, round(ease - 0.15, 2))
    else:
        days = 1 if reps == 0 else 3 if reps == 1 else _round(interval_days * ease)
        if grade == "easy":
            days = _round(days * 1.3)
            ease = round(ease + 0.15, 2)
    return Review(days, ease, reps + 1, now + timedelta(days=days))
