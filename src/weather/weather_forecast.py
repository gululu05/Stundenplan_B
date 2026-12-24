"""Module containing the WeatherForecast data class."""

from dataclasses import asdict, dataclass

type ForecastValue = str | int | float | None


@dataclass
class WeatherForecast:
    """Represent a weather forecast for a specific resort and date."""

    resort_name: str
    date: str
    min_temperature: float | None
    max_temperature: float | None
    precipitation: float | None
    snowfall: float | None
    weather_code: int | None
    condition: str

    def to_dict(self) -> dict[str, ForecastValue]:
        """Convert the weather forecast into a dictionary."""
        return asdict(self)
