"""Preprocessing and leakage-free grouped splitting for Model 3."""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

NUMERIC_FEATURES = [
    "skill_match",
    "distance_km",
    "availability",
    "experience_years",
    "rating",
    "completed_jobs",
    "cancellation_rate",
    "response_time_minutes",
    "reliability_score",
    "current_workload",
]

CATEGORICAL_FEATURES = ["required_skill"]
INPUT_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
EXCLUDED_COLUMNS = ["record_id", "task_id", "helper_id", "helper_skills", "label_source", "suitability_label"]
TARGET_COLUMN = "suitability_label"


def build_preprocessor() -> ColumnTransformer:
    """Create a scikit-learn ColumnTransformer for numerical & categorical features."""
    num_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
        ]
    )
    cat_pipe = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=False)),
        ]
    )
    return ColumnTransformer(
        transformers=[
            ("num", num_pipe, NUMERIC_FEATURES),
            ("cat", cat_pipe, CATEGORICAL_FEATURES),
        ],
        remainder="drop",
    )


def extract_features_and_target(df: pd.DataFrame) -> Tuple[pd.DataFrame, np.ndarray]:
    """Select only allowed pre-task input features and binary target."""
    X = df[INPUT_FEATURES].copy()
    y = df[TARGET_COLUMN].astype(int).to_numpy()
    return X, y


def grouped_stratified_split(
    df: pd.DataFrame,
    group_col: str = "helper_id",
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42,
    out_dir: Path | None = Path("datasets/processed"),
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split dataset 70/15/15 grouped by helper_id to prevent helper-level leakage."""
    assert abs((train_ratio + val_ratio + test_ratio) - 1.0) < 1e-6
    rng = np.random.default_rng(seed)

    groups = list(df.groupby(group_col))
    rng.shuffle(groups)
    # Sort largest groups first for balanced greedy assignment
    groups.sort(key=lambda g: len(g[1]), reverse=True)

    total_n = len(df)
    total_pos = int(df[TARGET_COLUMN].sum())
    targets_n = {"train": train_ratio * total_n, "val": val_ratio * total_n, "test": test_ratio * total_n}
    targets_pos = {"train": train_ratio * total_pos, "val": val_ratio * total_pos, "test": test_ratio * total_pos}

    buckets: dict[str, list[pd.DataFrame]] = {"train": [], "val": [], "test": []}
    counts_n = {"train": 0, "val": 0, "test": 0}
    counts_pos = {"train": 0, "val": 0, "test": 0}

    for _, grp_df in groups:
        g_n = len(grp_df)
        g_pos = int(grp_df[TARGET_COLUMN].sum())
        best_split = min(
            ("train", "val", "test"),
            key=lambda s: (
                ((counts_n[s] + g_n) / max(targets_n[s], 1.0))
                + 0.5 * ((counts_pos[s] + g_pos) / max(targets_pos[s], 1.0))
            ),
        )
        buckets[best_split].append(grp_df)
        counts_n[best_split] += g_n
        counts_pos[best_split] += g_pos

    train_df = pd.concat(buckets["train"], ignore_index=True)
    val_df = pd.concat(buckets["val"], ignore_index=True)
    test_df = pd.concat(buckets["test"], ignore_index=True)

    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        train_df.to_csv(out_dir / "helper_suitability_train.csv", index=False)
        val_df.to_csv(out_dir / "helper_suitability_validation.csv", index=False)
        test_df.to_csv(out_dir / "helper_suitability_test.csv", index=False)

    return train_df, val_df, test_df
