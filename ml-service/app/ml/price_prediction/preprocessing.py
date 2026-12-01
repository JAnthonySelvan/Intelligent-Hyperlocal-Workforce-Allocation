"""Preprocessing & scenario-grouped splitting for Model 4 (Service Price Prediction)."""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder

NUMERIC_FEATURES = [
    "expected_duration_hours",
    "distance_km",
    "number_of_workers",
    "worker_experience_years",
    "material_required",
]

CATEGORICAL_FEATURES = [
    "workflow_type",
    "service_category",
    "task_complexity",
    "urgency",
    "demand_level",
    "time_of_day",
    "day_type",
    "location_zone",
]

INPUT_FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
EXCLUDED_COLUMNS = ["record_id", "booking_scenario_id", "data_source", "final_price"]
TARGET_COLUMN = "final_price"


def build_preprocessor() -> ColumnTransformer:
    """Create a ColumnTransformer for numerical & categorical price features."""
    num_pipe = Pipeline(steps=[("imputer", SimpleImputer(strategy="median"))])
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
    """Return pre-task input features and continuous INR target."""
    X = df[INPUT_FEATURES].copy()
    y = df[TARGET_COLUMN].astype(float).to_numpy()
    return X, y


def group_split_service_price(
    df: pd.DataFrame,
    group_col: str = "booking_scenario_id",
    seed: int = 42,
    out_dir: Path | None = Path("datasets/processed"),
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Split 70/15/15 grouped by booking_scenario_id via GroupShuffleSplit."""
    gss1 = GroupShuffleSplit(n_splits=1, test_size=0.30, random_state=seed)
    train_idx, temp_idx = next(gss1.split(df, groups=df[group_col]))
    train_df = df.iloc[train_idx].reset_index(drop=True)
    temp_df = df.iloc[temp_idx].reset_index(drop=True)

    gss2 = GroupShuffleSplit(n_splits=1, test_size=0.50, random_state=seed)
    val_idx, test_idx = next(gss2.split(temp_df, groups=temp_df[group_col]))
    val_df = temp_df.iloc[val_idx].reset_index(drop=True)
    test_df = temp_df.iloc[test_idx].reset_index(drop=True)

    if out_dir is not None:
        out_dir.mkdir(parents=True, exist_ok=True)
        train_df.to_csv(out_dir / "service_price_train.csv", index=False)
        val_df.to_csv(out_dir / "service_price_validation.csv", index=False)
        test_df.to_csv(out_dir / "service_price_test.csv", index=False)

    return train_df, val_df, test_df
