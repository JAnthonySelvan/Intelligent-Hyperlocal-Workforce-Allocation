"""Service wrapper for Model 3 (Random Forest Helper Suitability)."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.ml.helper_suitability.explainability import explain_single_prediction
from app.ml.helper_suitability.preprocessing import INPUT_FEATURES

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ARTIFACTS_DIR = REPO_ROOT / "models" / "helper_suitability"


class HelperSuitabilityService:
    def __init__(
        self,
        artifacts_dir: Path | None = None,
    ) -> None:
        env_dir = os.environ.get("MODEL3_ARTIFACTS_DIR")
        self.artifacts_dir = (
            artifacts_dir or (Path(env_dir) if env_dir else DEFAULT_ARTIFACTS_DIR)
        ).resolve()
        self.pipeline: Any = None
        self.version: str = "1.0.0"

    def load(self) -> None:
        self.pipeline = None
        self.version = "1.0.0"

        pipe_path = self.artifacts_dir / "helper_suitability_pipeline.joblib"
        meta_path = self.artifacts_dir / "model_metadata.json"
        if not pipe_path.exists():
            logger.error("Model 3 pipeline artifact not found at %s", pipe_path)
            raise FileNotFoundError(f"Model 3 pipeline artifact not found at {pipe_path}")

        loaded_pipeline = joblib.load(pipe_path)
        loaded_version = "1.0.0"
        if meta_path.exists():
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            if not isinstance(meta, dict):
                raise ValueError(
                    f"Model 3 metadata at {meta_path} must be a JSON object."
                )
            loaded_version = str(meta.get("model_version", "1.0.0"))
        else:
            logger.warning(
                "Model 3 metadata file not found at %s; using default version %s",
                meta_path,
                loaded_version,
            )

        self.pipeline = loaded_pipeline
        self.version = loaded_version
        logger.info("Loaded Model 3 helper suitability pipeline from %s (v%s)", pipe_path, self.version)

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
