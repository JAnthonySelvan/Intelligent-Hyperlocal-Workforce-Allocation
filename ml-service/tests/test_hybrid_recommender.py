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
    # Popular items (1, 2, 3) have interactions, so is_cold_start must be False; item 4 has 0 interactions
    cold_recs = hyb.recommend_detailed(user_id=999999, top_k=4)
    assert len(cold_recs) == 4
    by_id = {r["item_id"]: r for r in cold_recs}
    assert by_id[1]["is_cold_start"] is False
    assert by_id[3]["is_cold_start"] is False
    assert by_id[4]["is_cold_start"] is True
    assert "cold-start fallback" in cold_recs[0]["reason"].lower()

    # Cold-start user with explicit genres -> content-based
    explicit_recs = hyb.recommend_detailed(
        user_id=999999, top_k=2, preferred_genres=["Drama"]
    )
    assert explicit_recs[0]["item_id"] == 2


def test_invalid_preferred_genres_fall_back_safely() -> None:
    df = pd.DataFrame(
        {
            "user_id": [1, 1, 2, 2],
            "item_id": [1, 2, 1, 2],
            "rating": [5, 2, 5, 3],
        }
    )
    hyb = HybridRecommender(alpha=0.2, cf_mode="user_based", k_neighbors=5).fit(
        df,
        item_ids=[1, 2],
        genre_matrix=np.array([[1, 0], [0, 1]], dtype=np.float32),
        genre_names=["Action", "Drama"],
        item_titles={1: "Movie 1", 2: "Movie 2"},
    )
    valid, invalid = hyb.validate_preferred_genres(["Plumbing", "action", "Plumbing"])
    assert valid == ["Action"]
    assert invalid == ["Plumbing", "Plumbing"]

    # All-invalid genres should fall back cleanly to [0, 1] popularity without 0.3x compression
    recs = hyb.recommend_detailed(user_id=999999, top_k=2, preferred_genres=["Plumbing"])
    assert recs[0]["item_id"] == 1
    assert recs[0]["hybrid_score"] == 1.0


def test_cold_item_does_not_outrank_strong_warm_item_and_zero_cf_safe() -> None:
    df = pd.DataFrame(
        {
            "user_id": [1, 1, 1, 2, 2, 2, 2],
            "item_id": [1, 2, 3, 1, 2, 4, 5],
            "rating": [5, 2, 1, 5, 2, 5, 3],
        }
    )
    # Item 6 has 0 interactions (cold-start) and matches Action; item 4 has strong CF support
    hyb = HybridRecommender(alpha=0.2, cf_mode="user_based", k_neighbors=5).fit(
        df,
        item_ids=[1, 2, 3, 4, 5, 6],
        genre_matrix=np.array(
            [
                [1, 0],
                [0, 1],
                [0, 1],
                [1, 0],
                [0, 1],
                [1, 0],
            ],
            dtype=np.float32,
        ),
        genre_names=["Action", "Drama"],
        item_titles={
            1: "Seen 1",
            2: "Seen 2",
            3: "Seen 3",
            4: "Warm Strong Item",
            5: "Warm Weak Item",
            6: "Cold Action Item",
        },
    )
    recs = hyb.recommend_detailed(user_id=1, top_k=3)
    by_id = {r["item_id"]: r for r in recs}
    assert by_id[4]["hybrid_score"] > by_id[6]["hybrid_score"]
    assert recs[0]["item_id"] == 4
    assert by_id[6]["is_cold_start"] is True
    assert by_id[6]["hybrid_score"] > by_id[5]["hybrid_score"]

    # User with no similar neighbors (all-zero CF support) should still score cleanly via content
    df_no_overlap = pd.DataFrame(
        {
            "user_id": [1, 2],
            "item_id": [1, 2],
            "rating": [5, 5],
        }
    )
    hyb_no_cf = HybridRecommender(alpha=0.2, cf_mode="user_based", k_neighbors=5).fit(
        df_no_overlap,
        item_ids=[1, 2, 3],
        genre_matrix=np.array([[1, 0], [1, 0], [0, 1]], dtype=np.float32),
        genre_names=["Action", "Drama"],
    )
    no_cf_recs = hyb_no_cf.recommend_detailed(user_id=1, top_k=2)
    assert len(no_cf_recs) == 2
    assert all(r["collaborative_score"] == 0.0 for r in no_cf_recs)
