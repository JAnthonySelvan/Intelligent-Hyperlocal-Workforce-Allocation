"""Baseline & Random Forest training pipeline for Model 3 (Helper Suitability)."""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score, roc_auc_score
from sklearn.pipeline import Pipeline

from app.ml.helper_suitability.data_validation import validate_helper_suitability_df
from app.ml.helper_suitability.preprocessing import (
    INPUT_FEATURES,
    TARGET_COLUMN,
    build_preprocessor,
    extract_features_and_target,
    grouped_stratified_split,
)


def compute_file_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def simple_heuristic_predict(X: pd.DataFrame) -> np.ndarray:
    """Simple operational heuristic baseline (availability + skill + distance)."""
    return (
        (X["availability"].astype(int) == 1)
        & (X["skill_match"].astype(float) >= 0.50)
        & (X["distance_km"].astype(float) <= 15.0)
    ).astype(int).to_numpy()


def compute_binary_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_prob: np.ndarray | None = None,
) -> dict[str, Any]:
    metrics: dict[str, Any] = {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, pos_label=1, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, pos_label=1, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, pos_label=1, zero_division=0)), 4),
    }
    if y_prob is not None and len(np.unique(y_true)) > 1:
        metrics["roc_auc"] = round(float(roc_auc_score(y_true, y_prob)), 4)
    else:
        metrics["roc_auc"] = None
    return metrics


def train_and_tune(
    raw_csv: Path = Path("datasets/raw/helper_suitability_synthetic.csv"),
    processed_dir: Path = Path("datasets/processed"),
    artifacts_dir: Path = Path("models/helper_suitability"),
    seed: int = 42,
    validation_report_path: Path | None = Path("datasets/reports/helper_suitability_validation_report.md"),
) -> dict[str, Any]:
    df = pd.read_csv(raw_csv)
    val_res = validate_helper_suitability_df(df, report_path=validation_report_path)
    if not val_res.is_valid:
        raise ValueError(f"Dataset validation failed: {val_res.errors}")

    train_df, val_df, test_df = grouped_stratified_split(
        df, group_col="helper_id", seed=seed, out_dir=processed_dir
    )

    X_train, y_train = extract_features_and_target(train_df)
    X_val, y_val = extract_features_and_target(val_df)

    # 1. Baselines on validation
    dummy = DummyClassifier(strategy="most_frequent", random_state=seed)
    dummy.fit(X_train, y_train)
    dummy_val_pred = dummy.predict(X_val)
    dummy_val_prob = dummy.predict_proba(X_val)[:, 1]
    dummy_val_metrics = compute_binary_metrics(y_val, dummy_val_pred, dummy_val_prob)

    heur_val_pred = simple_heuristic_predict(X_val)
    heur_val_metrics = compute_binary_metrics(y_val, heur_val_pred, None)

    # 2. Validation-based hyperparameter tuning for Random Forest
    param_grid = [
        {"n_estimators": 200, "max_depth": 10, "min_samples_split": 6, "min_samples_leaf": 3},
        {"n_estimators": 300, "max_depth": None, "min_samples_split": 4, "min_samples_leaf": 2},
        {"n_estimators": 300, "max_depth": 14, "min_samples_split": 4, "min_samples_leaf": 2},
        {"n_estimators": 400, "max_depth": 18, "min_samples_split": 2, "min_samples_leaf": 1},
    ]

    tuning_history: list[dict[str, Any]] = []
    best_pipe: Pipeline | None = None
    best_params: dict[str, Any] = {}
    best_val_f1 = -1.0

    for params in param_grid:
        pipe = Pipeline(
            steps=[
                ("preprocessor", build_preprocessor()),
                (
                    "classifier",
                    RandomForestClassifier(
                        n_estimators=params["n_estimators"],
                        max_depth=params["max_depth"],
                        min_samples_split=params["min_samples_split"],
                        min_samples_leaf=params["min_samples_leaf"],
                        class_weight="balanced",
                        random_state=seed,
                        n_jobs=-1,
                    ),
                ),
            ]
        )
        pipe.fit(X_train, y_train)
        val_pred = pipe.predict(X_val)
        val_prob = pipe.predict_proba(X_val)[:, 1]
        m = compute_binary_metrics(y_val, val_pred, val_prob)
        tuning_history.append({"params": params, "validation_metrics": m})
        print(
            f"  RF {params} -> val_acc={m['accuracy']:.4f} val_f1={m['f1']:.4f} val_auc={m['roc_auc']}"
        )
        if m["f1"] > best_val_f1:
            best_val_f1 = m["f1"]
            best_pipe = pipe
            best_params = params

    assert best_pipe is not None

    # Extract transformed feature names
    pre = best_pipe.named_steps["preprocessor"]
    transformed_feature_names = [str(f) for f in pre.get_feature_names_out()]

    # Save artifacts
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    pipe_path = artifacts_dir / "helper_suitability_pipeline.joblib"
    joblib.dump(best_pipe, pipe_path)

    (artifacts_dir / "feature_names.json").write_text(
        json.dumps(
            {
                "raw_input_features": INPUT_FEATURES,
                "transformed_features": transformed_feature_names,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (artifacts_dir / "class_names.json").write_text(
        json.dumps({"0": "Unsuitable", "1": "Suitable"}, indent=2),
        encoding="utf-8",
    )

    dataset_hash = compute_file_sha256(raw_csv)
    best_val_metrics = next(
        t["validation_metrics"] for t in tuning_history if t["params"] == best_params
    )

    metadata = {
        "model_name": "Model 3: Helper Suitability Prediction",
        "algorithm": "RandomForestClassifier",
        "model_version": "1.0.0",
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_type": "synthetic",
        "dataset_size": int(len(df)),
        "dataset_sha256": dataset_hash,
        "input_features": INPUT_FEATURES,
        "target_column": TARGET_COLUMN,
        "split_strategy": "70/15/15 grouped by helper_id (seed=42)",
        "split_counts": {
            "train": int(len(train_df)),
            "validation": int(len(val_df)),
            "test": int(len(test_df)),
        },
        "random_seed": seed,
        "hyperparameters": {
            **best_params,
            "class_weight": "balanced",
        },
        "baseline_validation_metrics": {
            "dummy_most_frequent": dummy_val_metrics,
            "simple_heuristic": heur_val_metrics,
        },
        "validation_metrics": best_val_metrics,
        "tuning_history": tuning_history,
        "known_limitations": [
            "Trained on synthetic rule-generated data; not validated on real-world worker assignments.",
            "Tree models can closely approximate predefined labeling rules, inflating offline metrics.",
            "Requires consent-based historical application outcomes before production deployment.",
        ],
    }
    (artifacts_dir / "model_metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description="Train Model 3 Random Forest.")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    meta = train_and_tune(seed=args.seed)
    print(f"Saved Model 3 artifacts -> models/helper_suitability/ (val F1={meta['validation_metrics']['f1']:.4f})")


if __name__ == "__main__":
    main()
