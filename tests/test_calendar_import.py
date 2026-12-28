from pathlib import Path

from calendar_import import import_calendar
from database import create_user, get_lessons, init_database


def test_calendar_import(tmp_path: Path) -> None:
    db_path = tmp_path / "test.db"
    init_database(db_path)
    user_id = create_user("Student", db_path)

    calendar = tmp_path / "test.ics"
    calendar.write_text(
        """BEGIN:VCALENDAR
VERSION:2.0
REFRESH-INTERVAL;VALUE=DURATION:P90M
BEGIN:VEVENT
UID:123
SUMMARY:Prüfung: Dynamik
DTSTART:20261228T081500Z
DTEND:20261228T094500Z
END:VEVENT
END:VCALENDAR
""",
        encoding="utf-8",
    )

    import_calendar(user_id, calendar, db_path)
    lessons = get_lessons(user_id, db_path)

    assert len(lessons) == 1
    assert lessons[0].subject_name == "Dynamik"
    assert lessons[0].subject_id == "dynamik"
    assert lessons[0].is_exam
