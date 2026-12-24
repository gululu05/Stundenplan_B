"""Core logic of the ski day recommendation engine.

All scores use a scale from 0 to 10.
"""

from models import Lesson, SubjectPreferences
from snow_conditions import SnowConditionAnalyzer, SnowData
from weather import WeatherForecast

# Points for the ratings of the SnowConditionAnalyzer.
SNOW_RATING_POINTS: dict[str, float] = {
    "Excellent": 10.0,
    "Good": 8.0,
    "Moderate": 5.0,
    "Poor": 2.0,
    "Unknown": 0.0,
}

# WMO weather codes (Open-Meteo) grouped into categories.
WEATHER_GROUPS: dict[str, set[int]] = {
    "sunny": {0, 1},
    "cloudy": {2, 3},
    "fog": {45, 48},
    "rain": {51, 53, 55, 61, 63, 65, 80},
    "snowfall": {71, 73, 75, 77, 85, 86},
    "thunderstorm": {95, 96, 99},
}

# Points per weather group. "thunderstorm" is a veto and has no points.
WEATHER_POINTS: dict[str, float] = {
    "sunny": 10.0,
    "cloudy": 6.0,
    "fog": 3.0,
    "rain": 1.0,
    "snowfall": 4.0,
    "unknown": 0.0,
}


def get_weather_group(weather_code: int | None) -> str:
    """Return the weather group of a WMO weather code.

    Returns "unknown" if the code is None or not in any group.
    """
    for group, codes in WEATHER_GROUPS.items():
        if weather_code in codes:
            return group

    return "unknown"


def ski_conditions_score(snow_data: SnowData | None, forecast: WeatherForecast | None) -> float:
    """Return the snow score (0-10) combining snow conditions and weather.

    A thunderstorm is a veto and always returns 0.
    Otherwise the better of snow points and weather points counts.
    """
    weather_code = forecast.weather_code if forecast is not None else None
    group = get_weather_group(weather_code)

    if group == "thunderstorm":
        return 0.0

    weather_points = WEATHER_POINTS[group]

    rating = str(SnowConditionAnalyzer().evaluate(snow_data)["rating"]) if snow_data is not None else "Unknown"
    snow_points = SNOW_RATING_POINTS.get(rating, 0.0)

    return max(weather_points, snow_points)


# --- Academic cost ---------------------------------------------------------

DEFAULT_IMPORTANCE = 3  # used when the user has not rated a subject
RECORDED_FACTOR = 0.25  # lesson is recorded
CATCH_UP_FACTOR = 0.5  # lesson can be made up in another way
LESSON_UNIT_MINUTES = 105  # one double lesson
FULL_DAY_COST = 20.0  # 4 double lessons x importance 5 -> academic cost 10


def lesson_cost(lesson: Lesson, preferences: SubjectPreferences | None) -> float:
    """Return the cost of missing a single lesson.

    cost = importance x factor x (duration / LESSON_UNIT_MINUTES)
    """
    # Importance
    importance = (
        preferences.importance if preferences is not None and preferences.importance is not None else DEFAULT_IMPORTANCE
    )

    # Factor calculation
    factor = 1.0
    if preferences is not None and preferences.recorded:
        factor *= RECORDED_FACTOR
    if preferences is not None and preferences.can_catch_up:
        factor *= CATCH_UP_FACTOR

    # Duration calculation
    time_dif = lesson.end - lesson.start
    duration_minutes = time_dif.total_seconds() / 60

    return importance * factor * (duration_minutes / LESSON_UNIT_MINUTES)


def academic_cost(lessons: list[Lesson], preferences: list[SubjectPreferences]) -> float:
    """Return the academic cost (0-10) of missing all given lessons."""
    prefs_by_subject = {pref.subject_id: pref for pref in preferences}
    total = 0.0
    for lesson in lessons:
        total += lesson_cost(lesson, prefs_by_subject.get(lesson.subject_id))

    return min(10.0, total / FULL_DAY_COST * 10)
