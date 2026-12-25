# Deploying AgroGuard to Production (Option 1B — Netlify / Cloudflare Pages + Railway)

Option 1B deploys **AgroGuard** using **Netlify** (live) or **Cloudflare Pages** for the React frontend, **Railway** for the single combined Docker backend (using lightweight ONNX Runtime), and free managed tiers for **Neon PostgreSQL** and **MongoDB Atlas**:

```text
Browser (https://agroguard-v1.netlify.app  or  https://<your-site>.pages.dev)
  ├── Static React/Vite SPA (apps/agroguard-web/dist)
  └── Same-origin proxy (/api/* -> API_TARGET)
        ├── Netlify Edge Function: apps/agroguard-web/netlify/edge-functions/api-proxy.js
        └── Cloudflare Pages Function: apps/agroguard-web/functions/api/[[path]].js
            │
            ▼
Combined Docker Service (Railway, 0.0.0.0:$PORT, ONNX Runtime)
  └── deploy/start_combined.py (runs Alembic migrations + supervises 3 processes)
        ├── deploy/proxy.py (0.0.0.0:$PORT, default 8080)
        │     ├── /api/v1/ml/*, /ml/* ──► plant_disease_detection (127.0.0.1:8001)
        │     └── /api/*, /docs         ──► backend/agroguard      (127.0.0.1:8000)
        ├── Managed Postgres: Neon (free tier)
        ├── Managed MongoDB:  MongoDB Atlas M0 (free 512 MB shared cluster)
        └── External APIs:    Groq / Gemini / OpenWeather
```

---

## Step 1: Create a Free PostgreSQL Database (Neon)

1. Sign in to [Neon](https://neon.tech/) and create a project (`agroguard-prod`).
2. Copy the **Connection string** (`postgresql://...`).
3. Leave the URL as-is (including `?sslmode=require&channel_binding=require`):
   - `backend/agroguard/src/app/core/database.py` automatically normalizes it to `postgresql+psycopg://` for Alembic migrations (`backend/agroguard/alembic/`) and converts it to `postgresql+asyncpg://` (stripping `channel_binding`) for FastAPI.
   - AgroGuard's SQL schema does not require PostGIS extensions on Neon.

---

## Step 2: Create a Free MongoDB Atlas M0 Cluster

Health updates, uploaded field photos (GridFS), and chat history are stored in MongoDB.

1. Sign in to [MongoDB Atlas](https://www.mongodb.com/atlas) and create a **Free M0** cluster.
2. Under **Database Access**, create a database user with **Read and write to any database** permissions and URL-encode any special characters in the password (such as `@` -> `%40`).
3. Under **Network Access**, add **`0.0.0.0/0`** (Allow Access from Anywhere) so Railway's dynamic outbound IPs can connect.
4. Copy the **Drivers (Python)** SRV URI (`mongodb+srv://<user>:<password>@<cluster>.mongodb.net/?retryWrites=true&w=majority`).

---

## Step 3: Prepare Secrets & Optional API Keys

Generate a strong `AGROGUARD_JWT_SECRET` in PowerShell:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Optional free-tier API keys:
- **AI Chat (`AGROGUARD_LLM_API_KEY` or `AGROGUARD_GEMINI_API_KEY`)**: [Groq Console](https://console.groq.com/keys) and/or [Google AI Studio](https://aistudio.google.com/apikey).
- **Weather (`AGROGUARD_OPENWEATHER_API_KEY`)**: [OpenWeatherMap](https://openweathermap.org/api).

---

## Step 4: Deploy the Combined Backend Docker Container to Railway

Railway automatically reads [`railway.toml`](../railway.toml) (`builder = "DOCKERFILE"`, `dockerfilePath = "docker/Dockerfile"`, `healthcheckPath = "/health"`) and builds [`docker/Dockerfile`](../docker/Dockerfile). The image excludes `.pth` weights via [`.dockerignore`](../.dockerignore) and serves all 5 crop disease models via **ONNX Runtime** (`model.onnx`, ~16 MB each) so the image stays compact and fits within Railway's 512 MB memory footprint.

### 4.1 Push to GitHub
- Push the repository to GitHub (confirm `backend/agroguard/.env` and `.venv/` are not committed).
- Because each `model.onnx` file is ~16 MB (well below GitHub's 100 MB limit), **Git LFS is not required** for GitHub + Railway.

### 4.2 Create the Railway Service & Variables
1. In [Railway](https://railway.app/), choose **New Project -> Deploy from GitHub repo** and select your repository.
2. Open your service -> **Variables** and configure:

**Required Variables:**
| Name | Value |
| --- | --- |
| `PORT` | `8080` |
| `AGROGUARD_DATABASE_URL` | Your Neon `postgresql://...` connection string |
| `AGROGUARD_MONGO_URL` | Your MongoDB Atlas `mongodb+srv://...` URI |
| `AGROGUARD_MONGO_DATABASE` | `agroguard` |
| `AGROGUARD_JWT_SECRET` | The 64-character hex secret generated in Step 3 |
| `AGROGUARD_ENVIRONMENT` | `production` |
| `AGROGUARD_CORS_ORIGINS` | Your frontend URL, e.g. `https://agroguard-v1.netlify.app` *(plain URL, comma-separated URLs, or JSON array are all accepted)* |
| `AGROGUARD_LLM_LOCAL_ENABLED` | `false` |
| `AGROGUARD_REDIS_URL` | Your managed Redis URL (e.g. Railway Redis / Upstash) |
| `AGROGUARD_RUN_MIGRATIONS` | `true` |

**Optional Variables (AI Chat, Weather, Review Queue):**
| Name | Value |
| --- | --- |
| `AGROGUARD_LLM_API_KEY` | Groq API key (OpenAI-compatible) |
| `AGROGUARD_GEMINI_API_KEY` | Gemini API key |
| `AGROGUARD_OPENWEATHER_API_KEY` | OpenWeatherMap API key |
| `AGROGUARD_REVIEW_TOKEN` | Secret token required to enable `/photo-review` |

### 4.3 Generate Domain on Port `8080`
1. Go to **Settings -> Networking -> Public Networking -> Generate Domain**.
2. Enter target port **`8080`** (never expose internal ports `8000` or `8001` separately; [`deploy/proxy.py`](../deploy/proxy.py) routes both behind `8080`).
3. Verify the Railway URL (`https://<service>.up.railway.app`):
   - First request right after deploy may return `502` for ~10 seconds while `:8001` and `:8000` finish starting.
   - Once ready, `/health` returns `{"status":"ok","api":"ok","disease_api":"ok"}` and `/api/v1/ml/groups` lists all 5 crop groups with `"available": true`.

---

## Step 5: Deploy the Frontend

Both **Netlify** and **Cloudflare Pages** work out of the box with zero frontend code changes. Leave `VITE_API_BASE_URL` unset on both so API requests stay same-origin (`/api/v1/...`).

### Option A: Netlify (using `apps/agroguard-web/netlify.toml` + Edge Function)
[`apps/agroguard-web/netlify.toml`](../apps/agroguard-web/netlify.toml) sets `command = "npm run build"`, `publish = "dist"`, and routes `/api/*` to [`apps/agroguard-web/netlify/edge-functions/api-proxy.js`](../apps/agroguard-web/netlify/edge-functions/api-proxy.js).

1. Connect your GitHub repository in Netlify.
2. In **Project configuration -> Build & deploy**:
   - **Base directory**: `apps/agroguard-web`
   - **Build command**: `npm run build`
   - **Publish directory**: `apps/agroguard-web/dist` *(enter `dist` if Netlify already prefixes `apps/agroguard-web/`)*
3. In **Project configuration -> Environment variables**, add:
   - `API_TARGET` = `https://<service>.up.railway.app` *(no trailing slash)*
4. Ensure `AGROGUARD_CORS_ORIGINS` on Railway matches your Netlify site URL (e.g. `https://agroguard-v1.netlify.app`).

### Option B: Cloudflare Pages (using `functions/api/[[path]].js` + `public/_redirects`)
[`apps/agroguard-web/functions/api/[[path]].js`](../apps/agroguard-web/functions/api/[[path]].js) proxies `/api/*` and [`apps/agroguard-web/public/_redirects`](../apps/agroguard-web/public/_redirects) serves SPA fallback routes.

1. In **Cloudflare Dashboard -> Workers & Pages -> Create -> Pages -> Connect to Git**, select your repo:
   - **Framework preset**: `React (Vite)` or `None`
   - **Root directory (advanced)**: `apps/agroguard-web`
   - **Build command**: `npm run build`
   - **Build output directory**: `dist`
   *(Note: [`apps/agroguard-web/package-lock.json`](../apps/agroguard-web/package-lock.json) is synced with `npm@10.9.9` used by Cloudflare build images.)*
2. Under **Settings -> Variables and Secrets**, add:
   - `API_TARGET` = `https://<service>.up.railway.app` *(no trailing slash)*
3. Redeploy once if `API_TARGET` was added after the initial deploy, and include the `.pages.dev` URL in Railway's `AGROGUARD_CORS_ORIGINS`.

> **Optional split-service upgrade later:** Adding `DISEASE_API_TARGET=https://<disease-host>` to either Netlify or Cloudflare Pages automatically routes `/api/v1/ml/*` requests to a separate ML host while keeping other `/api/*` calls on `API_TARGET`.

---

## Step 6: Production Smoke-Test Checklist

1. `GET https://<your-frontend-url>/dashboard` in a fresh browser tab -> loads the React app (no 404).
2. `GET https://<your-frontend-url>/api/v1/ml/groups` -> returns JSON listing all 5 crop groups with `available: true`.
3. Create an account (**Sign up**) and update farm details on `/profile` -> persists across reload (verifies Neon Postgres + JWT).
4. Upload a leaf image on `/disease-detection` -> returns ONNX diagnosis, top predictions, and `/disease-advice` steps.
5. Submit a **Health Update** with an image on `/health-updates` -> stores metadata in Neon and image bytes in MongoDB GridFS.
6. Send a farming question in `/ai-chat` -> streams incremental SSE tokens without buffering.
