"""FastAPI web interface for StundenplanB."""

import logging
from datetime import date, time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field

from models import Lesson, SubjectPreferences

from .service import RecommendationResult, RecommendationService, UnknownResortError

logger = logging.getLogger(__name__)

STATIC_DIR = Path(__file__).resolve().parent / "static"


# --- Request and response models ------------------------------------------


class LessonIn(BaseModel):
    """Data to create a lesson."""

    subject_name: str = Field(min_length=1)
    day: date
    start: time
    end: time
    is_exam: bool = False


class LessonOut(BaseModel):
    """A lesson as shown in the user interface."""

    event_id: str
    subject_name: str
    day: date
    start: time
    end: time
    is_exam: bool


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
    return LessonOut(
        event_id=lesson.event_id,
        subject_name=lesson.subject_name,
        day=lesson.start.date(),
        start=lesson.start_time,
        end=lesson.end_time,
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


# --- Application ------------------------------------------------------------


def create_app(service: RecommendationService | None = None) -> FastAPI:  # noqa: C901
    """Create the FastAPI application.

    A service can be passed in for tests (e.g. with fake weather APIs and a temporary database).
    """
    app = FastAPI(title="StundenplanB", description="Lohnt sich das Schwänzen für einen Skitag?")
    svc = service or RecommendationService()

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

    @app.get("/api/lessons")
    def list_lessons() -> list[LessonOut]:
        """Return all lessons of the timetable."""
        return [_to_lesson_out(lesson) for lesson in svc.get_lessons()]

    @app.post("/api/lessons", status_code=201)
    def add_lesson(data: LessonIn) -> LessonOut:
        """Add a lesson to the timetable."""
        try:
            lesson = svc.add_lesson(data.subject_name, data.day, data.start, data.end, data.is_exam)
        except ValueError as error:
            raise HTTPException(status_code=400, detail=str(error)) from error

        return _to_lesson_out(lesson)

    @app.delete("/api/lessons/{event_id}", status_code=204)
    def remove_lesson(event_id: str) -> None:
        """Remove a lesson from the timetable."""
        svc.remove_lesson(event_id)

    @app.get("/api/subjects")
    def list_subjects() -> list[SubjectOut]:
        """Return all subjects with their preferences."""
        return [
            SubjectOut(
                subject_id=subject.subject_id,
                subject_name=subject.subject_name,
                importance=subject.preferences.importance,
                recorded=subject.preferences.recorded,
                can_catch_up=subject.preferences.can_catch_up,
            )
            for subject in svc.get_subjects()
        ]

    @app.put("/api/subjects/{subject_id}", status_code=204)
    def update_subject(subject_id: str, data: PreferencesIn) -> None:
        """Store the preferences of a subject."""
        try:
            svc.update_preferences(
                SubjectPreferences(
                    subject_id=subject_id,
                    importance=data.importance,
                    recorded=data.recorded,
                    can_catch_up=data.can_catch_up,
                )
            )
        except ValueError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error

    @app.get("/api/recommendation")
    def get_recommendation(resort: str) -> RecommendationOut:
        """Return the recommendation for tomorrow at the given ski resort."""
        try:
            result = svc.recommend_for_tomorrow(resort)
        except UnknownResortError as error:
            raise HTTPException(status_code=404, detail=str(error)) from error

        return _to_recommendation_out(result)

    return app
