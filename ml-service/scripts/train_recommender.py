"""Train Model 2 Hybrid Recommender on MovieLens 100K & save inference artifacts."""

from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib
from sklearn.metrics.pairwise import cosine_similarity

ML_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(ML_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_SERVICE_ROOT))

from src.evaluation.cross_validation import tune_hyperparameters_on_validation
from src.preprocessing.recommendation_preprocessing import (
    load_ratings,
    preprocess_movielens,
)
from src.recommendation.hybrid_recommender import HybridRecommender


def main() -> None:
    raw_dir = Path("datasets/external/movielens/ml-100k")
    processed_dir = Path("datasets/processed/movielens")
    artifacts_dir = Path("ml-service/models/recommendation")
    artifacts_dir.mkdir(parents=True, exist_ok=True)

    processed = preprocess_movielens(raw_dir, processed_dir)
    movies_df = processed.movies
    item_ids = movies_df["movie_id"].astype(int).tolist()
    item_titles = dict(zip(movies_df["movie_id"].astype(int), movies_df["movie_title"].astype(str)))

    # Tune alpha & CF mode strictly on u1.base internal validation split (never touching test)
    u1_train = load_ratings(raw_dir / "u1.base")
    print("Tuning CF mode and hybrid alpha on internal validation split...")
    tuning = tune_hyperparameters_on_validation(
        u1_train,
        item_ids=item_ids,
        genre_matrix=processed.genre_matrix,
        genre_names=processed.genre_cols,
        item_titles=item_titles,
    )
    selected_alpha = tuning["selected_alpha"]
    selected_cf_mode = tuning["selected_cf_mode"]
    print(f"Selected CF mode: {selected_cf_mode} | Selected alpha: {selected_alpha}")

    # Fit final demonstration inference model on full u.data
    full_hybrid = HybridRecommender(
        alpha=selected_alpha,
        positive_threshold=4.0,
        cf_mode=selected_cf_mode,
        k_neighbors=30,
    ).fit(
        processed.ratings,
        item_ids=item_ids,
        genre_matrix=processed.genre_matrix,
        genre_names=processed.genre_cols,
        item_titles=item_titles,
    )

    # Save lightweight inference artifacts
    joblib.dump(
        {
            "item_ids": item_ids,
            "genre_names": processed.genre_cols,
            "genre_matrix": processed.genre_matrix,
            "content_model": full_hybrid.content_model_,
        },
        artifacts_dir / "movie_features.joblib",
    )

    # Sparse/compact item-item content similarity (top-30 per movie)
    content_sim = cosine_similarity(full_hybrid.content_model_.norm_item_matrix_, dense_output=False)
    joblib.dump(content_sim, artifacts_dir / "content_similarity.joblib")

    joblib.dump(
        {
            "collab_model": full_hybrid.collab_model_,
            "popularity_model": full_hybrid.popularity_model_,
        },
        artifacts_dir / "collaborative_model.joblib",
    )

    hybrid_config = {
        "alpha": selected_alpha,
        "cf_mode": selected_cf_mode,
        "k_neighbors": 30,
        "positive_threshold": 4.0,
        "tuning_summary": tuning,
    }
    (artifacts_dir / "hybrid_config.json").write_text(
        json.dumps(hybrid_config, indent=2), encoding="utf-8"
    )

    movie_meta = [
        {
            "item_id": int(row["movie_id"]),
            "item_title": str(row["movie_title"]),
            "release_date": str(row["release_date"]),
            "genres": [g for g in processed.genre_cols if int(row[g]) == 1],
        }
        for row in movies_df.to_dict(orient="records")
    ]
    (artifacts_dir / "movie_metadata.json").write_text(
        json.dumps(movie_meta, indent=2), encoding="utf-8"
    )

    model_meta = {
        "model_name": "Model 2: Hybrid Recommendation System (Content-Based + Collaborative Filtering)",
        "version": "1.0.0",
        "dataset": "MovieLens 100K (GroupLens Research) - Methodological Demonstration Only",
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "num_users": processed.summary["num_users"],
        "num_movies": processed.summary["total_movies_in_catalog"],
        "num_ratings": processed.summary["num_ratings"],
        "selected_alpha": selected_alpha,
        "selected_cf_mode": selected_cf_mode,
    }
    (artifacts_dir / "model_metadata.json").write_text(
        json.dumps(model_meta, indent=2), encoding="utf-8"
    )
    print(f"Saved Model 2 artifacts -> {artifacts_dir}")


if __name__ == "__main__":
    main()
