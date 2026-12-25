# AgroGuard FastAPI Backend

FastAPI backend for **AgroGuard** (`backend/agroguard`), serving versioned routes under `/api/v1` backed by PostgreSQL (Neon or local PostGIS container via SQLAlchemy + Alembic) and MongoDB/GridFS (health update photos and persistent chat history).

## Quick start (Windows PowerShell)

Run these commands from `backend/agroguard`:

1. Create the virtual environment: `python -m venv .venv`
2. Activate it: `.\.venv\Scripts\Activate.ps1`
3. Install dependencies: `python -m pip install -e ".[dev]"`
4. Copy `.env.example` to `.env` and fill in your credentials (`AGROGUARD_JWT_SECRET`, database URLs, and optional LLM/weather keys). Never commit `.env`.
5. Apply database migrations: `python -m alembic upgrade head`
6. Start the API: `python -m uvicorn app.main:app --reload --reload-dir src`
7. Open interactive API docs: `http://127.0.0.1:8000/docs`

*(Or run `npm run start` from the workspace root to launch Vite, this API on `:8000`, the disease detection API on `:8001`, and the gateway on `:4000` together.)*

## Authentication & User Profiles

- Password hashing uses Python stdlib `hashlib.scrypt` (`src/app/core/security.py`), signed with HMAC-SHA256 JWT bearer tokens (`AGROGUARD_JWT_SECRET`).
- Endpoints:
  - `POST /api/v1/auth/signup` — create account with email, password, and display name
  - `POST /api/v1/auth/login` — sign in with email and password
  - `GET /api/v1/me` — fetch authenticated farmer profile
  - `PATCH /api/v1/me` — update profile fields (`display_name`, `phone`, `region`, `township`, `farm_name`, `farm_size_acres`, `primary_crops`, `role`, `bio`)
  - `POST /api/v1/me/change-password` — change password
  - `POST /api/v1/auth/demo-login` — development/test helper only (returns `404` when `AGROGUARD_ENVIRONMENT=production`)

## Active API Route Groups (`src/app/api/v1/router.py`)

| Prefix / Tag | Purpose |
| --- | --- |
| `GET /health`, `GET /health/live`, `GET /health/ready`, `GET /api/v1/health` | Liveness, PostgreSQL + MongoDB readiness probes, and environment metadata |
| `/api/v1/auth/*`, `/api/v1/me*` | Email/password signup, login, profile read/update, password change |
| `/api/v1/dashboard*`, `/api/v1/analytics*` | Dashboard telemetry summaries and charts |
| `/api/v1/ndvi*`, `/api/v1/regions*` | Regional satellite NDVI/VHI trends and Myanmar region lookup |
| `/api/v1/crop-*` (`suggestion`, `explanation`, `suitability`, `profiles`) | GaussianNB + survival-rule crop recommendations, suitability scoring, and bilingual AI explanations |
| `/api/v1/disease-advice`, `/api/v1/disease-decision`, `/api/v1/disease-detect` | Cultural/nutrition/spray management advice (`app/data/disease_management.json`, `disease_decisions.json`) checked against Myanmar pesticide rules, plus legacy PyTorch fallback endpoint *(active 5-group detection runs on `:8001` via `/api/v1/ml/*`)* |
| `/api/v1/health-updates*`, `/api/v1/photos*` | Community field reports, MongoDB GridFS image storage, photo quality checks, and token-gated agronomist review queue (`X-AgroGuard-Review-Token` / `AGROGUARD_REVIEW_TOKEN`) |
| `/api/v1/chat*` | Streaming SSE bilingual farming chat (`POST /api/v1/chat`) and MongoDB conversation history |
| `/api/v1/location*`, `/api/v1/fields*`, `/api/v1/observations*`, `/api/v1/assessments*`, `/api/v1/alerts*`, `/api/v1/devices*`, `/api/v1/growth*`, `/api/v1/mcp*` | Field weather, GIS/sensor observations, assessments, alerts, growth tracking, and external MCP server bridge |
| `billing`, `export_quality`, `eu_export_quality`, `water_*`, `council`, `demo` | Backend routers retained for API compatibility (not surfaced in the current web sidebar) |

## AI Chat (Hybrid Providers + Guardrails)

`POST /api/v1/chat` (`app/services/llm.py`, `app/services/chat_providers.py`) streams SSE answers using the first configured provider in order:

1. **Local Ollama** (when `AGROGUARD_LLM_LOCAL_ENABLED=true`, default endpoint `http://127.0.0.1:11434/v1`, model `gemma4:latest`)
2. **Google Gemini** (`AGROGUARD_GEMINI_API_KEY`, default `gemini-2.5-flash`)
3. **OpenAI-compatible / Groq free tier** (`AGROGUARD_LLM_API_KEY`, default `https://api.groq.com/openai/v1`, model `openai/gpt-oss-120b`)

> **Cloud deployments:** Set `AGROGUARD_LLM_LOCAL_ENABLED=false` in Railway/cloud environments so chat skips `127.0.0.1:11434` and goes straight to Gemini or Groq.

**Farming-only guardrails:**
- Both English and Burmese system prompts enforce agriculture-only scope.
- `app/services/topic_guard.py` screens questions when `AGROGUARD_LLM_TOPIC_GUARD_ENABLED=true` (`AGROGUARD_LLM_TOPIC_GUARD_MODEL`, default `openai/gpt-oss-20b`). Off-topic prompts receive a polite farming refusal in English or Burmese without calling the main model.
- History is trimmed to the last 12 messages (max 4,000 characters each). Chat messages persist in MongoDB when `AGROGUARD_MONGO_URL` is reachable.

## Disease Advice & Agronomist Review

- `GET /api/v1/disease-advice` combines `app/data/disease_management.json` (62 disease classes), `app/data/disease_decisions.json`, `app/data/disease_advice_reviews.json`, and `app/data/myanmar_banned_restricted.csv`.
- `AGROGUARD_DISEASE_ADVICE_UNREVIEWED_SPRAYS` defaults to `true`; setting it to `false` hides spray active ingredients until a class is signed off in `disease_advice_reviews.json`. Banned and restricted ingredients are always stripped, and doses/brands are never shown.
- Photo review routes (`/api/v1/photos/...`) stay disabled until `AGROGUARD_REVIEW_TOKEN` is set.

## Configuration, CORS & Databases

All settings live in [`src/app/core/config.py`](src/app/core/config.py) with the `AGROGUARD_` prefix:
- **PostgreSQL URLs:** [`src/app/core/database.py`](src/app/core/database.py) normalizes `postgres://`, `postgresql://`, or Neon strings (`?sslmode=require&channel_binding=require`) to `postgresql+psycopg://` for Alembic migrations (`alembic/`) and `postgresql+asyncpg://` (mapping `sslmode` -> `ssl` and stripping `channel_binding`) for async FastAPI sessions.
- **CORS:** `AGROGUARD_CORS_ORIGINS` accepts a JSON array (`["https://agroguard-v1.netlify.app"]`), a single URL (`https://agroguard-v1.netlify.app`), or a comma-separated list, stripping trailing slashes automatically.
- **Database seeding:** Keep `AGROGUARD_INITIALIZE_DATABASE=false` in normal runs and use Alembic (`alembic upgrade head`); set `true` only if you want startup `create_all` + seed behavior.
- **Telegram bot:** Set `AGROGUARD_TELEGRAM_BOT_TOKEN` and `AGROGUARD_TELEGRAM_CHAT_ID` (`AGROGUARD_TELEGRAM_POLLING_ENABLED=false` in multi-worker/cloud setups unless single-worker polling is intended).

## MCP Servers

External MCP servers are configured via `AGROGUARD_MCP_SERVERS` (JSON array) and gated by `AGROGUARD_MCP_CHAT_DENY` (default `["lorawan_actuate", "drone_spray_guard"]`):
- `GET /api/v1/mcp/servers`
- `GET /api/v1/mcp/servers/{name}/tools`
- `POST /api/v1/mcp/servers/{name}/tools/{tool}`

## Quality Commands

Run from `backend/agroguard`:

```powershell
.venv\Scripts\python.exe -m pytest tests/unit
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m ruff check src tests alembic
.venv\Scripts\python.exe -m ruff format src tests alembic
```
