"""Central application configuration."""

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

# Load environment variables from the .env file.
load_dotenv()


@dataclass(frozen=True)
class AppConfig:
    """Store the application configuration."""

    weather_api_url: str = field(
        default_factory=lambda: os.getenv(
            "WEATHER_API_URL",
            "https://api.open-meteo.com/v1/forecast",
        )
    )

    geocoding_api_url: str = field(
        default_factory=lambda: os.getenv(
            "GEOCODING_API_URL",
            "https://geocoding-api.open-meteo.com/v1/search",
        )
    )

    ski_resort_name: str | None = field(default_factory=lambda: os.getenv("SKI_RESORT_NAME") or None)


# Create the central configuration instance.
config = AppConfig()
