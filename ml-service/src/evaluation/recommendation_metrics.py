"""Top-K Recommendation Evaluation Metrics (Precision@K, Recall@K, NDCG@K, Coverage)."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd


def precision_at_k(recommended: list[int], relevant: set[int], k: int) -> float:
    if k <= 0:
        return 0.0
    top_k = recommended[:k]
    if not top_k:
        return 0.0
    hits = sum(1 for item in top_k if item in relevant)
    return hits / float(k)


def recall_at_k(recommended: list[int], relevant: set[int], k: int) -> float:
    if not relevant:
        return 0.0
    top_k = recommended[:k]
    hits = sum(1 for item in top_k if item in relevant)
    return hits / float(len(relevant))


def ndcg_at_k(recommended: list[int], relevant: set[int], k: int) -> float:
    if not relevant or k <= 0:
        return 0.0
    top_k = recommended[:k]
    dcg = 0.0
    for rank, item in enumerate(top_k, start=1):
        if item in relevant:
            dcg += 1.0 / math.log2(rank + 1)
    ideal_hits = min(len(relevant), k)
    idcg = sum(1.0 / math.log2(rank + 1) for rank in range(1, ideal_hits + 1))
    return dcg / idcg if idcg > 0 else 0.0


def evaluate_recommendations(
    recommendations_by_user: dict[int, list[int]],
    test_ratings: pd.DataFrame,
    catalog_size: int,
    relevance_threshold: float = 4.0,
    k_values: tuple[int, ...] = (5, 10),
) -> dict[str, Any]:
    """Evaluate user-level Top-K recommendations against held-out test ratings.

    Users with zero relevant items (rating >= relevance_threshold) in the test
    fold are excluded from Precision/Recall/NDCG averaging and counted in
    ``skipped_users_no_relevant``.
    """
    relevant_by_user: dict[int, set[int]] = {}
    for uid, grp in test_ratings.groupby("user_id"):
        rel = set(int(x) for x in grp[grp["rating"] >= relevance_threshold]["item_id"].tolist())
        if rel:
            relevant_by_user[int(uid)] = rel

    all_test_users = int(test_ratings["user_id"].nunique())
    evaluated_users = 0
    skipped_users = 0
    total_recs = 0
    recommended_catalog: set[int] = set()
    list_lengths: list[int] = []

    metric_sums: dict[str, float] = {}
    for k in k_values:
        metric_sums[f"precision@{k}"] = 0.0
        metric_sums[f"recall@{k}"] = 0.0
        metric_sums[f"ndcg@{k}"] = 0.0

    for uid in sorted(test_ratings["user_id"].unique().tolist()):
        uid_int = int(uid)
        rel = relevant_by_user.get(uid_int)
        if not rel:
            skipped_users += 1
            continue

        recs = recommendations_by_user.get(uid_int, [])
        evaluated_users += 1
        list_lengths.append(len(recs))
        total_recs += len(recs)
        recommended_catalog.update(recs[: max(k_values)])

        for k in k_values:
            metric_sums[f"precision@{k}"] += precision_at_k(recs, rel, k)
            metric_sums[f"recall@{k}"] += recall_at_k(recs, rel, k)
            metric_sums[f"ndcg@{k}"] += ndcg_at_k(recs, rel, k)

    results: dict[str, Any] = {
        "total_test_users": all_test_users,
        "evaluated_users": evaluated_users,
        "skipped_users_no_relevant": skipped_users,
        "total_recommendations_generated": total_recs,
        "avg_recommendation_list_length": round(float(np.mean(list_lengths)), 2) if list_lengths else 0.0,
        "coverage": round(len(recommended_catalog) / max(catalog_size, 1), 4),
    }
    for key, val in metric_sums.items():
        results[key] = round(val / max(evaluated_users, 1), 4)
    return results
