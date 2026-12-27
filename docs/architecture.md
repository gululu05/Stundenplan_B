# Software Architecture

## 1. Database

StundenplanB uses SQLite to store user-specific timetables and subject preferences.

The database is automatically created at `data/stundenplanb.db` using Python's built-in `sqlite3` module. No external database server is required.

### Database Structure

| Table | Description |
|---|---|
| `users` | Stores user IDs and usernames. |
| `subjects` | Stores the imported subjects of each user. |
| `lessons` | Stores scheduled lessons and examinations. |
| `subject_preferences` | Stores personal subject ratings and catch-up options. |

All personal data is associated with a `user_id`. Different users can have different preferences for the same subject.

## 2. Shared Data Models

The shared data models are defined in `src/models.py`.

### Lesson

Represents an imported calendar event.

| Attribute | Type | Description |
|---|---|---|
| `event_id` | `str` | Unique calendar event identifier. |
| `subject_id` | `str` | Stable subject identifier. |
| `subject_name` | `str` | Display name of the subject. |
| `start` | `datetime` | Start time. |
| `end` | `datetime` | End time. |
| `is_exam` | `bool` | Indicates whether the event is an examination. |
| `location` | `str` | Optional location. |
| `description` | `str` | Optional additional information. |

The weekday and time of a lesson are read from `start` and `end`, so they do not have to be stored separately:

| Property | Type | Description |
|---|---|---|
| `weekday` | `str` | Weekday in English, for example `"Monday"`. |
| `start_time` | `time` | Start time without the date. |
| `end_time` | `time` | End time without the date. |

### SubjectPreferences

Represents the personal preferences of a user for a subject.

| Attribute | Type | Description |
|---|---|---|
| `subject_id` | `str` | Identifier of the subject. |
| `importance` | `int \| None` | Importance rating from 1 to 5. |
| `recorded` | `bool \| None` | Whether lessons are recorded. |
| `can_catch_up` | `bool \| None` | Whether lessons can be made up in another way. |

Preferences are initially set to `None`, indicating that the user has not configured them yet.

## 3. Calendar Import Interface

The calendar import module should convert ICS calendar events into `Lesson` objects.

| ICS property | Lesson attribute |
|---|---|
| `UID` | `event_id` |
| `SUMMARY` | `subject_name` |
| `DTSTART` | `start` |
| `DTEND` | `end` |
| `LOCATION` | `location` |
| `DESCRIPTION` | `description` |

Subject IDs should be generated dynamically from the subject name:

```python
subject_id = " ".join(subject_name.split()).casefold()
```

For FHGR examinations, the prefix `Prüfung: ` should be removed from the subject name and `is_exam` should be set to `True`.

Datetime values should include timezone information.

No subjects are hardcoded. New subjects are automatically added to the database when lessons are saved.

## 4. Database Interface

All database functions are implemented in `src/database.py`.

| Function | Return type | Description |
|---|---|---|
| `init_database()` | `None` | Initializes the database. |
| `create_user(username)` | `int` | Creates a user and returns the user ID. |
| `get_users()` | `dict[int, str]` | Returns all user IDs and usernames. |
| `get_user_by_username(username)` | `int \| None` | Returns the user ID or None if the user does not exist. |
| `save_lessons(user_id, lessons)` | `None` | Stores lessons and creates missing subjects and preferences. |
| `get_lessons(user_id)` | `list[Lesson]` | Returns all stored lessons of a user. |
| `delete_lesson(user_id, event_id)` | `None` | Deletes a lesson. Raises `ValueError` if it does not exist. |
| `get_subjects(user_id)` | `dict[str, str]` | Returns subject IDs and display names. |
| `get_subject_preferences(user_id)` | `list[SubjectPreferences]` | Returns personal subject preferences. |
| `update_subject_preferences(user_id, preferences)` | `None` | Updates the preferences of a subject. |

All functions accept an optional `path` parameter to use a different database, for example during testing.

Existing subject preferences are preserved when lessons are imported again.

### Usage Example

```python
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo

from database import (
    create_user,
    get_lessons,
    get_subjects,
    get_subject_preferences,
    init_database,
    save_lessons,
    update_subject_preferences,
)
from models import Lesson, SubjectPreferences

with TemporaryDirectory() as directory:
    db_path = Path(directory) / "example.db"
    init_database(db_path)

    user_id = create_user("Student", db_path)

    lesson = Lesson(
        event_id="example_1",
        subject_id="dynamik",
        subject_name="Dynamik",
        start=datetime(
            2026,
            12,
            1,
            8,
            15,
            tzinfo=ZoneInfo("Europe/Zurich"),
        ),
        end=datetime(
            2026,
            12,
            1,
            9,
            45,
            tzinfo=ZoneInfo("Europe/Zurich"),
        ),
    )

    save_lessons(user_id, [lesson], db_path)

    preferences = SubjectPreferences(
        subject_id="dynamik",
        importance=5,
        recorded=True,
        can_catch_up=False,
    )

    update_subject_preferences(user_id, preferences, db_path)

    lessons = get_lessons(user_id, db_path)
    subjects = get_subjects(user_id, db_path)
    preferences = get_subject_preferences(user_id, db_path)
```

This example uses a temporary database and does not modify the actual application database.

## 5. Timetable Module

The timetable module in `src/timetable/` lets a user manage their personal timetable. It checks the lessons before they are saved and uses the database module for storage.

| Method | Return type | Description |
|---|---|---|
| `Timetable(user_id)` | – | Creates the timetable of a user. |
| `get_lessons()` | `list[Lesson]` | Returns all lessons sorted by start time. |
| `get_lessons_on(weekday)` | `list[Lesson]` | Returns all lessons on a weekday, for example `"Monday"`. |
| `get_missed_lessons(day)` | `list[Lesson]` | Returns all lessons on the planned skiing day. Returns an empty list if there are no lessons. |
| `add_lesson(lesson)` | `None` | Adds a new lesson. |
| `update_lesson(lesson)` | `None` | Replaces the lesson with the same `event_id`. |
| `remove_lesson(event_id)` | `None` | Removes a lesson. |

A `ValueError` is raised if:

- the `event_id` or the subject name is empty,
- the lesson ends before it starts,
- the lesson does not start and end on the same day,
- a lesson is added with an `event_id` that already exists,
- a lesson is updated or removed that does not exist.

### Adding a Lesson

```mermaid
sequenceDiagram
    actor User
    participant Timetable
    participant Database

    User->>Timetable: add_lesson(lesson)
    Timetable->>Timetable: _check_lesson(lesson)
    Timetable->>Database: get_lessons(user_id)
    Database-->>Timetable: existing lessons
    alt event_id already exists
        Timetable-->>User: ValueError
    else new lesson
        Timetable->>Database: save_lessons(user_id, [lesson])
    end
```

### Usage Example

```python
from datetime import date, datetime
from zoneinfo import ZoneInfo

from models import Lesson
from timetable import Timetable

timetable = Timetable(user_id)

lesson = Lesson(
    event_id="example_1",
    subject_id="dynamik",
    subject_name="Dynamik",
    start=datetime(2026, 12, 1, 8, 15, tzinfo=ZoneInfo("Europe/Zurich")),
    end=datetime(2026, 12, 1, 9, 45, tzinfo=ZoneInfo("Europe/Zurich")),
)

timetable.add_lesson(lesson)

lesson.location = "Room 2.04"
timetable.update_lesson(lesson)

tuesday_lessons = timetable.get_lessons_on("Tuesday")
missed_lessons = timetable.get_missed_lessons(date(2026, 12, 1))

timetable.remove_lesson("example_1")
```

## 6. Module Integration

- **Calendar module:** Imports calendar events and provides `Lesson` objects.
- **Database module:** Stores and retrieves timetables and personal preferences.
- **Timetable module:** Adds, updates and removes lessons of a user.
- **User interface:** Displays subjects and allows users to configure their preferences.
- **Weather module:** Provides weather forecasts and snow conditions.
- **Recommendation engine:** Evaluates weather conditions, missed lessons and personal subject preferences.
- **Main application:** Connects the individual modules.

## 7. Persistence and Limitations

The database file and personal ICS files must not be committed to Git or included in Docker images.

When running the application in Docker, a persistent volume should be mounted at `/app/data`.

User authentication, authorization and complete calendar synchronization are not yet implemented.

The scoring rules for subject importance and catch-up options must still be agreed upon with the recommendation engine developer.
