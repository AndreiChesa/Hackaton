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

CI runs the same tests on every pull request and every push to `main`; failing tests block the deploy.

## Environment variables

| Variable | Required | Meaning |
|---|---|---|
| `API_KEY` | yes | Key every `/api` call must send in `X-API-Key` |
| `LLM_API_KEY` | for the AI endpoints | Gemini API key from Google AI Studio. Never in code, logs or responses |
| `LLM_MODEL` | no | Gemini model id. Default `gemini-3.5-flash-lite` (stable, free tier) |
| `DB_PATH` | no | SQLite file. Default `wellbeing.db` locally, `/home/data/wellbeing.db` on Azure |

## Azure

- `API_KEY` se setează în App Service → **Settings → Environment variables**.
- `LLM_API_KEY` goes in the same place. `LLM_MODEL` is optional; set it only to change the model.
- `DB_PATH` (optional): `/home/data/wellbeing.db`. Only `/home` survives restarts and deploys; the app itself runs from `/tmp`.
- Keep a single instance and the single uvicorn process below: SQLite on `/home` (a network share) supports one writer.
- Startup command (App Service → Configuration → General settings):
  `python -m uvicorn main:app --host 0.0.0.0 --port 8000`

## Demo day checklist

- Don't merge to `main` right before the pitch: every merge deploys, and a schema change resets the database.
