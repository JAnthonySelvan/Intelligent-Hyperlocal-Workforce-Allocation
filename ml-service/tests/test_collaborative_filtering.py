"""Unit tests for Collaborative Filtering (User-Based & Item-Based)."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ML_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(ML_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_SERVICE_ROOT))

from src.recommendation.collaborative_filtering import CollaborativeFilteringRecommender


def _sample_ratings() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "user_id": [1, 1, 1, 2, 2, 2, 2, 3, 3, 3],
            "item_id": [101, 102, 103, 101, 102, 103, 104, 101, 102, 105],
            "rating": [5, 4, 2, 5, 4, 2, 5, 2, 1, 5],
        }
    )


def test_user_based_cf_recommends_unseen_similar_user_item() -> None:
    df = _sample_ratings()
    cf = CollaborativeFilteringRecommender(mode="user_based", k_neighbors=5, shrinkage=1.0).fit(
        df, all_item_ids=[101, 102, 103, 104, 105]
    )
    recs = cf.recommend(user_id=1, top_k=2, exclude_seen=True)
    rec_ids = [iid for iid, _ in recs]
    assert all(iid not in {101, 102, 103} for iid in rec_ids)
    assert rec_ids[0] == 104


def test_item_based_cf_excludes_seen_and_handles_unknown_user() -> None:
    df = _sample_ratings()
    cf = CollaborativeFilteringRecommender(mode="item_based", k_neighbors=5, shrinkage=1.0).fit(
        df, all_item_ids=[101, 102, 103, 104, 105]
    )
    recs = cf.recommend(user_id=1, top_k=3, exclude_seen=True)
    assert all(iid not in {101, 102, 103} for iid, _ in recs)
    assert cf.recommend(user_id=99999, top_k=3) == []
