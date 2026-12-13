# Foreground – backend (Wellbeing API)

**Foreground** este o aplicație Android care învață, direct pe telefon, orele în care timpul petrecut în câteva aplicații alese de utilizator se lungește, și în acele momente îi arată o pauză scurtă cu una dintre propriile lui activități, fără să blocheze nimic.

Acest repository conține **backend-ul**: un API mic în FastAPI care transformă agregate trimise de aplicație în text scris de AI (sugestii de activități și o recenzie săptămânală). Aplicația Android, cu cea mai mare parte a codului și descrierea completă a ideii și a funcționării, este în [AndreiChesa/Hackaton-app](https://github.com/AndreiChesa/Hackaton-app).

**URL producție:** https://wellbeing-api-hackathon-gud3fxc7fxdgcwfe.polandcentral-01.azurewebsites.net

## Tehnologii folosite

- **Limbaj:** Python 3.13
- **Framework-uri:** FastAPI 0.115, Uvicorn, Pydantic 2 (validarea cererilor și a răspunsurilor AI), python-dotenv
- **API-uri:** Google Gemini prin SDK-ul `google-genai` (model implicit `gemini-3.5-flash-lite`, cu răspuns JSON validat după schemă)
- **Teste:** pytest
- **Infrastructură:** Azure App Service (Linux), deploy automat cu GitHub Actions; testele rulează pe fiecare pull request și blochează deploy-ul dacă pică

## Cum funcționează

1. Aplicația trimite doar **agregate**: interesele utilizatorului și timpul disponibil, sau, pentru recenzie, răspunsurile la check-in-ul săptămânal, numărul de activități făcute și minutele pe oră din săptămâna respectivă. Evenimentele brute de folosire și locația nu ajung niciodată aici.
2. Fiecare rută `/api` cere header-ul `X-API-Key`.
3. Backend-ul construiește un prompt din agregate (textul utilizatorului intră ca date, nu ca instrucțiuni), cere un răspuns JSON de la Gemini și îl validează: schemă, lungimi, cuvinte interzise (fără limbaj de tip „dependență” sau „detox”).
4. Dacă Gemini nu răspunde în ~10 s, a depășit cota sau întoarce ceva invalid, ruta răspunde tot cu `200` și aceeași schemă, completată dintr-un șablon. Câmpul `source` spune `ai` sau `fallback`.
5. Nu se stochează nimic: fiecare cerere primește răspuns și e uitată. Numărul de apeluri Gemini pe minut e limitat în memorie, ca să protejeze cota gratuită.

## Rute

| Metodă | Rută | Cheie necesară | Descriere |
|---|---|---|---|
| GET | `/` | nu | Info server |
| GET | `/health` | nu | Health-check pentru Azure |
| GET | `/api/ping` | da | Test autentificare |
| POST | `/api/suggestions` | da | Sugestii de activități din interese și timpul disponibil |
| POST | `/api/weekly-review` | da | Recenzia săptămânală și planul pentru săptămâna următoare |

Contractul complet (cereri, răspunsuri, limite): [docs/api.md](docs/api.md). Exemple de răspunsuri: [docs/samples/](docs/samples/). Ghidul proiectului: [docs/ProjectGuide.md](docs/ProjectGuide.md).

```bash
curl -H "X-API-Key: <cheia>" http://127.0.0.1:8000/api/ping
```

## Structura codului

| Fișier | Ce face |
|---|---|
| `main.py` | Aplicația FastAPI, rutele de sistem și router-ul `/api` protejat cu cheie |
| `app/auth.py` | Verificarea header-ului `X-API-Key` |
| `app/config.py` | Configurarea din variabile de mediu (chei, model, limite) |
| `app/llm.py` | Apelul la Gemini, validarea răspunsului, limita de apeluri pe minut |
| `app/suggestions.py` | `POST /api/suggestions` și șablonul de rezervă |
| `app/weekly_review.py` | `POST /api/weekly-review` și șablonul de rezervă |
| `app/activities.py` | Activitățile generice folosite de șabloane |
| `app/prompts/` | Prompt-urile pentru Gemini |
| `tests/` | Testele pytest |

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

# 3. Copiază template-ul de config și pune cheile reale (le cereți pe grup)
cp .env.example .env        # Windows: copy .env.example .env

# 4. Pornește serverul
uvicorn main:app --reload
```

Serverul rulează la http://127.0.0.1:8000 (documentație interactivă: http://127.0.0.1:8000/docs).

> ⚠️ Nu urcați niciodată `.env` pe Git — este deja în `.gitignore`.

## Teste

```bash
pip install -r requirements-dev.txt
python -m pytest
```

CI rulează aceleași teste pe fiecare pull request și pe fiecare push în `main`; dacă testele pică, deploy-ul nu pornește.

## Variabile de mediu

| Variabilă | Obligatorie | Ce înseamnă |
|---|---|---|
| `API_KEY` | da | Cheia pe care orice apel `/api` trebuie să o trimită în `X-API-Key` |
| `LLM_API_KEY` | pentru rutele AI | Cheia Gemini din Google AI Studio. Niciodată în cod, loguri sau răspunsuri |
| `LLM_MODEL` | nu | Id-ul modelului Gemini. Implicit `gemini-3.5-flash-lite` |

## Azure

- `API_KEY` și `LLM_API_KEY` se setează în App Service → **Settings → Environment variables**. `LLM_MODEL` e opțional.
- O singură instanță și un singur proces uvicorn: limita de apeluri Gemini pe minut e ținută în memorie.
- Comanda de pornire (App Service → Configuration → General settings):
  `python -m uvicorn main:app --host 0.0.0.0 --port 8000`

## Ziua demo-ului

- Nu faceți merge în `main` chiar înainte de prezentare: fiecare merge face deploy.
