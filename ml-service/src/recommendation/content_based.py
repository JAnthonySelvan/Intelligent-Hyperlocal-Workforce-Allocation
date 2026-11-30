"""Content-Based Filtering using multi-hot genre vectors and cosine similarity."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.preprocessing import normalize


@dataclass
class ContentBasedRecommender:
    """Content-based recommender using genre vectors and user preference profiles."""

    positive_threshold: float = 4.0

    def fit(
        self,
        train_ratings: pd.DataFrame,
        item_ids: list[int],
        genre_matrix: np.ndarray,
        genre_names: list[str],
    ) -> "ContentBasedRecommender":
        self.item_ids_ = np.array(item_ids, dtype=int)
        self.item_id_to_idx_ = {int(iid): idx for idx, iid in enumerate(self.item_ids_)}
        self.genre_names_ = list(genre_names)
        self.raw_genre_matrix_ = genre_matrix.astype(np.float32)
        self.norm_item_matrix_ = normalize(self.raw_genre_matrix_, norm="l2", axis=1)

        self.user_profiles_: dict[int, np.ndarray] = {}
        self.user_seen_: dict[int, set[int]] = {}

        for uid, grp in train_ratings.groupby("user_id"):
            uid_int = int(uid)
            seen_items = set(int(x) for x in grp["item_id"].tolist())
            self.user_seen_[uid_int] = seen_items

            pos = grp[grp["rating"] >= self.positive_threshold]
            if len(pos) == 0:
                # Fallback to items >= user's mean rating if user never rated >= threshold
                user_mean = float(grp["rating"].mean())
                pos = grp[grp["rating"] >= user_mean]

            profile = np.zeros(len(self.genre_names_), dtype=np.float32)
            for _, row in pos.iterrows():
                idx = self.item_id_to_idx_.get(int(row["item_id"]))
                if idx is not None:
                    weight = max(1.0, float(row["rating"]) - self.positive_threshold + 1.0)
                    profile += weight * self.norm_item_matrix_[idx]

            norm_val = float(np.linalg.norm(profile))
            if norm_val > 0:
                profile = profile / norm_val
            self.user_profiles_[uid_int] = profile

        return self

    def score_all_items(self, user_id: int) -> np.ndarray:
        profile = self.user_profiles_.get(int(user_id))
        if profile is None or np.linalg.norm(profile) == 0:
            return np.zeros(len(self.item_ids_), dtype=np.float32)
        scores = self.norm_item_matrix_ @ profile
        return np.clip(scores, 0.0, 1.0).astype(np.float32)

    def score_explicit_genres(self, preferred_genres: list[str]) -> np.ndarray:
        profile = np.zeros(len(self.genre_names_), dtype=np.float32)
        lower_map = {g.lower(): i for i, g in enumerate(self.genre_names_)}
        for g in preferred_genres:
            idx = lower_map.get(g.strip().lower())
            if idx is not None:
                profile[idx] = 1.0
        norm_val = float(np.linalg.norm(profile))
        if norm_val == 0:
            return np.zeros(len(self.item_ids_), dtype=np.float32)
        profile /= norm_val
        return np.clip(self.norm_item_matrix_ @ profile, 0.0, 1.0).astype(np.float32)

    def get_matching_genres(self, user_id: int, item_id: int, top_n: int = 3) -> list[str]:
        profile = self.user_profiles_.get(int(user_id))
        idx = self.item_id_to_idx_.get(int(item_id))
        if profile is None or idx is None:
            return []
        item_vec = self.raw_genre_matrix_[idx]
        contributions = profile * item_vec
        matched = [
            (self.genre_names_[i], float(contributions[i]))
            for i in range(len(self.genre_names_))
            if item_vec[i] > 0 and contributions[i] > 0
        ]
        matched.sort(key=lambda x: x[1], reverse=True)
        return [g for g, _ in matched[:top_n]]

    def recommend(
        self,
        user_id: int,
        top_k: int = 10,
        exclude_seen: bool = True,
    ) -> list[tuple[int, float]]:
        scores = self.score_all_items(user_id)
        if exclude_seen:
            for iid in self.user_seen_.get(int(user_id), set()):
                idx = self.item_id_to_idx_.get(iid)
                if idx is not None:
                    scores[idx] = -np.inf

        valid_indices = np.where(np.isfinite(scores))[0]
        if len(valid_indices) == 0:
            return []
        order = valid_indices[np.argsort(-scores[valid_indices])[:top_k]]
        return [(int(self.item_ids_[i]), float(scores[i])) for i in order]
