"""Shared data models for StundenplanB."""

from dataclasses import dataclass, field
from datetime import datetime, time

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


@dataclass
class Lesson:
    """Represent a scheduled lesson."""

    event_id: str
    subject_id: str
    subject_name: str
    start: datetime
    end: datetime
    is_exam: bool = False
    location: str = ""
    description: str = ""

    @property
    def weekday(self) -> str:
        """Return the weekday of the lesson, for example "Monday"."""
        return WEEKDAYS[self.start.weekday()]

    @property
    def start_time(self) -> time:
        """Return only the start time of the lesson."""
        return self.start.time()

    @property
    def end_time(self) -> time:
        """Return only the end time of the lesson."""
        return self.end.time()


@dataclass
class SubjectPreferences:
    """Represent personal subject preferences."""

    subject_id: str
    importance: int | None = None
    recorded: bool | None = None
    can_catch_up: bool | None = None


@dataclass
class Recommendation:
    """Represent the result of the ski day recommendation engine.

    All scores use a scale from 0 to 10.
    """

    score: float
    label: str
    ski_conditions_score: float
    academic_cost: float
    reasons: list[str] = field(default_factory=list)
