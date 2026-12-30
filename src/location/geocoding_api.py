"""Module for retrieving geographic coordinates using the Open-Meteo Geocoding API."""

import logging
from typing import ClassVar

import requests

from config import config

logger = logging.getLogger(__name__)


class GeocodingAPI:
    """Interact with the Open-Meteo Geocoding API."""

    BASE_URL: ClassVar[str] = config.geocoding_api_url

    def __init__(self, timeout: float = 10) -> None:
        """Initialize the Geocoding API client."""
        self.timeout = timeout

    def get_coordinates(
        self, resort_name_api: str, resort_country: str, resort_region: str | None = None
    ) -> dict[str, str | float | None] | None:
        """Retrieve geographic coordinates for a given location name."""
        params: dict[str, str | int] = {
            "name": resort_name_api,
            "countryCode": resort_country,
            "count": 5,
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

            if len(results) > 1 and resort_region:
                """Überprüft ob mehrere Ergebnise vorhanden sind und eine Region mitgegeben wurde"""
                results = [
                    location
                    for location in results
                    if location.get("admin1", "").lower() == resort_region.strip().lower()
                ]

            if not results:
                return None

            if len(results) > 1:
                """Überprüft ob am ende immernoch mehrere Ergebnise vorhanden sind
                (Mehrere Ortschaften des gleichen Namens in der Gleichen Region)"""

                logger.warning("Multiple locations found for %s", resort_name_api)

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
