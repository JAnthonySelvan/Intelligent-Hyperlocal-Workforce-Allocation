"""Popularity-Based Recommendation Baseline (training data only)."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


@dataclass
class PopularityRecommender:
    """Bayesian-damped popularity recommender fit strictly on training ratings."""

    damping_m: float = 10.0

    def fit(self, train_ratings: pd.DataFrame, all_item_ids: list[int] | None = None) -> "PopularityRecommender":
        if all_item_ids is None:
            all_item_ids = sorted(train_ratings["item_id"].unique().tolist())

        self.item_ids_ = np.array(all_item_ids, dtype=int)
        self.item_id_to_idx_ = {int(iid): idx for idx, iid in enumerate(self.item_ids_)}

        global_mean = float(train_ratings["rating"].mean()) if len(train_ratings) > 0 else 3.0
        stats = train_ratings.groupby("item_id")["rating"].agg(["count", "mean"])

        raw_scores = np.full(len(self.item_ids_), global_mean, dtype=np.float32)
        counts = np.zeros(len(self.item_ids_), dtype=np.float32)

        for iid, row in stats.iterrows():
            idx = self.item_id_to_idx_.get(int(iid))
            if idx is not None:
                c = float(row["count"])
                m_r = float(row["mean"])
                counts[idx] = c
                # Weighted rating * log1p(count) to reward both quality and popularity
                weighted = (c / (c + self.damping_m)) * m_r + (self.damping_m / (c + self.damping_m)) * global_mean
                raw_scores[idx] = weighted * np.log1p(c)

        max_s = float(raw_scores.max()) if raw_scores.size else 1.0
        min_s = float(raw_scores.min()) if raw_scores.size else 0.0
        denom = max(max_s - min_s, 1e-8)
        self.scores_ = ((raw_scores - min_s) / denom).astype(np.float32)
        self.item_counts_ = counts

        self.user_seen_: dict[int, set[int]] = {}
        for uid, grp in train_ratings.groupby("user_id"):
            self.user_seen_[int(uid)] = set(int(x) for x in grp["item_id"].tolist())
        return self

    def score_all_items(self) -> np.ndarray:
        return self.scores_.copy()

    def recommend(self, user_id: int | None, top_k: int = 10) -> list[tuple[int, float]]:
        seen = self.user_seen_.get(int(user_id), set()) if user_id is not None else set()
        scores = self.scores_.copy()
        for iid in seen:
            idx = self.item_id_to_idx_.get(iid)
            if idx is not None:
                scores[idx] = -np.inf

        valid_mask = np.isfinite(scores)
        valid_indices = np.where(valid_mask)[0]
        if len(valid_indices) == 0:
            return []
        order = valid_indices[np.argsort(-scores[valid_indices])[:top_k]]
        return [(int(self.item_ids_[i]), float(scores[i])) for i in order]
