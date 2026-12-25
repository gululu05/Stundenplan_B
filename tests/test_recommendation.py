from datetime import UTC, datetime, timedelta

from models import Lesson, SubjectPreferences
from recommendation.engine import (
    academic_cost,
    get_label,
    get_weather_group,
    lesson_cost,
    recommend,
    ski_conditions_score,
)
from snow_conditions import SnowData
from weather import WeatherForecast


def make_snow(last_24_hours: float | None) -> SnowData:
    """Build SnowData where only last_24_hours matters for the analyzer."""
    return SnowData(
        resort_name="Gstaad",
        previous_night=None,
        last_24_hours=last_24_hours,
        last_72_hours=None,
        daily_snowfall={},
    )


def make_forecast(weather_code: int | None) -> WeatherForecast:
    """Build a WeatherForecast where only weather_code matters."""
    return WeatherForecast(
        resort_name="Gstaad",
        date="2026-12-07",
        min_temperature=None,
        max_temperature=None,
        precipitation=None,
        snowfall=None,
        weather_code=weather_code,
        condition="",
    )


# --- ski_conditions_score -------------------------------------------------


def test_powder_day_with_fog_scores_ten() -> None:
    # Arrange
    snow = make_snow(25)
    forecast = make_forecast(45)  # fog

    # Act
    score = ski_conditions_score(snow, forecast)

    # Assert
    assert score == 10.0


def test_sunny_day_without_new_snow_scores_ten() -> None:
    snow = make_snow(0)
    forecast = make_forecast(0)  # clear sky

    assert ski_conditions_score(snow, forecast) == 10.0


def test_thunderstorm_is_veto() -> None:
    snow = make_snow(25)
    forecast = make_forecast(95)  # thunderstorm

    assert ski_conditions_score(snow, forecast) == 0.0


def test_missing_values_score_zero() -> None:
    snow = make_snow(None)
    forecast = make_forecast(None)

    assert ski_conditions_score(snow, forecast) == 0.0


def test_no_data_at_all_scores_zero() -> None:
    assert ski_conditions_score(None, None) == 0.0


def test_exactly_20_cm_is_excellent() -> None:
    snow = make_snow(20)
    forecast = make_forecast(3)  # overcast, 6 points

    assert ski_conditions_score(snow, forecast) == 10.0


def test_just_below_20_cm_is_good() -> None:
    snow = make_snow(19.9)
    forecast = make_forecast(3)  # overcast, 6 points

    assert ski_conditions_score(snow, forecast) == 8.0


# --- get_weather_group ----------------------------------------------------


def test_weather_group_thunderstorm() -> None:
    assert get_weather_group(95) == "thunderstorm"


def test_weather_group_none_is_unknown() -> None:
    assert get_weather_group(None) == "unknown"


def test_weather_group_unknown_code() -> None:
    assert get_weather_group(42) == "unknown"


# --- lesson_cost / academic_cost ------------------------------------------


def make_lesson(minutes: int = 105, subject_id: str = "software engineering", is_exam: bool = False) -> Lesson:
    """Build a lesson with the given duration."""
    start = datetime(2026, 12, 7, 8, 30, tzinfo=UTC)
    return Lesson(
        event_id=f"{subject_id}-{minutes}",
        subject_id=subject_id,
        subject_name=subject_id.title(),
        start=start,
        end=start + timedelta(minutes=minutes),
        is_exam=is_exam,
    )


def make_prefs(
    importance: int | None,
    recorded: bool = False,
    can_catch_up: bool = False,
    subject_id: str = "software engineering",
) -> SubjectPreferences:
    """Build subject preferences."""
    return SubjectPreferences(
        subject_id=subject_id,
        importance=importance,
        recorded=recorded,
        can_catch_up=can_catch_up,
    )


def test_lesson_not_catchable_costs_full_importance() -> None:
    assert lesson_cost(make_lesson(), make_prefs(5)) == 5.0


def test_recorded_lesson_costs_a_quarter() -> None:
    assert lesson_cost(make_lesson(), make_prefs(4, recorded=True)) == 1.0


def test_catchable_lesson_costs_half() -> None:
    assert lesson_cost(make_lesson(), make_prefs(4, can_catch_up=True)) == 2.0


def test_recorded_and_catchable_factors_multiply() -> None:
    assert lesson_cost(make_lesson(), make_prefs(4, recorded=True, can_catch_up=True)) == 0.5


def test_missing_preferences_use_default_importance() -> None:
    assert lesson_cost(make_lesson(), None) == 3.0


def test_missing_importance_uses_default() -> None:
    assert lesson_cost(make_lesson(), make_prefs(None)) == 3.0


def test_double_length_lesson_costs_double() -> None:
    assert lesson_cost(make_lesson(minutes=210), make_prefs(5)) == 10.0


def test_no_lessons_cost_nothing() -> None:
    assert academic_cost([], []) == 0.0


def test_full_day_of_important_lessons_costs_ten() -> None:
    lessons = [make_lesson() for _ in range(4)]

    assert academic_cost(lessons, [make_prefs(5)]) == 10.0


def test_academic_cost_is_capped_at_ten() -> None:
    lessons = [make_lesson() for _ in range(6)]

    assert academic_cost(lessons, [make_prefs(5)]) == 10.0


def test_academic_cost_uses_preferences_per_subject() -> None:
    lessons = [make_lesson(subject_id="math"), make_lesson(subject_id="physics")]
    preferences = [
        make_prefs(5, subject_id="math"),
        make_prefs(4, recorded=True, subject_id="physics"),
    ]

    assert academic_cost(lessons, preferences) == 3.0


# --- get_label / recommend ------------------------------------------------


def test_label_thresholds() -> None:
    assert get_label(10.0) == "Ab auf die Piste!"
    assert get_label(8.0) == "Ab auf die Piste!"
    assert get_label(7.9) == "Lohnt sich"
    assert get_label(3.0) == "Grenzwertig"
    assert get_label(0.0) == "Rentiert nicht, geh in die Vorlesung"


def test_perfect_day_without_lessons() -> None:
    result = recommend(make_snow(25), make_forecast(0), [], [])

    assert result.score == 10.0
    assert result.label == "Ab auf die Piste!"


def test_perfect_day_with_full_timetable_is_borderline() -> None:
    lessons = [make_lesson() for _ in range(4)]

    result = recommend(make_snow(25), make_forecast(0), lessons, [make_prefs(5)])

    assert result.score == 5.0
    assert result.label == "Grenzwertig"
    assert result.academic_cost == 10.0


def test_exam_is_veto() -> None:
    lessons = [make_lesson(is_exam=True)]

    result = recommend(make_snow(25), make_forecast(0), lessons, [])

    assert result.score == 0.0
    assert result.label == "Rentiert nicht, geh in die Vorlesung"
    assert result.ski_conditions_score == 10.0  # snow is still shown
    assert any("Prüfung" in reason for reason in result.reasons)


def test_thunderstorm_gives_no_recommendation() -> None:
    result = recommend(make_snow(25), make_forecast(95), [], [])

    assert result.score == 0.0
    assert result.label == "Rentiert nicht, geh in die Vorlesung"


def test_recommendation_includes_explanation() -> None:
    result = recommend(make_snow(25), make_forecast(0), [], [])

    assert len(result.reasons) >= 2
