"""FastAPI application entrypoint for Hyperlocal Workforce ML Service (Models 1, 3, 4)."""

from __future__ import annotations

import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI

ML_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(ML_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_SERVICE_ROOT))

from app.api.routes.classification import router as classification_router
from app.api.routes.helper_suitability import router as helper_suitability_router
from app.api.routes.price_prediction import router as price_prediction_router
from app.services.classification_service import ClassificationService
from app.services.helper_suitability_service import HelperSuitabilityService
from app.services.price_prediction_service import PricePredictionService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger(__name__)


def _load_model_service(name: str, service: Any, errors: dict[str, str]) -> Any:
    """Load an individual model service without crashing healthy sibling models."""
    try:
        service.load()
    except Exception as exc:
        logger.exception("Failed to load %s during FastAPI startup: %s", name, exc)
        errors[name] = f"{type(exc).__name__}: {exc}"
    return service


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_errors: dict[str, str] = {}

    cls_service = _load_model_service("model1", ClassificationService(), load_errors)
    hs_service = _load_model_service("model3", HelperSuitabilityService(), load_errors)
    pp_service = _load_model_service("model4", PricePredictionService(), load_errors)

    app.state.classification_service = cls_service
    app.state.helper_suitability_service = hs_service
    app.state.price_prediction_service = pp_service
    app.state.model_load_errors = load_errors
    yield


app = FastAPI(
    title="Intelligent Hyperlocal Workforce ML Service",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(classification_router)
app.include_router(helper_suitability_router)
app.include_router(price_prediction_router)


@app.get("/health")
def health() -> dict[str, object]:
    cls_loaded = getattr(app.state, "classification_service", None)
    hs_loaded = getattr(app.state, "helper_suitability_service", None)
    pp_loaded = getattr(app.state, "price_prediction_service", None)
    load_errors: dict[str, str] = getattr(app.state, "model_load_errors", {})

    model1_ok = bool(cls_loaded and cls_loaded.model is not None) and "model1" not in load_errors
    model3_ok = bool(hs_loaded and hs_loaded.pipeline is not None) and "model3" not in load_errors
    model4_ok = bool(pp_loaded and pp_loaded.pipeline is not None) and "model4" not in load_errors
    all_loaded = model1_ok and model3_ok and model4_ok and not load_errors

    payload: dict[str, object] = {
        "status": "ok" if all_loaded else "degraded",
        "model1_loaded": model1_ok,
        "model3_loaded": model3_ok,
        "model4_loaded": model4_ok,
    }
    if load_errors:
        payload["model_errors"] = load_errors
    return payload
