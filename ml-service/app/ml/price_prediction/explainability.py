"""Explainability & diagnostic visualizations for Model 4 (XGBoost)."""

from __future__ import annotations

from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance

from app.ml.price_prediction.preprocessing import extract_features_and_target


def generate_explainability(
    processed_dir: Path = Path("datasets/processed"),
    artifacts_dir: Path = Path("models/price_prediction"),
    reports_dir: Path = Path("datasets/reports"),
    seed: int = 42,
) -> pd.DataFrame:
    val_df = pd.read_csv(processed_dir / "service_price_validation.csv")
    test_df = pd.read_csv(processed_dir / "service_price_test.csv")
    X_val, y_val = extract_features_and_target(val_df)
    X_test, y_test = extract_features_and_target(test_df)

    pipe = joblib.load(artifacts_dir / "xgboost_price_pipeline.joblib")
    pre = pipe.named_steps["preprocessor"]
    reg = pipe.named_steps["regressor"]

    transformed_names = [str(n) for n in pre.get_feature_names_out()]
    xgb_imp = reg.feature_importances_

    # Permutation importance on validation data (raw features)
    perm = permutation_importance(
        pipe,
        X_val,
        y_val,
        n_repeats=10,
        random_state=seed,
        scoring="neg_root_mean_squared_error",
        n_jobs=-1,
    )

    raw_names = list(X_val.columns)
    agg_xgb: dict[str, float] = {r: 0.0 for r in raw_names}
    for t_name, imp_val in zip(transformed_names, xgb_imp):
        clean = t_name.split("__", 1)[-1]
        matched = next((r for r in raw_names if clean == r or clean.startswith(f"{r}_")), None)
        if matched is not None:
            agg_xgb[matched] += float(imp_val)

    rows = []
    for idx, feat in enumerate(raw_names):
        rows.append(
            {
                "feature": feat,
                "xgb_gain_importance": round(agg_xgb[feat], 5),
                "val_permutation_rmse_drop_mean": round(float(perm.importances_mean[idx]), 2),
                "val_permutation_rmse_drop_std": round(float(perm.importances_std[idx]), 2),
            }
        )

    imp_df = pd.DataFrame(rows).sort_values(
        "val_permutation_rmse_drop_mean", ascending=False
    ).reset_index(drop=True)

    reports_dir.mkdir(parents=True, exist_ok=True)
    imp_df.to_csv(reports_dir / "service_price_feature_importance.csv", index=False)

    plt.rcParams.update({"figure.dpi": 140, "axes.grid": True, "grid.alpha": 0.25})

    # 1. Feature importance chart
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.5))
    ord1 = imp_df.sort_values("xgb_gain_importance", ascending=True)
    ax1.barh(ord1["feature"], ord1["xgb_gain_importance"], color="#2B6CB0")
    ax1.set_title("XGBoost Feature Importance (Train)")
    ax1.set_xlabel("Relative Importance")

    ord2 = imp_df.sort_values("val_permutation_rmse_drop_mean", ascending=True)
    ax2.barh(
        ord2["feature"],
        ord2["val_permutation_rmse_drop_mean"],
        xerr=ord2["val_permutation_rmse_drop_std"],
        color="#38A169",
    )
    ax2.set_title("Permutation Importance (Validation RMSE Drop)")
    ax2.set_xlabel("RMSE Increase When Permuted (INR)")
    plt.tight_layout()
    fig.savefig(reports_dir / "service_price_feature_importance.png")
    plt.close(fig)

    # 2. Actual vs Predicted (Test)
    y_pred = pipe.predict(X_test)
    fig, ax = plt.subplots(figsize=(7, 6))
    ax.scatter(y_test, y_pred, alpha=0.45, s=16, color="#2B6CB0")
    lim_max = float(max(y_test.max(), y_pred.max())) * 1.03
    ax.plot([0, lim_max], [0, lim_max], "r--", linewidth=1.5, label="Ideal (y = x)")
    ax.set_xlabel("Actual Synthetic Price (INR)")
    ax.set_ylabel("Predicted Price (INR)")
    ax.set_title("Model 4: Actual vs Predicted Price (Test Set)")
    ax.legend()
    plt.tight_layout()
    fig.savefig(reports_dir / "service_price_actual_vs_predicted.png")
    plt.close(fig)

    # 3. Residual plot & error distribution (Test)
    residuals = y_pred - y_test
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.5, 4.8))
    ax1.scatter(y_pred, residuals, alpha=0.45, s=15, color="#805AD5")
    ax1.axhline(0.0, color="red", linestyle="--", linewidth=1.2)
    ax1.set_xlabel("Predicted Price (INR)")
    ax1.set_ylabel("Residual (Predicted - Actual, INR)")
    ax1.set_title("Residuals vs Predicted Price (Test)")

    ax2.hist(residuals, bins=35, color="#DD6B20", edgecolor="white")
    ax2.axvline(0.0, color="red", linestyle="--", linewidth=1.2)
    ax2.set_xlabel("Residual (INR)")
    ax2.set_ylabel("Count")
    ax2.set_title("Residual Error Distribution (Test)")
    plt.tight_layout()
    fig.savefig(reports_dir / "service_price_residuals.png")
    plt.close(fig)

    return imp_df


def main() -> None:
    imp_df = generate_explainability()
    print("Explainability artifacts saved -> datasets/reports/")
    print(imp_df.head(8).to_string(index=False))


if __name__ == "__main__":
    main()
