"""Unit tests for Hybrid Recommender & Cold-Start Handling."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ML_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(ML_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_SERVICE_ROOT))

from src.recommendation.hybrid_recommender import HybridRecommender


def test_hybrid_recommender_and_cold_start() -> None:
    df = pd.DataFrame(
        {
            "user_id": [1, 1, 2, 2, 2],
            "item_id": [1, 2, 1, 2, 3],
            "rating": [5, 2, 5, 2, 5],
        }
    )
    item_ids = [1, 2, 3, 4]  # item 4 is a cold-start item (no ratings)
    genres = ["Action", "Drama"]
    genre_matrix = np.array(
        [
            [1, 0],
            [0, 1],
            [1, 0],
            [1, 0],
        ],
        dtype=np.float32,
    )
    titles = {1: "Movie 1", 2: "Movie 2", 3: "Movie 3", 4: "Cold Action Movie"}

    hyb = HybridRecommender(alpha=0.3, cf_mode="user_based", k_neighbors=5).fit(
        df, item_ids, genre_matrix, genres, item_titles=titles
    )

    # Known user: should exclude 1 and 2, recommend 3 and 4
    recs = hyb.recommend_detailed(user_id=1, top_k=2)
    rec_ids = [r["item_id"] for r in recs]
    assert 1 not in rec_ids and 2 not in rec_ids
    assert len(recs) == 2
    assert all(r["reason"] for r in recs)

    # Cold-start user without explicit genres -> popularity fallback
    cold_recs = hyb.recommend_detailed(user_id=999999, top_k=2)
    assert len(cold_recs) == 2
    assert all(r["is_cold_start"] is True for r in cold_recs)
    assert "cold-start fallback" in cold_recs[0]["reason"].lower()

    # Cold-start user with explicit genres -> content-based
    explicit_recs = hyb.recommend_detailed(
        user_id=999999, top_k=2, preferred_genres=["Drama"]
    )
    assert explicit_recs[0]["item_id"] == 2
