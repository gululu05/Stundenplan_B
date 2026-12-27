from datetime import UTC, date, datetime, time

from models import Lesson


def test_lesson_weekday_and_time() -> None:
    # 1 December 2026 is a Tuesday
    lesson = Lesson(
        event_id="event_1",
        subject_id="dynamik",
        subject_name="Dynamik",
        start=datetime(2026, 12, 1, 8, 15, tzinfo=UTC),
        end=datetime(2026, 12, 1, 9, 45, tzinfo=UTC),
    )

    assert lesson.weekday == "Tuesday"
    assert lesson.start_time == time(8, 15)
    assert lesson.end_time == time(9, 45)


def test_lesson_after_midnight_uses_swiss_date() -> None:
    # 23:30 UTC on Tuesday is already 00:30 on Wednesday in Switzerland (winter time)
    lesson = Lesson(
        event_id="event_1",
        subject_id="dynamik",
        subject_name="Dynamik",
        start=datetime(2026, 12, 1, 23, 30, tzinfo=UTC),
        end=datetime(2026, 12, 1, 23, 45, tzinfo=UTC),
    )

    assert lesson.day == date(2026, 12, 2)
    assert lesson.weekday == "Wednesday"


def test_lesson_after_midnight_in_summer_time() -> None:
    # In summer Switzerland is UTC+2, so 22:30 UTC is already the next day
    lesson = Lesson(
        event_id="event_1",
        subject_id="dynamik",
        subject_name="Dynamik",
        start=datetime(2026, 6, 30, 22, 30, tzinfo=UTC),
        end=datetime(2026, 6, 30, 23, 0, tzinfo=UTC),
    )

    assert lesson.day == date(2026, 7, 1)


def test_lesson_without_timezone_keeps_its_date() -> None:
    lesson = Lesson(
        event_id="event_1",
        subject_id="dynamik",
        subject_name="Dynamik",
        start=datetime(2026, 12, 1, 23, 30),  # noqa: DTZ001
        end=datetime(2026, 12, 1, 23, 45),  # noqa: DTZ001
    )

    assert lesson.day == date(2026, 12, 1)
    assert lesson.weekday == "Tuesday"
