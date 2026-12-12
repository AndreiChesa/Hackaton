# Project guide

The short version for anyone working on the backend. Product, architecture and data rules live in
AndreiChesa/Hackaton-app#1; where this file and that issue disagree, the issue wins. Team workflow and
code style: [CLAUDE.md](../CLAUDE.md). API contract: [docs/api.md](api.md).

## Product

Foreground is a single-user Android app. It learns the hours when the user drifts into apps they regret,
gives a heads-up before those hours, and offers one of the user's own tasks instead. A weekly check-in
and review show how the week went: tasks first, minutes second.

## The backend

A thin FastAPI service on Azure App Service that turns aggregates from the app into Romanian text:

- task suggestions from the user's interests (#5),
- the weekly review (#6),
- the heads-up notification text (#7),
- optional: an inbox for tasks sent from a web page during the demo (#9).

Gemini (`google-genai` SDK) writes the text, with one prompt per endpoint in `app/prompts/`. When Gemini
fails, the endpoint answers with a template marked `"source": "fallback"`.

## Rules from issue #1 that touch the backend

- Raw usage data and location stay on the phone. The backend gets aggregates only: interests, counts and
  minutes per weekday-hour bucket. No accounts and no user id.
- The AI endpoints store nothing between requests. `app/storage.py` is used only by the optional inbox.
- All user-facing text, from the app and from the model, is Romanian and supportive. No shaming and no
  addiction or detox language. Prompts also forbid health advice, diagnosis and clinical language.
- The model is never called at the moment a nudge appears: the app fetches text ahead of time and keeps
  the last good response.
- API conventions: `X-API-Key` on `/api/*`, `snake_case`, ISO 8601 UTC, error shape
  `{"detail": {"code", "message"}}`.
- Risk detection, the step-down budget and the streak live on the phone. There are no points, rewards
  or partners.
