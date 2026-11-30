"""Collaborative Filtering (User-Based & Item-Based) using sparse matrices.

Missing ratings are never filled with zero and treated as dislikes; mean-centering
is applied strictly over observed ratings, and similarities are computed only
across observed interaction vectors.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd
from scipy.sparse import csr_matrix
from sklearn.metrics.pairwise import cosine_similarity


@dataclass
class CollaborativeFilteringRecommender:
    """Sparse User-Based or Item-Based Collaborative Filtering."""

    mode: Literal["item_based", "user_based"] = "item_based"
    k_neighbors: int = 30
    shrinkage: float = 3.0

    def fit(
        self,
        train_ratings: pd.DataFrame,
        all_item_ids: list[int] | None = None,
    ) -> "CollaborativeFilteringRecommender":
        if all_item_ids is None:
            all_item_ids = sorted(train_ratings["item_id"].unique().tolist())

        self.item_ids_ = np.array(all_item_ids, dtype=int)
        self.item_id_to_idx_ = {int(iid): idx for idx, iid in enumerate(self.item_ids_)}

        unique_users = sorted(train_ratings["user_id"].unique().tolist())
        self.user_ids_ = np.array(unique_users, dtype=int)
        self.user_id_to_idx_ = {int(uid): idx for idx, uid in enumerate(self.user_ids_)}

        n_users = len(self.user_ids_)
        n_items = len(self.item_ids_)

        self.global_mean_ = float(train_ratings["rating"].mean()) if len(train_ratings) > 0 else 3.0

        # Compute per-user observed mean
        user_means = train_ratings.groupby("user_id")["rating"].mean().to_dict()
        self.user_means_ = np.array(
            [float(user_means.get(int(uid), self.global_mean_)) for uid in self.user_ids_],
            dtype=np.float32,
        )

        rows: list[int] = []
        cols: list[int] = []
        raw_vals: list[float] = []
        centered_vals: list[float] = []

        self.user_seen_: dict[int, set[int]] = {}
        self.item_interaction_counts_ = np.zeros(n_items, dtype=np.int32)

        for row in train_ratings.itertuples(index=False):
            u_idx = self.user_id_to_idx_.get(int(row.user_id))
            i_idx = self.item_id_to_idx_.get(int(row.item_id))
            if u_idx is None or i_idx is None:
                continue
            r = float(row.rating)
            rows.append(u_idx)
            cols.append(i_idx)
            raw_vals.append(r)
            centered_vals.append(r - float(self.user_means_[u_idx]))
            self.user_seen_.setdefault(int(row.user_id), set()).add(int(row.item_id))
            self.item_interaction_counts_[i_idx] += 1

        self.rating_matrix_ = csr_matrix(
            (raw_vals, (rows, cols)), shape=(n_users, n_items), dtype=np.float32
        )
        self.centered_matrix_ = csr_matrix(
            (centered_vals, (rows, cols)), shape=(n_users, n_items), dtype=np.float32
        )

        if self.mode == "item_based":
            # Item-item cosine similarity on mean-centered user vectors (adjusted cosine)
            sim = cosine_similarity(self.centered_matrix_.T, dense_output=False).tolil()
            sim.setdiag(0.0)
            self.item_sim_ = self._keep_top_k_per_row(sim.tocsr(), self.k_neighbors)
            self.user_sim_ = None
        else:
            sim = cosine_similarity(self.centered_matrix_, dense_output=False).tolil()
            sim.setdiag(0.0)
            self.user_sim_ = self._keep_top_k_per_row(sim.tocsr(), self.k_neighbors)
            self.item_sim_ = None

        return self

    @staticmethod
    def _keep_top_k_per_row(mat: csr_matrix, k: int) -> csr_matrix:
        """Retain only top-k positive similarities per row to keep matrix sparse."""
        mat = mat.tocsr()
        indptr = [0]
        indices: list[int] = []
        data: list[float] = []
        for r in range(mat.shape[0]):
            start, end = mat.indptr[r], mat.indptr[r + 1]
            row_idx = mat.indices[start:end]
            row_val = mat.data[start:end]
            pos_mask = row_val > 0
            row_idx = row_idx[pos_mask]
            row_val = row_val[pos_mask]
            if len(row_val) > k:
                top_pos = np.argpartition(-row_val, k)[:k]
                row_idx = row_idx[top_pos]
                row_val = row_val[top_pos]
            indices.extend(row_idx.tolist())
            data.extend(row_val.tolist())
            indptr.append(len(indices))
        return csr_matrix((data, indices, indptr), shape=mat.shape, dtype=np.float32)

    def score_all_items(self, user_id: int) -> tuple[np.ndarray, np.ndarray]:
        """Return (predicted_scores, neighbor_support_counts) for all items."""
        n_items = len(self.item_ids_)
        u_idx = self.user_id_to_idx_.get(int(user_id))
        if u_idx is None:
            return np.zeros(n_items, dtype=np.float32), np.zeros(n_items, dtype=np.int32)

        user_mean = float(self.user_means_[u_idx])

        if self.mode == "item_based":
            assert self.item_sim_ is not None
            user_centered = self.centered_matrix_[u_idx]  # 1 x n_items
            # Numerator: sum_j sim(i, j) * (r_uj - mean_u)
            numer = (self.item_sim_ @ user_centered.T).toarray().ravel()
            # Denominator: sum_j |sim(i, j)| over items rated by user
            rated_mask = (self.rating_matrix_[u_idx] > 0).astype(np.float32)
            denom = (self.item_sim_ @ rated_mask.T).toarray().ravel()
            # Support count per item
            support = (self.item_sim_.sign() @ rated_mask.T).toarray().ravel().astype(np.int32)
        else:
            assert self.user_sim_ is not None
            sim_row = self.user_sim_[u_idx]  # 1 x n_users
            numer = (sim_row @ self.centered_matrix_).toarray().ravel()
            rated_mat = (self.rating_matrix_ > 0).astype(np.float32)
            denom = (sim_row @ rated_mat).toarray().ravel()
            support = (sim_row.sign() @ rated_mat).toarray().ravel().astype(np.int32)

        preds = np.zeros(n_items, dtype=np.float32)
        has_support = denom > 1e-8
        # Confidence-damped rating prediction: mean_u + (numer / denom) * (support / (support + shrinkage))
        damping = np.where(
            has_support,
            support / (support + self.shrinkage),
            0.0,
        )
        preds[has_support] = user_mean + (numer[has_support] / denom[has_support]) * damping[has_support]
        preds = np.where(has_support, np.clip(preds, 1.0, 5.0), 0.0).astype(np.float32)
        return preds, support

    def recommend(
        self,
        user_id: int,
        top_k: int = 10,
        exclude_seen: bool = True,
    ) -> list[tuple[int, float]]:
        scores, _ = self.score_all_items(user_id)
        if exclude_seen:
            for iid in self.user_seen_.get(int(user_id), set()):
                idx = self.item_id_to_idx_.get(iid)
                if idx is not None:
                    scores[idx] = -np.inf

        valid_indices = np.where(np.isfinite(scores) & (scores > 0))[0]
        if len(valid_indices) == 0:
            return []
        order = valid_indices[np.argsort(-scores[valid_indices])[:top_k]]
        return [(int(self.item_ids_[i]), float(scores[i])) for i in order]
