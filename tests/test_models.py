from datetime import UTC, datetime, time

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
