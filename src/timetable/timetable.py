"""Module containing the Timetable class."""

from datetime import date
from pathlib import Path

from database import DB_PATH, delete_lesson, get_lessons, save_lessons
from models import WEEKDAYS, Lesson


class Timetable:
    """Manage the personal timetable of one user."""

    def __init__(self, user_id: int, path: Path = DB_PATH) -> None:
        """Create a timetable for the given user."""
        self.user_id = user_id
        self.path = path

    def get_lessons(self) -> list[Lesson]:
        """Return all lessons of the user sorted by start time."""
        return get_lessons(self.user_id, self.path)

    def get_lessons_on(self, weekday: str) -> list[Lesson]:
        """Return all lessons on a weekday, for example "Monday"."""
        if weekday not in WEEKDAYS:
            raise ValueError(f"Unknown weekday: {weekday}")

        return [lesson for lesson in self.get_lessons() if lesson.weekday == weekday]

    def get_missed_lessons(self, day: date) -> list[Lesson]:
        """Return all lessons on the given day, i.e. the lessons you would miss if you went skiing that day."""
        missed_lessons = []
        for lesson in self.get_lessons():
            # Use the local date, otherwise a lesson right after midnight
            # (Swiss time) would be counted for the previous day in UTC.
            if lesson.day == day:
                missed_lessons.append(lesson)
        return missed_lessons

    def add_lesson(self, lesson: Lesson) -> None:
        """Add a new lesson to the timetable."""
        self._check_lesson(lesson)

        if self._find_lesson(lesson.event_id) is not None:
            raise ValueError("A lesson with this ID already exists.")

        save_lessons(self.user_id, [lesson], self.path)

    def update_lesson(self, lesson: Lesson) -> None:
        """Replace an existing lesson with the same ID."""
        self._check_lesson(lesson)

        if self._find_lesson(lesson.event_id) is None:
            raise ValueError("Lesson not found.")

        save_lessons(self.user_id, [lesson], self.path)

    def remove_lesson(self, event_id: str) -> None:
        """Remove a lesson from the timetable."""
        delete_lesson(self.user_id, event_id, self.path)

    def _find_lesson(self, event_id: str) -> Lesson | None:
        """Return the lesson with the given ID or None if it does not exist."""
        for lesson in self.get_lessons():
            if lesson.event_id == event_id:
                return lesson
        return None

    @staticmethod
    def _check_lesson(lesson: Lesson) -> None:
        """Check that a lesson has valid values."""
        if not lesson.event_id.strip():
            raise ValueError("Event ID must not be empty.")

        if not lesson.subject_name.strip():
            raise ValueError("Subject name must not be empty.")

        if lesson.end <= lesson.start:
            raise ValueError("A lesson must end after it starts.")

        if lesson.start.date() != lesson.end.date():
            raise ValueError("A lesson must start and end on the same day.")
