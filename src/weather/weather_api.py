"""Module for retrieving weather forecasts using the Open-Meteo API."""

import logging
from typing import Any, ClassVar

import requests

from config import config
from location.geocoding_api import GeocodingAPI

from .weather_forecast import WeatherForecast

logger = logging.getLogger(__name__)


class WeatherAPI:
    """Interact with the Open-Meteo weather API."""

    BASE_URL: ClassVar[str] = config.weather_api_url

    WEATHER_CODES: ClassVar[dict[int, str]] = {
        0: "Clear sky",
        1: "Mainly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Fog",
        48: "Depositing rime fog",
        51: "Light drizzle",
        53: "Moderate drizzle",
        55: "Dense drizzle",
        61: "Slight rain",
        63: "Moderate rain",
        65: "Heavy rain",
        71: "Slight snowfall",
        73: "Moderate snowfall",
        75: "Heavy snowfall",
        77: "Snow grains",
        80: "Rain showers",
        85: "Snow showers",
        86: "Heavy snow showers",
        95: "Thunderstorm",
        96: "Thunderstorm with hail",
        99: "Thunderstorm with heavy hail",
    }

    def __init__(
        self,
        geocoding_api: GeocodingAPI | None = None,
        timeout: float = 10,
    ) -> None:
        """Initialize the weather API client."""
        self.geocoding_api = geocoding_api or GeocodingAPI()
        self.timeout = timeout

    def get_tomorrows_forecast(
        self, resort_name: str, resort_country: str, resort_region: str
    ) -> WeatherForecast | None:
        """Fetch the weather forecast for tomorrow for a given resort."""
        location = self.geocoding_api.get_coordinates(resort_name, resort_country, resort_region)

        if location is None:
            return None

        latitude = location["latitude"]
        longitude = location["longitude"]

        if not isinstance(latitude, (int, float)) or not isinstance(longitude, (int, float)):
            return None

        params: dict[str, str | int | float] = {
            "latitude": latitude,
            "longitude": longitude,
            "daily": ("temperature_2m_max,temperature_2m_min,precipitation_sum,snowfall_sum,weather_code"),
            "forecast_days": 2,
            "timezone": "auto",
        }

        try:
            response = requests.get(
                self.BASE_URL,
                params=params,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()

            daily = data.get("daily", {})
            dates = daily.get("time", [])

            if len(dates) < 2:
                raise ValueError("Tomorrow's forecast unavailable")

            def get_numeric_value(key: str) -> float | None:
                values = daily.get(key, [])
                value = values[1] if len(values) > 1 else None

                if isinstance(value, (int, float)):
                    return float(value)

                return None

            def get_weather_code() -> int | None:
                values = daily.get("weather_code", [])
                value = values[1] if len(values) > 1 else None

                if isinstance(value, int):
                    return value

                return None

            weather_code = get_weather_code()

            condition = self.WEATHER_CODES.get(weather_code, "Unknown") if weather_code is not None else "Unknown"

            return WeatherForecast(
                resort_name=resort_name,
                date=dates[1],
                min_temperature=get_numeric_value("temperature_2m_min"),
                max_temperature=get_numeric_value("temperature_2m_max"),
                precipitation=get_numeric_value("precipitation_sum"),
                snowfall=get_numeric_value("snowfall_sum"),
                weather_code=weather_code,
                condition=condition,
            )

        except (requests.RequestException, ValueError) as error:
            logger.error("Weather API error: %s", error)
            return None

    def get_coordinates(self, resort_name: str, resort_country: str, resort_region: str) -> dict[str, Any] | None:
        """Retrieve coordinates for a given resort using the geocoding API."""
        return self.geocoding_api.get_coordinates(resort_name, resort_country, resort_region)
