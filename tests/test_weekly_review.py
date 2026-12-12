import json
from pathlib import Path

import pytest

from app import llm
from app.weekly_review import WeeklyReviewRequest, WeeklyReviewResponse, week_numbers

KEY = {"X-API-Key": "test-key"}
SAMPLE = Path(__file__).parent.parent / "docs" / "samples" / "weekly-review.json"
SAMPLE_TEXT = {key: value for key, value in json.loads(SAMPLE.read_text(encoding="utf-8")).items()
               if key not in ("minutes_reclaimed", "source")}

EVENING = [5, 0, 0, 0, 0, 0, 0, 0, 5, 0, 0, 0, 0, 10, 0, 0, 0, 0, 5, 10, 15, 20, 15, 10]
DOCS_GRID = [EVENING, EVENING, EVENING, EVENING[:21] + [45, 40, 10], EVENING,
             EVENING[:13] + [25] + EVENING[14:], EVENING[:13] + [20] + EVENING[14:]]
DOCS_BODY = {  # the example request in docs/api.md
    "checkin": {"felt_control": 3, "focus": 4, "nights_sleep_delayed": 2, "week_mood": 4, "offline_satisfaction": 3},
    "tasks_done": 9,
    "tagged_minutes_by_hour": DOCS_GRID,
    "baseline_minutes_per_day": 120,
    "days_counted": 7,
    "budget_minutes": 110,
    "last_plan": "If it is Thursday at 21:00, then I read 10 pages.",
    "task_titles": ["Read 10 pages", "Short walk"],
}
ZEROS = [[0] * 24 for _ in range(7)]
BAD_WEEK = {  # more minutes than the baseline, a low check-in, nothing done
    **DOCS_BODY,
    "checkin": {"felt_control": 1, "focus": 1, "nights_sleep_delayed": 6, "week_mood": 1, "offline_satisfaction": 1},
    "tasks_done": 0,
    "baseline_minutes_per_day": 60,
    "last_plan": None,
}


def post(client, body=DOCS_BODY, headers=KEY):
    return client.post("/api/weekly-review", headers=headers, json=body)


def model_answer(**changes):
    return json.dumps({**SAMPLE_TEXT, **changes})


def assert_fallback(response, minutes_reclaimed):
    body = response.json()
    assert response.status_code == 200
    assert body["source"] == "fallback"
    assert body["minutes_reclaimed"] == minutes_reclaimed
    assert 1 <= len(body["plans"]) <= 3
    assert all(plan.startswith("If ") and ", then " in plan for plan in body["plans"])
    assert llm.FORBIDDEN_WORDS.search(json.dumps(body)) is None  # the template keeps the wording rules too
    return body


def test_docs_example_numbers():
    numbers = week_numbers(WeeklyReviewRequest(**DOCS_BODY))
    assert numbers["week_minutes"] == 740
    assert numbers["minutes_reclaimed"] == 100  # 120 × 7 − 740
    slots = [(s["day"], s["hour"]) for s in numbers["busiest_hours"]]
    assert slots[0] == ("Thursday", "21:00")
    assert ("Saturday", "13:00") in slots


def test_hours_before_four_belong_to_the_next_calendar_day():
    grid = [row[:] for row in ZEROS]
    grid[3][1] = 30  # Thursday's usage day, 01:00: Friday on the calendar
    body = WeeklyReviewRequest(**{**DOCS_BODY, "tagged_minutes_by_hour": grid})
    assert week_numbers(body)["busiest_hours"] == [{"day": "Friday", "hour": "01:00", "minutes": 30}]


def test_valid_model_answer_is_returned_with_the_computed_minutes(client, gemini):
    models = gemini(model_answer())
    body = post(client).json()
    assert body == {**SAMPLE_TEXT, "minutes_reclaimed": 100, "source": "ai"}
    sent = json.loads(models.calls[0]["contents"])
    assert sent["last_plan"] == DOCS_BODY["last_plan"]  # user text reaches the model as data
    assert sent["task_titles"] == DOCS_BODY["task_titles"]
    assert sent["minutes_reclaimed"] == 100 and sent["week_minutes"] == 740 and sent["baseline_minutes"] == 840
    assert "tagged_minutes_by_hour" not in sent  # the model gets the worked-out numbers, not the raw grid


def test_model_cannot_set_minutes_reclaimed(client, gemini):
    gemini(model_answer(minutes_reclaimed=9999))
    assert post(client).json()["minutes_reclaimed"] == 100


FAILURES = {
    "timeout": TimeoutError("timed out"),
    "quota or server error": RuntimeError("429 RESOURCE_EXHAUSTED"),
    "invalid json": "not json",
    "no plans": model_answer(plans=[]),
    "four plans": model_answer(plans=SAMPLE_TEXT["plans"] * 2),
    "plan without if": model_answer(plans=["On Thursday at 21:00 I read 10 pages."]),
    "plan without then": model_answer(plans=["If it is Thursday at 21:00 I read 10 pages."]),
    "summary too long": model_answer(summary="x" * 281),
    "forbidden word": model_answer(summary="Keep your 9-day streak going and earn points."),
}


@pytest.mark.parametrize("reply", FAILURES.values(), ids=FAILURES.keys())
def test_model_failures_return_the_fallback(client, gemini, reply):
    gemini(reply)
    assert_fallback(post(client), 100)


def test_slow_model_hits_the_overall_deadline(client, gemini, monkeypatch):
    monkeypatch.setattr(llm, "LLM_TIMEOUT_SECONDS", 0.05)
    gemini(model_answer(), delay=0.5)
    assert_fallback(post(client), 100)


def test_no_key_returns_the_fallback(client):
    assert llm._client is None  # tests run without LLM_API_KEY
    body = assert_fallback(post(client), 100)
    assert body["plans"] == [
        "If it is Thursday at 21:00, then I choose “Read 10 pages”.",
        "If it is Thursday at 22:00, then I choose “Short walk”.",
        "If it is Saturday at 13:00, then I choose “Read 10 pages”.",
    ]


def test_rate_limit_returns_the_fallback_without_calling_the_model(client, gemini, monkeypatch):
    monkeypatch.setattr(llm, "AI_CALLS_PER_MINUTE", 1)
    models = gemini(model_answer())
    assert post(client).json()["source"] == "ai"
    assert_fallback(post(client), 100)
    assert len(models.calls) == 1


def test_fallback_with_a_grid_of_zeros(client):
    body = assert_fallback(post(client, {**DOCS_BODY, "tagged_minutes_by_hour": ZEROS}), 840)
    assert body["plans"] == ["If I feel like picking up my phone, then I choose “Read 10 pages”."]


def test_fallback_without_task_titles_uses_offline_activities(client):
    body = {key: value for key, value in DOCS_BODY.items() if key != "task_titles"}
    plans = assert_fallback(post(client, body), 100)["plans"]
    assert plans[0] == "If it is Thursday at 21:00, then I go for a short walk."


def test_fallback_with_long_titles_stays_within_limits(client):
    titles = ["x" * 60] * 5
    wednesday = [row[:] for row in ZEROS]
    wednesday[2][21:24] = [60, 59, 58]  # three plans on the longest day name
    for grid in (wednesday, ZEROS):  # both cues
        body = {**DOCS_BODY, "task_titles": titles, "tagged_minutes_by_hour": grid, "last_plan": "y" * 160}
        response = post(client, body)
        assert response.status_code == 200
        WeeklyReviewResponse.model_validate(response.json())


def test_fallback_for_one_counted_day(client):
    grid = [row[:] for row in ZEROS]
    grid[2][21] = 30
    body = {**DOCS_BODY, "tagged_minutes_by_hour": grid, "days_counted": 1, "last_plan": None}
    review = assert_fallback(post(client, body), 90)
    assert "Wednesday around 21:00" in review["grid_insight"]


def test_fallback_for_a_week_over_the_baseline_stays_supportive(client):
    review = assert_fallback(post(client, BAD_WEEK), 0)
    assert "says more about the week than about you" in review["grid_insight"]
    assert "This week left little room for tasks, and that happens." in review["summary"]


def test_fallback_with_no_minutes_and_no_baseline_does_not_call_the_week_full(client):
    body = {**DOCS_BODY, "tagged_minutes_by_hour": ZEROS, "baseline_minutes_per_day": 0}
    review = assert_fallback(post(client, body), 0)
    assert "fuller" not in review["grid_insight"]


def with_checkin(**changes):
    return {**DOCS_BODY, "checkin": {**DOCS_BODY["checkin"], **changes}}


@pytest.mark.parametrize("body", [
    {**DOCS_BODY, "tagged_minutes_by_hour": DOCS_GRID[:6]},
    {**DOCS_BODY, "tagged_minutes_by_hour": DOCS_GRID + [EVENING]},
    {**DOCS_BODY, "tagged_minutes_by_hour": [EVENING[:23], *DOCS_GRID[1:]]},
    {**DOCS_BODY, "tagged_minutes_by_hour": [EVENING + [0], *DOCS_GRID[1:]]},
    {**DOCS_BODY, "tagged_minutes_by_hour": [[61] + EVENING[1:], *DOCS_GRID[1:]]},
    {**DOCS_BODY, "tagged_minutes_by_hour": [[-1] + EVENING[1:], *DOCS_GRID[1:]]},
    with_checkin(felt_control=0),
    with_checkin(focus=6),
    with_checkin(nights_sleep_delayed=8),
    with_checkin(week_mood=0),
    with_checkin(offline_satisfaction=6),
    {**DOCS_BODY, "tasks_done": 501},
    {**DOCS_BODY, "tasks_done": -1},
    {**DOCS_BODY, "baseline_minutes_per_day": 1441},
    {**DOCS_BODY, "days_counted": 0},
    {**DOCS_BODY, "days_counted": 8},
    {**DOCS_BODY, "budget_minutes": 1441},
    {**DOCS_BODY, "last_plan": ""},
    {**DOCS_BODY, "last_plan": "x" * 161},
    {**DOCS_BODY, "task_titles": ["Read"] * 6},
    {**DOCS_BODY, "task_titles": ["x" * 61]},
    {**DOCS_BODY, "task_titles": ["  "]},
    {key: value for key, value in DOCS_BODY.items() if key != "checkin"},
    {key: value for key, value in DOCS_BODY.items() if key != "budget_minutes"},
], ids=lambda body: next((k for k in body if body.get(k) != DOCS_BODY.get(k)), "missing field"))
def test_request_limits(client, body):
    assert post(client, body).status_code == 422


def test_nullable_fields_accept_null(client):
    assert post(client, {**DOCS_BODY, "budget_minutes": None, "last_plan": None}).status_code == 200


def test_requires_api_key(client):
    assert post(client, headers={}).status_code == 401
    assert post(client, headers={"X-API-Key": "wrong"}).status_code == 401


def test_sample_loads_through_the_response_model():
    assert WeeklyReviewResponse.model_validate_json(SAMPLE.read_text(encoding="utf-8")).minutes_reclaimed == 100
