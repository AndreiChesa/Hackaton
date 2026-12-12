# Hackaton – Wellbeing API (FastAPI)

Backend FastAPI, deployat pe Azure App Service (Linux) prin GitHub Actions.

**URL producție:** https://wellbeing-api-hackathon-gud3fxc7fxdgcwfe.polandcentral-01.azurewebsites.net

## Pornire locală

```bash
# 1. Creează și activează mediul virtual
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate

# 2. Instalează dependențele
pip install -r requirements.txt

# 3. Copiază template-ul de config și pune cheia reală (o cereți pe grup)
cp .env.example .env        # Windows: copy .env.example .env

# 4. Pornește serverul
uvicorn main:app --reload
```

Serverul rulează la http://127.0.0.1:8000 (documentație interactivă: http://127.0.0.1:8000/docs).

> ⚠️ Nu urcați niciodată `.env` pe Git — este deja în `.gitignore`.

## Rute

| Metodă | Rută        | Cheie necesară | Descriere                     |
|--------|-------------|----------------|-------------------------------|
| GET    | `/`         | nu             | Info server                   |
| GET    | `/health`   | nu             | Health-check pentru Azure     |
| GET    | `/api/ping` | da             | Test autentificare            |
| GET    | `/api/config` | da           | Toate valorile configurabile  |

All other routes (profile, onboarding, daily quests, missions, ...) are listed in [docs/api.md](docs/api.md).
User routes also need `X-User-Id` (demo users: `alex`, `mama`, `radu`).

Rutele protejate cer header-ul `X-API-Key`:

```bash
curl -H "X-API-Key: <cheia>" http://127.0.0.1:8000/api/ping
```

**API contract (Android + web):** [docs/api.md](docs/api.md). Project guide: [docs/ProjectGuide.md](docs/ProjectGuide.md).

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

CI runs the same tests on every push to `main`; failing tests block the deploy.

Interests, location types and task templates are data in `app/catalog.json` (Romanian text): edit that file, not code.

## Environment variables

| Variable | Required | Meaning |
|---|---|---|
| `API_KEY` | yes | Key every `/api` call must send in `X-API-Key` |
| `DB_PATH` | no | SQLite file. Default `wellbeing.db` locally, `/home/data/wellbeing.db` on Azure |
| Any config key in upper case | no | Overrides a tunable, e.g. `DAILY_POOL_SIZE=6`, `RISK_APP_CATEGORIES=["social"]`. Full list in `app/config.py` and `GET /api/config` |

## Azure

- `API_KEY` se setează în App Service → **Settings → Environment variables**.
- `DB_PATH` (optional): `/home/data/wellbeing.db`. Only `/home` survives restarts and deploys; the app itself runs from `/tmp`.
- Keep a single instance and the single uvicorn process below: SQLite on `/home` (a network share) supports one writer.
- Startup command (App Service → Configuration → General settings):
  `python -m uvicorn main:app --host 0.0.0.0 --port 8000`

## Demo day checklist

- Don't merge to `main` right before the pitch: every merge deploys, and a schema change resets the database.
