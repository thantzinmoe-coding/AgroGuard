# AgroGuard Roadmap & Known Limitations

> **Repository scope note:** Earlier drafts of this document covered experimental `farm-simulation` / `agriquill` features (`apps/agroguard-web/src/features/farm-simulation/` and `backend/agriquill/`). Neither exists in this standalone **AgroGuard** repository, and Water Management, Export Quality, Multi-Agent Council, and IoT Simulation have been removed from the web product. The roadmap below reflects the **live standalone AgroGuard system**.

## Implemented foundation today

- **Frontend (`apps/agroguard-web`):** Landing page (`/`), Email/Password Sign Up & Sign In, Farmer Profile (`/profile`), Dashboard (`/dashboard`), Regional NDVI Analysis (`/ndvi-analysis`), ASEAN Top-50 Crop Suggestion (`/crop-suggestion`), 5-Group Plant Disease Detection with bilingual guidance (`/disease-detection`), Bilingual AI Farming Chat (`/ai-chat`), Community Health Updates (`/health-updates`), and Agronomist Photo Review (`/photo-review`).
- **Backends:** `backend/agroguard` (`:8000`, FastAPI + PostgreSQL/Neon + MongoDB/GridFS) and `plant_disease_detection` (`:8001`, 5-group classifier with PyTorch locally and ONNX Runtime in production containers).
- **Production Deployment:** Combined container (`Dockerfile` + `railway.toml` + `deploy/start_combined.py` + `deploy/proxy.py`) paired with Netlify (`netlify.toml` + Edge Function proxy) or Cloudflare Pages (`functions/api/[[path]].js` + `_redirects`). See [`DEPLOY_OPTION_1B.md`](DEPLOY_OPTION_1B.md).

---

## Current limitations & planned improvements

1. **Agronomist sign-off for disease spray tiers (`disease_advice_reviews.json` is empty)**
   - **Current state:** `backend/agroguard/app/data/disease_management.json` covers 62 disease classes and `myanmar_banned_restricted.csv` filters banned/restricted ingredients, while `disease_advice_reviews.json` has `{}` (no formal reviewer sign-offs yet) and the 41 banned Notification 6/2018 names still need word-for-word verification against PPD's PDF.
   - **Next:** Obtain PPD / extension agronomist review for all 62 disease classes and switch `AGROGUARD_DISEASE_ADVICE_UNREVIEWED_SPRAYS=false` in production so unreviewed classes show only cultural + nutrition guidance.

2. **Model evaluation tracking per crop group**
   - **Current state:** [`plant_disease_detection/app/ml/evaluation.py`](../plant_disease_detection/app/ml/evaluation.py) is written and unit-tested, while `1_scripts/train_pytorch_groups.py` does not yet emit a saved `eval.json` report alongside `best_model.pth` / `model.onnx`.
   - **Next:** Emit held-out balanced accuracy, confusion matrices, and gatekeeper (`Not_A_Plant`) rejection metrics for all 5 groups and add parity checks verifying PyTorch (`.pth`) and ONNX (`.onnx`) predictions match within floating-point tolerance.

3. **Real Myanmar field photo feedback loop (`/photo-review`)**
   - **Current state:** Community health update photos with farmer consent flow into MongoDB GridFS and the active-learning review queue (`/api/v1/photos/review-queue`).
   - **Next:** Assign `AGROGUARD_REVIEW_TOKEN` to partner agronomists, build an export script for reviewed Myanmar leaf photos, and retrain/fine-tune models using real smallholder field lighting conditions.

4. **Static/historical NDVI baselines vs. live Sentinel-2 per-farm scenes**
   - **Current state:** Regional NDVI endpoints serve sub-national Myanmar datasets (`mmr-ndvi-subnat-full.csv` / seeded `ndvi_measurements`), rather than per-field Sentinel-2 scenes with automated cloud masking.
   - **Next:** Add optional STAC-based Sentinel-2 L2A fetching with cloud-mask gating (returning `null` + a reason when cloud-obscured, and showing the capture date alongside NDVI/NDRE values).

5. **Native speaker & usability verification (Burmese / English)**
   - **Current state:** Both UI translations (`LanguageContext.jsx`), disease labels (`translation_service.py`), disease management rows (`disease_management.json`), and AI chat (`SYSTEM_PROMPT_MY`) ship English and Burmese strings.
   - **Next:** Complete agronomic + native Burmese review of all crop disease descriptions and test end-to-end flows on mid-range Android devices over slow mobile networks (including larger Vite bundle chunk splitting via dynamic imports).

6. **Container startup resilience & CI checks**
   - **Current state:** Immediately after a cold start on Railway, `/api/v1/ml/*` briefly returns `502` for ~10 seconds until internal Uvicorn workers on `:8001` and `:8000` finish binding (`deploy/proxy.py` + `railway.toml` already use `/health` checks).
   - **Next:** Add an optional readiness wait loop in `deploy/proxy.py` or a brief warmup check plus GitHub Actions CI running backend `pytest` + `ruff`, frontend `npm test` + `npm run build`, and a Docker image smoke test on push.
