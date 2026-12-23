# InsightPilot Monorepo

- `backend/` - FastAPI backend, Celery tasks, database models
- `frontend/` - Next.js dashboard
- `scripts/` - local seed scripts and local backend runner

## Requirements

- Python 3.11+ (3.12 recommended; the project declares `>=3.12`)
- Node.js 18+ and npm
- Redis (for Celery and NLP sessions)

## 1. Start Redis

Run Redis on port 6379, or use Docker:

```bash
docker run -d --name insightpilot-redis -p 6379:6379 redis:7
```

## 2. Set up the backend

```bash
cd backend
python -m venv .venv
.venv/Scripts/activate        # Windows (Git Bash: source .venv/Scripts/activate)
# source .venv/bin/activate   # Linux/macOS
pip install -r requirements.txt
copy .env.example .env        # Windows; on Linux/macOS: cp .env.example .env
```

Edit `backend/.env` and set at least `SECRET_KEY` and one AI provider. If more than one is set, the backend uses the first one in this list:

- Option 1 - 100milionseek (OpenAI-compatible API): set `100milionseek_apikey_kgp=...`.
  Optional: `MILIONSEEK_MODEL` (default `deepseek-v4.1-flash-free`) and `MILIONSEEK_BASE_URL`
  (default `https://100milionseek.top/v1`).
- Option 2 - NVIDIA (OpenAI-compatible API): set `NVIDIA_APIKEY=nvapi-...`.
  Optional: `NVIDIA_MODEL` (default `nvidia/nemotron-3-nano-omni-30b-a3b-reasoning`) and `NVIDIA_BASE_URL`
  (default `https://integrate.api.nvidia.com/v1`).
- Option 3 - Azure OpenAI: set the `AZURE_OPENAI__*` values.

## 3. Start the backend

Option A - an AI provider works (100milionseek, NVIDIA or Azure):

```bash
cd backend
.venv/Scripts/python.exe main.py        # or: uvicorn main:app --host 127.0.0.1 --port 8000
```

Option B - no AI provider is reachable (skips only the startup ping):

```bash
cd backend
.venv/Scripts/python.exe ../scripts/run_backend_local.py
```

Check it: `curl http://localhost:8000/health` must return 200.

## 4. Create the demo user

The seed scripts need a user with email `demo@neuralledger.co`.
Tables are created on backend startup. Then register:

```bash
curl -X POST "http://localhost:8000/auth/register?email=demo@neuralledger.co&password=admin&full_name=Demo"
```

To make this user an admin for the admin UI, set `is_superuser=1, role='admin'` in the database.

## 5. Seed demo data

Run from the repo root, with the backend virtualenv:

```bash
backend/.venv/Scripts/python.exe scripts/seed_demo_data.py
curl -X POST http://localhost:8000/core-data/seed-financial-data
backend/.venv/Scripts/python.exe scripts/seed_extra_data.py
```

`seed_demo_data.py` clears all tables except `users` and `companies`. Run it before the other two steps.

## 6. Start the Celery worker

The worker runs background jobs: dashboard creation from tables, file ingestion, and NLP queries.
Without it, those tasks stay `PENDING`.

```bash
cd backend
.venv/Scripts/python.exe -m celery -A celery_app.celery_app worker --loglevel=info --pool=solo
```

Use `--pool=solo` on Windows. On Linux/macOS you can use the default pool.
Optional: run Celery Beat for daily cleanup tasks:

```bash
.venv/Scripts/python.exe -m celery -A celery_app.celery_app beat --loglevel=info
```

## 7. Start the frontend

```bash
cd frontend
npm install
```

Set the API URL in `frontend/.env.local`:

```
NEXT_PUBLIC_API_URL=http://localhost:8000
```

Then:

```bash
npm run dev
```

Open http://localhost:3000 and log in with `demo@neuralledger.co` / `admin`.

Use `localhost` (not `127.0.0.1`) in the browser URL. The backend CORS list allows `http://localhost:3000`.

## Production notes

- `backend/Dockerfile` runs the API with gunicorn on port 80.
- Required env vars in production: `DATABASE_URL` (PostgreSQL), `SECRET_KEY`, Redis URLs, SMTP settings, Azure OpenAI settings.
- `backend/.github/workflows/main_insightpilot-backend.yml` is the old deploy workflow.
  It sits under `backend/`, so GitHub Actions does not run it in this monorepo.
