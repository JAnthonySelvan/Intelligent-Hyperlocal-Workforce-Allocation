"""Evaluation on validation and untouched test splits for Model 4."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import pandas as pd
from sklearn.dummy import DummyRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline

from app.ml.price_prediction.preprocessing import build_preprocessor, extract_features_and_target
from app.ml.price_prediction.train import compute_regression_metrics


def evaluate_model4(
    processed_dir: Path = Path("datasets/processed"),
    artifacts_dir: Path = Path("models/price_prediction"),
    reports_dir: Path = Path("datasets/reports"),
) -> dict[str, Any]:
    train_df = pd.read_csv(processed_dir / "service_price_train.csv")
    val_df = pd.read_csv(processed_dir / "service_price_validation.csv")
    test_df = pd.read_csv(processed_dir / "service_price_test.csv")

    X_train, y_train = extract_features_and_target(train_df)
    X_val, y_val = extract_features_and_target(val_df)
    X_test, y_test = extract_features_and_target(test_df)

    pipe = joblib.load(artifacts_dir / "xgboost_price_pipeline.joblib")

    # Baselines
    dummy = DummyRegressor(strategy="mean").fit(X_train, y_train)
    dummy_test = compute_regression_metrics(y_test, dummy.predict(X_test))

    ridge = Pipeline([("preprocessor", build_preprocessor()), ("regressor", Ridge(alpha=1.0))])
    ridge.fit(X_train, y_train)
    ridge_test = compute_regression_metrics(y_test, ridge.predict(X_test))

    xgb_val_pred = pipe.predict(X_val)
    xgb_val = compute_regression_metrics(y_val, xgb_val_pred)

    xgb_test_pred = pipe.predict(X_test)
    xgb_test = compute_regression_metrics(y_test, xgb_test_pred)

    # Subgroup metrics on test
    test_eval = test_df.copy()
    test_eval["predicted_price"] = xgb_test_pred
    test_eval["abs_error"] = (test_eval["final_price"] - test_eval["predicted_price"]).abs()
    test_eval["signed_error"] = test_eval["predicted_price"] - test_eval["final_price"]

    def group_stats(col: str) -> dict[str, dict[str, float]]:
        out: dict[str, dict[str, float]] = {}
        for k, grp in test_eval.groupby(col):
            m = compute_regression_metrics(grp["final_price"].to_numpy(), grp["predicted_price"].to_numpy())
            m["count"] = int(len(grp))
            out[str(k)] = m
        return out

    by_category = group_stats("service_category")
    by_workflow = group_stats("workflow_type")
    by_urgency = group_stats("urgency")
    by_zone = group_stats("location_zone")

    reports_dir.mkdir(parents=True, exist_ok=True)
    results = {
        "currency": "INR",
        "split_sizes": {"train": len(train_df), "validation": len(val_df), "test": len(test_df)},
        "baselines_test": {"dummy_mean": dummy_test, "ridge_regression": ridge_test},
        "xgboost_validation": xgb_val,
        "xgboost_test": xgb_test,
        "test_by_workflow": by_workflow,
        "test_by_category": by_category,
        "test_by_urgency": by_urgency,
        "test_by_location_zone": by_zone,
    }
    (reports_dir / "service_price_metrics.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )

    meta_path = artifacts_dir / "model_metadata.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["test_metrics"] = xgb_test
        meta["baselines_test"] = results["baselines_test"]
        meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    lines = [
        "# Service Price Prediction Evaluation Report (Model 4)",
        "",
        "> **Preliminary Synthetic-Data Implementation**: All metrics below were measured on synthetic pricing data and do **not** represent verified real-world market pricing accuracy.",
        "",
        "## 1. Split Summary",
        f"- **Train**: {len(train_df):,} records",
        f"- **Validation**: {len(val_df):,} records",
        f"- **Test (Untouched until final evaluation)**: {len(test_df):,} records",
        "",
        "## 2. Baseline vs. XGBoost Regressor (Test Set, INR)",
        "| Model | MAE (INR) | RMSE (INR) | Median AE (INR) | R² |",
        "|---|---:|---:|---:|---:|",
        f"| Dummy (Mean) | {dummy_test['mae_inr']:.2f} | {dummy_test['rmse_inr']:.2f} | {dummy_test['median_ae_inr']:.2f} | {dummy_test['r2']:.4f} |",
        f"| Ridge Regression | {ridge_test['mae_inr']:.2f} | {ridge_test['rmse_inr']:.2f} | {ridge_test['median_ae_inr']:.2f} | {ridge_test['r2']:.4f} |",
        f"| **XGBoost (Validation)** | {xgb_val['mae_inr']:.2f} | {xgb_val['rmse_inr']:.2f} | {xgb_val['median_ae_inr']:.2f} | {xgb_val['r2']:.4f} |",
        f"| **XGBoost (Test)** | **{xgb_test['mae_inr']:.2f}** | **{xgb_test['rmse_inr']:.2f}** | **{xgb_test['median_ae_inr']:.2f}** | **{xgb_test['r2']:.4f}** |",
        "",
        "## 3. Metric Interpretation",
        f"- **MAE ({xgb_test['mae_inr']:.2f} INR)**: Average absolute difference between predicted and synthetic target price.",
        f"- **RMSE ({xgb_test['rmse_inr']:.2f} INR)**: Penalizes large errors more heavily; higher than MAE due to high-price multi-worker/long-duration tasks.",
        f"- **R² ({xgb_test['r2']:.4f})**: Proportion of target variance explained relative to the mean baseline.",
        f"- **Mean Actual vs. Mean Predicted**: {xgb_test['mean_actual_inr']:.2f} INR vs. {xgb_test['mean_predicted_inr']:.2f} INR.",
        "",
        "## 4. Test Performance by Workflow",
        "| Workflow | Count | MAE (INR) | RMSE (INR) | R² |",
        "|---|---:|---:|---:|---:|",
    ]
    for wf, m in by_workflow.items():
        lines.append(f"| {wf} | {m['count']} | {m['mae_inr']:.2f} | {m['rmse_inr']:.2f} | {m['r2']:.4f} |")

    lines.extend(["", "## 5. Test Performance by Service Category", "| Category | Count | MAE (INR) | RMSE (INR) | R² |", "|---|---:|---:|---:|---:|"])
    for cat, m in sorted(by_category.items()):
        lines.append(f"| {cat} | {m['count']} | {m['mae_inr']:.2f} | {m['rmse_inr']:.2f} | {m['r2']:.4f} |")

    (reports_dir / "service_price_evaluation_report.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    return results


def main() -> None:
    res = evaluate_model4()
    print("Evaluation complete:")
    print(f"  Test XGBoost -> {res['xgboost_test']}")


if __name__ == "__main__":
    main()
