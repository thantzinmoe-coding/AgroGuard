# Plant Disease Detection Service

Standalone FastAPI microservice (`port 8001`) serving AgroGuard's **5-Group Modular Plant Disease Classifier** for ASEAN crops, with bilingual (English / Burmese) labels and structured confidence/organ metadata.

## Supported runtimes & weights

[`src/app/ml/model.py`](src/app/ml/model.py) loads the first available weight file per group in this order:
1. **Ultralytics YOLO** (`best.pt` / `<Group_ID>.pt`)
2. **PyTorch MobileNetV3-Large** (`trained_models/<Group_ID>/best_model.pth`) — used locally
3. **ONNX Runtime** (`trained_models/<Group_ID>/model.onnx`) — used in production Docker builds ([`docker/Dockerfile`](../docker/Dockerfile) excludes `.pth` weights via [`.dockerignore`](../.dockerignore) to keep image size and memory low)

## Supported plant groups & crops

86 total classes across 5 groups (25 crops, 15 healthy classes, 5 `Not_A_Plant` background rejection classes, and 66 disease, condition, or fruit-grading classes):

| Group ID | Group Name | Crops | Classes |
| --- | --- | --- | --- |
| `Group_1_Grains_Legumes_Oilseeds` | Grains, Legumes & Oilseeds | Rice, Corn (Maize), Soybean, Peanut (Groundnut), Sesame | 20 |
| `Group_2_Palms_Industrial_Trees` | Palms, Industrial Trees & Vines | Coconut, Oil Palm, Rubber, Cashew, Black Pepper | 6 |
| `Group_3_Beverage_Sugar_Root_Crops` | Beverage, Sugar & Root Crops | Cassava, Coffee, Sugarcane, Tea, Cacao | 21 |
| `Group_4_Orchard_Tree_Fruits` | Orchard & Tree Fruits | Banana, Durian, Mango (Leaf & Fruit), Papaya, Dragon Fruit | 21 |
| `Group_5_Vegetables_Vine_Fruits` | Vegetables & Vine Fruits | Tomato (Leaf & Fruit), Pepper / Chili (Leaf & Fruit), Eggplant, Pineapple, Watermelon | 18 |

## Endpoints

| Method & Path | Purpose |
| --- | --- |
| `GET /health`, `GET /health/live`, `GET /api/v1/health` | Service liveness probes |
| `GET /health/ready` | Model weights readiness probe (`trained_models/`) |
| `GET /api/v1/ml/groups`, `GET /ml/groups` | List groups, availability, and crop leaf/fruit flags |
| `POST /api/v1/ml/predict`, `POST /ml/predict` | Classify an uploaded image (`file`, `group_id`, optional `crop_name`, `language`/`Accept-Language`) |

CORS origins are read from `CORS_ORIGINS` or `AGROGUARD_CORS_ORIGINS` (JSON array or comma-separated list; defaults to `["http://localhost:5173"]`).

## Running locally (Windows PowerShell)

### Option 1: Start the whole workspace from the repo root (recommended)

```powershell
npm run start
```

`scripts/start.mjs` launches this service on `:8001`, automatically falling back to `backend/agroguard/.venv` if `plant_disease_detection/.venv` is empty or missing packages.

### Option 2: Run standalone

```powershell
cd plant_disease_detection
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
uvicorn app.main:app --app-dir src --host 0.0.0.0 --port 8001 --reload --reload-dir src
```

- API docs: `http://localhost:8001/docs`
- Health check: `http://localhost:8001/api/v1/health`

## Tests

```powershell
cd plant_disease_detection
python -m pytest
```
