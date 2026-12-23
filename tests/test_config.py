"""Tests for the application configuration."""

import pytest

from config import AppConfig


def test_default_configuration() -> None:
    """Test that default configuration values are used."""
    config = AppConfig()

    assert config.weather_api_url == ("https://api.open-meteo.com/v1/forecast")
    assert config.geocoding_api_url == ("https://geocoding-api.open-meteo.com/v1/search")
    assert config.ski_resort_name is None


def test_custom_configuration(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test that custom environment variables are loaded."""
    monkeypatch.setenv("WEATHER_API_URL", "https://example.com/weather")
    monkeypatch.setenv("GEOCODING_API_URL", "https://example.com/geocoding")
    monkeypatch.setenv("SKI_RESORT_NAME", "Davos")

    config = AppConfig()

    assert config.weather_api_url == "https://example.com/weather"
    assert config.geocoding_api_url == "https://example.com/geocoding"
    assert config.ski_resort_name == "Davos"


def test_empty_ski_resort_name(monkeypatch: pytest.MonkeyPatch) -> None:
    """Test that an empty ski resort name is treated as None."""
    monkeypatch.setenv("SKI_RESORT_NAME", "")

    config = AppConfig()

    assert config.ski_resort_name is None
