# ML Service — Model 1 (Classification) & Model 2 (Hybrid Recommendation)

## Overview
- **Model 1**: `TF-IDF + Logistic Regression` for 7-class hyperlocal service request classification (`Electrician`, `Plumber`, `Carpenter`, `Cleaning`, `Helper`, `Painter`, `AC Technician`).
- **Model 2**: `Hybrid Recommendation System` combining Content-Based Filtering (multi-hot genre cosine similarity) and Collaborative Filtering (sparse mean-centered User-Based / Item-Based CF), demonstrated on **MovieLens 100K** (`datasets/external/movielens/ml-100k/`).

## Directory Structure
```text
ml-service/
├── app/
│   ├── api/routes/          # classification.py, recommendation.py
│   ├── schemas/             # Pydantic request/response schemas
│   ├── services/            # Model loading & inference services
│   └── main.py              # FastAPI entrypoint
├── src/
│   ├── preprocessing/       # recommendation_preprocessing.py
│   ├── recommendation/      # content_based.py, collaborative_filtering.py, hybrid_recommender.py, popularity_baseline.py, recommendation_explanation.py
│   └── evaluation/          # recommendation_metrics.py, cross_validation.py, baseline_comparison.py
├── scripts/
│   ├── inspect_movielens.py
│   ├── preprocess_movielens.py
│   ├── train_recommender.py
│   └── evaluate_recommender.py
├── models/recommendation/   # Saved joblib & json inference artifacts
├── reports/                 # Inspection & evaluation reports + charts
├── tests/                   # Unit & FastAPI integration tests
├── train_model1.py          # Model 1 training script
└── predict_model1.py        # Model 1 CLI inference script
```

## Exact Execution Commands

### 1. Model 1 (Classification)
```powershell
python ml-service/train_model1.py
python ml-service/predict_model1.py "My kitchen tap is leaking badly"
```

### 2. Model 2 (MovieLens 100K Demonstration)
```powershell
# Inspect dataset & generate EDA report/charts
python ml-service/scripts/inspect_movielens.py

# Preprocess & export clean CSVs/numpy arrays to datasets/processed/movielens/
python ml-service/scripts/preprocess_movielens.py

# Tune hyperparameters on internal validation split & save artifacts to ml-service/models/recommendation/
python ml-service/scripts/train_recommender.py

# Run 5-fold evaluation (u1..u5) & generate evaluation charts
python ml-service/scripts/evaluate_recommender.py
```

### 3. Run Tests
```powershell
pytest ml-service/tests -v
```

### 4. Start FastAPI Service
```powershell
uvicorn ml-service.app.main:app --host 0.0.0.0 --port 8000 --reload
```
- `GET /health`
- `POST /api/ml/classify` (`{"request_text": "..."}`)
- `POST /api/ml/recommendations` (`{"user_id": 196, "top_k": 5}`)

## Reloading Saved Model 2 Artifacts in Python
```python
from pathlib import Path
from app.services.recommendation_service import RecommendationService

svc = RecommendationService(Path("ml-service/models/recommendation"))
svc.load()
print(svc.recommend(user_id=196, top_k=5))
```

## Dataset Citation
MovieLens 100K (GroupLens Research, University of Minnesota):
F. Maxwell Harper and Joseph A. Konstan. 2015. *The MovieLens Datasets: History and Context*. ACM TiiS 5, 4, Article 19. DOI: `10.1145/2827872`.
