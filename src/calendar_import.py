"""Import lessons from an ICS file."""

from pathlib import Path

from icalendar import Calendar

from database import DB_PATH, save_lessons
from models import Lesson


def read_calendar(path: Path) -> list[Lesson]:
    """Read lessons from an FHGR calendar."""
    data = path.read_bytes()

    # Fix invalid FHGR refresh interval
    data = data.replace(b"REFRESH-INTERVAL;VALUE=DURATION:P90M", b"REFRESH-INTERVAL;VALUE=DURATION:PT90M")

    calendar = Calendar.from_ical(data)
    lessons = []

    for event in calendar.walk("VEVENT"):
        title = str(event["SUMMARY"]).strip()
        subject_name = title.removeprefix("Prüfung:").strip()

        lesson = Lesson(
            event_id=str(event["UID"]),
            subject_id=" ".join(subject_name.split()).casefold(),
            subject_name=subject_name,
            start=event.decoded("DTSTART"),
            end=event.decoded("DTEND"),
            is_exam=title.startswith("Prüfung:"),
            location=str(event.get("LOCATION", "")),
            description=str(event.get("DESCRIPTION", "")),
        )
        lessons.append(lesson)

    return lessons


def import_calendar(user_id: int, path: Path, db_path: Path = DB_PATH) -> None:
    """Import calendar into the database."""
    lessons = read_calendar(path)
    save_lessons(user_id, lessons, db_path)
