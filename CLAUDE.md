# CLAUDE.md

Team rules for this repository, for people and coding agents alike.

**Foreground**: a single-user Android app that spots the hours when the user drifts into apps they regret, gives a heads-up beforehand, and offers one of the user's own tasks instead. This repo is the **backend**: a thin FastAPI service on Azure that turns aggregates from the app into task suggestions, the weekly review and heads-up text. The Android app is AndreiChesa/Hackaton-app.

## Commands

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env              # then set API_KEY; never commit .env
uvicorn main:app --reload         # http://127.0.0.1:8000/docs
python -m pytest                  # must pass before every PR
```

## Backend rules

- **Every push to `main` deploys to production** (`.github/workflows/`). Work on a branch and merge through a PR only. CI runs the tests first.
- `docs/api.md` is the contract with the app. Any endpoint change updates it in the same PR, listed under "Contract changes" in the PR description.
- The backend receives aggregates only: no raw usage events, no location, no accounts. The AI endpoints store nothing between requests.
- `docs/ProjectGuide.md` predates the current plan (users, friends, co-op quests, server geofencing). Where it disagrees with issue AndreiChesa/Hackaton-app#1, the issue wins until AndreiChesa/Hackaton#8 updates the docs. Ask before you build on the old plan.
- Config values and keys come from `app/config.py` and environment variables, never from code. The language model is never called on a request path the app needs instantly.
- Prompts forbid health advice, diagnosis, clinical language and addiction or detox wording. Model output is validated against a typed schema before it is returned.
- Every route has a test, including the 401 without `X-API-Key`.

## Source of truth

- Product, architecture and data rules: Android repo issue AndreiChesa/Hackaton-app#1. Read it before any task. If code or docs disagree with it, stop and ask.
- Work is planned as GitHub issues, one per feature, each with acceptance criteria and dependencies. Do not start work that has no issue.

## When to ask

You are one member of a team. The team makes the decisions.

- If you are not sure, ask. Do not guess about scope, product behaviour, API shapes, data rules or anything another person depends on.
- When you hit a problem or a choice, propose two or three options with their trade-offs and say which one you recommend. Then wait for the team to decide.
- Record the decision as a comment on the issue so the next person (or agent) sees it.
- Do not quietly widen the scope. If you find work outside the issue, suggest a new issue instead of doing it.
- Ask before you: add a dependency, change CI or deploy config, change a shared schema or API contract, delete or move files, or touch another person's open branch.

## Workflow

1. Pick an issue whose dependencies are done. Assign yourself.
2. Branch from an up-to-date `main`: `<area>/<issue-number>-<short-name>`, e.g. `android/7-risky-sessions`.
3. Keep the change to that issue. Small PRs are better than big ones.
4. Open a PR with `Closes #<n>`, the acceptance criteria as a checklist with each item ticked or explained, and how you tested it.
5. Someone else reviews and merges. Never push to `main` directly.

Commit messages: imperative, short, about the change (`Add risk grid weighting`). One logical change per commit.

## Never commit

Run `git status` and `git diff --staged` before every commit and read them.

- Secrets: `.env`, `local.properties`, API keys, tokens, keystores. Keys come from config, never from code.
- Build output, caches, virtual environments, databases (`build/`, `.gradle/`, `__pycache__/`, `.venv/`, `*.db`).
- Personal IDE or OS files (`.idea/workspace.xml`, `.vscode/`, `.DS_Store`).
- Agent scratch files: plans, notes, `TODO.md`, logs, screenshots, test dumps. Keep them outside the repository.
- Commented-out code, dead code, leftover debug prints, unused imports.
- Unrelated changes: reformatting files you did not need to touch, renames, drive-by refactors.
- Real personal data, real usage data or real locations in fixtures.

If something that should not be there gets committed, say so. Do not rewrite shared history yourself.

## Code style

Write code a tired teammate can read at 3 a.m. during the hackathon.

- Low cognitive complexity: small functions that do one thing, early returns, at most two levels of nesting.
- Clear names over comments. A function name says what it does; a variable name says what it holds.
- Comments only where the *why* is not obvious (a platform quirk, a rule from issue #1, a non-obvious threshold). No comments that repeat the code, no banner comments, no long docstrings.
- Plain code over clever code. No abstractions, interfaces or generics until a second real use needs them.
- Constants and thresholds live in one place with a clear name, not as magic numbers.
- Follow the patterns already in the repository before inventing new ones.
- User-facing text is Romanian, supportive, and never shaming. No addiction or detox wording.

## Working as an agent

- Read the issue, issue #1 and the code you will touch before writing anything. For a change across several files, write a short plan first and check it with the person you are working with.
- Do not invent APIs, endpoints, fields or library functions. Check the contract (`docs/api.md` in the backend repo) or the source.
- Write or update tests for logic you add. Run the build and the tests before saying something works, and report failures honestly.
- Prefer the smallest change that meets the acceptance criteria.
- When you finish, summarise what changed, what you tested and anything still open.
