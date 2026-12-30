"""FastAPI web interface for StundenplanB."""

import logging
from datetime import date, time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from models import LOCAL_TIMEZONE, Lesson, SubjectPreferences

from .service import RecommendationResult, RecommendationService, UnknownResortError, UnknownUserError

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parent / "static"


# --- Request and response models ------------------------------------------


class UserIn(BaseModel):
    """Data to create a user."""

    username: str = Field(min_length=1)


class UserOut(BaseModel):
    """A user of the application."""

    user_id: int
    username: str


class LessonIn(BaseModel):
    """Data to create a lesson."""

    subject_name: str = Field(min_length=1)
    day: date
    start: time
    end: time
    is_exam: bool = False


class LessonOut(BaseModel):
    """A lesson as shown in the user interface (Swiss local time)."""

    event_id: str
    subject_name: str
    day: date
    start: time
    end: time
    is_exam: bool


class ImportResult(BaseModel):
    """Result of a calendar import."""

    imported: int


class PreferencesIn(BaseModel):
    """Preferences of a subject."""

    importance: int | None = Field(default=None, ge=1, le=5)
    recorded: bool | None = None
    can_catch_up: bool | None = None


class SubjectOut(PreferencesIn):
    """A subject with its preferences."""

    subject_id: str
    subject_name: str


class RecommendationOut(BaseModel):
    """A recommendation with everything the user interface shows."""

    resort_name: str
    day: date
    score: float
    label: str
    ski_conditions_score: float
    academic_cost: float
    reasons: list[str]
    weather: str | None
    min_temperature: float | None
    max_temperature: float | None
    snow_last_24h_cm: float | None
    snow_last_72h_cm: float | None
    missed_lessons: list[LessonOut]
    warnings: list[str]
    available: bool


def _to_lesson_out(lesson: Lesson) -> LessonOut:
    # Lessons from a calendar file may be stored in UTC, so always show Swiss local time.
    end = lesson.end.astimezone(LOCAL_TIMEZONE) if lesson.end.tzinfo else lesson.end

    return LessonOut(
        event_id=lesson.event_id,
        subject_name=lesson.subject_name,
        day=lesson.day,
        start=lesson.local_start.time(),
        end=end.time(),
        is_exam=lesson.is_exam,
    )


def _to_recommendation_out(result: RecommendationResult) -> RecommendationOut:
    rec = result.recommendation
    forecast = result.forecast
    snow = result.snow

    return RecommendationOut(
        resort_name=result.resort_name,
        day=result.day,
        score=round(rec.score, 1),
        label=rec.label,
        ski_conditions_score=round(rec.ski_conditions_score, 1),
        academic_cost=round(rec.academic_cost, 1),
        reasons=rec.reasons,
        weather=forecast.condition if forecast else None,
        min_temperature=forecast.min_temperature if forecast else None,
        max_temperature=forecast.max_temperature if forecast else None,
        snow_last_24h_cm=snow.last_24_hours if snow else None,
        snow_last_72h_cm=snow.last_72_hours if snow else None,
        missed_lessons=[_to_lesson_out(lesson) for lesson in result.missed_lessons],
        warnings=result.warnings,
        available=result.available,
    )


# --- Routes ---------------------------------------------------------------


def _add_user_routes(app: FastAPI, svc: RecommendationService) -> None:
    """Register the user routes."""

    @app.get("/api/users")
    def list_users() -> list[UserOut]:
        """Return all users."""
        return [UserOut(user_id=user.user_id, username=user.username) for user in svc.get_users()]

    @app.post("/api/users", status_code=201)
    def create_user(data: UserIn) -> UserOut:
        """Create a new user."""
        try:
            user = svc.create_user(data.username)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

        return UserOut(user_id=user.user_id, username=user.username)


def _add_timetable_routes(app: FastAPI, svc: RecommendationService) -> None:
    """Register the timetable routes."""

    @app.get("/api/users/{user_id}/lessons")
    def list_lessons(user_id: int) -> list[LessonOut]:
        """Return all lessons of the user's timetable."""
        return [_to_lesson_out(lesson) for lesson in svc.get_lessons(user_id)]

    @app.post("/api/users/{user_id}/lessons", status_code=201)
    def add_lesson(user_id: int, data: LessonIn) -> LessonOut:
        """Add a lesson to the user's timetable."""
        try:
            lesson = svc.add_lesson(
                user_id,
                subject_name=data.subject_name,
                day=data.day,
                start=data.start,
                end=data.end,
                is_exam=data.is_exam,
            )
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

        return _to_lesson_out(lesson)

    @app.post("/api/users/{user_id}/calendar")
    async def import_calendar(user_id: int, file: UploadFile) -> ImportResult:
        """Import all lessons of an ICS calendar file (e.g. the FHGR timetable)."""
        data = await file.read()

        try:
            imported = svc.import_calendar(user_id, data)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

        return ImportResult(imported=imported)

    @app.delete("/api/users/{user_id}/lessons/{event_id}", status_code=204)
    def remove_lesson(user_id: int, event_id: str) -> None:
        """Remove a lesson from the user's timetable."""
        try:
            svc.remove_lesson(user_id, event_id)
        except ValueError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error


def _add_subject_routes(app: FastAPI, svc: RecommendationService) -> None:
    """Register the subject routes."""

    @app.get("/api/users/{user_id}/subjects")
    def list_subjects(user_id: int) -> list[SubjectOut]:
        """Return all subjects of the user with their preferences."""
        return [
            SubjectOut(
                subject_id=subject.subject_id,
                subject_name=subject.subject_name,
                importance=subject.preferences.importance,
                recorded=subject.preferences.recorded,
                can_catch_up=subject.preferences.can_catch_up,
            )
            for subject in svc.get_subjects(user_id)
        ]

    @app.put("/api/users/{user_id}/subjects/{subject_id}", status_code=204)
    def update_subject(user_id: int, subject_id: str, data: PreferencesIn) -> None:
        """Store the preferences of one of the user's subjects."""
        try:
            svc.update_preferences(
                user_id,
                SubjectPreferences(
                    subject_id=subject_id,
                    importance=data.importance,
                    recorded=data.recorded,
                    can_catch_up=data.can_catch_up,
                ),
            )
        except ValueError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error


def _add_recommendation_routes(app: FastAPI, svc: RecommendationService) -> None:
    """Register the recommendation routes."""

    @app.get("/api/users/{user_id}/recommendation")
    def get_recommendation(user_id: int, resort: str) -> RecommendationOut:
        """Return the user's recommendation for tomorrow at the given ski resort."""
        try:
            result = svc.recommend_for_tomorrow(user_id, resort)
        except UnknownResortError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error

        return _to_recommendation_out(result)


# --- Application ------------------------------------------------------------


def create_app(service: RecommendationService | None = None) -> FastAPI:
    """Create the FastAPI application.

    A service can be passed in for tests (e.g. with fake weather APIs and a temporary database).
    """
    app = FastAPI(title="StundenplanB", description="Lohnt sich das Schwänzen für einen Skitag?")
    svc = service or RecommendationService()

    @app.exception_handler(UnknownUserError)
    async def handle_unknown_user(_request: Request, error: UnknownUserError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(error)})

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_request: Request, error: Exception) -> JSONResponse:
        logger.exception("Unexpected error", exc_info=error)
        return JSONResponse(status_code=500, content={"detail": "Interner Fehler. Bitte später erneut versuchen."})

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/resorts")
    def list_resorts() -> list[str]:
        """Return all ski resorts."""
        return svc.get_resort_names()

    _add_user_routes(app, svc)
    _add_timetable_routes(app, svc)
    _add_subject_routes(app, svc)
    _add_recommendation_routes(app, svc)

    return app
