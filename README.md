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

## Azure

- `API_KEY` se setează în App Service → **Settings → Environment variables**.
- Startup command (App Service → Configuration → General settings):
  `python -m uvicorn main:app --host 0.0.0.0 --port 8000`
