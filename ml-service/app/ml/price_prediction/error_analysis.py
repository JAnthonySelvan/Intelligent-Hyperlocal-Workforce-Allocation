"""Dedicated error analysis for Model 4 (Service Price Prediction)."""

from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from app.ml.price_prediction.preprocessing import extract_features_and_target


def run_error_analysis(
    processed_dir: Path = Path("datasets/processed"),
    artifacts_dir: Path = Path("models/price_prediction"),
    reports_dir: Path = Path("datasets/reports"),
) -> dict[str, object]:
    test_df = pd.read_csv(processed_dir / "service_price_test.csv")
    X_test, y_test = extract_features_and_target(test_df)
    pipe = joblib.load(artifacts_dir / "xgboost_price_pipeline.joblib")
    preds = pipe.predict(X_test)

    df = test_df.copy()
    df["predicted_price"] = preds
    df["signed_error"] = df["predicted_price"] - df["final_price"]  # + means overestimate
    df["abs_error"] = df["signed_error"].abs()

    def slice_summary(sub: pd.DataFrame) -> dict[str, float]:
        return {
            "count": int(len(sub)),
            "mae": round(float(sub["abs_error"].mean()), 2),
            "bias": round(float(sub["signed_error"].mean()), 2),
        }

    findings = {
        "overall_bias_inr": round(float(df["signed_error"].mean()), 2),
        "low_duration_le_2h": slice_summary(df[df["expected_duration_hours"] <= 2.0]),
        "long_duration_gt_5h": slice_summary(df[df["expected_duration_hours"] > 5.0]),
        "single_worker": slice_summary(df[df["number_of_workers"] == 1]),
        "multi_worker": slice_summary(df[df["number_of_workers"] > 1]),
        "normal_urgency": slice_summary(df[df["urgency"] == "Normal"]),
        "urgent_or_emergency": slice_summary(df[df["urgency"].isin(["Urgent", "Emergency"])]),
        "low_demand": slice_summary(df[df["demand_level"] == "Low"]),
        "high_demand": slice_summary(df[df["demand_level"] == "High"]),
    }

    top_errors = df.sort_values("abs_error", ascending=False).head(5)[
        ["record_id", "workflow_type", "service_category", "expected_duration_hours", "number_of_workers", "final_price", "predicted_price", "signed_error"]
    ]

    lines = [
        "# Service Price Error Analysis Report (Model 4)",
        "",
        f"- **Overall Mean Signed Error (Predicted - Actual)**: {findings['overall_bias_inr']:+.2f} INR",
        "",
        "## Slice Error Breakdown (Test Set)",
        "| Slice | Count | MAE (INR) | Mean Bias (INR) |",
        "|---|---:|---:|---:|",
    ]
    for name, s in findings.items():
        if isinstance(s, dict):
            lines.append(f"| {name} | {s['count']} | {s['mae']:.2f} | {s['bias']:+.2f} |")

    lines.extend(
        [
            "",
            "## Top 5 Largest Absolute Errors (Test Set)",
            top_errors.to_markdown(index=False),
        ]
    )
    reports_dir.mkdir(parents=True, exist_ok=True)
    (reports_dir / "service_price_error_analysis.md").write_text(
        "\n".join(lines) + "\n", encoding="utf-8"
    )
    return findings


def main() -> None:
    findings = run_error_analysis()
    print("Error analysis complete:", findings)


if __name__ == "__main__":
    main()
