from datetime import datetime, time, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from snow_conditions import SnowData
from weather import WeatherForecast
from webapp.api import create_app
from webapp.service import TIMEZONE, RecommendationService, get_or_create_user

RESORT = "Arosa Lenzerheide"


class FakeWeatherAPI:
    """Returns a fixed forecast instead of calling Open-Meteo."""

    def __init__(self, weather_code: int | None = 0) -> None:
        self.weather_code = weather_code

    def get_tomorrows_forecast(self, resort_name: str, resort_country: str, resort_region: str) -> WeatherForecast:
        return WeatherForecast(resort_name, "2026-12-07", -8.0, -2.0, 0.0, 0.0, self.weather_code, "Clear sky")


class FakeSnowAPI:
    """Returns fixed snowfall data instead of calling Open-Meteo."""

    def __init__(self, last_24_hours: float = 25) -> None:
        self.last_24_hours = last_24_hours

    def get_snowfall(self, resort_name: str, resort_country: str, resort_region: str) -> SnowData:
        return SnowData(resort_name, 20, self.last_24_hours, 40, {})


class BrokenAPI:
    """Simulates an API that crashes."""

    def get_tomorrows_forecast(self, resort_name: str, resort_country: str, resort_region: str) -> WeatherForecast:
        raise RuntimeError("network down")

    def get_snowfall(self, resort_name: str, resort_country: str, resort_region: str) -> SnowData:
        raise RuntimeError("network down")


def tomorrow() -> str:
    return (datetime.now(TIMEZONE).date() + timedelta(days=1)).isoformat()


@pytest.fixture
def service(tmp_path: Path) -> RecommendationService:
    return RecommendationService(tmp_path / "test.db", weather_api=FakeWeatherAPI(), snowfall_api=FakeSnowAPI())


@pytest.fixture
def client(service: RecommendationService) -> TestClient:
    return TestClient(create_app(service))


# --- Service ----------------------------------------------------------------


def test_get_or_create_user_returns_same_id(tmp_path: Path) -> None:
    service = RecommendationService(tmp_path / "test.db", weather_api=FakeWeatherAPI(), snowfall_api=FakeSnowAPI())

    assert get_or_create_user("default", tmp_path / "test.db") == service.user_id


def test_resorts_are_loaded_from_csv(service: RecommendationService) -> None:
    assert RESORT in service.get_resort_names()


def test_perfect_day_without_lessons(service: RecommendationService) -> None:
    result = service.recommend_for_tomorrow(RESORT)

    assert result.recommendation.score == 10.0
    assert result.warnings == []


def test_lessons_tomorrow_reduce_the_score(service: RecommendationService) -> None:
    day = datetime.now(TIMEZONE).date() + timedelta(days=1)
    service.add_lesson("Software Engineering", day, time(8, 30), time(10, 15))

    result = service.recommend_for_tomorrow(RESORT)

    assert len(result.missed_lessons) == 1
    assert result.recommendation.score < 10.0


def test_failing_apis_do_not_crash(tmp_path: Path) -> None:
    service = RecommendationService(tmp_path / "test.db", weather_api=BrokenAPI(), snowfall_api=BrokenAPI())

    result = service.recommend_for_tomorrow(RESORT)

    assert result.available is False
    assert result.recommendation.label == "Keine Empfehlung möglich"
    assert len(result.warnings) == 2


def test_one_failing_api_still_gives_recommendation(tmp_path: Path) -> None:
    service = RecommendationService(tmp_path / "test.db", weather_api=BrokenAPI(), snowfall_api=FakeSnowAPI())

    result = service.recommend_for_tomorrow(RESORT)

    assert result.available is True
    assert result.recommendation.score == 10.0  # 25 cm fresh snow is enough
    assert len(result.warnings) == 1


# --- Web API: complete workflow ---------------------------------------------


def test_index_page_is_served(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "Stundenplan B" in response.text


def test_complete_workflow(client: TestClient) -> None:
    # 1. Add a lesson for tomorrow
    response = client.post(
        "/api/lessons",
        json={"subject_name": "Mathematik", "day": tomorrow(), "start": "08:30", "end": "12:00"},
    )
    assert response.status_code == 201

    # 2. The subject appears and can be rated
    subjects = client.get("/api/subjects").json()
    assert [s["subject_name"] for s in subjects] == ["Mathematik"]

    response = client.put(
        f"/api/subjects/{subjects[0]['subject_id']}",
        json={"importance": 5, "recorded": False, "can_catch_up": False},
    )
    assert response.status_code == 204

    # 3. Get a recommendation: 2 double lessons x importance 5 = cost 5 -> 10 x (1 - 0.5 x 0.5) = 7.5
    data = client.get("/api/recommendation", params={"resort": RESORT}).json()
    assert data["score"] == 7.5
    assert data["label"] == "Lohnt sich"
    assert data["reasons"]
    assert data["missed_lessons"][0]["subject_name"] == "Mathematik"


def test_unknown_resort_returns_404(client: TestClient) -> None:
    response = client.get("/api/recommendation", params={"resort": "Atlantis"})

    assert response.status_code == 404


def test_invalid_lesson_returns_400(client: TestClient) -> None:
    response = client.post(
        "/api/lessons",
        json={"subject_name": "Physik", "day": tomorrow(), "start": "12:00", "end": "10:00"},
    )

    assert response.status_code == 400


def test_invalid_importance_is_rejected(client: TestClient) -> None:
    response = client.put("/api/subjects/physik", json={"importance": 9})

    assert response.status_code == 422


def test_lesson_can_be_deleted(client: TestClient) -> None:
    lesson = client.post(
        "/api/lessons",
        json={"subject_name": "Physik", "day": tomorrow(), "start": "08:30", "end": "10:15"},
    ).json()

    response = client.delete(f"/api/lessons/{lesson['event_id']}")

    assert response.status_code == 204
    assert client.get("/api/lessons").json() == []
