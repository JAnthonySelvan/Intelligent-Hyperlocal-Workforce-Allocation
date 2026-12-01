"""Service wrapper for Model 3 (Random Forest Helper Suitability)."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.ml.helper_suitability.explainability import explain_single_prediction
from app.ml.helper_suitability.preprocessing import INPUT_FEATURES

logger = logging.getLogger(__name__)


class HelperSuitabilityService:
    def __init__(
        self,
        artifacts_dir: Path = Path("models/helper_suitability"),
    ) -> None:
        self.artifacts_dir = artifacts_dir
        self.pipeline: Any = None
        self.version: str = "1.0.0"

    def load(self) -> None:
        pipe_path = self.artifacts_dir / "helper_suitability_pipeline.joblib"
        meta_path = self.artifacts_dir / "model_metadata.json"
        if pipe_path.exists():
            self.pipeline = joblib.load(pipe_path)
            if meta_path.exists():
                meta = json.loads(meta_path.read_text(encoding="utf-8"))
                self.version = str(meta.get("model_version", "1.0.0"))
            logger.info("Loaded Model 3 helper suitability pipeline (v%s)", self.version)
        else:
            logger.warning("Model 3 pipeline artifact not found")

    def predict(self, payload: dict[str, Any]) -> dict[str, Any]:
        if self.pipeline is None:
            raise RuntimeError("Helper suitability model is not loaded.")

        row_df = pd.DataFrame([{col: payload[col] for col in INPUT_FEATURES}])
        pred_label = int(self.pipeline.predict(row_df)[0])
        prob_suitable = float(self.pipeline.predict_proba(row_df)[0][1])

        factors = explain_single_prediction(payload, pred_label)
        return {
            "model_version": self.version,
            "prediction": {
                "suitability_label": pred_label,
                "suitability": "Suitable" if pred_label == 1 else "Unsuitable",
                "suitability_probability": round(prob_suitable, 4),
            },
            "explanation": {
                "important_factors": factors,
            },
        }
