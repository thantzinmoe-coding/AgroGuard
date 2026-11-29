# Gateway

`localhost:4000` forwards, in a single hop, straight to AgroGuard's own
landing page (`apps/agroguard-web`, port 5173). This gateway does not change,
proxy, copy or replace the app, and it has no npm dependencies of its own.

## Ports

| Port | Service |
|---|---|
| 4000 | This gateway |
| 5173 | AgroGuard frontend (Vite default) |
| 8000 | AgroGuard API (`backend/agroguard`) |
| 8001 | Plant disease detection service (`plant_disease_detection`, optional) |

## Run

```powershell
cd gateway
npm run start:all     # starts frontend, API, gateway, and optional disease service; Ctrl+C stops everything
# open http://localhost:4000/
npm run verify        # in a second terminal, while start:all is running
```

## Files

| File | Purpose |
|---|---|
| `gateway.config.json` | App frontend/backend dirs, URLs, labels, fingerprints |
| `server.mjs` | Redirects `/` to AgroGuard's landing page; serves `/apps.json` and `/status.json` |
| `config.mjs` | Loads the config, resolves paths, probes app health |
| `start-all.mjs` | Starts AgroGuard's frontend, backend, optional disease service, and this gateway |
| `verify.mjs` | Checks the redirect, AgroGuard's identity, API health, and proxy routing |
