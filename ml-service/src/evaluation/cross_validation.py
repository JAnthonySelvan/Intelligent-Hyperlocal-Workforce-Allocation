"""Hyperparameter validation & 5-fold cross-validation for MovieLens 100K."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from src.evaluation.recommendation_metrics import evaluate_recommendations
from src.preprocessing.recommendation_preprocessing import load_ratings
from src.recommendation.collaborative_filtering import CollaborativeFilteringRecommender
from src.recommendation.content_based import ContentBasedRecommender
from src.recommendation.hybrid_recommender import HybridRecommender
from src.recommendation.popularity_baseline import PopularityRecommender


def make_internal_validation_split(
    train_df: pd.DataFrame,
    val_ratio: float = 0.15,
    seed: int = 42,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Carve an internal validation split from training data only (per user)."""
    rng = np.random.default_rng(seed)
    tr_parts: list[pd.DataFrame] = []
    va_parts: list[pd.DataFrame] = []
    for _, grp in train_df.groupby("user_id"):
        idx = grp.index.to_numpy(copy=True)
        rng.shuffle(idx)
        n_val = max(1, int(round(len(idx) * val_ratio)))
        va_parts.append(train_df.loc[idx[:n_val]])
        tr_parts.append(train_df.loc[idx[n_val:]])
    return pd.concat(tr_parts, ignore_index=True), pd.concat(va_parts, ignore_index=True)


def tune_hyperparameters_on_validation(
    base_train_df: pd.DataFrame,
    item_ids: list[int],
    genre_matrix: np.ndarray,
    genre_names: list[str],
    item_titles: dict[int, str],
    alphas: list[float] = [0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8],
    seed: int = 42,
) -> dict[str, Any]:
    """Select CF mode and hybrid alpha strictly on an internal validation split."""
    inner_train, inner_val = make_internal_validation_split(base_train_df, val_ratio=0.15, seed=seed)
    val_users = sorted(inner_val["user_id"].unique().tolist())

    # Compare user-based vs item-based CF on internal validation
    cf_comparison: dict[str, dict[str, Any]] = {}
    for mode in ("item_based", "user_based"):
        cf = CollaborativeFilteringRecommender(mode=mode, k_neighbors=30).fit(
            inner_train, all_item_ids=item_ids
        )
        recs = {uid: [iid for iid, _ in cf.recommend(uid, top_k=10)] for uid in val_users}
        cf_comparison[mode] = evaluate_recommendations(
            recs, inner_val, catalog_size=len(item_ids), relevance_threshold=4.0
        )

    best_cf_mode = max(
        cf_comparison.keys(),
        key=lambda m: (cf_comparison[m]["ndcg@10"], cf_comparison[m]["precision@10"]),
    )

    # Tune alpha on internal validation
    alpha_results: list[dict[str, Any]] = []
    for alpha in alphas:
        hyb = HybridRecommender(
            alpha=alpha,
            positive_threshold=4.0,
            cf_mode=best_cf_mode,
            k_neighbors=30,
        ).fit(inner_train, item_ids, genre_matrix, genre_names, item_titles=item_titles)
        recs = {uid: [iid for iid, _ in hyb.recommend(uid, top_k=10)] for uid in val_users}
        metrics = evaluate_recommendations(
            recs, inner_val, catalog_size=len(item_ids), relevance_threshold=4.0
        )
        alpha_results.append({"alpha": alpha, **metrics})

    best_entry = max(alpha_results, key=lambda r: (r["ndcg@10"], r["precision@10"]))
    return {
        "cf_mode_validation": cf_comparison,
        "selected_cf_mode": best_cf_mode,
        "alpha_validation_sweep": alpha_results,
        "selected_alpha": float(best_entry["alpha"]),
    }


def run_five_fold_evaluation(
    raw_dir: Path,
    item_ids: list[int],
    genre_matrix: np.ndarray,
    genre_names: list[str],
    item_titles: dict[int, str],
    selected_alpha: float,
    selected_cf_mode: str,
) -> dict[str, Any]:
    """Run strict 5-fold evaluation across u1..u5 official splits."""
    per_fold: list[dict[str, Any]] = []
    model_names = [
        "Popularity",
        "Content-Based",
        "User-Based CF",
        "Item-Based CF",
        "Hybrid",
    ]
    agg: dict[str, list[dict[str, Any]]] = {name: [] for name in model_names}

    for fold in range(1, 6):
        train_df = load_ratings(raw_dir / f"u{fold}.base")
        test_df = load_ratings(raw_dir / f"u{fold}.test")
        test_users = sorted(test_df["user_id"].unique().tolist())

        pop = PopularityRecommender().fit(train_df, all_item_ids=item_ids)
        cb = ContentBasedRecommender(positive_threshold=4.0).fit(
            train_df, item_ids, genre_matrix, genre_names
        )
        ucf = CollaborativeFilteringRecommender(mode="user_based", k_neighbors=30).fit(
            train_df, all_item_ids=item_ids
        )
        icf = CollaborativeFilteringRecommender(mode="item_based", k_neighbors=30).fit(
            train_df, all_item_ids=item_ids
        )
        hyb = HybridRecommender(
            alpha=selected_alpha,
            positive_threshold=4.0,
            cf_mode=selected_cf_mode,
            k_neighbors=30,
        ).fit(train_df, item_ids, genre_matrix, genre_names, item_titles=item_titles)

        models = {
            "Popularity": pop,
            "Content-Based": cb,
            "User-Based CF": ucf,
            "Item-Based CF": icf,
            "Hybrid": hyb,
        }

        fold_metrics: dict[str, Any] = {"fold": f"u{fold}"}
        for name, mdl in models.items():
            recs = {uid: [iid for iid, _ in mdl.recommend(uid, top_k=10)] for uid in test_users}
            m = evaluate_recommendations(
                recs, test_df, catalog_size=len(item_ids), relevance_threshold=4.0
            )
            fold_metrics[name] = m
            agg[name].append(m)

        per_fold.append(fold_metrics)
        print(
            f"  Fold u{fold} | "
            f"Pop NDCG@10={fold_metrics['Popularity']['ndcg@10']:.4f} | "
            f"CB NDCG@10={fold_metrics['Content-Based']['ndcg@10']:.4f} | "
            f"ICF NDCG@10={fold_metrics['Item-Based CF']['ndcg@10']:.4f} | "
            f"Hyb NDCG@10={fold_metrics['Hybrid']['ndcg@10']:.4f}"
        )

    summary: dict[str, dict[str, float]] = {}
    metric_keys = [
        "precision@5",
        "recall@5",
        "ndcg@5",
        "precision@10",
        "recall@10",
        "ndcg@10",
        "coverage",
        "evaluated_users",
        "avg_recommendation_list_length",
        "total_recommendations_generated",
    ]
    for name, fold_list in agg.items():
        summary[name] = {
            k: round(float(np.mean([f[k] for f in fold_list])), 4) for k in metric_keys
        }
        summary[name]["ndcg@10_std"] = round(float(np.std([f["ndcg@10"] for f in fold_list])), 4)

    return {
        "per_fold": per_fold,
        "five_fold_mean": summary,
    }
