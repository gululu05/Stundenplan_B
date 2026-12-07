from datetime import UTC, datetime
from pathlib import Path

import pytest

from database import create_user, init_database
from models import Lesson
from timetable import Timetable


def create_timetable(tmp_path: Path) -> Timetable:
    db_path = tmp_path / "test.db"
    init_database(db_path)
    user_id = create_user("Student", db_path)
    return Timetable(user_id, db_path)


def create_lesson(event_id: str = "event_1", day: int = 1) -> Lesson:
    # December 2026: day 1 is a Tuesday, day 2 is a Wednesday
    return Lesson(
        event_id=event_id,
        subject_id="dynamik",
        subject_name="Dynamik",
        start=datetime(2026, 12, day, 8, 15, tzinfo=UTC),
        end=datetime(2026, 12, day, 9, 45, tzinfo=UTC),
    )


def test_add_lesson(tmp_path: Path) -> None:
    timetable = create_timetable(tmp_path)
    lesson = create_lesson()

    timetable.add_lesson(lesson)

    assert timetable.get_lessons() == [lesson]


def test_add_lesson_twice_is_not_allowed(tmp_path: Path) -> None:
    timetable = create_timetable(tmp_path)
    timetable.add_lesson(create_lesson())

    with pytest.raises(ValueError, match="already exists"):
        timetable.add_lesson(create_lesson())


def test_add_lesson_with_wrong_time(tmp_path: Path) -> None:
    timetable = create_timetable(tmp_path)
    lesson = create_lesson()
    lesson.end = datetime(2026, 12, 1, 7, 0, tzinfo=UTC)

    with pytest.raises(ValueError, match="end after it starts"):
        timetable.add_lesson(lesson)

    assert timetable.get_lessons() == []


def test_add_lesson_without_subject_name(tmp_path: Path) -> None:
    timetable = create_timetable(tmp_path)
    lesson = create_lesson()
    lesson.subject_name = "  "

    with pytest.raises(ValueError, match="Subject name"):
        timetable.add_lesson(lesson)


def test_get_lessons_on_weekday(tmp_path: Path) -> None:
    timetable = create_timetable(tmp_path)
    tuesday_lesson = create_lesson("event_1", day=1)
    wednesday_lesson = create_lesson("event_2", day=2)

    timetable.add_lesson(tuesday_lesson)
    timetable.add_lesson(wednesday_lesson)

    assert timetable.get_lessons_on("Tuesday") == [tuesday_lesson]
    assert timetable.get_lessons_on("Wednesday") == [wednesday_lesson]
    assert timetable.get_lessons_on("Friday") == []

    with pytest.raises(ValueError, match="Unknown weekday"):
        timetable.get_lessons_on("Montag")


def test_update_lesson(tmp_path: Path) -> None:
    timetable = create_timetable(tmp_path)
    timetable.add_lesson(create_lesson())

    changed_lesson = create_lesson()
    changed_lesson.start = datetime(2026, 12, 1, 10, 15, tzinfo=UTC)
    changed_lesson.end = datetime(2026, 12, 1, 11, 45, tzinfo=UTC)
    changed_lesson.location = "Room 2.04"

    timetable.update_lesson(changed_lesson)

    assert timetable.get_lessons() == [changed_lesson]


def test_update_lesson_that_does_not_exist(tmp_path: Path) -> None:
    timetable = create_timetable(tmp_path)

    with pytest.raises(ValueError, match="not found"):
        timetable.update_lesson(create_lesson())

    assert timetable.get_lessons() == []


def test_update_lesson_with_wrong_time(tmp_path: Path) -> None:
    timetable = create_timetable(tmp_path)
    lesson = create_lesson()
    timetable.add_lesson(lesson)

    changed_lesson = create_lesson()
    changed_lesson.end = datetime(2026, 12, 1, 7, 0, tzinfo=UTC)

    with pytest.raises(ValueError, match="end after it starts"):
        timetable.update_lesson(changed_lesson)

    # The old lesson must still be there
    assert timetable.get_lessons() == [lesson]


def test_remove_lesson(tmp_path: Path) -> None:
    timetable = create_timetable(tmp_path)
    timetable.add_lesson(create_lesson("event_1", day=1))
    timetable.add_lesson(create_lesson("event_2", day=2))

    timetable.remove_lesson("event_1")

    assert timetable.get_lessons() == [create_lesson("event_2", day=2)]

    with pytest.raises(ValueError, match="not found"):
        timetable.remove_lesson("event_1")
