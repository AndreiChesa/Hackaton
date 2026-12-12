"""POST /api/suggestions (#5): three plain, generic tasks built from the user's interests."""

from typing import Annotated, Literal, NamedTuple

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints

from app.activities import GENERIC_ACTIVITIES
from app.llm import FORBIDDEN_WORDS, ask_gemini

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


# Stricter than the contract (60 and 120 chars): a longer answer reads like a script, so it gets the template.
MAX_TITLE_WORDS = 5
MAX_TITLE_CHARS = 40
MAX_DESCRIPTION_CHARS = 80

# Template durations, rounded down to a multiple of DURATION_STEP so they read as round numbers.
DO_MINUTES = 20
LEARN_MINUTES = 15
DURATION_STEP = 5
MIN_DURATION = 5

DO_DESCRIPTION = "Any way you like."
LEARN_DESCRIPTION = "Pick one thing you are curious about."

# An interest typed by the user becomes "Learn more about <interest>" only if it is this short and plain.
MAX_FREE_INTEREST_CHARS = 30


class InterestTasks(NamedTuple):
    keywords: tuple[str, ...]  # whole words, lower case, matched in the user's interest
    do: str
    learn: str | None


INTEREST_TASKS = [
    InterestTasks(("boxing", "kickboxing"), "Workout", "Learn more about boxing"),
    InterestTasks(("gym", "fitness", "workout", "sport", "sports", "strength"), "Workout",
                  "Read about strength training"),
    InterestTasks(("running", "run", "jogging"), "Go for a run", "Read about running"),
    InterestTasks(("yoga",), "Do yoga", "Learn more about yoga"),
    InterestTasks(("reading", "books", "book", "read"), "Read 10 pages", "Find your next book"),
    InterestTasks(("guitar",), "Play guitar", "Learn a new song"),
    InterestTasks(("piano",), "Play piano", "Learn a new song"),
    InterestTasks(("music", "singing"), "Play some music", "Learn more about music"),
    InterestTasks(("cooking", "cook", "baking", "food", "nutrition"), "Cook a meal", "Research nutrition"),
    InterestTasks(("nature", "walking", "walks", "hiking", "outdoors"), "Go for a walk",
                  "Learn more about nature"),
    InterestTasks(("drawing", "art", "painting", "sketching"), "Draw something", "Learn more about art"),
    InterestTasks(("writing", "journaling"), "Write a page", "Read about writing"),
    InterestTasks(("languages", "language"), "Practice a language", "Learn 10 new words"),
    InterestTasks(("learning", "studying", "science", "history"), "Study", "Research a new topic"),
    InterestTasks(("gardening", "plants"), "Water the plants", "Learn more about gardening"),
    InterestTasks(("dancing", "dance"), "Dance", "Learn more about dancing"),
    InterestTasks(("friends",), "Meet a friend", None),
    InterestTasks(("family",), "Spend time with family", None),
]


def is_plain_title(title: str) -> bool:
    return len(title) <= MAX_TITLE_CHARS and len(title.split()) <= MAX_TITLE_WORDS


def is_plain(suggestion: Suggestion) -> bool:
    return is_plain_title(suggestion.title) and len(suggestion.description) <= MAX_DESCRIPTION_CHARS


def round_duration(minutes: int, available_minutes: int) -> int:
    fitting = min(minutes, available_minutes)
    return max(MIN_DURATION, fitting - fitting % DURATION_STEP)


def known_tasks(interest: str) -> InterestTasks | None:
    words = set(interest.lower().split())
    return next((tasks for tasks in INTEREST_TASKS if words.intersection(tasks.keywords)), None)


def free_learn_title(interest: str) -> str | None:
    """"Learn more about <interest>" for an interest the table does not know, if it is short and plain."""
    topic = " ".join(interest.split())
    if len(topic) > MAX_FREE_INTEREST_CHARS or not all(ch.isalpha() or ch == " " for ch in topic):
        return None
    if FORBIDDEN_WORDS.search(topic):
        return None
    title = f"Learn more about {topic}"
    return title if is_plain_title(title) else None


def interest_options(interests: list[str]) -> tuple[list[tuple[int, str]], list[tuple[int, str]]]:
    """Do and learn titles, each tagged with the index of the interest it came from."""
    do_titles, learn_titles = [], []
    for index, interest in enumerate(interests):
        tasks = known_tasks(interest)
        learn = tasks.learn if tasks else free_learn_title(interest)
        if tasks:
            do_titles.append((index, tasks.do))
        if learn:
            learn_titles.append((index, learn))
    return do_titles, learn_titles


def fallback_picks(interests: list[str]) -> list[tuple[str, int, str]]:
    """Up to two "do" tasks, then one "learn" task, preferably from another interest, then generic ones."""
    do_titles, learn_titles = interest_options(interests)
    picks, used_interests = [], set()
    for index, title in do_titles:
        if len(picks) < 2 and title not in {pick[0] for pick in picks}:
            picks.append((title, DO_MINUTES, DO_DESCRIPTION))
            used_interests.add(index)
    other_learns = [title for index, title in learn_titles if index not in used_interests]
    learn = (other_learns or [title for _, title in learn_titles] or [None])[0]
    if learn:
        picks.append((learn, LEARN_MINUTES, LEARN_DESCRIPTION))
    for activity in GENERIC_ACTIVITIES:
        if len(picks) < 3 and activity.title not in {pick[0] for pick in picks}:
            picks.append((activity.title, activity.minutes, DO_DESCRIPTION))
    return picks[:3]


def fallback(interests: list[str], available_minutes: int) -> SuggestionsResponse:
    suggestions = [
        Suggestion(title=title, duration_minutes=round_duration(minutes, available_minutes), description=description)
        for title, minutes, description in fallback_picks(interests)
    ]
    return SuggestionsResponse(suggestions=suggestions, source="fallback")


# Plain def: FastAPI runs it in its threadpool, so the blocking Gemini call doesn't stall other requests.
@router.post("/suggestions")
def suggest(body: SuggestionsRequest) -> SuggestionsResponse:
    answer = ask_gemini("suggestions.txt", body.model_dump(), Suggestions)
    if answer is None or not all(
        s.duration_minutes <= body.available_minutes and is_plain(s) for s in answer.suggestions
    ):
        return fallback(body.interests, body.available_minutes)
    return SuggestionsResponse(suggestions=answer.suggestions, source="ai")
