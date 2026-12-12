# Wellbeing API contract

This file is the contract between the backend and the Android app.
Every endpoint change updates this file in the same PR, and the PR lists it under "Contract changes".

**Status:** `live` = implemented. `planned (#n)` = the shape is agreed; build against it with mocks until
issue #n ships.

Field limits may still be tuned. Changes stay additive (new optional fields, wider limits) unless a PR
announces a breaking change.

The phase 1 routes and models (users, onboarding, quests, missions, friends, co-op quests, location
events, screen-time samples, stats, demo controls, streak, points) are gone: see AndreiChesa/Hackaton-app#1.

## Conventions

- **Base URL**: production `https://wellbeing-api-hackathon-gud3fxc7fxdgcwfe.polandcentral-01.azurewebsites.net`,
  local `http://127.0.0.1:8000`. Interactive docs at `/docs`.
- **API key**: every `/api/*` route needs the header `X-API-Key: <key>` (ask the team for it, never commit it).
  Missing or wrong key → `401 {"detail": "Invalid or missing API key"}`.
- **Anonymous**: no accounts. The AI endpoints get no user id and no install id, only aggregates:
  interests, counts and minutes per weekday-hour bucket. Never raw usage events, never location.
- **JSON**: `snake_case` keys. Times are ISO 8601 UTC with `Z` (`2026-12-12T09:30:00Z`).
- **Errors**: app errors are `{"detail": {"code": "<machine_code>", "message": "<English text>"}}`.
  Branch on `code`, show `message` to the user. Request validation errors are FastAPI's default
  `422 {"detail": [...]}`.
- **Text**: every user-facing string the API returns is English, short and supportive. No health advice,
  diagnosis, clinical language, shaming, or addiction or detox wording.

## Endpoints

### System

#### `GET /` · live · no key

Response `200`: `{"status": "ok", "message": "Wellbeing API is running"}`

#### `GET /health` · live · no key

Azure health check. Response `200`: `{"status": "healthy"}`

#### `GET /api/ping` · live

Checks the API key. Response `200`: `{"status": "authenticated", "message": "Backend connected!"}`. Errors: `401`.

```bash
curl -H "X-API-Key: $API_KEY" $BASE/api/ping
```

### AI endpoints

`POST /api/suggestions` and `POST /api/weekly-review` turn aggregates into English text with Gemini.
Both:

- **Store nothing.** Each request is answered and forgotten.
- **Always answer.** If Gemini is unavailable, slow (no answer within about 10 s), over quota (its own or
  the backend's limit of calls per minute) or returns something invalid, the endpoint still answers `200`
  with the same schema, filled from a template.
  `source` says which: `ai` or `fallback`. Only `401` and `422` are errors.
- **Stay off the nudge path.** Call them ahead of time and keep the last good response (Android #19),
  never at the moment a nudge appears. A call can take about 10 s: use a client timeout of 15 s.
- **Treat user text as data.** Interests, task titles and last week's plan reach the model as data and
  never change its instructions.

The reviewed example responses are in `docs/samples/`, for the app's cache and tests.

#### `POST /api/suggestions` · live

Three short, generic tasks built from the user's interests, worded the way a person writes their own to-do
list ("Workout", "Play guitar", "Research nutrition"), doable without a phone, that fit the time available.
The Tasks tab offers them with one tap (Android #12).

Request:

| Field | Type | Limits | Notes |
|---|---|---|---|
| `interests` | list of string | 1 to 10 items, each 1 to 40 chars | The user's own words |
| `available_minutes` | integer | 5 to 120 | Time the user has now |

```json
{ "interests": ["gym", "reading", "guitar"], "available_minutes": 20 }
```

Response `200`:

| Field | Type | Limits | Notes |
|---|---|---|---|
| `suggestions` | list | exactly 3 items | |
| `suggestions[].title` | string | 1 to 60 chars | Plain to-do wording, usually 2 to 5 words: a verb or a bare activity like "Workout". No technique, place or benefit |
| `suggestions[].duration_minutes` | integer | 5 to `available_minutes` | |
| `suggestions[].description` | string | 1 to 120 chars | One short, neutral sentence, never a how-to, e.g. "Any way you like." |
| `source` | `ai` \| `fallback` | | |

A model answer with a title over 5 words or 40 characters, or a description over 80 characters, is
replaced by the fallback template, so wordy suggestions never reach the app. The template picks tasks
for the interests it knows (up to two "do" tasks and one "learn" task, e.g. "Workout", "Read 10 pages",
"Learn a new song"), "Learn more about <interest>" for a short, plain interest it does not know, and
fills the rest with "Go for a walk", "Read 10 pages" and "Stretch". It keeps `duration_minutes` a multiple
of 5 between 5 and `available_minutes`, so with `available_minutes` = 5 every suggestion is exactly 5 minutes.

Example: [`docs/samples/suggestions.json`](samples/suggestions.json)

```json
{
  "suggestions": [
    { "title": "Workout", "duration_minutes": 20, "description": "Any way you like." },
    { "title": "Play guitar", "duration_minutes": 15, "description": "Anything you already know." },
    { "title": "Read about strength training", "duration_minutes": 10,
      "description": "Pick one thing you are curious about." }
  ],
  "source": "ai"
}
```

Errors: `401`, `422`.

#### `POST /api/weekly-review` · live

The short weekly review shown in Profile after the check-in (Android #18): check-in and tasks done first,
minutes second. Replaces the old `GET /api/weekly-review`.

Request:

| Field | Type | Limits | Notes |
|---|---|---|---|
| `checkin.felt_control` | integer | 1 to 5 | "How much did you feel in charge of how long you spent on your phone?" 1 = not at all, 5 = completely |
| `checkin.focus` | integer | 1 to 5 | "How easy was it to focus on what you planned?" 1 = very hard, 5 = very easy |
| `checkin.nights_sleep_delayed` | integer | 0 to 7 | "On how many evenings did your phone push back your bedtime?" |
| `checkin.week_mood` | integer | 1 to 5 | "How was your week overall?" 1 = hard, 5 = very good |
| `checkin.offline_satisfaction` | integer | 1 to 5 | "How happy are you with your time away from your phone?" 1 = not at all, 5 = very |
| `tasks_done` | integer | 0 to 500 | Tasks completed this week |
| `tagged_minutes_by_hour` | 7 lists of 24 integers | each 0 to 60 | Minutes on tagged apps this week. Outer index 0 = Monday ... 6 = Sunday, inner index = local clock hour. A day runs from 04:00 to 03:59, like the app's usage day, so 00:00 to 03:59 count toward the previous weekday. Days outside `days_counted` are 0, even if the phone has older usage history. The app caps each cell at 60 (the hour repeated when daylight saving time ends) |
| `baseline_minutes_per_day` | integer | 0 to 1440 | Measured baseline on tagged apps |
| `days_counted` | integer | 1 to 7 | Days of this week the app was monitoring, days with 0 minutes included; 7 for a full week |
| `budget_minutes` | integer \| null | 0 to 1440 | The user's daily budget for tagged apps; `null` when the budget is off |
| `last_plan` | string \| null | 1 to 160 chars | The if-then plan the user picked last week, in their own words; `null` in the first week or when none was picked |
| `task_titles` | list of string | optional, 0 to 5 items, each 1 to 60 chars | The user's own tasks, used in the plans. Empty or missing: the plans use simple offline activities |

The questions are suggested wording: the app may reword them but keeps the keys and the scales.
Possible later field: minutes per non-tagged app category, to show where the saved time went (#6). It is
not part of the request yet.

```json
{
  "checkin": { "felt_control": 3, "focus": 4, "nights_sleep_delayed": 2, "week_mood": 4, "offline_satisfaction": 3 },
  "tasks_done": 9,
  "tagged_minutes_by_hour": [
    [5,0,0,0,0,0,0,0,5,0,0,0,0,10,0,0,0,0,5,10,15,20,15,10],
    [5,0,0,0,0,0,0,0,5,0,0,0,0,10,0,0,0,0,5,10,15,20,15,10],
    [5,0,0,0,0,0,0,0,5,0,0,0,0,10,0,0,0,0,5,10,15,20,15,10],
    [5,0,0,0,0,0,0,0,5,0,0,0,0,10,0,0,0,0,5,10,15,45,40,10],
    [5,0,0,0,0,0,0,0,5,0,0,0,0,10,0,0,0,0,5,10,15,20,15,10],
    [5,0,0,0,0,0,0,0,5,0,0,0,0,25,0,0,0,0,5,10,15,20,15,10],
    [5,0,0,0,0,0,0,0,5,0,0,0,0,20,0,0,0,0,5,10,15,20,15,10]
  ],
  "baseline_minutes_per_day": 120,
  "days_counted": 7,
  "budget_minutes": 110,
  "last_plan": "If it is Thursday at 21:00, then I read 10 pages.",
  "task_titles": ["Read 10 pages", "Short walk"]
}
```

Response `200`:

| Field | Type | Limits | Notes |
|---|---|---|---|
| `summary` | string | 1 to 280 chars | Check-in and tasks done. Shown first |
| `grid_insight` | string | 1 to 200 chars | What the hour grid shows |
| `minutes_reclaimed` | integer | 0 or more | `max(0, baseline_minutes_per_day × days_counted − sum of the grid)`, computed in code, not by the model |
| `suggestion.text` | string | 1 to 120 chars | One small step for next week |
| `suggestion.reason` | string | 1 to 160 chars | Why, from the week's numbers |
| `plans` | list of string | 1 to 3 items, each 1 to 120 chars | If-then plans for next week in the form "If ..., then ...", built from the busiest hours and `task_titles`. The user picks one, and the app sends it back as `last_plan` the next week |
| `source` | `ai` \| `fallback` | | |

The fallback template writes `summary`, `grid_insight` and `suggestion` from the numbers, and 1 to 3
`plans` from the busiest hours with a task title when there is one, or a plain activity ("I go for a walk",
"I read 10 pages", "I stretch"), e.g.
"If it is Thursday at 21:00, then I choose “Read 10 pages”." With no busiest hour (a grid of zeros), the
cue is "If I feel like picking up my phone", in the model's answer and in the template.

Example: [`docs/samples/weekly-review.json`](samples/weekly-review.json), the answer to the request above
(840 − 740 = 100 minutes reclaimed)

```json
{
  "summary": "You completed 9 tasks this week and found it easy to focus. You picked a clear plan for Thursday evening: reading 10 pages at 21:00. Two evenings ran later than planned, and that is okay.",
  "grid_insight": "Most app minutes were on Thursday, between 21:00 and 23:00. Overall, you reclaimed 100 minutes compared with a usual week.",
  "minutes_reclaimed": 100,
  "suggestion": {
    "text": "Keep your Thursday plan and try a new one for Saturday at lunchtime.",
    "reason": "Saturday at 13:00 is the second busiest slot, and your Thursday plan already gives you a starting point."
  },
  "plans": [
    "If it is Thursday at 21:00, then I read 10 pages.",
    "If it is Saturday at 13:00, then I go for a walk."
  ],
  "source": "ai"
}
```

Errors: `401`, `422`.
