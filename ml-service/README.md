# ML Service — Model 1 (Service Request Classification)

## Overview
- **Model 1**: `TF-IDF (Word + Character N-grams) + Logistic Regression` for 7-class hyperlocal service request classification (`Electrician`, `Plumber`, `Carpenter`, `Cleaning`, `Helper`, `Painter`, `AC Technician`) across English and Tanglish inputs, with out-of-scope, ambiguity, and multi-service clarification flags.
- **Future Workforce Recommendation Engine**: Planned to match customers, service providers, and helpers using domain worker profiles, ESCO skills, location distance, availability, and operational reliability. See [docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md](../docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md) for the algorithmic design reference.

## Directory Structure
```text
ml-service/
├── app/
│   ├── api/routes/          # classification.py
│   ├── schemas/             # classification_schema.py
│   ├── services/            # classification_service.py
│   └── main.py              # FastAPI entrypoint
├── tests/                   # FastAPI & Model 1 regression tests
├── train_model1.py          # Model 1 training script
├── predict_model1.py        # Model 1 CLI inference script
└── requirements.txt
```

## Execution Commands (from repository root)

### 1. Model 1 CLI & Training
```powershell
python ml-service/train_model1.py
python ml-service/predict_model1.py "My kitchen tap is leaking badly"
```

### 2. Run Tests
```powershell
python -m pytest ml-service/tests -v
```

### 3. Start FastAPI Service
```powershell
uvicorn ml-service.app.main:app --host 127.0.0.1 --port 8000 --reload
```
- `GET /health`
- `POST /api/ml/classify` (`{"request_text": "..."}`)
