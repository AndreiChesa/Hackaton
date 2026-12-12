# Wellbeing API contract

This file is the contract between the backend, the Android app and the web co-op page.
Every endpoint change updates this file in the same commit, and the PR lists it under
"Contract changes".

**Status:** `live` = implemented. `planned (phase N)` = the shape is final enough to build against
(use mocks until it is live). Live shapes only change additively (new optional fields) unless
a PR announces a breaking change.

## Conventions

- **Base URL**: production `https://wellbeing-api-hackathon-gud3fxc7fxdgcwfe.polandcentral-01.azurewebsites.net`,
  local `http://127.0.0.1:8000`. Interactive docs at `/docs`.
- **API key**: every `/api/*` route needs the header `X-API-Key: <key>` (ask the team for it, never commit it).
  Missing or wrong key → `401 {"detail": "Invalid or missing API key"}`.
- **User**: routes marked *user* also need `X-User-Id: <user id>`. This is demo-only identification
  (no passwords). Missing or unknown id → `400 {"detail": {"code": "unknown_user", "message": "..."}}`.
  Demo users (seeded in phase 5): `alex` (the sample user with history), `mama` (family), `radu` (friend).
- **JSON**: `snake_case` keys. Ids are opaque strings. Times are ISO 8601 UTC with `Z`
  (`2026-12-12T09:30:00Z`). Dates are `YYYY-MM-DD`, a calendar day in Europe/Bucharest.
  Coordinates are WGS84 decimal degrees, `lat` / `lon`.
- **Errors**: app errors are `{"detail": {"code": "<machine_code>", "message": "<Romanian text>"}}`.
  Branch on `code`, show `message` to the user. Request validation errors are FastAPI's default
  `422 {"detail": [...]}`.
- **Text**: every user-facing string the API returns (`message`, `title`, `description`, `summary`, ...)
  is Romanian and supportive, never scolding.

## Shared models

### UserRef

```json
{ "id": "mama", "display_name": "Mama" }
```

### Interest

| Field | Type | Notes |
|---|---|---|
| `id` | string | Stable key, currently `gym`, `running`, `reading`, `coding`, `drawing`, `instrument`, `skill` (open decision 4: always read the list from `GET /api/onboarding/options`) |
| `label` | string | Romanian label |
| `location_type` | string \| null | Key-location type its physical tasks use (`gym`, `park`, `library`); `null` = not tied to a place |

```json
{ "id": "gym", "label": "Sală", "location_type": "gym" }
```

### KeyLocation

| Field | Type | Notes |
|---|---|---|
| `id` | string | Server-assigned |
| `type` | string | One of `location_types` from `GET /api/onboarding/options` |
| `name` | string | |
| `lat`, `lon` | number | |
| `radius_m` | integer | Geofence radius, 10 to 2000. Optional on input, default `geofence_radius_m` from config |

```json
{ "id": "loc_1", "type": "gym", "name": "Sala de lângă casă", "lat": 44.4268, "lon": 26.1025, "radius_m": 100 }
```

### Mission

One model for every pin and task. Map pins are styled by `type`.

| Field | Type | Notes |
|---|---|---|
| `id` | string | |
| `type` | `daily` \| `comfort_zone` \| `coop` | `comfort_zone` gives bonus points; `coop` was sent by a friend |
| `status` | `offered` \| `active` \| `completed` | `offered`: shown, not chosen (coop: received, not accepted). `active`: chosen/accepted, on the map, completable |
| `title` | string | Romanian |
| `description` | string | Romanian |
| `interest_id` | string \| null | |
| `activity` | `visit` \| `walk` \| `run` \| `cycle` | Anticheat speed profile (`max_speed_kmh_<activity>`) |
| `verification` | `gps` \| `self_report` | `gps`: completes only through location events. `self_report`: through `POST /api/missions/{id}/complete` |
| `location` | `{ "name": string, "lat": number, "lon": number }` \| null | `null` when `verification` is `self_report` |
| `radius_m` | integer \| null | `null` for `self_report` |
| `min_dwell_seconds` | integer \| null | Real time to spend inside the area; `null` for `self_report` |
| `points` | integer | Already includes the comfort-zone bonus |
| `date` | date \| null | Quest day for `daily` / `comfort_zone`; `null` for `coop` |
| `from_user` | UserRef \| null | Sender, `coop` only |
| `created_at` | datetime | |
| `completed_at` | datetime \| null | |

```json
{
  "id": "m_20261212_alex_2",
  "type": "comfort_zone",
  "status": "active",
  "title": "Antrenament într-o sală nouă",
  "description": "Încearcă azi o clasă de grup la care n-ai mai fost.",
  "interest_id": "gym",
  "activity": "visit",
  "verification": "gps",
  "location": { "name": "Sala de lângă casă", "lat": 44.4268, "lon": 26.1025 },
  "radius_m": 100,
  "min_dwell_seconds": 300,
  "points": 30,
  "date": "2026-12-12",
  "from_user": null,
  "created_at": "2026-12-12T06:00:00Z",
  "completed_at": null
}
```

### Streak

An **active day** is a day with at least `required_tasks_per_day` completed missions (any type).
**Rule (decided): a missed day pauses the streak.** It neither breaks it nor adds to it, so
`current_days` is the number of active days and never goes down. Under this rule `current_days`,
`best_days` and `total_active_days` are always equal; the last two stay for compatibility.
`paused` is `true` when the last active day is before yesterday (show it as "în pauză", never as lost).
`last_active_date` is `null` before the first active day.

```json
{ "current_days": 21, "best_days": 21, "total_active_days": 21, "last_active_date": "2026-12-11", "paused": false }
```

### Milestone

`completed_days` counts active days (see Streak) since `started_on` and never decreases, e.g. "12 / 15".
It can pass `target_days`; `reached` turns `true` at `target_days`. `started_on` is set at the first
onboarding and kept when onboarding is edited.

```json
{ "target_days": 30, "completed_days": 21, "started_on": "2026-11-12", "reached": false }
```

### User

```json
{
  "id": "alex",
  "display_name": "Alex",
  "onboarded": true,
  "interests": [ { "id": "gym", "label": "Sală", "location_type": "gym" } ],
  "key_locations": [ { "id": "loc_1", "type": "gym", "name": "Sala de lângă casă", "lat": 44.4268, "lon": 26.1025, "radius_m": 100 } ],
  "milestone": { "target_days": 30, "completed_days": 21, "started_on": "2026-11-12", "reached": false },
  "streak": { "current_days": 21, "best_days": 21, "total_active_days": 21, "last_active_date": "2026-12-11", "paused": false },
  "points": 640,
  "mode": "demo"
}
```

`milestone` is `null` until onboarding. `mode` is `real` or `demo` (Demo Switcher).

### Friendship

`quests_completed` counts co-op quests completed between the two users, in either direction.

```json
{ "friend": { "id": "mama", "display_name": "Mama" }, "relation": "family", "level": 3, "quests_completed": 7, "next_level_at": 9 }
```

`relation` is `family` or `friend`.

### LocationEvent

| Field | Type | Notes |
|---|---|---|
| `lat`, `lon` | number | `-90..90`, `-180..180` |
| `accuracy_m` | number | Android `Location.getAccuracy()` |
| `recorded_at` | datetime | When the phone took the fix; not in the future |
| `mission_id` | string \| null | Optional hint (e.g. from a geofence enter). The server checks all active `gps` missions anyway |

### Reason

Why a completion did not happen (yet). Never final: the mission stays `active` and can be retried.

| `code` | When |
|---|---|
| `speed_too_high` | Movement between two events was faster than `max_speed_kmh_<activity>` |
| `dwell_too_short` | Left the area before `min_dwell_seconds` |
| `low_accuracy` | GPS fix too imprecise to count |
| `invalid_timestamp` | `recorded_at` in the future or too old |
| `daily_limit_reached` | `max_tasks_per_day` personal (`daily` + `comfort_zone`) completions already reached today. Co-op quests never count |

```json
{ "code": "dwell_too_short", "message": "Mai stai puțin acolo și misiunea se bifează singură." }
```

### MissionProgress

Result of a location event batch or a completion attempt for one mission.

| Field | Type | Notes |
|---|---|---|
| `mission_id` | string | |
| `status` | `outside` \| `dwelling` \| `completed` \| `rejected` | |
| `dwell_seconds` | integer | Time inside the area so far (0 for `self_report`) |
| `required_dwell_seconds` | integer | |
| `reason` | Reason \| null | Set when `status` is `rejected` |
| `points_awarded` | integer | 0 unless `completed` |
| `streak` | Streak \| null | Updated streak, when `completed` |
| `milestone` | Milestone \| null | Updated milestone, when `completed` |
| `friendship` | Friendship \| null | Updated friendship, when a `coop` mission is `completed` |

```json
{ "mission_id": "m_20261212_alex_2", "status": "dwelling", "dwell_seconds": 120, "required_dwell_seconds": 300,
  "reason": null, "points_awarded": 0, "streak": null, "milestone": null, "friendship": null }
```

### DailyQuests

`completed_today` counts today's personal (`daily` + `comfort_zone`) completions, the ones `max_per_day` caps.

```json
{
  "date": "2026-12-12",
  "missions": [ /* up to offered_task_count Missions, exactly one of type comfort_zone */ ],
  "required_per_day": 1,
  "max_per_day": 3,
  "completed_today": 0,
  "streak": { "current_days": 21, "best_days": 21, "total_active_days": 21, "last_active_date": "2026-12-11", "paused": false }
}
```

### ScreenTimeSample

Aggregated foreground time per app per day, from `UsageStatsManager`.

| Field | Type | Notes |
|---|---|---|
| `date` | date | |
| `package` | string | e.g. `com.instagram.android` |
| `app_label` | string | |
| `category` | `social` \| `video` \| `games` \| `other` | From `ApplicationInfo.category`; unknown → `other` |
| `foreground_minutes` | integer | Total for that day, `0..1440` |

Key: (user, `date`, `package`). Uploading the same key again replaces it, so the app can resend a whole day.

```json
{ "date": "2026-12-11", "package": "com.instagram.android", "app_label": "Instagram", "category": "social", "foreground_minutes": 95 }
```

### Invitation

```json
{ "id": "inv_17", "message": "Ce zici de o pauză? Parcul e la 6 minute de tine.", "mission": { /* Mission */ } }
```

### TimeReclaimed

`reclaimed_minutes` is never negative. A week with more screen time shows 0 and a supportive message.

```json
{ "period_days": 7, "baseline_minutes_per_day": 182, "current_minutes_per_day": 145, "reclaimed_minutes": 259,
  "message": "Ai completat 5 misiuni în lumea reală săptămâna asta, iar timpul tău pe social media a scăzut natural cu 4h 19m." }
```

### WeeklyReview

```json
{
  "week_start": "2026-12-07",
  "week_end": "2026-12-13",
  "summary": "A fost o săptămână bună: ai ieșit la sală de trei ori și ai descoperit un parc nou.",
  "highlights": ["3 antrenamente", "1 misiune co-op cu Mama"],
  "missions_completed": 5,
  "time_reclaimed": { /* TimeReclaimed */ },
  "difficulty_suggestion": "same",
  "source": "ai",
  "generated_at": "2026-12-13T18:00:00Z"
}
```

`difficulty_suggestion` is `easier`, `same` or `harder`. `source` is `ai` (Gemini) or `template` (fallback).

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

### Config

#### `GET /api/config` · live

All tunable numbers. The app reads them from here and never hardcodes them. Each can be
overridden on the server by the env var of the same name in upper case. New keys may be added.
Errors: `401`.

| Key | Default | Meaning |
|---|---|---|
| `daily_pool_size` | 8 | Tasks generated per day |
| `offered_task_count` | 3 | Tasks offered to the user per day |
| `required_tasks_per_day` | 1 | Completed tasks that count the day as active |
| `max_tasks_per_day` | = `offered_task_count` | Cap on personal (`daily` + `comfort_zone`) completions per day; co-op quests never count. Env `MAX_TASKS_PER_DAY=null` = no cap |
| `base_task_points` | 10 | Points for a normal task |
| `comfort_zone_bonus_points` | 20 | Extra points for the comfort-zone task |
| `milestone_options_days` | [15, 30] | First milestone choices at onboarding |
| `geofence_radius_m` | 100 | Default radius of a location |
| `min_dwell_seconds` | 300 | Default time to spend inside a location |
| `max_speed_kmh_visit` | 150 | Max speed between events for `visit` missions (catches teleports only) |
| `max_speed_kmh_walk` | 9 | ... for `walk` |
| `max_speed_kmh_run` | 25 | ... for `run` |
| `max_speed_kmh_cycle` | 45 | ... for `cycle` |
| `risk_continuous_minutes` | 20 | Continuous use of a risk-category app that counts as a risk moment |
| `risk_daily_minutes` | 120 | Daily total on risk-category apps that counts as a risk moment |
| `risk_cooldown_minutes` | 60 | Minimum gap between two invitations |
| `risk_app_categories` | ["social", "video"] | `ScreenTimeSample.category` values that count for risk and Time Reclaimed |

```bash
curl -H "X-API-Key: $API_KEY" $BASE/api/config
```

```json
{ "daily_pool_size": 8, "offered_task_count": 3, "required_tasks_per_day": 1, "max_tasks_per_day": 3,
  "base_task_points": 10, "comfort_zone_bonus_points": 20, "milestone_options_days": [15, 30],
  "geofence_radius_m": 100, "min_dwell_seconds": 300, "max_speed_kmh_visit": 150.0, "max_speed_kmh_walk": 9.0,
  "max_speed_kmh_run": 25.0, "max_speed_kmh_cycle": 45.0, "risk_continuous_minutes": 20,
  "risk_daily_minutes": 120, "risk_cooldown_minutes": 60, "risk_app_categories": ["social", "video"] }
```

### Users and onboarding

#### `GET /api/users` · live

Demo users, for the Demo Switcher and the web page's sender picker. No `X-User-Id`.
Response `200`: `{"users": [UserRef]}`. Errors: `401`.

```json
{ "users": [ { "id": "alex", "display_name": "Alex" }, { "id": "mama", "display_name": "Mama" }, { "id": "radu", "display_name": "Radu" } ] }
```

#### `GET /api/onboarding/options` · live

What onboarding offers (open decision 4: data on the server, not in the app). Milestone choices
are `milestone_options_days` in config. Response `200`:

```json
{
  "interests": [ { "id": "gym", "label": "Sală", "location_type": "gym" }, { "id": "reading", "label": "Citit", "location_type": "library" }, "..." ],
  "location_types": [ { "id": "gym", "label": "Sală" }, { "id": "park", "label": "Parc" }, { "id": "library", "label": "Bibliotecă" } ]
}
```

Errors: `401`.

#### `GET /api/me` · live · user

Response `200`: User. Errors: `401`, `400 unknown_user`.

#### `PUT /api/me/onboarding` · live · user

Sets (replaces) interests, key locations and the first milestone. Can be called again to edit.

Request:

```json
{
  "display_name": "Alex",
  "interest_ids": ["gym", "reading"],
  "key_locations": [ { "type": "gym", "name": "Sala de lângă casă", "lat": 44.4268, "lon": 26.1025, "radius_m": 100 } ],
  "milestone_days": 30
}
```

`display_name` (1 to 40 chars) and `radius_m` are optional. `interest_ids`: 1 to 20, `key_locations`: up to 20.
Physical tasks of an interest are only offered when the user has a key location of that interest's `location_type`.
Today's offer, once generated, stays as it is: changed interests show up from the next day.
Response `200`: User.
Errors: `401`, `400 unknown_user`, `400 invalid_choice` (unknown interest, location type or
milestone value), `422` (bad coordinates, lengths or types).

### Daily quests

#### `GET /api/quests/today` · live · user

Today's offer: up to `offered_task_count` missions picked from a pool of `daily_pool_size`, exactly one
of them `comfort_zone`. Fewer only when the user's interests and key locations allow fewer tasks
(e.g. only `gym` and no gym location): don't hardcode the number of cards. Generated on the first call of the day; the same user on the same day always
gets the same offer, so the app can refetch freely. The user may complete all of them.
Response `200`: DailyQuests.
Errors: `401`, `400 unknown_user`, `409 not_onboarded`.

#### `POST /api/quests/today/select` · live · user

Chooses one offered mission (it becomes `active` and appears on the map). Call again to choose more.

Request: `{"mission_id": "m_20261212_alex_2"}` · Response `200`: DailyQuests.
Errors: `401`, `400 unknown_user`, `409 not_onboarded`, `404 mission_not_found`, `409 mission_not_offered` (not in today's offer, or already active/completed).

### Missions and location

#### `GET /api/missions` · live · user

Everything for the map: today's `daily` and `comfort_zone` missions (generated if needed, like
`GET /api/quests/today`) plus `coop` missions. Not onboarded: only `coop` missions.
Query: `status` (optional, repeatable: `offered`, `active`, `completed`; default `offered` + `active`).
Response `200`: `{"missions": [Mission]}`. Errors: `401`, `400 unknown_user`.

```bash
curl -H "X-API-Key: $API_KEY" -H "X-User-Id: alex" "$BASE/api/missions?status=active"
```

#### `POST /api/location-events` · planned (phase 2) · user

The app sends location fixes; the backend alone decides completion (geofence, speed, dwell).
Send periodically while a `gps` mission is active, and on geofence transitions.
Events are processed in `recorded_at` order; duplicates are ignored.

Request (1 to 100 events):

```json
{ "events": [ { "lat": 44.4268, "lon": 26.1025, "accuracy_m": 12, "recorded_at": "2026-12-12T09:30:00Z", "mission_id": "m_20261212_alex_2" } ] }
```

Response `200`: `{"updates": [MissionProgress]}`, one entry per active `gps` mission whose state
this batch touched (empty list when nothing is nearby).

```json
{ "updates": [ { "mission_id": "m_20261212_alex_2", "status": "rejected", "dwell_seconds": 0, "required_dwell_seconds": 300,
  "reason": { "code": "speed_too_high", "message": "Pare că ai ajuns cu mașina. Misiunea te așteaptă când ajungi pe jos." },
  "points_awarded": 0, "streak": null, "milestone": null, "friendship": null } ] }
```

Errors: `401`, `400 unknown_user`, `422` (coordinates out of range, empty or oversized batch).

#### `POST /api/missions/{mission_id}/complete` · live · user

Completes a non-physical (`self_report`) mission (any type, including `coop`). No body. The mission must be
`active` (selected or accepted); `daily` / `comfort_zone` missions only on their own day.
Physical (`gps`) missions are refused: they complete only through `POST /api/location-events` or the demo
`POST /api/demo/simulate-arrival`.
Response `200`: MissionProgress with `status` `completed`, or `rejected` with `daily_limit_reached`.
Errors: `401`, `400 unknown_user`, `404 mission_not_found`, `409 mission_not_active`, `409 gps_required`.

```json
{ "mission_id": "m_20261212_alex_1", "status": "completed", "dwell_seconds": 0, "required_dwell_seconds": 0, "reason": null,
  "points_awarded": 10, "streak": { "current_days": 22, "best_days": 22, "total_active_days": 22, "last_active_date": "2026-12-12", "paused": false },
  "milestone": { "target_days": 30, "completed_days": 22, "started_on": "2026-11-12", "reached": false }, "friendship": null }
```

### Co-op quests

A co-op quest is a Mission with `type: coop`. It completes like any mission: `gps` through
`POST /api/location-events`, `self_report` through `POST /api/missions/{id}/complete`.
Completing one raises the Friendship Level of both users.

#### `POST /api/coop-quests` · planned (phase 3) · user (the sender)

Used by the app and by the web co-op page during the pitch.

Request:

```json
{
  "to_user_id": "alex",
  "title": "Ia-mi o pâine de la brutărie",
  "description": "Cea de pe colț, te rog. Mulțumesc!",
  "verification": "gps",
  "activity": "walk",
  "location": { "name": "Brutăria de pe colț", "lat": 44.4301, "lon": 26.1012 },
  "radius_m": 50
}
```

`description`, `activity` (default `visit`) and `radius_m` (default `geofence_radius_m`) are optional.
`location` is required when `verification` is `gps`. Points come from config.
Response `201`: Mission (`type: coop`, `status: offered`, `from_user` = sender).
Errors: `401`, `400 unknown_user` (sender or `to_user_id`), `400 location_required`,
`409 not_friends` (rule confirmed in phase 3), `422`.

```bash
curl -X POST -H "X-API-Key: $API_KEY" -H "X-User-Id: mama" -H "Content-Type: application/json" \
  -d '{"to_user_id":"alex","title":"Ia-mi o pâine","verification":"self_report"}' $BASE/api/coop-quests
```

#### `GET /api/coop-quests` · planned (phase 3) · user

Query: `box` = `received` (default) or `sent`. Response `200`: `{"quests": [Mission]}`.
Errors: `401`, `400 unknown_user`.

#### `POST /api/coop-quests/{mission_id}/accept` · planned (phase 3) · user (the receiver)

Response `200`: Mission with `status: active` (now on the map).
Errors: `401`, `400 unknown_user`, `404 mission_not_found`, `409 mission_not_offered`.

### Friends

#### `GET /api/friends` · planned (phase 3) · user

Response `200`: `{"friends": [Friendship]}`. Errors: `401`, `400 unknown_user`.

```json
{ "friends": [ { "friend": { "id": "mama", "display_name": "Mama" }, "relation": "family", "level": 3, "quests_completed": 7, "next_level_at": 9 } ] }
```

### Screen time

#### `POST /api/screen-time` · planned (phase 4) · user

Uploads daily per-app aggregates. Request (1 to 500 samples): `{"samples": [ScreenTimeSample]}`.
Response `200`: `{"stored": 12}`. Errors: `401`, `400 unknown_user`, `422`.

#### `POST /api/screen-time/risk-moment` · planned (phase 4) · user

The app calls this when its own reading crosses `risk_continuous_minutes` or
`risk_daily_minutes` on a `risk_app_categories` app. The backend answers with an invitation,
never a prohibition.

Request:

```json
{ "trigger": "continuous_use", "package": "com.zhiliaoapp.musically", "app_label": "TikTok", "category": "video", "minutes": 25 }
```

`trigger` is `continuous_use` or `daily_total`. Response `200`: `{"invitation": Invitation}`, or
`{"invitation": null}` inside `risk_cooldown_minutes` of the previous one (show nothing).
Errors: `401`, `400 unknown_user`, `422`.

### Stats

#### `GET /api/stats` · planned (phase 4) · user

Query: `days` (default 7, 1 to 30). Response `200`:

```json
{
  "period_start": "2026-12-06",
  "period_end": "2026-12-12",
  "missions_completed": 5,
  "points_earned": 80,
  "streak": { "current_days": 22, "best_days": 22, "total_active_days": 22, "last_active_date": "2026-12-12", "paused": false },
  "milestone": { "target_days": 30, "completed_days": 22, "started_on": "2026-11-12", "reached": false },
  "time_reclaimed": { /* TimeReclaimed */ }
}
```

Errors: `401`, `400 unknown_user`, `422`.

### Weekly review

#### `GET /api/weekly-review` · planned (phase 4) · user

The review of the current week (Monday to Sunday), cached per user per week. Never resets or
penalizes progress. Query: `refresh=true` regenerates it (demo). Response `200`: WeeklyReview.
Works without network: falls back to a template (`source: template`).
Errors: `401`, `400 unknown_user`.

### Demo controls

Demo-only helpers for the Demo Switcher and the pitch (guide section 8).

#### `GET /api/demo/mode` · planned (phase 5) · user

Response `200`: `{"mode": "real"}`. Errors: `401`, `400 unknown_user`.

#### `PUT /api/demo/mode` · planned (phase 5) · user

The backend stores the mode; the app decides which data source to use.
Request: `{"mode": "demo"}` · Response `200`: `{"mode": "demo"}`. Errors: `401`, `400 unknown_user`, `422`.

#### `POST /api/demo/simulate-arrival` · planned (phase 5) · user

Simulates arriving at an active `gps` mission and staying long enough. Goes through the real
completion path; only the GPS fixes are synthetic.
Request: `{"mission_id": "m_20261212_alex_2"}` · Response `200`: MissionProgress.
Errors: `401`, `400 unknown_user`, `404 mission_not_found`, `409 mission_not_active`.

#### `POST /api/demo/simulate-screen-time-drop` · planned (phase 5) · user

Writes synthetic ScreenTimeSamples showing a gradual drop.
Request: `{"days": 7, "drop_percent": 40}` (both optional, these are the defaults; `days` 1 to 30, `drop_percent` 1 to 90).
Response `200`: TimeReclaimed. Errors: `401`, `400 unknown_user`, `422`.

#### `POST /api/demo/reset` · planned (phase 5)

Resets every demo user to the seeded state. No `X-User-Id`. Response `200`: `{"status": "ok"}`.
Errors: `401`.

```bash
curl -X POST -H "X-API-Key: $API_KEY" $BASE/api/demo/reset
```
