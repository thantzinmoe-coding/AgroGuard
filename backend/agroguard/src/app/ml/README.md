# AgroGuard ML Modules (`backend/agroguard/app/ml`)

Machine learning inference, image quality checks, and crop dataset utilities inside the main AgroGuard backend:

- [`crop_predictor.py`](crop_predictor.py):
  - `CropPredictor` / `crop_predictor`: Primary **ASEAN Top-50 Gaussian Naive Bayes** model (`artifacts/asean_crop_gnb.joblib`) filtered by each crop's biological pH/rainfall/temperature survival bounds (`data/ASEAN_Top50_Crop_Rules_Cleaned.csv`).
  - `predict_crop` / `predict_crops`: Secondary Myanmar township Random Forest model (`artifacts/crop_model.joblib` + `artifacts/label_encoder.joblib`).
- [`plant_recommender.py`](plant_recommender.py): Combines `crop_predictor` with [`../data/plants.csv`](../data/plants.csv) (244 plant rows + header), `../data/plants_mm.csv`, `../data/township_agricultural_data.csv`, and `../data/ASEAN_Crop_Prices_Lookup.csv` for crop suitability and recommendations.
- [`photo_quality.py`](photo_quality.py): Image blur, exposure, and quality checks used before saving field photos and interpreting confidence.
- [`leaf_segmentation.py`](leaf_segmentation.py): K-means leaf foreground segmentation masks.
- [`disease_detection.py`](disease_detection.py): Legacy single-model PyTorch classifier (`artifacts/disease_model.pth`, used only by `/api/v1/disease-detect`; the active 5-group classifier runs in `plant_disease_detection/` on `:8001` via `/api/v1/ml/*`).
- `artifacts/`: Serialized `.joblib` crop models, `disease_classes.json`, and `disease_model.pth` (excluded from Docker builds via `.dockerignore`).
- `data/`: Cleaned ASEAN crop training/rules CSVs and Myanmar/Shan State agricultural datasets.
- `training/`: Offline dataset generation and model training scripts.

## Retraining crop models

Run from `backend/agroguard`:

```powershell
.venv\Scripts\python.exe -m app.ml.training.generate_dataset
.venv\Scripts\python.exe -m app.ml.training.train_model
# Add --township to retrain the Myanmar township Random Forest model
```

Generated Python bytecode (`.pyc`) is excluded via `.gitignore` and `.dockerignore`.
