"""FastAPI application entrypoint for Model 1 (Classification) & Model 2 (Recommendation)."""

from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

ML_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(ML_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_SERVICE_ROOT))

from app.api.routes.classification import router as classification_router
from app.api.routes.recommendation import router as recommendation_router
from app.services.classification_service import ClassificationService
from app.services.recommendation_service import RecommendationService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    cls_service = ClassificationService()
    cls_service.load()
    rec_service = RecommendationService()
    rec_service.load()

    app.state.classification_service = cls_service
    app.state.recommendation_service = rec_service
    yield


app = FastAPI(
    title="Intelligent Hyperlocal Workforce ML Service",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(classification_router)
app.include_router(recommendation_router)


@app.get("/health")
def health() -> dict[str, object]:
    cls_loaded = getattr(app.state, "classification_service", None)
    rec_loaded = getattr(app.state, "recommendation_service", None)
    return {
        "status": "ok",
        "model1_loaded": bool(cls_loaded and cls_loaded.model is not None),
        "model2_loaded": bool(rec_loaded and rec_loaded.recommender is not None),
    }
