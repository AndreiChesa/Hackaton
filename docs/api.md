# Wellbeing API contract

This file is the contract between the backend, the Android app and the web co-op page.
Every endpoint change updates this file in the same commit, and the PR lists it under
"Contract changes".

**Status:** `live` = implemented. `planned (phase N)` = the shape is final enough to build against
(use mocks until it is live). `removed` = gone, do not build against it. Live shapes only change
additively (new optional fields) unless a PR announces a breaking change.

## Conventions

- **Base URL**: production `https://wellbeing-api-hackathon-gud3fxc7fxdgcwfe.polandcentral-01.azurewebsites.net`,
  local `http://127.0.0.1:8000`. Interactive docs at `/docs`.
- **API key**: every `/api/*` route needs the header `X-API-Key: <key>` (ask the team for it, never commit it).
  Missing or wrong key → `401 {"detail": "Invalid or missing API key"}`.
- **User**: removed, see AndreiChesa/Hackaton-app#1. No accounts and no `X-User-Id`.
- **JSON**: `snake_case` keys. Ids are opaque strings. Times are ISO 8601 UTC with `Z`
  (`2026-12-12T09:30:00Z`). Dates are `YYYY-MM-DD`, a calendar day in Europe/Bucharest.
  Coordinates are WGS84 decimal degrees, `lat` / `lon`.
- **Errors**: app errors are `{"detail": {"code": "<machine_code>", "message": "<Romanian text>"}}`.
  Branch on `code`, show `message` to the user. Request validation errors are FastAPI's default
  `422 {"detail": [...]}`.
- **Text**: every user-facing string the API returns (`message`, `title`, `description`, `summary`, ...)
  is Romanian and supportive, never scolding.

## Shared models

Removed, see AndreiChesa/Hackaton-app#1: `UserRef`, `Interest`, `KeyLocation`, `Mission`, `Streak`,
`Milestone`, `User`, `Friendship`, `LocationEvent`, `Reason`, `MissionProgress`, `DailyQuests`,
`ScreenTimeSample`, `Invitation`, `TimeReclaimed`, `WeeklyReview`.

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

### Removed

Removed, see AndreiChesa/Hackaton-app#1. They answer `404`. AndreiChesa/Hackaton#8 adds the contracts
of the three AI endpoints (task suggestions, weekly review, heads-up text).

| Route | Was |
|---|---|
| `GET /api/config` | live |
| `GET /api/users` | live |
| `GET /api/onboarding/options` | live |
| `GET /api/me` | live |
| `PUT /api/me/onboarding` | live |
| `GET /api/quests/today` | live |
| `POST /api/quests/today/select` | live |
| `GET /api/missions` | live |
| `POST /api/missions/{mission_id}/complete` | live |
| `POST /api/location-events` | planned |
| `POST /api/coop-quests` | planned |
| `GET /api/coop-quests` | planned |
| `POST /api/coop-quests/{mission_id}/accept` | planned |
| `GET /api/friends` | planned |
| `POST /api/screen-time` | planned |
| `POST /api/screen-time/risk-moment` | planned |
| `GET /api/stats` | planned |
| `GET /api/weekly-review` | planned |
| `GET /api/demo/mode` | planned |
| `PUT /api/demo/mode` | planned |
| `POST /api/demo/simulate-arrival` | planned |
| `POST /api/demo/simulate-screen-time-drop` | planned |
| `POST /api/demo/reset` | planned |
