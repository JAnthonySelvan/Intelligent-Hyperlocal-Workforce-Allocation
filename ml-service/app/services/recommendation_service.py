"""Service wrapper for Model 2 Hybrid Recommendation System."""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path
from typing import Any

import joblib

from src.recommendation.hybrid_recommender import HybridRecommender

logger = logging.getLogger(__name__)

ML_SERVICE_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_ARTIFACTS_DIR = ML_SERVICE_ROOT / "models" / "recommendation"


class RecommendationService:
    def __init__(
        self,
        artifacts_dir: Path | None = None,
    ) -> None:
        env_dir = os.environ.get("MODEL2_ARTIFACTS_DIR")
        self.artifacts_dir = (artifacts_dir or (Path(env_dir) if env_dir else DEFAULT_ARTIFACTS_DIR)).resolve()
        self.recommender: HybridRecommender | None = None
        self.version: str = "1.0.0"
        self.alpha: float = 0.2

    def load(self) -> None:
        feat_path = self.artifacts_dir / "movie_features.joblib"
        collab_path = self.artifacts_dir / "collaborative_model.joblib"
        cfg_path = self.artifacts_dir / "hybrid_config.json"
        meta_path = self.artifacts_dir / "movie_metadata.json"
        model_meta_path = self.artifacts_dir / "model_metadata.json"

        missing = [p.name for p in (feat_path, collab_path, cfg_path, meta_path) if not p.exists()]
        if missing:
            logger.error("Model 2 artifacts missing in %s: %s", self.artifacts_dir, ", ".join(missing))
            raise FileNotFoundError(
                f"Model 2 artifacts incomplete in {self.artifacts_dir}; missing: {', '.join(missing)}"
            )

        feat_data = joblib.load(feat_path)
        collab_data = joblib.load(collab_path)
        hybrid_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        movie_meta = json.loads(meta_path.read_text(encoding="utf-8"))
        if model_meta_path.exists():
            model_meta = json.loads(model_meta_path.read_text(encoding="utf-8"))
            self.version = str(model_meta.get("version", "1.0.0"))

        self.alpha = float(hybrid_cfg.get("alpha", 0.2))
        item_titles = {int(m["item_id"]): str(m["item_title"]) for m in movie_meta}

        hyb = HybridRecommender(
            alpha=self.alpha,
            positive_threshold=float(hybrid_cfg.get("positive_threshold", 4.0)),
            cf_mode=str(hybrid_cfg.get("cf_mode", "user_based")),
            k_neighbors=int(hybrid_cfg.get("k_neighbors", 30)),
        )
        hyb.item_ids_ = feat_data["content_model"].item_ids_
        hyb.item_id_to_idx_ = feat_data["content_model"].item_id_to_idx_
        hyb.item_titles_ = item_titles
        hyb.content_model_ = feat_data["content_model"]
        hyb.collab_model_ = collab_data["collab_model"]
        hyb.popularity_model_ = collab_data["popularity_model"]

        self.recommender = hyb
        logger.info("Loaded Model 2 from %s (version=%s, alpha=%.2f)", self.artifacts_dir, self.version, self.alpha)

    def recommend(
        self,
        user_id: int,
        top_k: int = 5,
        preferred_genres: list[str] | None = None,
    ) -> dict[str, Any]:
        if self.recommender is None:
            raise RuntimeError("Recommendation model is not loaded.")

        is_cold_user = int(user_id) not in self.recommender.collab_model_.user_id_to_idx_
        valid_genres, invalid_genres = self.recommender.validate_preferred_genres(preferred_genres)

        validation_message: str | None = None
        if invalid_genres:
            if is_cold_user and not valid_genres:
                validation_message = (
                    f"Unrecognized preferred_genres {invalid_genres}. "
                    "Falling back to popularity recommendations."
                )
            elif is_cold_user and valid_genres:
                validation_message = (
                    f"Ignored unrecognized genres {invalid_genres}; "
                    f"applied valid genres {valid_genres}."
                )
            else:
                validation_message = (
                    f"Ignored unrecognized genres {invalid_genres}; "
                    "warm user recommendations use interaction history."
                )

        recs = self.recommender.recommend_detailed(
            user_id=user_id,
            top_k=top_k,
            preferred_genres=valid_genres if valid_genres else None,
            exclude_seen=True,
        )
        return {
            "user_id": int(user_id),
            "top_k": int(top_k),
            "is_cold_start_user": is_cold_user,
            "model_version": self.version,
            "ignored_genres": invalid_genres,
            "validation_message": validation_message,
            "recommendations": recs,
        }
