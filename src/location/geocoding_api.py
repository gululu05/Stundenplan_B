"""Module for retrieving geographic coordinates using the Open-Meteo Geocoding API."""

import logging
from typing import ClassVar

import requests

logger = logging.getLogger(__name__)


class GeocodingAPI:
    """Interact with the Open-Meteo Geocoding API."""

    BASE_URL: ClassVar[str] = "https://geocoding-api.open-meteo.com/v1/search"

    def __init__(self, timeout: float = 10) -> None:
        """Initialize the Geocoding API client."""
        self.timeout = timeout

    def get_coordinates(self, location_name: str) -> dict[str, str | float | None] | None:
        """Retrieve geographic coordinates for a given location name."""
        params: dict[str, str | int] = {
            "name": location_name,
            "count": 1,
            "language": "en",
            "format": "json",
        }

        try:
            response = requests.get(
                self.BASE_URL,
                params=params,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()

            results = data.get("results", [])

            if not results:
                return None

            location = results[0]

            return {
                "name": location.get("name"),
                "country": location.get("country"),
                "latitude": location.get("latitude"),
                "longitude": location.get("longitude"),
                "timezone": location.get("timezone"),
            }

        except (requests.RequestException, ValueError) as error:
            logger.error("Geocoding API error: %s", error)
            return None
