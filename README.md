# LIFEOS — Personal AI Life Operating System

A full-stack starter application with React, FastAPI, PostgreSQL, JWT authentication,
personal data modules, baseline ML forecasting, an AI assistant adapter, CSV import,
and Render/Vercel deployment configuration.

## Features
- Personal management: tasks, goals, habits, calendar events
- Academic & career: academic records and skill goals
- Finance: transactions, budgets and monthly spending estimates
- Lifestyle: daily logs for sleep, exercise and mood
- Predictive intelligence: productivity, spending, habit and anomaly insights
- Personal AI assistant: answers using the authenticated user's saved records;
  uses OpenAI when `OPENAI_API_KEY` is configured, otherwise provides a local fallback
- Data export and CSV transaction import
- Per-user data isolation and configurable integration status

## Architecture
- `frontend/`: React + Vite
- `backend/`: FastAPI + SQLAlchemy + PostgreSQL
- `backend/app/ml/`: lightweight baseline models and forecasting functions
- `render.yaml`: Render API + PostgreSQL deployment
- Vercel deployment: set the frontend root to `frontend` and configure `VITE_API_URL`

## Local setup

### Requirements
- Python 3.11+
- Node.js 20+
- PostgreSQL 14+ (or Docker)

### 1. Start PostgreSQL with Docker
```bash
docker compose up -d db
```

### 2. Configure backend
```bash
cd backend
python -m venv .venv
# macOS/Linux:
source .venv/bin/activate
# Windows PowerShell:
# .venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
```
Edit `backend/.env` and set a strong `SECRET_KEY` and your database URL.
Then run:
```bash
uvicorn app.main:app --reload
```
API docs: http://localhost:8000/docs

The API creates tables automatically on first launch for this starter. For production,
use Alembic migrations before making schema changes.

### 3. Start frontend
In a second terminal:
```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```
Open http://localhost:5173

Demo data is not silently inserted. Register an account, then add records from the UI.

## Environment variables

Backend (`backend/.env`):
- `DATABASE_URL` — PostgreSQL connection string
- `SECRET_KEY` — long random secret
- `ACCESS_TOKEN_MINUTES` — JWT lifetime
- `OPENAI_API_KEY` — optional; enables hosted LLM responses
- `OPENAI_MODEL` — optional, defaults to `gpt-4.1-mini`
- `FRONTEND_ORIGINS` — comma-separated allowed origins

Frontend (`frontend/.env`):
- `VITE_API_URL` — API base URL, e.g. `http://localhost:8000`

## Deployment

### Render
1. Push this project to a Git repository.
2. Create a Render Blueprint from `render.yaml`.
3. Set `SECRET_KEY` to a generated secret in Render.
4. Optionally add `OPENAI_API_KEY`.
5. Copy the deployed API URL.

### Vercel
1. Import the repository into Vercel.
2. Set Root Directory to `frontend`.
3. Set `VITE_API_URL` to the Render API URL.
4. Deploy.

Add the Vercel URL to Render's `FRONTEND_ORIGINS` environment variable.

## Integrations
The application includes an integration status endpoint and a provider-ready architecture.
Calendar/health integrations require provider OAuth credentials and explicit user consent.
This starter does not claim those providers are connected automatically. Add Google OAuth
credentials and token storage before enabling real Calendar sync. Never put provider
secrets in frontend code.

## ML limitations
The included models are transparent baselines, not clinically, financially or academically
validated predictors. They need sufficient user history and out-of-sample evaluation.
The app labels low-data estimates accordingly. Predictions are advisory, not guarantees.

## Security checklist before public launch
- Use a unique production `SECRET_KEY`
- Configure HTTPS and exact CORS origins
- Use Alembic migrations and managed backups
- Add email verification, password reset and rate limiting
- Add OAuth state validation and encrypted provider token storage
- Review privacy policy, retention and deletion requirements
- Avoid collecting sensitive data you do not need
