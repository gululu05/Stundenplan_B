"""Connect all modules to calculate a ski day recommendation.

The service is the only place that knows all modules. The web layer only talks to the service.
"""

import logging
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Protocol, TypeVar
from uuid import uuid4
from zoneinfo import ZoneInfo

from calendar_import import read_calendar
from database import (
    DB_PATH,
    create_user,
    get_subject_preferences,
    get_subjects,
    get_user_by_username,
    get_users,
    init_database,
    save_lessons,
    update_subject_preferences,
)
from models import Lesson, Recommendation, SubjectPreferences
from recommendation.engine import recommend
from ski_resort_data import ClassDatabaseSkiResort, ClassSkiResort
from snow_conditions import SnowData, SnowfallAPI
from timetable import Timetable
from weather import WeatherAPI, WeatherForecast

logger = logging.getLogger(__name__)

RESORT_CSV = Path(__file__).resolve().parents[1] / "ski_resort_data" / "data_ski_resort.csv"
TIMEZONE = ZoneInfo("Europe/Zurich")
NO_DATA_LABEL = "Keine Empfehlung möglich"

MAX_CALENDAR_BYTES = 5_000_000  # 5 MB is far more than a semester timetable

T = TypeVar("T")


class WeatherSource(Protocol):
    """Anything that can deliver tomorrow's weather forecast (real API or test double)."""

    def get_tomorrows_forecast(
        self, resort_name: str, resort_country: str, resort_region: str
    ) -> WeatherForecast | None:
        """Return tomorrow's forecast or None."""
        ...


class SnowSource(Protocol):
    """Anything that can deliver recent snowfall data (real API or test double)."""

    def get_snowfall(self, resort_name: str, resort_country: str, resort_region: str) -> SnowData | None:
        """Return recent snowfall data or None."""
        ...


class UnknownResortError(ValueError):
    """Raised when a ski resort is not in the resort list."""


class UnknownUserError(LookupError):
    """Raised when a user does not exist (handled by the web layer as 404)."""


@dataclass
class User:
    """A user of the application."""

    user_id: int
    username: str


@dataclass
class SubjectOverview:
    """A subject of the user together with its preferences."""

    subject_id: str
    subject_name: str
    preferences: SubjectPreferences


@dataclass
class RecommendationResult:
    """Everything the user interface needs to show a recommendation."""

    resort_name: str
    day: date
    recommendation: Recommendation
    forecast: WeatherForecast | None
    snow: SnowData | None
    missed_lessons: list[Lesson]
    warnings: list[str] = field(default_factory=list)
    available: bool = True


def make_subject_id(subject_name: str) -> str:
    """Create a stable subject ID from a subject name (see docs/architecture.md)."""
    return " ".join(subject_name.split()).casefold()


class RecommendationService:
    """Combine ski resorts, weather, snow, timetable and the recommendation engine."""

    def __init__(
        self,
        db_path: Path = DB_PATH,
        resort_csv: Path = RESORT_CSV,
        weather_api: WeatherSource | None = None,
        snowfall_api: SnowSource | None = None,
    ) -> None:
        """Prepare the database, the resort list and the API clients."""
        self.db_path = db_path
        init_database(db_path)

        self.resorts = ClassDatabaseSkiResort()
        self.resorts.load_from_csv(str(resort_csv))

        self.weather_api: WeatherSource = weather_api or WeatherAPI()
        self.snowfall_api: SnowSource = snowfall_api or SnowfallAPI()

    # --- Users ----------------------------------------------------------------

    def get_users(self) -> list[User]:
        """Return all users sorted by name."""
        return [User(user_id, name) for user_id, name in get_users(self.db_path).items()]

    def create_user(self, username: str) -> User:
        """Create a new user and return it."""
        name = username.strip()

        if not name:
            raise ValueError("Der Benutzername darf nicht leer sein.")

        if get_user_by_username(name, self.db_path) is not None:
            raise ValueError(f"Den Benutzer «{name}» gibt es schon.")

        return User(create_user(name, self.db_path), name)

    def _timetable(self, user_id: int) -> Timetable:
        """Return the timetable of a user and check that the user exists."""
        if user_id not in get_users(self.db_path):
            raise UnknownUserError(f"Unbekannter Benutzer: {user_id}")

        return Timetable(user_id, self.db_path)

    # --- Ski resorts ---------------------------------------------------------

    def get_resort_names(self) -> list[str]:
        """Return the names of all ski resorts sorted alphabetically."""
        return sorted(resort.resort_name for resort in self.resorts.get_all_resorts())

    def _get_resort(self, resort_name: str) -> ClassSkiResort:
        resort = self.resorts.get_resort(resort_name)

        if resort is None:
            raise UnknownResortError(f"Unbekanntes Skigebiet: {resort_name}")

        return resort

    # --- Timetable -----------------------------------------------------------

    def get_lessons(self, user_id: int) -> list[Lesson]:
        """Return all lessons of the user sorted by start time."""
        return self._timetable(user_id).get_lessons()

    def add_lesson(  # noqa: PLR0913
        self, user_id: int, *, subject_name: str, day: date, start: time, end: time, is_exam: bool = False
    ) -> Lesson:
        """Add a lesson to the timetable and return it."""
        lesson = Lesson(
            event_id=uuid4().hex,
            subject_id=make_subject_id(subject_name),
            subject_name=" ".join(subject_name.split()),
            start=datetime.combine(day, start, tzinfo=TIMEZONE),
            end=datetime.combine(day, end, tzinfo=TIMEZONE),
            is_exam=is_exam,
        )
        self._timetable(user_id).add_lesson(lesson)
        return lesson

    def import_calendar(self, user_id: int, data: bytes) -> int:
        """Import all lessons of an ICS calendar file and return how many were imported.

        Importing the same file again updates the lessons instead of duplicating them (same event ID).
        """
        self._timetable(user_id)  # checks that the user exists

        if len(data) > MAX_CALENDAR_BYTES:
            raise ValueError("Die Kalenderdatei ist zu gross.")

        try:
            with tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "calendar.ics"
                path.write_bytes(data)
                lessons = read_calendar(path)
        except (ValueError, KeyError) as error:
            raise ValueError("Die Datei ist keine gültige Kalenderdatei (.ics).") from error

        # All-day events (e.g. holidays) have a date instead of a time and are no lessons.
        lessons = [lesson for lesson in lessons if isinstance(lesson.start, datetime) and lesson.end > lesson.start]

        save_lessons(user_id, lessons, self.db_path)
        return len(lessons)

    def remove_lesson(self, user_id: int, event_id: str) -> None:
        """Remove a lesson from the timetable."""
        self._timetable(user_id).remove_lesson(event_id)

    # --- Subject preferences -------------------------------------------------

    def get_subjects(self, user_id: int) -> list[SubjectOverview]:
        """Return all subjects of the user with their preferences."""
        self._timetable(user_id)  # checks that the user exists
        names = get_subjects(user_id, self.db_path)
        preferences = {pref.subject_id: pref for pref in get_subject_preferences(user_id, self.db_path)}

        return [
            SubjectOverview(
                subject_id=subject_id,
                subject_name=name,
                preferences=preferences.get(subject_id, SubjectPreferences(subject_id)),
            )
            for subject_id, name in names.items()
        ]

    def update_preferences(self, user_id: int, preferences: SubjectPreferences) -> None:
        """Store the preferences of a subject."""
        self._timetable(user_id)  # checks that the user exists
        update_subject_preferences(user_id, preferences, self.db_path)

    # --- Recommendation ------------------------------------------------------

    def recommend_for_tomorrow(self, user_id: int, resort_name: str) -> RecommendationResult:
        """Calculate whether skipping tomorrow's lessons for skiing at the given resort is worth it."""
        timetable = self._timetable(user_id)
        resort = self._get_resort(resort_name)
        day = datetime.now(TIMEZONE).date() + timedelta(days=1)
        warnings: list[str] = []

        region = resort.resort_region or ""
        forecast = self._call_api(
            lambda: self.weather_api.get_tomorrows_forecast(resort.resort_name_api, resort.resort_country, region)
        )
        if forecast is None:
            warnings.append("Wetterdaten sind gerade nicht verfügbar.")

        snow = self._call_api(
            lambda: self.snowfall_api.get_snowfall(resort.resort_name_api, resort.resort_country, region)
        )
        if snow is None:
            warnings.append("Schneedaten sind gerade nicht verfügbar.")

        lessons = timetable.get_missed_lessons(day)
        preferences = get_subject_preferences(user_id, self.db_path)
        recommendation = recommend(snow, forecast, lessons, preferences)

        # Without weather AND snow data the ski conditions are unknown, not bad.
        # One missing source is fine: the engine uses the better of snow and weather.
        available = forecast is not None or snow is not None
        if not available:
            recommendation = replace(
                recommendation,
                label=NO_DATA_LABEL,
                reasons=[
                    "Ohne Wetter- und Schneedaten kann der Skitag nicht bewertet werden.",
                    *recommendation.reasons,
                ],
            )

        return RecommendationResult(
            resort_name=resort.resort_name,
            day=day,
            recommendation=recommendation,
            forecast=forecast,
            snow=snow,
            missed_lessons=lessons,
            warnings=warnings,
            available=available,
        )

    @staticmethod
    def _call_api(call: Callable[[], T | None]) -> T | None:
        """Call an external API and turn every unexpected error into None.

        The engine already handles missing data, so a failing API never crashes the application.
        """
        try:
            return call()
        except Exception:
            logger.exception("External API call failed")
            return None
