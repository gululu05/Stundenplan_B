from datetime import UTC, date, datetime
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


def test_get_missed_lessons(tmp_path: Path) -> None:
    timetable = create_timetable(tmp_path)
    first_tuesday_lesson = create_lesson("event_1", day=1)
    second_tuesday_lesson = create_lesson("event_2", day=1)
    second_tuesday_lesson.start = datetime(2026, 12, 1, 10, 15, tzinfo=UTC)
    second_tuesday_lesson.end = datetime(2026, 12, 1, 11, 45, tzinfo=UTC)
    wednesday_lesson = create_lesson("event_3", day=2)
    next_tuesday_lesson = create_lesson("event_4", day=8)

    timetable.add_lesson(first_tuesday_lesson)
    timetable.add_lesson(second_tuesday_lesson)
    timetable.add_lesson(wednesday_lesson)
    timetable.add_lesson(next_tuesday_lesson)

    # Both lessons on Tuesday must be found, not only the first one
    assert timetable.get_missed_lessons(date(2026, 12, 1)) == [
        first_tuesday_lesson,
        second_tuesday_lesson,
    ]
    assert timetable.get_missed_lessons(date(2026, 12, 2)) == [wednesday_lesson]
    # Friday, no lessons on that day
    assert timetable.get_missed_lessons(date(2026, 12, 4)) == []


def test_get_missed_lessons_with_empty_timetable(tmp_path: Path) -> None:
    timetable = create_timetable(tmp_path)

    assert timetable.get_missed_lessons(date(2026, 12, 1)) == []


def test_get_missed_lessons_for_upcoming_day(tmp_path: Path) -> None:
    # The app is used to plan ahead (e.g. "should I go skiing tomorrow?"),
    # so lessons that have not happened yet must also be returned.
    timetable = create_timetable(tmp_path)
    lesson = create_lesson()
    lesson.start = datetime(2030, 1, 7, 8, 15, tzinfo=UTC)
    lesson.end = datetime(2030, 1, 7, 9, 45, tzinfo=UTC)
    timetable.add_lesson(lesson)

    assert timetable.get_missed_lessons(date(2030, 1, 7)) == [lesson]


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


def test_get_missed_lessons_uses_swiss_date(tmp_path: Path) -> None:
    # 23:30 UTC on 1 December is 00:30 on 2 December in Switzerland,
    # so the lesson belongs to 2 December.
    timetable = create_timetable(tmp_path)
    lesson = create_lesson()
    lesson.start = datetime(2026, 12, 1, 23, 30, tzinfo=UTC)
    lesson.end = datetime(2026, 12, 1, 23, 45, tzinfo=UTC)
    timetable.add_lesson(lesson)

    assert timetable.get_missed_lessons(date(2026, 12, 2)) == [lesson]
    assert timetable.get_missed_lessons(date(2026, 12, 1)) == []
