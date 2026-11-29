# AgroGuard

Standalone workspace for **AgroGuard** — satellite NDVI monitoring, crop recommendations, 5-group plant disease detection, water management, export quality tracking, Multi-Agent Council deliberation, IoT sensor simulation, health updates, and bilingual (English / Burmese) AI farming chat.

## Architecture

```
┌─────────────┐     redirects to      ┌─────────────────────────────────────┐
│ gateway:4000│ ─────────────────────▶│ apps/agroguard-web :5173             │
└─────────────┘                       │  React + Vite frontend              │
                                      │  Landing page, sign-in, dashboard   │
                                      └──────┬─────────────────────┬────────┘
                         /api proxy          │         /api/v1/ml  │
                ┌────────────────────────────┘                     ▼
                ▼                                   ┌──────────────────────────────┐
 ┌──────────────────────────┐                       │ plant_disease_detection :8001│
 │ backend/agroguard :8000  │                       │  5-group leaf classifier     │
 │  FastAPI — PostgreSQL +  │                       └──────────────────────────────┘
 │  MongoDB                 │
 └──────────────────────────┘
```

## Directory layout

```
AgroGuard/
├── apps/
│   └── agroguard-web/        React/Vite frontend (landing page, dashboard, NDVI,
│                             crop suggestion, disease detection, water management,
│                             export quality, AI chat, Council, IoT, health updates)
├── backend/
│   └── agroguard/            FastAPI backend (:8000) — PostgreSQL/PostGIS + MongoDB
├── plant_disease_detection/  5-group plant disease detection service (:8001)
├── gateway/                  Landing redirect (:4000) + startup & health check scripts
├── scripts/                  Workspace start/stop helpers
└── docker-compose.yml        Local PostgreSQL/PostGIS and MongoDB containers
```

## One-time setup

### 1. AgroGuard backend (`backend/agroguard`)

```powershell
cd backend\agroguard
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
copy .env.example .env
# Set AGROGUARD_LLM_API_KEY in .env to a Groq API key for live AI chat
```

### 2. Plant disease detection service (`plant_disease_detection`, optional)

```powershell
cd plant_disease_detection
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Frontend (`apps/agroguard-web`)

```powershell
cd apps\agroguard-web
npm install
copy .env.example .env   # optional — defaults already point at localhost
```

## Run

Start the local Docker databases (`agroguard-standalone-postgres` on `127.0.0.1:5432` and `agroguard-standalone-mongo` on `127.0.0.1:27017`), run the initial database migration once, then start AgroGuard:

```powershell
docker compose up -d
cd backend\agroguard
.\.venv\Scripts\python.exe -m alembic upgrade head
cd ..\..
npm run start
```

Open **http://localhost:4000/** (or **http://localhost:5173/** directly). Press **Ctrl+C** to stop all services, or run `npm run stop` to clean up any orphaned ports (`4000`, `5173`, `8000`, `8001`).

While `npm run start` is running, verify all services in a second terminal:

```powershell
npm run verify
```

## Quality checks

- **Frontend build & tests** (from `apps/agroguard-web`):
  ```powershell
  npm test
  npm run build
  ```
- **Backend tests & lint** (from `backend/agroguard`):
  ```powershell
  .venv\Scripts\python.exe -m pytest
  .venv\Scripts\python.exe -m ruff check .
  ```
