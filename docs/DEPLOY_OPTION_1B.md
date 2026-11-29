# Deploying AgroGuard to Production (Option 1B — Railway + Cloudflare Pages)

Option 1B deploys **AgroGuard** using Cloudflare Pages for the React frontend, **Railway** for the combined Docker backend (using lightweight ONNX Runtime), and free managed tiers for Neon PostgreSQL and MongoDB Atlas:

```text
Browser (https://<your-site>.pages.dev)
  ├── Static React/Vite SPA + React Router fallback (public/_redirects)
  └── Same-origin proxy: functions/api/[[path]].js (/api/* -> API_TARGET)
            │
            ▼
Combined Docker Service (Railway, 0.0.0.0:$PORT, ONNX Runtime)
  └── deploy/start_combined.py (runs Alembic migrations + supervises 3 processes)
        ├── deploy/proxy.py (0.0.0.0:$PORT)
        │     ├── /api/v1/ml/*, /ml/* ──► plant_disease_detection (127.0.0.1:8001)
        │     └── /api/*, /docs         ──► backend/agroguard      (127.0.0.1:8000)
        ├── Managed Postgres: Neon (free tier)
        ├── Managed MongoDB:  MongoDB Atlas M0 (free 512 MB shared cluster)
        └── External APIs:    Gemini / Groq / OpenWeather
```

---

## Step 1: Create a Free PostgreSQL Database (Neon)

1. Sign in to [Neon](https://neon.tech/) and create a new project (`agroguard-prod`).
2. Copy the **Connection string** from the Neon dashboard (`postgresql://...`).
3. Leave the URL as-is (including `?sslmode=require&channel_binding=require`):
   - `backend/agroguard/app/db/urls.py` automatically normalizes it to `postgresql+psycopg://` for Alembic migrations and converts it to `postgresql+asyncpg://` (stripping `channel_binding`) for the FastAPI runtime.
   - AgroGuard's SQL schema does not require PostGIS extensions on Neon.

---

## Step 2: Create a Free MongoDB Atlas M0 Cluster

Health updates, uploaded field photos (GridFS), and chat history are stored in MongoDB.

1. Sign in to [MongoDB Atlas](https://www.mongodb.com/atlas) and create a **Free M0** cluster.
2. In **Database Access**, create a database user with **Read and write to any database** permissions and save the password (URL-encode special characters like `@` as `%40`).
3. In **Network Access**, click **Add IP Address** and choose **Allow Access from Anywhere** (`0.0.0.0/0`), because cloud container hosts use dynamic outbound IPs.
4. Copy the **Drivers (Python)** SRV connection string (`mongodb+srv://<user>:<password>@<cluster>.mongodb.net/?retryWrites=true&w=majority`).

---

## Step 3: Prepare Your Production Secrets & API Keys

Generate a strong `AGROGUARD_JWT_SECRET` locally in PowerShell:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

Optional free-tier API keys:
- **AI Chat (`AGROGUARD_LLM_API_KEY` or `AGROGUARD_GEMINI_API_KEY`)**: Get a free key from [Groq Console](https://console.groq.com/keys) and/or [Google AI Studio](https://aistudio.google.com/apikey).
- **Weather (`AGROGUARD_OPENWEATHER_API_KEY`)**: Get a free key from [OpenWeatherMap](https://openweathermap.org/api).

---

## Step 4: Deploy the Combined Backend Docker Container to Railway

Railway automatically reads [`railway.toml`](../railway.toml) and builds [`Dockerfile`](../Dockerfile). The image excludes heavy PyTorch `.pth` weights via [`.dockerignore`](../.dockerignore) and serves the 5 crop disease models via lightweight **ONNX Runtime** (`model.onnx`, ~16 MB each), fitting cleanly within Railway's 512 MB Free tier while saving ~1 GB of image size.

### 4.1 Push Your Repo to GitHub
1. Push your AgroGuard project to a GitHub repository (public or private).
2. Double-check `git status` before pushing:
   - **Never** commit `backend/agroguard/.env` or `.venv/` folders.
   - Because each `model.onnx` file is ~16 MB (well under GitHub's 100 MB limit), **Git LFS is not required** for GitHub + Railway. *(If you want to keep the repo lightweight, you can skip tracking `*.pth` files on GitHub or keep `.dockerignore` excluding them from the Railway build.)*

### 4.2 Create the Railway Service
1. Go to [Railway](https://railway.app/) and click **New Project -> Deploy from GitHub repo**.
2. Select your AgroGuard repository. Railway detects `railway.toml` and starts building `Dockerfile` (with `/health` health check configured).
3. Open your new service -> **Variables** and add:

**Required Variables:**
| Name | Value |
| --- | --- |
| `AGROGUARD_DATABASE_URL` | Your Neon `postgresql://...` connection string |
| `AGROGUARD_MONGO_URL` | Your MongoDB Atlas `mongodb+srv://...` URI |
| `AGROGUARD_MONGO_DATABASE` | `agroguard` |
| `AGROGUARD_JWT_SECRET` | The 64-character hex secret generated in Step 3 |
| `AGROGUARD_ENVIRONMENT` | `production` |
| `AGROGUARD_CORS_ORIGINS` | `["https://<your-site>.pages.dev"]` |
| `AGROGUARD_LLM_LOCAL_ENABLED` | `false` |
| `AGROGUARD_TELEGRAM_POLLING_ENABLED` | `false` |
| `AGROGUARD_RUN_MIGRATIONS` | `true` |

**Optional AI Chat & Weather Variables:**
| Name | Value |
| --- | --- |
| `AGROGUARD_LLM_API_KEY` | Optional Groq API key (OpenAI-compatible) |
| `AGROGUARD_GEMINI_API_KEY` | Optional Gemini API key |
| `AGROGUARD_OPENWEATHER_API_KEY` | Optional OpenWeatherMap API key |

### 4.3 Expose a Public Domain on Railway
1. Open your Railway service -> **Settings -> Networking -> Public Networking**.
2. Click **Generate Domain** (for example `https://agroguard-production.up.railway.app`). Railway automatically routes HTTPS traffic to the `$PORT` environment variable injected into the container.
3. Verify both endpoints in a browser:
   - `https://<service>.up.railway.app/health` -> `{"status":"ok","api":"ok","disease_api":"ok"}`
   - `https://<service>.up.railway.app/api/v1/ml/groups` -> JSON listing all 5 plant groups with `"available": true`.

> **Note on Railway Free / Trial Limits:** Railway's Free plan provides 512 MB RAM and limited monthly resource usage (and Trial accounts include a one-time \$5 credit). Using ONNX Runtime in the Docker image keeps runtime memory low enough to run within Railway's 512 MB free tier.

---

## Step 5: Deploy the Frontend to Cloudflare Pages

The frontend uses same-origin `/api/v1/*` requests through [`apps/agroguard-web/functions/api/[[path]].js`](../apps/agroguard-web/functions/api/[[path]].js), while [`apps/agroguard-web/public/_redirects`](../apps/agroguard-web/public/_redirects) handles React Router SPA deep links (`/* /index.html 200`).

### Option A: Connect via Cloudflare Dashboard (Recommended)
1. In **Cloudflare Dashboard -> Workers & Pages -> Create -> Pages -> Connect to Git**, select your GitHub repository.
2. Configure **Build settings**:
   - **Framework preset**: `None` (or `Vite`)
   - **Root directory (advanced)**: `apps/agroguard-web`
   - **Build command**: `npm run build`
   - **Build output directory**: `dist`
3. Under **Settings -> Variables and Secrets** (for both **Production** and **Preview**), add:
   - `API_TARGET` = `https://<service>.up.railway.app` *(no trailing slash)*
   - Leave `VITE_API_BASE_URL` **unset** so the browser sends requests same-origin to `/api/v1/...`.
4. Redeploy if you added `API_TARGET` after the first build so the Pages Function receives the binding.
5. Update `AGROGUARD_CORS_ORIGINS` in Railway **Variables** with your final `https://<your-site>.pages.dev` URL (plus any custom domain).

### Option B: Direct CLI Deploy via Wrangler
From the `apps/agroguard-web` directory:

```bash
npm ci
npm run build
npx wrangler pages deploy dist --project-name agroguard
```

Then set `API_TARGET=https://<service>.up.railway.app` in **Cloudflare Dashboard -> Workers & Pages -> agroguard -> Settings -> Variables and Secrets** and trigger a fresh deployment (or add it before deploying).

> **Zero-Code Split Option Later:** If you ever move the disease classifier to its own service, simply add `DISEASE_API_TARGET=https://<your-disease-host>` in Cloudflare Pages Variables—`functions/api/[[path]].js` already routes `/api/v1/ml/*` there automatically.

---

## Step 6: Production Smoke-Test Checklist

1. `GET https://<your-site>.pages.dev/dashboard` directly in a fresh browser tab -> loads the React app (no 404).
2. `GET https://<your-site>.pages.dev/api/v1/ml/groups` -> returns JSON with all 5 crop groups `available: true`.
3. Create a new account (**Sign up**) and update farm info in `/profile` -> persists across page reload (verifies Neon Postgres + JWT).
4. Upload a plant leaf image on **Disease Detection** -> returns ONNX diagnosis and top predictions (verifies combined proxy + multipart forwarding).
5. Submit a **Health Update** with an image -> stores metadata in Neon and image in MongoDB GridFS.
6. Send a farming prompt in **AI Chat** -> streams incremental SSE tokens without buffering.
