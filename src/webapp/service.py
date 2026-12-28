"""Connect all modules to calculate a ski day recommendation.

The service is the only place that knows all modules. The web layer only talks to the service.
"""

import logging
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass, field, replace
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Protocol, TypeVar
from uuid import uuid4
from zoneinfo import ZoneInfo

from database import (
    DB_PATH,
    connect_database,
    create_user,
    get_subject_preferences,
    get_subjects,
    init_database,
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
DEFAULT_USERNAME = "default"
NO_DATA_LABEL = "Keine Empfehlung möglich"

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


def get_or_create_user(username: str, path: Path = DB_PATH) -> int:
    """Return the ID of a user and create the user if it does not exist yet."""
    with closing(connect_database(path)) as connection:
        row = connection.execute("SELECT user_id FROM users WHERE username = ?", (username,)).fetchone()

    if row is not None:
        return int(row[0])

    return create_user(username, path)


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
        self.user_id = get_or_create_user(DEFAULT_USERNAME, db_path)
        self.timetable = Timetable(self.user_id, db_path)

        self.resorts = ClassDatabaseSkiResort()
        self.resorts.load_from_csv(str(resort_csv))

        self.weather_api: WeatherSource = weather_api or WeatherAPI()
        self.snowfall_api: SnowSource = snowfall_api or SnowfallAPI()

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

    def get_lessons(self) -> list[Lesson]:
        """Return all lessons of the user sorted by start time."""
        return self.timetable.get_lessons()

    def add_lesson(self, subject_name: str, day: date, start: time, end: time, is_exam: bool = False) -> Lesson:
        """Add a lesson to the timetable and return it."""
        lesson = Lesson(
            event_id=uuid4().hex,
            subject_id=make_subject_id(subject_name),
            subject_name=" ".join(subject_name.split()),
            start=datetime.combine(day, start, tzinfo=TIMEZONE),
            end=datetime.combine(day, end, tzinfo=TIMEZONE),
            is_exam=is_exam,
        )
        self.timetable.add_lesson(lesson)
        return lesson

    def remove_lesson(self, event_id: str) -> None:
        """Remove a lesson from the timetable."""
        self.timetable.remove_lesson(event_id)

    # --- Subject preferences -------------------------------------------------

    def get_subjects(self) -> list[SubjectOverview]:
        """Return all subjects of the user with their preferences."""
        names = get_subjects(self.user_id, self.db_path)
        preferences = {pref.subject_id: pref for pref in get_subject_preferences(self.user_id, self.db_path)}

        return [
            SubjectOverview(
                subject_id=subject_id,
                subject_name=name,
                preferences=preferences.get(subject_id, SubjectPreferences(subject_id)),
            )
            for subject_id, name in names.items()
        ]

    def update_preferences(self, preferences: SubjectPreferences) -> None:
        """Store the preferences of a subject."""
        update_subject_preferences(self.user_id, preferences, self.db_path)

    # --- Recommendation ------------------------------------------------------

    def recommend_for_tomorrow(self, resort_name: str) -> RecommendationResult:
        """Calculate whether skipping tomorrow's lessons for skiing at the given resort is worth it."""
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

        lessons = self.timetable.get_missed_lessons(day)
        preferences = get_subject_preferences(self.user_id, self.db_path)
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
