"""POST /api/weekly-review (#6): the short weekly review, ending with if-then plans for next week."""

from typing import Annotated, Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field, StringConstraints

from app.llm import ask_gemini

router = APIRouter(tags=["ai"])

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
# The app's usage day runs from 04:00 to 03:59 (docs/api.md), so earlier hours belong to the day before.
USAGE_DAY_START_HOUR = 4
BUSIEST_HOURS_COUNT = 3
NO_BUSY_HOUR_CUE = "If I feel like picking up my phone"
OFFLINE_ACTIVITIES = ["go for a short walk", "read a few pages", "draw something I can see"]

HourMinutes = Annotated[int, Field(ge=0, le=60)]
DayMinutes = Annotated[list[HourMinutes], Field(min_length=24, max_length=24)]
TaskTitle = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
LastPlan = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]


class Checkin(BaseModel):
    felt_control: int = Field(ge=1, le=5)
    focus: int = Field(ge=1, le=5)
    nights_sleep_delayed: int = Field(ge=0, le=7)
    week_mood: int = Field(ge=1, le=5)
    offline_satisfaction: int = Field(ge=1, le=5)


class WeeklyReviewRequest(BaseModel):
    checkin: Checkin
    tasks_done: int = Field(ge=0, le=500)
    tagged_minutes_by_hour: list[DayMinutes] = Field(min_length=7, max_length=7)
    baseline_minutes_per_day: int = Field(ge=0, le=1440)
    days_counted: int = Field(ge=1, le=7)
    budget_minutes: int | None = Field(ge=0, le=1440)
    last_plan: LastPlan | None
    task_titles: list[TaskTitle] = Field(default=[], max_length=5)


class NextStep(BaseModel):
    text: str = Field(min_length=1, max_length=120)
    reason: str = Field(min_length=1, max_length=160)


class WeeklyReviewText(BaseModel):
    """What the model writes. The numbers come from our code."""

    summary: str = Field(min_length=1, max_length=280)
    grid_insight: str = Field(min_length=1, max_length=200)
    suggestion: NextStep
    plans: list[Annotated[str, Field(min_length=1, max_length=120)]] = Field(min_length=1, max_length=3)


class WeeklyReviewResponse(WeeklyReviewText):
    minutes_reclaimed: int = Field(ge=0)
    source: Literal["ai", "fallback"]


def calendar_day(usage_day: int, hour: int) -> str:
    return DAYS[(usage_day + 1) % 7] if hour < USAGE_DAY_START_HOUR else DAYS[usage_day]


def busiest_hours(grid: list[list[int]]) -> list[dict]:
    """Up to three hours with the most minutes, most first; ties keep week order."""
    cells = [(minutes, day, hour) for day, row in enumerate(grid) for hour, minutes in enumerate(row) if minutes]
    cells.sort(key=lambda cell: (-cell[0], cell[1], cell[2]))
    return [
        {"day": calendar_day(day, hour), "hour": f"{hour:02d}:00", "minutes": minutes}
        for minutes, day, hour in cells[:BUSIEST_HOURS_COUNT]
    ]


def week_numbers(body: WeeklyReviewRequest) -> dict:
    """Every number the review mentions, worked out here so the model never does arithmetic."""
    week_minutes = sum(map(sum, body.tagged_minutes_by_hour))
    baseline_minutes = body.baseline_minutes_per_day * body.days_counted
    return {
        "week_minutes": week_minutes,
        "baseline_minutes": baseline_minutes,
        "minutes_reclaimed": max(0, baseline_minutes - week_minutes),
        "busiest_hours": busiest_hours(body.tagged_minutes_by_hour),
        "average_minutes_per_day": round(week_minutes / body.days_counted),
    }


def model_input(body: WeeklyReviewRequest, numbers: dict) -> dict:
    """The input the prompt file describes; last_plan and task_titles go in as data."""
    return {
        "checkin": body.checkin.model_dump(),
        "tasks_done": body.tasks_done,
        "last_plan": body.last_plan,
        "task_titles": body.task_titles,
        "days_counted": body.days_counted,
        "budget_minutes": body.budget_minutes,
        **numbers,
    }


def is_plan(plan: str) -> bool:
    return plan.startswith("If ") and ", then " in plan


def fallback_summary(body: WeeklyReviewRequest) -> str:
    if body.tasks_done:
        tasks = f"You completed {body.tasks_done} task{'s' if body.tasks_done != 1 else ''} this week."
    else:
        tasks = "This week left little room for tasks, and that happens."
    if body.checkin.focus >= 4:
        checkin = " Focusing felt easy."
    elif body.checkin.felt_control >= 4:
        checkin = " You felt in charge of your phone time."
    else:
        checkin = " It was a full week, and next week is a fresh start."
    plan = " You had a plan ready from last week." if body.last_plan else ""
    return tasks + checkin + plan


def fallback_grid_insight(numbers: dict) -> str:
    busiest = numbers["busiest_hours"]
    where = (
        f"Most app minutes were on {busiest[0]['day']} around {busiest[0]['hour']}."
        if busiest
        else "There were no minutes on your chosen apps this week."
    )
    if numbers["minutes_reclaimed"]:
        return f"{where} You reclaimed {numbers['minutes_reclaimed']} minutes compared with a usual week."
    if numbers["week_minutes"] > numbers["baseline_minutes"]:
        return f"{where} This week ran fuller than usual, which says more about the week than about you."
    return where


def fallback_step(numbers: dict) -> NextStep:
    if not numbers["busiest_hours"]:
        return NextStep(
            text="Pick one small offline task for the moment you reach for your phone.",
            reason="No hour stood out this week, so a plan for that moment is the simplest start.",
        )
    top = numbers["busiest_hours"][0]
    return NextStep(
        text=f"Choose one task for {top['day']} at {top['hour']} before that hour starts.",
        reason=f"{top['day']} at {top['hour']} had the most minutes ({top['minutes']}), so a plan made in advance helps most there.",
    )


def fallback_plans(task_titles: list[str], numbers: dict) -> list[str]:
    actions = [f"I choose “{title}”" for title in task_titles] or [f"I {activity}" for activity in OFFLINE_ACTIVITIES]
    cues = [f"If it is {slot['day']} at {slot['hour']}" for slot in numbers["busiest_hours"]] or [NO_BUSY_HOUR_CUE]
    return [f"{cue}, then {actions[i % len(actions)]}." for i, cue in enumerate(cues)]


def fallback(body: WeeklyReviewRequest, numbers: dict) -> WeeklyReviewText:
    return WeeklyReviewText(
        summary=fallback_summary(body),
        grid_insight=fallback_grid_insight(numbers),
        suggestion=fallback_step(numbers),
        plans=fallback_plans(body.task_titles, numbers),
    )


# Plain def: FastAPI runs it in its threadpool, so the blocking Gemini call doesn't stall other requests.
@router.post("/weekly-review")
def weekly_review(body: WeeklyReviewRequest) -> WeeklyReviewResponse:
    numbers = week_numbers(body)
    text = ask_gemini("weekly_review.txt", model_input(body, numbers), WeeklyReviewText)
    source = "ai"
    if text is None or not all(is_plan(plan) for plan in text.plans):
        text, source = fallback(body, numbers), "fallback"
    return WeeklyReviewResponse(**text.model_dump(), minutes_reclaimed=numbers["minutes_reclaimed"], source=source)
