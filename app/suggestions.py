"""POST /api/suggestions (#5): three short offline activities from the user's interests."""

from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints

from app.llm import ask_gemini

router = APIRouter(tags=["ai"])

Interest = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class SuggestionsRequest(BaseModel):
    interests: list[Interest] = Field(min_length=1, max_length=10)
    available_minutes: int = Field(ge=5, le=120)


class Suggestion(BaseModel):
    title: str = Field(min_length=1, max_length=60)
    duration_minutes: int = Field(ge=5, le=120)
    description: str = Field(min_length=1, max_length=120)


class Suggestions(BaseModel):
    """What the model writes."""

    suggestions: list[Suggestion] = Field(min_length=3, max_length=3)


class SuggestionsResponse(Suggestions):
    source: Literal["ai", "fallback"]


# Used when Gemini can't answer: activities that need no phone, money or special place.
FALLBACK_ACTIVITIES = [
    ("Ieși la o plimbare scurtă", 15, "Mergi pe jos prin apropiere și uită-te în jur, fără grabă."),
    ("Citește câteva pagini dintr-o carte", 15, "Alege o carte la îndemână și citește în liniște, doar de plăcere."),
    ("Desenează ceva din jurul tău", 10, "Ia o foaie și un creion și desenează un obiect pe care îl vezi acum."),
]


def fallback(available_minutes: int) -> SuggestionsResponse:
    suggestions = [
        Suggestion(title=title, duration_minutes=min(minutes, available_minutes), description=description)
        for title, minutes, description in FALLBACK_ACTIVITIES
    ]
    return SuggestionsResponse(suggestions=suggestions, source="fallback")


# Plain def: FastAPI runs it in its threadpool, so the blocking Gemini call doesn't stall other requests.
@router.post("/suggestions")
def suggest(body: SuggestionsRequest) -> SuggestionsResponse:
    answer = ask_gemini("suggestions.txt", body.model_dump(), Suggestions)
    if answer is None or any(s.duration_minutes > body.available_minutes for s in answer.suggestions):
        return fallback(body.available_minutes)
    return SuggestionsResponse(suggestions=answer.suggestions, source="ai")
