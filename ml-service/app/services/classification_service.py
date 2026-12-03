"""Service wrapper for Model 1 (TF-IDF + Logistic Regression)."""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Any

import joblib

logger = logging.getLogger(__name__)

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODEL_PATH = REPO_ROOT / "models" / "model1" / "model1_tfidf_logreg.joblib"
DEFAULT_METADATA_PATH = REPO_ROOT / "models" / "model1" / "model1_metadata.json"

# Empirically calibrated on datasets/processed/service_requests_validation.csv (n=831)
# and datasets/review/validation_audit_intermediate.csv (without touching test set):
# - Validation clean: p01 top1=0.3937, Tanglish min top1=0.3995
# - Validation clean: p01 margin=0.1365, Tanglish min margin=0.2475
CONFIDENCE_THRESHOLD = 0.38
MARGIN_THRESHOLD = 0.15
SECONDARY_PROB_THRESHOLD = 0.18
MULTI_SERVICE_SECONDARY_THRESHOLD = 0.12

# Out-of-scope domain patterns aligned with scripts/generate_pass1_predictions.py and validate_labels.py
_OUT_OF_SCOPE_PATTERNS = tuple(
    re.compile(pat, re.IGNORECASE)
    for pat in (
        r"\b(dentist|doctor|hospital|medicine|pharmacy|surgery|blood test|clinic)\b",
        r"\b(lawyer|legal|attorney|court|notary|tax filing|gst|audit)\b",
        r"\b(tutor|tuition|homework|coaching|exam|syllabus|piano class|guitar class)\b",
        r"\b(biryani|pizza|food delivery|groceries|cake order|catering|restaurant)\b",
        r"\b(website|web app|mobile app|python|java|coding|software bug|seo|logo design|laptop|macbook|iphone|android phone|blue screen|wifi router|broadband)\b",
        r"\b(flight ticket|train ticket|hotel booking|cab booking|visa|passport)\b",
        r"\b(haircut|salon|facial|manicure|pedicure|makeup|bridal|babysitter|nanny)\b",
        r"\b(car engine|car brake|bike puncture|tyre|clutch plate|auto mechanic|motorcycle|scooter)\b",
    )
)

# Strong in-domain home-service override cues (prevent false OOS rejection e.g. "socket near laptop")
_IN_DOMAIN_OVERRIDE_PATTERN = re.compile(
    r"\b(electrician|plumber|carpenter|painter|ac technician|switchboard|mcb|wiring|short circuit|"
    r"tap|faucet|sink|flush tank|commode|drain|seepage|hinge|wardrobe|cupboard|whitewash|wall putty|"
    r"split ac|window ac|gas refill|refrigerant|deep clean|scrubbing|housekeeping|shifting boxes)\b",
    re.IGNORECASE,
)

_MULTI_SERVICE_CONNECTOR_PATTERN = re.compile(
    r"\b(and|also|along with|as well as|plus|additionally|ooda serthu|appuram)\b",
    re.IGNORECASE,
)


class ClassificationService:
    def __init__(
        self,
        model_path: Path | None = None,
        metadata_path: Path | None = None,
    ) -> None:
        env_model = os.environ.get("MODEL1_PATH")
        env_meta = os.environ.get("MODEL1_METADATA_PATH")
        self.model_path = (model_path or (Path(env_model) if env_model else DEFAULT_MODEL_PATH)).resolve()
        self.metadata_path = (metadata_path or (Path(env_meta) if env_meta else DEFAULT_METADATA_PATH)).resolve()
        self.model: Any = None
        self.version: str = "1.0.0"

    def load(self) -> None:
        self.model = None
        self.version = "1.0.0"

        if not self.model_path.exists():
            logger.error("Model 1 artifact not found at %s", self.model_path)
            raise FileNotFoundError(f"Model 1 artifact not found at {self.model_path}")

        loaded_model = joblib.load(self.model_path)
        loaded_version = "1.0.0"
        if self.metadata_path.exists():
            meta = json.loads(self.metadata_path.read_text(encoding="utf-8"))
            if not isinstance(meta, dict):
                raise ValueError(
                    f"Model 1 metadata at {self.metadata_path} must be a JSON object."
                )
            loaded_version = str(meta.get("version", "1.0.0"))
        else:
            logger.warning(
                "Model 1 metadata file not found at %s; using default version %s",
                self.metadata_path,
                loaded_version,
            )

        self.model = loaded_model
        self.version = loaded_version
        logger.info("Loaded Model 1 from %s", self.model_path)

    def _word_feature_nnz(self, text: str) -> int | None:
        features = getattr(self.model, "named_steps", {}).get("features")
        if features is None or not hasattr(features, "transformer_list"):
            return None
        for name, transformer in features.transformer_list:
            if name == "word_tfidf":
                return int(transformer.transform([text]).nnz)
        return None

    def predict(self, request_text: str) -> dict[str, Any]:
        if self.model is None:
            raise RuntimeError("Model 1 is not loaded.")

        cleaned = request_text.strip()
        if len(cleaned) < 2:
            raise ValueError("request_text must contain at least 2 non-whitespace characters.")

        probs = self.model.predict_proba([cleaned])[0]
        classes = [str(c) for c in self.model.classes_]
        order = probs.argsort()[::-1]

        top1_idx = int(order[0])
        top2_idx = int(order[1])
        top1_cat = classes[top1_idx]
        top2_cat = classes[top2_idx]
        top1_prob = float(probs[top1_idx])
        top2_prob = float(probs[top2_idx])
        margin = top1_prob - top2_prob

        prob_map = {c: round(float(p), 4) for c, p in zip(classes, probs)}
        word_nnz = self._word_feature_nnz(cleaned)
        oos_match = any(rx.search(cleaned) for rx in _OUT_OF_SCOPE_PATTERNS)
        in_domain_override = bool(_IN_DOMAIN_OVERRIDE_PATTERN.search(cleaned))

        # 1. Explicit out-of-scope or completely unrecognized vocabulary with low confidence
        if (oos_match and not in_domain_override) or (
            word_nnz == 0 and top1_prob < CONFIDENCE_THRESHOLD
        ):
            return {
                "predicted_category": "Out-of-Scope",
                "confidence": round(top1_prob, 4),
                "probabilities": prob_map,
                "status": "out_of_scope",
                "needs_clarification": True,
                "secondary_categories": [],
                "clarification_reason": (
                    "Request appears outside the 7 supported home-service categories "
                    "(Electrician, Plumber, Carpenter, Cleaning, Helper, Painter, AC Technician)."
                ),
                "model_version": self.version,
            }

        has_connector = bool(_MULTI_SERVICE_CONNECTOR_PATTERN.search(cleaned))

        # 2. Potential multi-service request (conjunction + meaningful secondary signal)
        if has_connector and top1_prob >= CONFIDENCE_THRESHOLD and top2_prob >= MULTI_SERVICE_SECONDARY_THRESHOLD:
            secondary = [
                classes[int(idx)]
                for idx in order[1:]
                if float(probs[int(idx)]) >= MULTI_SERVICE_SECONDARY_THRESHOLD
            ]
            return {
                "predicted_category": top1_cat,
                "confidence": round(top1_prob, 4),
                "probabilities": prob_map,
                "status": "potential_multi_service",
                "needs_clarification": True,
                "secondary_categories": secondary,
                "clarification_reason": (
                    f"Request may involve multiple services ({', '.join([top1_cat] + secondary)}). "
                    "Confirm primary service or split into separate requests."
                ),
                "model_version": self.version,
            }

        # 3. Low confidence or narrow top-two margin -> ambiguous / needs clarification
        if top1_prob < CONFIDENCE_THRESHOLD or margin < MARGIN_THRESHOLD:
            secondary = [
                classes[int(idx)]
                for idx in order[1:]
                if float(probs[int(idx)]) >= SECONDARY_PROB_THRESHOLD
            ]
            if not secondary and margin < MARGIN_THRESHOLD:
                secondary = [top2_cat]
            return {
                "predicted_category": top1_cat,
                "confidence": round(top1_prob, 4),
                "probabilities": prob_map,
                "status": "ambiguous",
                "needs_clarification": True,
                "secondary_categories": secondary,
                "clarification_reason": (
                    f"Low classification confidence ({top1_prob:.2f}) or narrow margin "
                    f"between {top1_cat} and {top2_cat}; please clarify the required service."
                ),
                "model_version": self.version,
            }

        # 4. Confident single-service classification
        secondary = [
            classes[int(idx)]
            for idx in order[1:]
            if float(probs[int(idx)]) >= SECONDARY_PROB_THRESHOLD
        ]
        return {
            "predicted_category": top1_cat,
            "confidence": round(top1_prob, 4),
            "probabilities": prob_map,
            "status": "classified",
            "needs_clarification": False,
            "secondary_categories": secondary,
            "clarification_reason": None,
            "model_version": self.version,
        }
