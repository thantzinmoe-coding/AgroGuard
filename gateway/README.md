# Gateway

Local entry point (`http://127.0.0.1:4000`) and process orchestrator for AgroGuard. `server.mjs` redirects `/` in a single hop to the Vite frontend (`http://localhost:5173/`) and does not proxy or alter the app.

## Ports

| Port | Service |
| --- | --- |
| `4000` | Landing gateway (`server.mjs`) |
| `5173` | AgroGuard React + Vite frontend (`apps/agroguard-web`) |
| `8000` | AgroGuard FastAPI backend (`backend/agroguard`) |
| `8001` | 5-group plant disease detection API (`plant_disease_detection`, optional) |

## Run

From the repository root:

```powershell
npm run start         # starts Vite (:5173), API (:8000), disease API (:8001), and gateway (:4000)
npm run verify        # in a second terminal while running
npm run stop          # kills orphaned processes on ports 4000/5173/8000/8001
```

Or directly inside `gateway/`:

```powershell
cd gateway
npm run start:all
npm run verify
```

## Python interpreter selection

`start-all.mjs` checks `gateway/.env` first (see `.env.example`), then local `.venv` folders:
- `AGROGUARD_PYTHON` -> defaults to `backend/agroguard/.venv`.
- `DISEASE_PYTHON` -> defaults to `plant_disease_detection/.venv` if it can import `uvicorn`, `fastapi`, `python-multipart`, `torch`, `torchvision`, `Pillow`, and `numpy`; otherwise `start-all.mjs` automatically reuses `backend/agroguard/.venv`.

## Files

| File | Purpose |
| --- | --- |
| `gateway.config.json` | Frontend/backend directories, URLs, UI fingerprint, and health check URLs |
| `server.mjs` | Redirects `/` to `http://localhost:5173/`; serves `/apps.json` and `/status.json` |
| `config.mjs` | Resolves `.env` overrides, loads `gateway.config.json`, probes service URLs |
| `start-all.mjs` | Checks ports/DBs and spawns Vite, `:8000`, optional `:8001`, and `:4000` |
| `verify.mjs` | Verifies the redirect, `/apps.json`, Vite fingerprint, `:8000` health, `/api/v1/ml/predict` proxy, `:8001` health, and MongoDB health updates |
