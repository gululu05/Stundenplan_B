from recommendation.engine import get_weather_group, ski_conditions_score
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
