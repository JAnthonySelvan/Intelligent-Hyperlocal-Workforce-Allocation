"""Service wrapper for Model 1 (TF-IDF + Logistic Regression)."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import joblib

logger = logging.getLogger(__name__)


class ClassificationService:
    def __init__(
        self,
        model_path: Path = Path("models/model1/model1_tfidf_logreg.joblib"),
        metadata_path: Path = Path("models/model1/model1_metadata.json"),
    ) -> None:
        self.model_path = model_path
        self.metadata_path = metadata_path
        self.model: Any = None
        self.version: str = "1.0.0"

    def load(self) -> None:
        if self.model_path.exists():
            self.model = joblib.load(self.model_path)
            if self.metadata_path.exists():
                meta = json.loads(self.metadata_path.read_text(encoding="utf-8"))
                self.version = str(meta.get("version", "1.0.0"))
            logger.info("Loaded Model 1 from %s", self.model_path)
        else:
            logger.warning("Model 1 artifact not found at %s", self.model_path)

    def predict(self, request_text: str) -> dict[str, Any]:
        if self.model is None:
            raise RuntimeError("Model 1 is not loaded.")
        probs = self.model.predict_proba([request_text])[0]
        classes = [str(c) for c in self.model.classes_]
        best_idx = int(probs.argmax())
        return {
            "predicted_category": classes[best_idx],
            "confidence": round(float(probs[best_idx]), 4),
            "probabilities": {c: round(float(p), 4) for c, p in zip(classes, probs)},
            "model_version": self.version,
        }
