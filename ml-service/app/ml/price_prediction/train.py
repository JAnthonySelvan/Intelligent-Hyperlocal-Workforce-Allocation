"""Baseline & XGBoost Regressor training pipeline for Model 4 (Price Prediction)."""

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
from sklearn.dummy import DummyRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, median_absolute_error, r2_score, root_mean_squared_error
from sklearn.pipeline import Pipeline
from xgboost import XGBRegressor

from app.ml.price_prediction.data_validation import validate_service_price_df
from app.ml.price_prediction.preprocessing import (
    CATEGORICAL_FEATURES,
    INPUT_FEATURES,
    NUMERIC_FEATURES,
    TARGET_COLUMN,
    build_preprocessor,
    extract_features_and_target,
    group_split_service_price,
)
from app.ml.price_prediction.pricing_rules import PricingAssumptions


def compute_sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def compute_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> dict[str, float]:
    return {
        "mae_inr": round(float(mean_absolute_error(y_true, y_pred)), 2),
        "rmse_inr": round(float(root_mean_squared_error(y_true, y_pred)), 2),
        "median_ae_inr": round(float(median_absolute_error(y_true, y_pred)), 2),
        "r2": round(float(r2_score(y_true, y_pred)), 4),
        "mean_actual_inr": round(float(np.mean(y_true)), 2),
        "mean_predicted_inr": round(float(np.mean(y_pred)), 2),
    }


def train_and_tune(
    raw_csv: Path = Path("datasets/raw/service_price_synthetic.csv"),
    processed_dir: Path = Path("datasets/processed"),
    artifacts_dir: Path = Path("models/price_prediction"),
    seed: int = 42,
    validation_report_path: Path | None = Path("datasets/reports/service_price_validation_report.md"),
) -> dict[str, Any]:
    df = pd.read_csv(raw_csv)
    val_res = validate_service_price_df(df, report_path=validation_report_path)
    if not val_res.is_valid:
        raise ValueError(f"Dataset validation failed: {val_res.errors}")

    train_df, val_df, test_df = group_split_service_price(
        df, group_col="booking_scenario_id", seed=seed, out_dir=processed_dir
    )

    X_train, y_train = extract_features_and_target(train_df)
    X_val, y_val = extract_features_and_target(val_df)

    # 1. Baseline models on validation
    dummy = DummyRegressor(strategy="mean").fit(X_train, y_train)
    dummy_val = compute_regression_metrics(y_val, dummy.predict(X_val))

    ridge_pipe = Pipeline([("preprocessor", build_preprocessor()), ("regressor", Ridge(alpha=1.0))])
    ridge_pipe.fit(X_train, y_train)
    ridge_val = compute_regression_metrics(y_val, ridge_pipe.predict(X_val))

    # 2. Fit preprocessor once on train to support XGBoost validation early stopping
    pre = build_preprocessor()
    X_train_t = pre.fit_transform(X_train)
    X_val_t = pre.transform(X_val)

    candidates = [
        {"n_estimators": 400, "max_depth": 4, "learning_rate": 0.05, "subsample": 0.85, "colsample_bytree": 0.85, "min_child_weight": 3, "reg_alpha": 0.1, "reg_lambda": 1.0},
        {"n_estimators": 500, "max_depth": 5, "learning_rate": 0.05, "subsample": 0.80, "colsample_bytree": 0.80, "min_child_weight": 2, "reg_alpha": 0.5, "reg_lambda": 1.5},
        {"n_estimators": 600, "max_depth": 6, "learning_rate": 0.05, "subsample": 0.80, "colsample_bytree": 0.80, "min_child_weight": 2, "reg_alpha": 0.5, "reg_lambda": 2.0},
        {"n_estimators": 700, "max_depth": 6, "learning_rate": 0.03, "subsample": 0.85, "colsample_bytree": 0.85, "min_child_weight": 1, "reg_alpha": 0.1, "reg_lambda": 1.0},
    ]

    tuning_history: list[dict[str, Any]] = []
    best_xgb: XGBRegressor | None = None
    best_params: dict[str, Any] = {}
    best_val_rmse = float("inf")

    for params in candidates:
        xgb = XGBRegressor(
            n_estimators=params["n_estimators"],
            max_depth=params["max_depth"],
            learning_rate=params["learning_rate"],
            subsample=params["subsample"],
            colsample_bytree=params["colsample_bytree"],
            min_child_weight=params["min_child_weight"],
            reg_alpha=params["reg_alpha"],
            reg_lambda=params["reg_lambda"],
            objective="reg:squarederror",
            early_stopping_rounds=30,
            eval_metric="rmse",
            random_state=seed,
            n_jobs=-1,
        )
        xgb.fit(X_train_t, y_train, eval_set=[(X_val_t, y_val)], verbose=False)
        val_pred = xgb.predict(X_val_t)
        m = compute_regression_metrics(y_val, val_pred)
        best_iter = int(getattr(xgb, "best_iteration", params["n_estimators"] - 1)) + 1
        tuning_history.append({"params": params, "best_iteration": best_iter, "validation_metrics": m})
        print(
            f"  XGB depth={params['max_depth']} lr={params['learning_rate']} trees={best_iter} -> "
            f"val_MAE={m['mae_inr']:.2f} val_RMSE={m['rmse_inr']:.2f} val_R2={m['r2']:.4f}"
        )
        if m["rmse_inr"] < best_val_rmse:
            best_val_rmse = m["rmse_inr"]
            best_xgb = xgb
            best_params = {**params, "effective_n_estimators": best_iter}

    assert best_xgb is not None
    # Remove early_stopping_rounds from inference-wrapped pipeline clone safety; pipeline uses fitted objects directly
    best_xgb.set_params(early_stopping_rounds=None)
    full_pipeline = Pipeline([("preprocessor", pre), ("regressor", best_xgb)])

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(full_pipeline, artifacts_dir / "xgboost_price_pipeline.joblib")

    transformed_names = [str(n) for n in pre.get_feature_names_out()]
    (artifacts_dir / "feature_names.json").write_text(
        json.dumps(
            {
                "raw_input_features": INPUT_FEATURES,
                "numeric_features": NUMERIC_FEATURES,
                "categorical_features": CATEGORICAL_FEATURES,
                "transformed_features": transformed_names,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    (artifacts_dir / "preprocessing_metadata.json").write_text(
        json.dumps(
            {
                "numeric_imputation": "median",
                "categorical_imputation": "most_frequent",
                "categorical_encoding": "OneHotEncoder(handle_unknown='ignore')",
                "excluded_columns": ["record_id", "booking_scenario_id", "data_source", "final_price"],
            },
            indent=2,
        ),
        encoding="utf-8",
    )

    assumptions = PricingAssumptions()
    best_val_metrics = next(
        t["validation_metrics"] for t in tuning_history if t["params"]["max_depth"] == best_params["max_depth"] and t["params"]["learning_rate"] == best_params["learning_rate"] and t["params"]["n_estimators"] == best_params["n_estimators"]
    )
    metadata = {
        "model_name": "Model 4: Service Price Prediction",
        "algorithm": "XGBRegressor",
        "model_version": "1.0.0",
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_type": "synthetic",
        "dataset_size": int(len(df)),
        "dataset_sha256": compute_sha256(raw_csv),
        "data_provenance": assumptions.data_source,
        "target_column": TARGET_COLUMN,
        "target_definition": assumptions.target_definition,
        "currency": assumptions.currency,
        "feature_list": INPUT_FEATURES,
        "split_strategy": "70/15/15 GroupShuffleSplit by booking_scenario_id (seed=42)",
        "split_counts": {
            "train": int(len(train_df)),
            "validation": int(len(val_df)),
            "test": int(len(test_df)),
        },
        "random_seed": seed,
        "hyperparameters": best_params,
        "baseline_validation_metrics": {
            "dummy_mean": dummy_val,
            "ridge_regression": ridge_val,
        },
        "validation_metrics": best_val_metrics,
        "tuning_history": tuning_history,
        "known_limitations": [
            "Trained on controlled synthetic pricing rules; does not reflect verified real-world market prices.",
            "Requires retraining on consent-based observed booking prices before production quotation use.",
        ],
    }
    (artifacts_dir / "model_metadata.json").write_text(
        json.dumps(metadata, indent=2), encoding="utf-8"
    )
    return metadata


def main() -> None:
    parser = argparse.ArgumentParser(description="Train Model 4 XGBoost Regressor.")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    meta = train_and_tune(seed=args.seed)
    print(f"Saved Model 4 artifacts -> models/price_prediction/ (val RMSE={meta['validation_metrics']['rmse_inr']:.2f} INR)")


if __name__ == "__main__":
    main()
