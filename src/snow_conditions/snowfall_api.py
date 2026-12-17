"""Module for retrieving and processing snowfall data from Open-Meteo."""

import logging
from datetime import datetime, timedelta
from typing import ClassVar
from zoneinfo import ZoneInfo

import requests

from src.location.geocoding_api import GeocodingAPI

from .snow_data import SnowData

logger = logging.getLogger(__name__)


class SnowfallAPI:
    """Retrieve and process snowfall measurements for a ski resort."""

    BASE_URL: ClassVar[str] = "https://api.open-meteo.com/v1/forecast"

    def __init__(
        self,
        geocoding_api: GeocodingAPI | None = None,
        timeout: float = 10,
    ) -> None:
        """Initialize the snowfall API client."""
        self.geocoding_api = geocoding_api or GeocodingAPI()
        self.timeout = timeout

    def get_snowfall(self, resort_name: str, resort_country: str, resort_region: str) -> SnowData | None:
        """Retrieve snowfall measurements for a given ski resort."""
        location = self.geocoding_api.get_coordinates(resort_name, resort_country, resort_region)

        if location is None:
            return None

        params = {
            "latitude": location["latitude"],
            "longitude": location["longitude"],
            "hourly": "snowfall",
            "daily": "snowfall_sum",
            "past_hours": 72,
            "past_days": 3,
            "timezone": location["timezone"],
        }

        try:
            response = requests.get(
                self.BASE_URL,
                params=params,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()

            hourly = data.get("hourly", {})
            daily = data.get("daily", {})

            times = hourly.get("time", [])
            snowfall = hourly.get("snowfall", [])

            if not times or not snowfall:
                return None

            timezone = ZoneInfo(data["timezone"])
            now = datetime.now(timezone)

            previous_night_start = now.replace(hour=18, minute=0, second=0, microsecond=0) - timedelta(days=1)

            previous_night_end = now.replace(
                hour=8,
                minute=0,
                second=0,
                microsecond=0,
            )

            last_24_hours_start = now - timedelta(hours=24)
            last_72_hours_start = now - timedelta(hours=72)

            previous_night: list[float] = []
            last_24_hours: list[float] = []
            last_72_hours: list[float] = []

            for time, amount in zip(times, snowfall, strict=False):
                if amount is None:
                    continue

                timestamp = datetime.fromisoformat(time).replace(tzinfo=timezone)

                if timestamp >= previous_night_start and timestamp < previous_night_end:
                    previous_night.append(amount)

                if last_24_hours_start <= timestamp <= now:
                    last_24_hours.append(amount)

                if last_72_hours_start <= timestamp <= now:
                    last_72_hours.append(amount)

            def calculate_total(values: list[float]) -> float | None:
                """Calculate the total snowfall for a given time period."""
                return round(sum(values), 1) if values else None

            daily_snowfall = {
                date: amount
                for date, amount in zip(
                    daily.get("time", []),
                    daily.get("snowfall_sum", []),
                    strict=False,
                )
            }

            return SnowData(
                resort_name=resort_name,
                previous_night=calculate_total(previous_night),
                last_24_hours=calculate_total(last_24_hours),
                last_72_hours=calculate_total(last_72_hours),
                daily_snowfall=daily_snowfall,
            )

        except (requests.RequestException, ValueError, KeyError) as error:
            logger.error("Snowfall API error: %s", error)
            return None
