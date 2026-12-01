"""Hybrid Recommendation Model combining Content-Based and Collaborative Filtering."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from src.recommendation.collaborative_filtering import CollaborativeFilteringRecommender
from src.recommendation.content_based import ContentBasedRecommender
from src.recommendation.popularity_baseline import PopularityRecommender
from src.recommendation.recommendation_explanation import build_recommendation_reason


def _min_max_normalize(scores: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """Calibrate scores to [0, 1] over eligible candidate items."""
    out = np.zeros_like(scores, dtype=np.float32)
    valid = scores[mask]
    if valid.size == 0:
        return out
    lo = float(valid.min())
    hi = float(valid.max())
    if hi - lo <= 1e-8:
        out[mask] = np.where(valid > 0, 1.0, 0.0)
        return out
    out[mask] = (valid - lo) / (hi - lo)
    return out


@dataclass
class HybridRecommender:
    """Weighted hybrid recommender with score calibration and cold-start handling."""

    alpha: float = 0.3
    positive_threshold: float = 4.0
    cf_mode: str = "item_based"
    k_neighbors: int = 30

    def fit(
        self,
        train_ratings: pd.DataFrame,
        item_ids: list[int],
        genre_matrix: np.ndarray,
        genre_names: list[str],
        item_titles: dict[int, str] | None = None,
    ) -> "HybridRecommender":
        self.item_ids_ = np.array(item_ids, dtype=int)
        self.item_id_to_idx_ = {int(iid): idx for idx, iid in enumerate(self.item_ids_)}
        self.item_titles_ = item_titles or {}

        self.content_model_ = ContentBasedRecommender(
            positive_threshold=self.positive_threshold
        ).fit(train_ratings, item_ids, genre_matrix, genre_names)

        self.collab_model_ = CollaborativeFilteringRecommender(
            mode=self.cf_mode,  # type: ignore[arg-type]
            k_neighbors=self.k_neighbors,
        ).fit(train_ratings, all_item_ids=item_ids)

        self.popularity_model_ = PopularityRecommender().fit(
            train_ratings, all_item_ids=item_ids
        )
        return self

    def validate_preferred_genres(
        self,
        preferred_genres: list[str] | None,
    ) -> tuple[list[str], list[str]]:
        """Validate requested genres against known catalog genres (case-insensitive)."""
        if not preferred_genres:
            return [], []
        canonical_map = {g.lower(): g for g in self.content_model_.genre_names_}
        valid: list[str] = []
        invalid: list[str] = []
        seen_valid: set[str] = set()
        for raw in preferred_genres:
            cleaned = str(raw).strip()
            if not cleaned:
                continue
            matched = canonical_map.get(cleaned.lower())
            if matched is not None:
                if matched not in seen_valid:
                    valid.append(matched)
                    seen_valid.add(matched)
            else:
                invalid.append(cleaned)
        return valid, invalid

    def recommend_detailed(
        self,
        user_id: int,
        top_k: int = 10,
        preferred_genres: list[str] | None = None,
        exclude_seen: bool = True,
    ) -> list[dict[str, Any]]:
        uid = int(user_id)
        seen = self.collab_model_.user_seen_.get(uid, set())
        is_cold_user = uid not in self.collab_model_.user_id_to_idx_ or len(seen) == 0
        valid_genres, _ = self.validate_preferred_genres(preferred_genres)

        candidate_mask = np.ones(len(self.item_ids_), dtype=bool)
        if exclude_seen and seen:
            for iid in seen:
                idx = self.item_id_to_idx_.get(iid)
                if idx is not None:
                    candidate_mask[idx] = False

        if is_cold_user:
            pop_scores = self.popularity_model_.score_all_items()
            if valid_genres:
                cb_scores = self.content_model_.score_explicit_genres(valid_genres)
                cb_norm = _min_max_normalize(cb_scores, candidate_mask)
                pop_norm = _min_max_normalize(pop_scores, candidate_mask)
                final_scores = 0.7 * cb_norm + 0.3 * pop_norm
                used_explicit = True
            else:
                cb_norm = np.zeros(len(self.item_ids_), dtype=np.float32)
                final_scores = _min_max_normalize(pop_scores, candidate_mask)
                used_explicit = False

            cand_idx = np.where(candidate_mask)[0]
            order = cand_idx[np.argsort(-final_scores[cand_idx])[:top_k]]
            valid_genre_set = {pg.lower() for pg in valid_genres}
            results: list[dict[str, Any]] = []
            for idx in order:
                iid = int(self.item_ids_[idx])
                is_cold_item = bool(self.collab_model_.item_interaction_counts_[idx] == 0)
                matched = []
                if valid_genres:
                    row_vec = self.content_model_.raw_genre_matrix_[idx]
                    matched = [
                        g
                        for g_idx, g in enumerate(self.content_model_.genre_names_)
                        if g.lower() in valid_genre_set and row_vec[g_idx] > 0
                    ]
                results.append(
                    {
                        "item_id": iid,
                        "item_title": self.item_titles_.get(iid, f"Item {iid}"),
                        "content_score": round(float(cb_norm[idx]), 4),
                        "collaborative_score": 0.0,
                        "hybrid_score": round(float(final_scores[idx]), 4),
                        "is_cold_start": is_cold_item,
                        "reason": build_recommendation_reason(
                            is_cold_start_user=True,
                            used_explicit_genres=used_explicit,
                            is_cold_start_item=is_cold_item,
                            content_score=float(cb_norm[idx]),
                            collaborative_score=0.0,
                            matching_genres=matched,
                            neighbor_support=0,
                        ),
                    }
                )
            return results

        cb_raw = self.content_model_.score_all_items(uid)
        cf_raw, cf_support = self.collab_model_.score_all_items(uid)

        cb_norm = _min_max_normalize(cb_raw, candidate_mask)
        # Normalize CF predictions strictly over items with actual neighbor support
        cf_supported_mask = candidate_mask & (cf_raw > 0) & (cf_support > 0)
        cf_norm = _min_max_normalize(cf_raw, cf_supported_mask)

        # For genuine cold-start items (0 platform interactions), shrink unknown CF signal
        # toward a neutral 0.5 prior scaled by content match rather than 1.0, so cold items
        # remain discoverable via content without outranking strongly supported warm items.
        cold_item_mask = self.collab_model_.item_interaction_counts_ == 0
        hybrid_scores = self.alpha * cb_norm + (1.0 - self.alpha) * cf_norm
        cold_item_scores = (self.alpha + (1.0 - self.alpha) * 0.5) * cb_norm
        hybrid_scores = np.where(cold_item_mask, cold_item_scores, hybrid_scores)

        cand_idx = np.where(candidate_mask)[0]
        order = cand_idx[np.argsort(-hybrid_scores[cand_idx])[:top_k]]

        results = []
        for idx in order:
            iid = int(self.item_ids_[idx])
            matched = self.content_model_.get_matching_genres(uid, iid)
            is_cold_item = bool(cold_item_mask[idx])
            results.append(
                {
                    "item_id": iid,
                    "item_title": self.item_titles_.get(iid, f"Item {iid}"),
                    "content_score": round(float(cb_norm[idx]), 4),
                    "collaborative_score": round(float(cf_norm[idx]), 4),
                    "hybrid_score": round(float(hybrid_scores[idx]), 4),
                    "is_cold_start": is_cold_item,
                    "reason": build_recommendation_reason(
                        is_cold_start_user=False,
                        used_explicit_genres=False,
                        is_cold_start_item=is_cold_item,
                        content_score=float(cb_norm[idx]),
                        collaborative_score=float(cf_norm[idx]),
                        matching_genres=matched,
                        neighbor_support=int(cf_support[idx]),
                    ),
                }
            )
        return results

    def recommend(self, user_id: int, top_k: int = 10) -> list[tuple[int, float]]:
        detailed = self.recommend_detailed(user_id=user_id, top_k=top_k)
        return [(r["item_id"], r["hybrid_score"]) for r in detailed]
