# Agent & ML Evaluation Build Notes

> **Repository scope note:** Phases 1–4 and Phase 5's `agriquill/bq.py` items in the original 23 Oct plan targeted the sibling **AgriQill** backend (`backend/agriquill/` and its farm-map vault), which is **not part of this standalone `AgroGuard` repository**. Only the AgroGuard vision evaluation pieces and standalone backend features live here.

## What exists in standalone AgroGuard

| Area | Implemented in this repo | Remaining gap |
| --- | --- | --- |
| Held-out disease model evaluation | [`plant_disease_detection/app/ml/evaluation.py`](../plant_disease_detection/app/ml/evaluation.py) (held-out accuracy, balanced accuracy, per-class precision/recall, confusion matrix) + [`plant_disease_detection/tests/test_evaluation.py`](../plant_disease_detection/tests/test_evaluation.py) | Not yet wired into [`plant_disease_detection/1_scripts/train_pytorch_groups.py`](../plant_disease_detection/1_scripts/train_pytorch_groups.py) to write per-group `eval.json` metrics |
| 5-group inference & ONNX deployment | PyTorch (`best_model.pth`) and ONNX Runtime (`model.onnx`) in `plant_disease_detection/trained_models/`, served locally on `:8001` and in production via `Dockerfile` + `deploy/proxy.py` | Held-out evaluation artifacts per crop group (`eval.json`) and gatekeeper rejection-rate logging |
| Photo quality & agronomist active-learning loop | [`backend/agroguard/app/ml/photo_quality.py`](../backend/agroguard/app/ml/photo_quality.py), `GET/POST /api/v1/photos/*` review queue (`AGROGUARD_REVIEW_TOKEN`), and `/photo-review` UI | Needs agronomist labels and exported dataset retraining loop |
| Safe disease advice | [`backend/agroguard/app/services/disease_advice.py`](../backend/agroguard/app/services/disease_advice.py), `decision_engine.py`, `pesticide_rules.py`, and [`DiseaseAdvice.jsx`](../apps/agroguard-web/src/components/DiseaseAdvice.jsx) | Agronomist sign-off entries in `disease_advice_reviews.json` |
| External MCP tool integration | [`backend/agroguard/app/api/v1/endpoints/mcp.py`](../backend/agroguard/app/api/v1/endpoints/mcp.py) & `app/services/mcp_chat.py` (`AGROGUARD_MCP_SERVERS`, `AGROGUARD_MCP_CHAT_DENY`) | Optional runtime hookup when paired with an external MCP server |
| AgriQill Vault / DAWN sync / BigQuery (`backend/agriquill`) | *Not present in standalone AgroGuard* (kept in sibling AgriQill repo if used externally) | N/A in this repository |

## Recommended next steps inside standalone AgroGuard

1. **Wire evaluation export into training (`plant_disease_detection/1_scripts/train_pytorch_groups.py`):**
   - Call `evaluation.py` at the end of training to write held-out metrics, per-class precision/recall, confusion matrix, and gatekeeper out-of-distribution rejection rate next to each group model in `trained_models/<group>/eval.json`.
   - Any newly trained MobileNetV3 / YOLO / ONNX candidate only promotes if it beats the current held-out baseline on the same split.
2. **Collect Myanmar field labels via `/photo-review`:**
   - Enable `AGROGUARD_REVIEW_TOKEN` in production once an agronomist reviewer is assigned so uncertain scans (`disease_confidence`, `quality_issues`) can be labelled and folded into group retraining.
3. **Optional BigQuery export (only if a GCP project is provisioned later):**
   - Export anonymised health updates, reviewed disease labels, and NDVI aggregates behind an explicit opt-in config flag (returning `503` when unconfigured).
