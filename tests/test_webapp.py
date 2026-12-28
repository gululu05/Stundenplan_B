from datetime import datetime, time, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from snow_conditions import SnowData
from weather import WeatherForecast
from webapp.api import create_app
from webapp.service import TIMEZONE, RecommendationService, UnknownUserError

RESORT = "Arosa Lenzerheide"

CALENDAR = b"""BEGIN:VCALENDAR
VERSION:2.0
REFRESH-INTERVAL;VALUE=DURATION:P90M
BEGIN:VEVENT
UID:lesson-1
SUMMARY:Software Engineering
DTSTART:20270111T073000Z
DTEND:20270111T091500Z
END:VEVENT
BEGIN:VEVENT
UID:exam-1
SUMMARY:Pr\xc3\xbcfung: Dynamik
DTSTART:20270112T081500Z
DTEND:20270112T094500Z
END:VEVENT
BEGIN:VEVENT
UID:holiday-1
SUMMARY:Feiertag
DTSTART;VALUE=DATE:20270113
DTEND;VALUE=DATE:20270114
END:VEVENT
END:VCALENDAR
"""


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
def user_id(service: RecommendationService) -> int:
    return service.create_user("Flurin").user_id


@pytest.fixture
def client(service: RecommendationService) -> TestClient:
    return TestClient(create_app(service))


@pytest.fixture
def base(client: TestClient) -> str:
    """URL prefix of a freshly created user."""
    user = client.post("/api/users", json={"username": "Flurin"}).json()
    return f"/api/users/{user['user_id']}"


# --- Service ----------------------------------------------------------------


def test_create_and_list_users(service: RecommendationService) -> None:
    service.create_user("Flurin")
    service.create_user("Anna")

    assert [user.username for user in service.get_users()] == ["Anna", "Flurin"]


def test_duplicate_user_is_rejected(service: RecommendationService) -> None:
    service.create_user("Flurin")

    with pytest.raises(ValueError, match="gibt es schon"):
        service.create_user("Flurin")


def test_unknown_user_is_rejected(service: RecommendationService) -> None:
    with pytest.raises(UnknownUserError):
        service.get_lessons(999)


def test_users_have_separate_timetables(service: RecommendationService) -> None:
    day = datetime.now(TIMEZONE).date() + timedelta(days=1)
    flurin = service.create_user("Flurin").user_id
    anna = service.create_user("Anna").user_id
    service.add_lesson(flurin, subject_name="Mathematik", day=day, start=time(8, 30), end=time(10, 15))

    assert len(service.get_lessons(flurin)) == 1
    assert service.get_lessons(anna) == []


def test_resorts_are_loaded_from_csv(service: RecommendationService) -> None:
    assert RESORT in service.get_resort_names()


def test_perfect_day_without_lessons(service: RecommendationService, user_id: int) -> None:
    result = service.recommend_for_tomorrow(user_id, RESORT)

    assert result.recommendation.score == 10.0
    assert result.warnings == []


def test_lessons_tomorrow_reduce_the_score(service: RecommendationService, user_id: int) -> None:
    day = datetime.now(TIMEZONE).date() + timedelta(days=1)
    service.add_lesson(user_id, subject_name="Software Engineering", day=day, start=time(8, 30), end=time(10, 15))

    result = service.recommend_for_tomorrow(user_id, RESORT)

    assert len(result.missed_lessons) == 1
    assert result.recommendation.score < 10.0


def test_failing_apis_do_not_crash(tmp_path: Path) -> None:
    service = RecommendationService(tmp_path / "test.db", weather_api=BrokenAPI(), snowfall_api=BrokenAPI())
    user_id = service.create_user("Flurin").user_id

    result = service.recommend_for_tomorrow(user_id, RESORT)

    assert result.available is False
    assert result.recommendation.label == "Keine Empfehlung möglich"
    assert len(result.warnings) == 2


def test_one_failing_api_still_gives_recommendation(tmp_path: Path) -> None:
    service = RecommendationService(tmp_path / "test.db", weather_api=BrokenAPI(), snowfall_api=FakeSnowAPI())
    user_id = service.create_user("Flurin").user_id

    result = service.recommend_for_tomorrow(user_id, RESORT)

    assert result.available is True
    assert result.recommendation.score == 10.0  # 25 cm fresh snow is enough
    assert len(result.warnings) == 1


# --- Web API: complete workflow ---------------------------------------------


def test_index_page_is_served(client: TestClient) -> None:
    response = client.get("/")

    assert response.status_code == 200
    assert "Stundenplan B" in response.text


def test_complete_workflow(client: TestClient, base: str) -> None:
    # 1. Add a lesson for tomorrow
    response = client.post(
        f"{base}/lessons",
        json={"subject_name": "Mathematik", "day": tomorrow(), "start": "08:30", "end": "12:00"},
    )
    assert response.status_code == 201

    # 2. The subject appears and can be rated
    subjects = client.get(f"{base}/subjects").json()
    assert [s["subject_name"] for s in subjects] == ["Mathematik"]

    response = client.put(
        f"{base}/subjects/{subjects[0]['subject_id']}",
        json={"importance": 5, "recorded": False, "can_catch_up": False},
    )
    assert response.status_code == 204

    # 3. Get a recommendation: 2 double lessons x importance 5 = cost 5 -> 10 x (1 - 0.5 x 0.5) = 7.5
    data = client.get(f"{base}/recommendation", params={"resort": RESORT}).json()
    assert data["score"] == 7.5
    assert data["label"] == "Lohnt sich"
    assert data["reasons"]
    assert data["missed_lessons"][0]["subject_name"] == "Mathematik"


def test_unknown_resort_returns_404(client: TestClient, base: str) -> None:
    response = client.get(f"{base}/recommendation", params={"resort": "Atlantis"})

    assert response.status_code == 404


def test_invalid_lesson_returns_400(client: TestClient, base: str) -> None:
    response = client.post(
        f"{base}/lessons",
        json={"subject_name": "Physik", "day": tomorrow(), "start": "12:00", "end": "10:00"},
    )

    assert response.status_code == 400


def test_invalid_importance_is_rejected(client: TestClient, base: str) -> None:
    response = client.put(f"{base}/subjects/physik", json={"importance": 9})

    assert response.status_code == 422


def test_lesson_can_be_deleted(client: TestClient, base: str) -> None:
    lesson = client.post(
        f"{base}/lessons",
        json={"subject_name": "Physik", "day": tomorrow(), "start": "08:30", "end": "10:15"},
    ).json()

    response = client.delete(f"{base}/lessons/{lesson['event_id']}")

    assert response.status_code == 204
    assert client.get(f"{base}/lessons").json() == []


def test_create_user_via_api(client: TestClient) -> None:
    response = client.post("/api/users", json={"username": "Anna"})

    assert response.status_code == 201
    assert [user["username"] for user in client.get("/api/users").json()] == ["Anna"]


def test_duplicate_user_via_api_returns_400(client: TestClient) -> None:
    client.post("/api/users", json={"username": "Anna"})

    response = client.post("/api/users", json={"username": "Anna"})

    assert response.status_code == 400


def test_unknown_user_returns_404(client: TestClient) -> None:
    response = client.get("/api/users/999/lessons")

    assert response.status_code == 404


# --- Calendar import --------------------------------------------------------


def test_calendar_import_skips_all_day_events(service: RecommendationService, user_id: int) -> None:
    imported = service.import_calendar(user_id, CALENDAR)

    assert imported == 2  # the holiday is not a lesson
    assert [lesson.subject_name for lesson in service.get_lessons(user_id)] == ["Software Engineering", "Dynamik"]


def test_importing_twice_does_not_duplicate_lessons(service: RecommendationService, user_id: int) -> None:
    service.import_calendar(user_id, CALENDAR)
    service.import_calendar(user_id, CALENDAR)

    assert len(service.get_lessons(user_id)) == 2


def test_calendar_upload_via_api(client: TestClient, base: str) -> None:
    response = client.post(f"{base}/calendar", files={"file": ("stundenplan.ics", CALENDAR, "text/calendar")})

    assert response.json() == {"imported": 2}
    lessons = client.get(f"{base}/lessons").json()
    assert lessons[0]["start"] == "08:30:00"  # 07:30 UTC is shown in Swiss time
    assert lessons[1]["is_exam"] is True


def test_invalid_calendar_returns_400(client: TestClient, base: str) -> None:
    response = client.post(f"{base}/calendar", files={"file": ("kaputt.ics", b"kein Kalender", "text/calendar")})

    assert response.status_code == 400
