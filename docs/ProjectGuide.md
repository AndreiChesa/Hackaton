# Project Guide for Coding Agents

This document is the shared source of truth for every coding agent working on this project. Read it fully before starting a task. Several agents work in parallel on different modules, so this guide describes the product, the modules, the interfaces between them, and the rules everyone follows. It does not assign work to specific agents.

If something you need is not covered here, or two parts of this document seem to conflict, **stop and ask** instead of guessing. Do not silently invent behavior that other modules depend on.

---

## 1. What we are building

An Android app (Kotlin + Jetpack Compose) with a Python backend (FastAPI) hosted on Azure. It improves digital wellbeing by **replacing harmful habits with real-world actions**, not by punishing or restricting the user.

The app never scolds the user for using their phone. Instead it pulls them out of their comfort zone through:

- an interactive, stylized map (dark/neon, GTA-style look) where missions appear as pins or zones,
- a daily quest and streak system based on the user's own interests,
- co-op quests sent by friends and family,
- passive screen-time reading that triggers *invitations* to missions, and later shows a positive "Time Reclaimed" impact statistic.

### Design principles (these override implementation convenience)

1. **Never punitive.** No blocking, no guilt messages, no "you failed" screens. A bad day never resets progress.
2. **Replacement, not restriction.** Screen-time data is used to offer an alternative, not to forbid anything.
3. **Screen time is background + impact stat**, not a daily chore the user has to manage.
4. **Real-world first.** Physical tasks are verified automatically via GPS/geofencing.
5. **Demo-ready at all times.** The project is built for a hackathon demo in front of a jury. The demo path (section 8) must always work.

---

## 2. Scope

Everything described in this document is **MVP scope**. Priorities inside the MVP:

| Priority | Items |
|---|---|
| P0 (demo path, must work) | Android shell + navigation, stylized map with mission pins, daily quest generation and selection, geofencing completion, preloaded sample user + Demo Switcher, backend API on Azure |
| P1 | Screen-time reading and risk-moment trigger, co-op quests from friends/family (including the minimal web sender page), anticheat, Friendship Level, Time Reclaimed stat, AI Weekly Review |
| P2 | Onboarding polish, map day/night toggle, milestone extension, suggestion of adjacent interest branches (e.g. gym → outdoor cardio) |

If time is short, protect P0 first. Do not spend effort on P2 while P0 or P1 is broken.

---

## 3. Core mechanics

### 3.1 Onboarding and profile
- The user picks **interests** (gym, reading by genre, running, coding, drawing, playing an instrument, practicing a skill, etc.).
- The user sets **key locations** (gym, park, library, etc.).
- The user chooses a first **milestone of 15 or 30 days** (Duolingo-style). It can be extended gradually as the habit forms.

### 3.2 Daily quests
- Each day the backend generates a pool of tasks from the user's interests, then offers a subset to the user.
- The user picks from the offered tasks to maintain their streak.
- One of the offered tasks is a **comfort-zone task** that gives **bonus points**.
- Physical tasks (e.g. "Mergi la sală") complete automatically via GPS/geofencing on arrival.

**All of the following numbers must be configurable in one place and trivially easy to change. Never hardcode them in logic or UI:**

| Setting | Meaning | Current default |
|---|---|---|
| `DAILY_POOL_SIZE` | Tasks generated per day | 8 (not final) |
| `OFFERED_TASK_COUNT` | Tasks shown to the user | 3 (not final) |
| `REQUIRED_TASKS_PER_DAY` | Tasks required to keep the streak | 1 (not final) |
| `MAX_TASKS_PER_DAY` | Max tasks the user can complete per day | open, see section 10 |
| `COMFORT_ZONE_BONUS_POINTS` | Bonus for the comfort-zone task | to be tuned |

These live in a single backend config (served to the app via the API) so the app never duplicates the values. The defaults above are placeholders for the MVP, not final design decisions.

### 3.3 Friends and family co-op quests
- Friends and family can send real missions directly onto the user's map, for example a pin at a shop on the way ("buy something for me") or a challenge to run together in the park.
- Completing quests for each other increases a **Friendship Level** between the two users.
- A minimal web page (HTML/JS, hosted on Azure) lets the team send a live quest from "Mama" or a friend during the pitch. It talks to the same backend API as the app.

### 3.4 Geofencing and anticheat
- Physical missions are verified by GPS/geofencing.
- The anticheat layer validates: travel **speed** (reject impossible movement, e.g. teleporting or driving for a "run") and **real time spent** in the location (minimum dwell time).
- Validation logic lives on the **backend**. The app only sends location events; it does not decide whether a mission is complete.

### 3.5 Screen time
- The app reads usage passively with Android `UsageStatsManager`.
- When it detects a doomscrolling pattern or a personal risk moment, it sends an **invitation to a map mission or a short offline challenge**. This is a pre-commitment/safeguard, never a prohibition message.
- Reduced time on toxic apps is shown as an **impact statistic** (e.g. "Ai completat 5 misiuni în lumea reală săptămâna asta, iar timpul tău pe social media a scăzut natural cu 4h 20m"), not as a daily task.

### 3.6 AI Weekly Review
- A short weekly summary generated by a backend endpoint.
- It adapts task difficulty and presents the Time Reclaimed statistic.
- **It must never reset or penalize progress after a bad day.**

---

## 4. Architecture

```
Android app (Kotlin, Jetpack Compose)
 ├─ Map screen (Azure Maps)        ┐
 ├─ Daily Quests screen            │
 ├─ Friends screen                 ├──► REST API (FastAPI, Azure App Service)
 ├─ Stats / Time Reclaimed screen  │        ├─ Task generator
 ├─ Onboarding                     │        ├─ Geofence + anticheat validation
 ├─ UsageStatsManager reader       │        ├─ Friendship Level
 └─ Demo Switcher                  ┘        ├─ AI Weekly Review endpoint
                                            └─ Storage (see section 10)

Minimal web page (HTML/JS) ──► same REST API (sends live co-op quests)
```

### Modules and responsibilities

| Module | Responsibility |
|---|---|
| **Android core** | App skeleton, navigation between Map / Daily Quests / Friends / Stats, API client, state handling |
| **Map** | Azure Maps integration, dark/neon style, optional day/night toggle, mission pins, real-time GPS position, geofence events |
| **Screen time** | `UsageStatsManager` reader, risk-moment detection, sends data/triggers to the app and backend |
| **Backend API** | FastAPI service, auth/session for demo users, all endpoints below |
| **Game logic** | Task generator, comfort-zone bonus, geofence + anticheat validation, streak/milestone rules, Friendship Level |
| **AI Review** | Weekly review endpoint, Time Reclaimed computation |
| **Demo data** | Preloaded sample user with 15/30 days of history, Demo Switcher support |
| **Web co-op page** | Minimal page to send live quests to the app |
| **UI/UX** | Mission card design, icons, onboarding screens, milestone screens (GTA-style, dark/neon) |

### Interfaces: rules for working in parallel
- **The REST API contract is the boundary between modules.** If you change an endpoint, request, or response shape, update the API contract file (create `docs/api.md` if it does not exist) in the same change and mention it clearly.
- Do not change another module's internals to make your own work easier. If you need something from another module, define or request the interface.
- Prefer small, additive changes. Avoid renaming shared models or fields without strong reason.
- Mock what you depend on if the other module is not ready (e.g. fake API responses on the Android side, a stub for location events on the backend side).

---

## 5. Map specifics

- The map uses **Azure Maps** (decision from the project owner; if the current Azure Maps Android SDK turns out to be unsuitable or deprecated, stop and report instead of silently switching libraries).
- The main style is **dark/neon, GTA-inspired**. A toggle to a normal day/night map (Waze-style) is P2.
- Azure Maps Android SDK is View-based; embed it in Compose with `AndroidView` and manage lifecycle correctly.
- Mission pins must be visually distinct by type: personal daily quest, comfort-zone/bonus quest, co-op quest from a friend/family member.
- Verify the current Azure Maps SDK version and API in official docs before writing integration code. Do not rely on memory.

---

## 6. Backend specifics

- FastAPI (Python), deployed on Azure App Service.
- Keep endpoints simple and well-typed (Pydantic models). Suggested groups: user/profile, daily quests, mission completion (location events), co-op quests, friends/friendship, stats and weekly review, demo controls.
- Task and bonus parameters come from the central config (section 3.2).
- Geofence/anticheat validation is server-side and must return a clear reason when a completion is rejected (for debugging and the demo), but the app should show it in a non-punitive tone.

---

## 7. Android specifics

- Kotlin + Jetpack Compose, single-activity, navigation between the four main areas.
- `UsageStatsManager` requires the user to grant Usage Access in system settings. Handle the not-granted state gracefully and guide the user there, and let the Demo Switcher substitute simulated data.
- Location permissions: request foreground first; handle denial gracefully.
- No secrets (API keys, connection strings, Azure Maps keys) in source control. Use local config / environment and document required variables in the README of the relevant module.

---

## 8. Demo requirements (highest priority)

The jury demo must show the full arc, so this path must always work:

1. A **preloaded sample user** with historical data over 15/30 days.
2. A discreet **Demo Switcher** to toggle between:
   - **real mode**: actual screen-time and GPS data from the phone,
   - **demo mode**: simulated data, including simulating arrival at a pin and a drop in screen time.
3. The full evolution: first 15/30-day milestone missions → live co-op task received from family (sent from the web page) → Time Reclaimed statistics and AI Weekly Review.

Any change that could break this path needs extra care and a quick manual check of the whole flow.

---

## 9. Conventions for all agents

- **Language:** code, comments, commits, and documentation in English. **User-facing UI strings stay in Romanian**, with the tone from the original concept (supportive, never scolding). Keep strings in resource files, not inline.
- **Tone check for any user-facing text:** if it sounds like a reprimand, rewrite it.
- **Configuration over constants:** anything that is a tunable number or threshold goes in config.
- **Keep it hackathon-pragmatic:** working and demoable beats perfect. But do not hardcode data in a way that breaks the sample-user or Demo Switcher flow.
- **Document as you go:** short notes on how to run, configure, and test your module.
- **Security basics:** never commit credentials; do not ask for or store the project owner's Azure account credentials. Deployments use scoped access (e.g. publish profile or resource group access).
- **Be explicit about assumptions:** if you make one, write it in your summary so other agents and the owner can catch it.
- **When unsure, ask.** Especially about the open decisions below.

---

## 10. Open decisions (do not assume, ask first)

| # | Question | Status |
|---|---|---|
| 1 | Final values for `DAILY_POOL_SIZE`, `OFFERED_TASK_COUNT`, `REQUIRED_TASKS_PER_DAY` | Placeholders (8 / 3 / 1), must stay easy to change |
| 2 | Can the user complete multiple tasks per day, and is there a cap (`MAX_TASKS_PER_DAY`)? | Open. Earlier concept text said "one or more"; later text said "one" |
| 3 | Database: real Azure database vs SQLite/JSON for speed | Open. Abstract storage behind an interface so it can be swapped |
| 4 | Which interest types and which key locations are offered at onboarding | Open, start with the examples in section 3.1 |
| 5 | Hackathon deadline | Not provided. Assume it is near, prioritize P0 |
| 6 | Map day/night toggle details | P2, style approach to be decided with the Map module |

---

## 11. Business context (for awareness only, not implementation)

The product has no mandatory subscription. The planned acquisition strategy is targeted ads on Reels/TikTok aimed at people caught in doomscrolling, and the main differentiator is habit replacement versus blocking. This matters for product decisions (for example, never gate core features behind payment) but nothing here needs to be built.