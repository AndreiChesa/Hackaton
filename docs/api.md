# Wellbeing API contract

This file is the contract between the backend, the Android app and the optional send-a-task page.
Every endpoint change updates this file in the same PR, and the PR lists it under "Contract changes".

**Status:** `live` = implemented. `planned (#n)` = the shape is agreed; build against it with mocks until
issue #n ships. `optional` = cut first if time runs short.

Field limits may still be tuned. Changes stay additive (new optional fields, wider limits) unless a PR
announces a breaking change.

The phase 1 routes and models (users, onboarding, quests, missions, friends, co-op quests, location
events, screen-time samples, stats, demo controls, streak, points) are gone: see AndreiChesa/Hackaton-app#1.

## Conventions

- **Base URL**: production `https://wellbeing-api-hackathon-gud3fxc7fxdgcwfe.polandcentral-01.azurewebsites.net`,
  local `http://127.0.0.1:8000`. Interactive docs at `/docs`.
- **API key**: every `/api/*` route needs the header `X-API-Key: <key>` (ask the team for it, never commit it).
  Missing or wrong key → `401 {"detail": "Invalid or missing API key"}`.
- **Anonymous**: no accounts and no user id. The three AI endpoints get no user id and no install id, only
  aggregates: interests, counts and minutes per weekday-hour bucket. Never raw usage events, never location.
  Only the optional inbox uses an anonymous install id.
- **JSON**: `snake_case` keys. Times are ISO 8601 UTC with `Z` (`2026-12-12T09:30:00Z`).
- **Errors**: app errors are `{"detail": {"code": "<machine_code>", "message": "<Romanian text>"}}`.
  Branch on `code`, show `message` to the user. Request validation errors are FastAPI's default
  `422 {"detail": [...]}`.
- **Text**: every user-facing string the API returns is Romanian, short and supportive. No health advice,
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

`POST /api/suggestions`, `POST /api/weekly-review` and `POST /api/heads-up-text` turn aggregates into
Romanian text with Gemini. All three:

- **Store nothing.** Each request is answered and forgotten.
- **Always answer.** If Gemini is unavailable, slow (no answer within about 10 s), over quota or returns
  something invalid, the endpoint still answers `200` with the same schema, filled from a template.
  `source` says which: `ai` or `fallback`. Only `401` and `422` are errors.
- **Stay off the nudge path.** Call them ahead of time and keep the last good response (Android #19),
  never at the moment a nudge appears. A call can take about 10 s: use a client timeout of 15 s.
- **Treat user text as data.** Interests and task titles reach the model as data and never change its
  instructions.

The reviewed example responses are in `docs/samples/`, for the app's cache and tests.

#### `POST /api/suggestions` · planned (#5)

Three short activities from the user's interests, doable without a phone, that fit the time available.
The Tasks tab offers them with one tap (Android #12).

Request:

| Field | Type | Limits | Notes |
|---|---|---|---|
| `interests` | list of string | 1 to 10 items, each 1 to 40 chars | The user's own words |
| `available_minutes` | integer | 5 to 120 | Time the user has now |

```json
{ "interests": ["sală", "citit", "chitară"], "available_minutes": 20 }
```

Response `200`:

| Field | Type | Limits | Notes |
|---|---|---|---|
| `suggestions` | list | exactly 3 items | |
| `suggestions[].title` | string | 1 to 60 chars | Starts with a verb |
| `suggestions[].duration_minutes` | integer | 5 to `available_minutes` | |
| `suggestions[].description` | string | 1 to 120 chars | One sentence |
| `source` | `ai` \| `fallback` | | |

Example: [`docs/samples/suggestions.json`](samples/suggestions.json)

```json
{
  "suggestions": [
    { "title": "Citește 10 pagini din cartea începută", "duration_minutes": 15,
      "description": "Fă-ți un ceai, lasă telefonul în altă cameră și bucură-te de câteva pagini." },
    { "title": "Cântă la chitară piesa ta preferată", "duration_minutes": 20,
      "description": "Acordează chitara și cântă ceva ce știi deja, doar de plăcere." },
    { "title": "Fă o rundă scurtă de stretching", "duration_minutes": 10,
      "description": "Pune o melodie care îți place și întinde-te ușor, în ritmul tău." }
  ],
  "source": "ai"
}
```

Errors: `401`, `422`.

#### `POST /api/weekly-review` · planned (#6)

The short weekly review shown in Profile after the check-in (Android #18): check-in and tasks done first,
minutes second. Replaces the old `GET /api/weekly-review`.

Request:

| Field | Type | Limits | Notes |
|---|---|---|---|
| `checkin.felt_control` | integer | 1 to 5 | "Cât de mult ai simțit că tu decizi cât stai pe telefon?" 1 = deloc, 5 = complet |
| `checkin.focus` | integer | 1 to 5 | "Cât de ușor ți-a fost să te concentrezi pe ce ți-ai propus?" 1 = foarte greu, 5 = foarte ușor |
| `checkin.nights_sleep_delayed` | integer | 0 to 7 | "În câte seri ai amânat somnul din cauza telefonului?" |
| `checkin.week_mood` | integer | 1 to 5 | "Cum a fost săptămâna ta, per total?" 1 = grea, 5 = foarte bună |
| `checkin.offline_satisfaction` | integer | 1 to 5 | "Cât de mulțumit ești de timpul petrecut fără telefon?" 1 = deloc, 5 = foarte |
| `tasks_done` | integer | 0 to 500 | Tasks completed this week |
| `tagged_minutes_by_hour` | 7 lists of 24 integers | each 0 to 60 | Minutes on tagged apps this week. Outer index 0 = Monday ... 6 = Sunday, inner index = local clock hour. A day runs from 04:00 to 03:59, like the app's usage day, so 00:00 to 03:59 count toward the previous weekday. Days without data are 0. The app caps each cell at 60 (the hour repeated when daylight saving time ends) |
| `baseline_minutes_per_day` | integer | 0 to 1440 | Measured baseline on tagged apps |
| `days_counted` | integer | 1 to 7 | Days of this week the app was monitoring, days with 0 minutes included; 7 for a full week |
| `budget_start_minutes` | integer \| null | 0 to 1440 | Daily budget at the start of the week; `null` when the budget is off |
| `budget_end_minutes` | integer \| null | 0 to 1440 | Daily budget at the end of the week; `null` when the budget is off |

The questions are suggested wording: the app may reword them but keeps the keys and the scales.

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
  "budget_start_minutes": 120,
  "budget_end_minutes": 110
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
| `source` | `ai` \| `fallback` | | |

Example: [`docs/samples/weekly-review.json`](samples/weekly-review.json), the answer to the request above
(840 − 740 = 100 minutes reclaimed)

```json
{
  "summary": "Ai bifat 9 activități săptămâna asta și ți-a fost ușor să te concentrezi. Au fost și două seri în care te-ai culcat mai târziu, iar asta e în regulă.",
  "grid_insight": "Cele mai multe minute pe aplicații au fost joi, între 21:00 și 23:00. Per total, ai recâștigat 100 de minute față de o săptămână obișnuită.",
  "minutes_reclaimed": 100,
  "suggestion": {
    "text": "Joia viitoare, alege din timp o activitate pentru ora 21:00.",
    "reason": "Joi seara e intervalul tău cel mai plin, iar un plan făcut dinainte e mai ușor de urmat."
  },
  "source": "ai"
}
```

Errors: `401`, `422`.

#### `POST /api/heads-up-text` · planned (#7)

The text of the heads-up notification shown ten minutes before a risky window (Android #8). Fetch it when
the risk grid changes, not when the notification fires. If the call fails, the app uses its own fixed
template.

Request:

| Field | Type | Limits | Notes |
|---|---|---|---|
| `weekday` | integer | 1 to 7 | 1 = Monday, same 04:00 day start as the weekly grid: a window at 01:00 after Thursday evening is weekday 4 |
| `start_hour` | integer | 0 to 23 | Local hour the window starts |
| `hours` | integer | 1 to 6 | Window length; may run past midnight |
| `average_minutes` | integer | 1 to 240 | Average minutes on tagged apps in this window |
| `task_titles` | list of string | 0 to 3 items, each 1 to 60 chars | The user's own tasks to offer |

```json
{ "weekday": 4, "start_hour": 21, "hours": 2, "average_minutes": 45, "task_titles": ["Citește 10 pagini", "Plimbare scurtă"] }
```

Response `200`:

| Field | Type | Limits | Notes |
|---|---|---|---|
| `text` | string | 1 to 119 chars | One sentence that says why, in numbers |
| `source` | `ai` \| `fallback` | | |

Example: [`docs/samples/heads-up-text.json`](samples/heads-up-text.json)

```json
{ "text": "Joia, de la 21:00, stai de obicei 45 de minute pe aplicații, așa că poate e momentul pentru „Citește 10 pagini”.", "source": "ai" }
```

Errors: `401`, `422`.

### Inbox · optional (#9)

Lets a friend or family member send a task to the demo phone from a small web page (Android #22). #9
defines the request and response.

- `POST /api/inbox/{install_id}` · optional (#9): stores one sent task (sender name, task title, optional duration).
- `GET /api/inbox/{install_id}` · optional (#9): returns the pending tasks for this install and clears them.

`install_id` is a random id the app makes on first run. It is not an account.
