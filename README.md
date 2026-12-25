# AgroGuard

Standalone workspace for **AgroGuard** — satellite NDVI monitoring, crop recommendations, 5-group plant disease detection, bilingual disease management advice, community health updates with photo review, bilingual (English / Burmese) AI farming chat, and email/password user profiles.

## Architecture

### Local development (`npm run start`)

```text
┌──────────────┐   redirects to   ┌─────────────────────────────────────────────┐
│ gateway:4000 │ ───────────────▶ │ apps/agroguard-web :5173                    │
└──────────────┘                  │  React + Vite SPA                           │
                                  │  Landing page, Auth/Profile, Dashboard,     │
                                  │  NDVI, Crop Suggestion, Disease Detection,  │
                                  │  AI Chat, Health Updates, Photo Review      │
                                  └──────┬───────────────────────────┬──────────┘
                           /api proxy    │                /api/v1/ml │
                      ┌──────────────────┘                           ▼
                      ▼                               ┌──────────────────────────────┐
       ┌──────────────────────────┐                   │ plant_disease_detection :8001│
       │ backend/agroguard :8000  │                   │  5-group leaf/fruit model    │
       │  FastAPI — PostgreSQL +  │                   │  (PyTorch locally / ONNX)    │
       │  MongoDB (GridFS + Chat) │                   └──────────────────────────────┘
       └──────────────────────────┘
```

### Production (Option 1B — Netlify / Cloudflare Pages + Railway)

- **Frontend:** Static Vite build (`apps/agroguard-web/dist`) on Netlify or Cloudflare Pages, proxying `/api/*` via Netlify Edge Function (`netlify/edge-functions/api-proxy.js`) or Cloudflare Pages Function (`functions/api/[[path]].js`) to the single Railway URL.
- **Combined Backend Container:** [`docker/Dockerfile`](docker/Dockerfile) + [`railway.toml`](railway.toml) run [`deploy/start_combined.py`](deploy/start_combined.py) via [`docker/entrypoint.sh`](docker/entrypoint.sh), executing Alembic migrations and supervising `:8000` (main API), `:8001` (ONNX disease API), and [`deploy/proxy.py`](deploy/proxy.py) on `$PORT` (default `8080`).
- **Managed Databases:** Neon PostgreSQL + MongoDB Atlas M0. See [`docs/DEPLOY_OPTION_1B.md`](docs/DEPLOY_OPTION_1B.md).

## Directory layout

```text
AgroGuard/
├── apps/
│   └── agroguard-web/        React + Vite frontend, Netlify Edge Function & Cloudflare Pages proxy
├── backend/
│   └── agroguard/            FastAPI backend (:8000) — src/app/{core,api,services,repositories,models,schemas,ml,data}, alembic/, tests/{unit,integration}
├── plant_disease_detection/  5-group plant disease classification service (:8001) — src/app/{core,api,services,repositories,schemas,ml}, tests/{unit,integration}
├── docker/                   Multi-stage Dockerfile (api, disease-api, combined) & entrypoint.sh
├── deploy/                   Combined container supervisor (start_combined.py) & ASGI proxy (proxy.py)
├── gateway/                  Local redirect server (:4000), start-all.mjs, and verify.mjs
├── scripts/                  Root `npm run start` and `npm run stop` wrappers
├── docs/                     Deployment runbook and research/planning notes
├── compose.yaml              Local dev stack (PostgreSQL/PostGIS, MongoDB, API, Disease API)
├── Makefile                  Common shortcuts (dev, db-up, docker-up, test, lint, migrate)
└── railway.toml              Railway Dockerfile (`docker/Dockerfile`) and `/health` deploy config
```

## One-time setup (Windows PowerShell)

### 1. AgroGuard backend (`backend/agroguard`)

```powershell
cd backend\agroguard
python -m venv .venv
.venv\Scripts\python.exe -m pip install -e ".[dev]"
copy .env.example .env
# Fill in AGROGUARD_JWT_SECRET and (optionally) AGROGUARD_LLM_API_KEY / AGROGUARD_GEMINI_API_KEY
```

### 2. Plant disease detection service (`plant_disease_detection`, optional separate venv)

If `plant_disease_detection/.venv` is omitted or lacks packages, `gateway/start-all.mjs` automatically reuses `backend/agroguard/.venv`. To create its own environment:

```powershell
cd plant_disease_detection
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 3. Frontend (`apps/agroguard-web`)

```powershell
cd apps\agroguard-web
npm install
copy .env.example .env   # optional — defaults point at localhost
```

## Run locally

Start local databases (`agroguard-standalone-postgres` on `127.0.0.1:5432` and `agroguard-standalone-mongo` on `127.0.0.1:27017`), apply migrations, and start all services:

```powershell
docker compose up -d postgres mongo
cd backend\agroguard
.\.venv\Scripts\python.exe -m alembic upgrade head
cd ..\..
npm run start
```

Or run the full containerized backend stack (`postgres`, `mongo`, `api`, `disease-api`) with:

```powershell
docker compose up --build
```

Open **http://localhost:4000/** (or **http://localhost:5173/** directly). Press **Ctrl+C** to stop everything, or run `npm run stop` to free ports `4000`, `5173`, `8000`, and `8001`.

Verify all running services in a second terminal:

```powershell
npm run verify
```

## Quality checks

- **Frontend tests & build** (from `apps/agroguard-web`):
  ```powershell
  npm test
  npm run build
  ```
- **Backend tests & lint** (from `backend/agroguard`):
  ```powershell
  .venv\Scripts\python.exe -m pytest tests/unit
  .venv\Scripts\python.exe -m pytest
  .venv\Scripts\python.exe -m ruff check src tests alembic
  ```
- **Disease API tests** (from `plant_disease_detection`):
  ```powershell
  ..\backend\agroguard\.venv\Scripts\python.exe -m pytest
  ```

## Production deployment

See [`docs/DEPLOY_OPTION_1B.md`](docs/DEPLOY_OPTION_1B.md) for step-by-step instructions to deploy the combined backend on **Railway**, databases on **Neon** + **MongoDB Atlas**, and the frontend on **Netlify** or **Cloudflare Pages**.
