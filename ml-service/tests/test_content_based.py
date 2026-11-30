"""Unit tests for Content-Based Filtering."""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ML_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(ML_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_SERVICE_ROOT))

from src.recommendation.content_based import ContentBasedRecommender


def test_content_based_prefers_matching_genres_and_excludes_seen() -> None:
    ratings = pd.DataFrame(
        {
            "user_id": [1, 1, 1],
            "item_id": [10, 20, 30],
            "rating": [5, 4, 1],
        }
    )
    item_ids = [10, 20, 30, 40, 50]
    genres = ["Action", "Comedy", "Drama"]
    genre_matrix = np.array(
        [
            [1, 0, 0],  # 10: Action (liked)
            [1, 0, 0],  # 20: Action (liked)
            [0, 1, 0],  # 30: Comedy (disliked)
            [1, 0, 0],  # 40: Action (unseen -> should rank #1)
            [0, 0, 1],  # 50: Drama (unseen)
        ],
        dtype=np.float32,
    )

    model = ContentBasedRecommender(positive_threshold=4.0).fit(
        ratings, item_ids, genre_matrix, genres
    )
    recs = model.recommend(user_id=1, top_k=2, exclude_seen=True)
    rec_ids = [iid for iid, _ in recs]

    assert 10 not in rec_ids and 20 not in rec_ids and 30 not in rec_ids
    assert rec_ids[0] == 40
    assert model.get_matching_genres(1, 40) == ["Action"]


def test_content_based_explicit_genres_for_cold_start() -> None:
    ratings = pd.DataFrame({"user_id": [1], "item_id": [10], "rating": [5]})
    item_ids = [10, 20]
    genres = ["Action", "Comedy"]
    genre_matrix = np.array([[1, 0], [0, 1]], dtype=np.float32)

    model = ContentBasedRecommender().fit(ratings, item_ids, genre_matrix, genres)
    scores = model.score_explicit_genres(["Comedy"])
    assert scores[1] > scores[0]
