"""Global & local explainability for Model 3 (Random Forest Helper Suitability)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.inspection import permutation_importance

from app.ml.helper_suitability.preprocessing import extract_features_and_target


def generate_explainability_reports(
    processed_dir: Path = Path("datasets/processed"),
    artifacts_dir: Path = Path("models/helper_suitability"),
    reports_dir: Path = Path("datasets/reports"),
    seed: int = 42,
) -> pd.DataFrame:
    """Compute RF impurity importance and held-out test permutation importance."""
    test_df = pd.read_csv(processed_dir / "helper_suitability_test.csv")
    X_test, y_test = extract_features_and_target(test_df)

    pipe = joblib.load(artifacts_dir / "helper_suitability_pipeline.joblib")
    pre = pipe.named_steps["preprocessor"]
    clf = pipe.named_steps["classifier"]

    transformed_names = [str(n) for n in pre.get_feature_names_out()]
    rf_imp = clf.feature_importances_

    # Permutation importance on raw input features using the full pipeline
    perm = permutation_importance(
        pipe,
        X_test,
        y_test,
        n_repeats=10,
        random_state=seed,
        scoring="f1",
        n_jobs=-1,
    )

    # Aggregate transformed RF importances back to raw feature names for direct comparison
    raw_names = list(X_test.columns)
    agg_rf: dict[str, float] = {r: 0.0 for r in raw_names}
    for t_name, imp_val in zip(transformed_names, rf_imp):
        clean_name = t_name.split("__", 1)[-1]
        matched_raw = next((r for r in raw_names if clean_name == r or clean_name.startswith(f"{r}_")), None)
        if matched_raw is not None:
            agg_rf[matched_raw] += float(imp_val)

    rows = []
    for idx, feat in enumerate(raw_names):
        rows.append(
            {
                "feature": feat,
                "rf_impurity_importance": round(agg_rf[feat], 5),
                "test_permutation_importance_mean": round(float(perm.importances_mean[idx]), 5),
                "test_permutation_importance_std": round(float(perm.importances_std[idx]), 5),
            }
        )

    imp_df = pd.DataFrame(rows).sort_values(
        "test_permutation_importance_mean", ascending=False
    ).reset_index(drop=True)

    reports_dir.mkdir(parents=True, exist_ok=True)
    imp_df.to_csv(reports_dir / "helper_suitability_feature_importance.csv", index=False)

    # Visualization
    plt.rcParams.update({"figure.dpi": 140, "axes.grid": True, "grid.alpha": 0.25})
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 5.2))

    ordered_rf = imp_df.sort_values("rf_impurity_importance", ascending=True)
    ax1.barh(ordered_rf["feature"], ordered_rf["rf_impurity_importance"], color="#2B6CB0")
    ax1.set_title("Random Forest Impurity Importance (Train)")
    ax1.set_xlabel("Mean Decrease in Impurity")

    ordered_perm = imp_df.sort_values("test_permutation_importance_mean", ascending=True)
    ax2.barh(
        ordered_perm["feature"],
        ordered_perm["test_permutation_importance_mean"],
        xerr=ordered_perm["test_permutation_importance_std"],
        color="#38A169",
    )
    ax2.set_title("Permutation Importance (Held-Out Test F1)")
    ax2.set_xlabel("F1 Drop When Permuted")

    plt.tight_layout()
    fig.savefig(reports_dir / "helper_suitability_feature_importance.png")
    plt.close(fig)
    return imp_df


def explain_single_prediction(features: dict[str, Any], predicted_label: int) -> list[str]:
    """Generate grounded, non-causal factor summary for an individual prediction."""
    factors: list[str] = []
    skill_match = float(features["skill_match"])
    dist = float(features["distance_km"])
    avail = int(features["availability"])
    workload = int(features["current_workload"])
    cancel = float(features["cancellation_rate"])
    rel = float(features["reliability_score"])

    if predicted_label == 1:
        if skill_match >= 0.70:
            factors.append(f"High skill compatibility ({skill_match:.2f})")
        elif skill_match >= 0.45:
            factors.append(f"Acceptable skill compatibility ({skill_match:.2f})")
        if dist <= 6.0:
            factors.append(f"Short travel distance ({dist:.1f} km)")
        elif dist <= 15.0:
            factors.append(f"Within hyperlocal distance ({dist:.1f} km)")
        if avail == 1:
            factors.append("Available for the requested task")
        if rel >= 0.75:
            factors.append(f"Strong reliability score ({rel:.2f})")
        if workload <= 4:
            factors.append(f"Manageable current workload ({workload} active jobs)")
    else:
        if avail == 0:
            factors.append("Currently unavailable for immediate assignment")
        if skill_match < 0.45:
            factors.append(f"Low skill compatibility ({skill_match:.2f})")
        if dist > 20.0:
            factors.append(f"Long travel distance ({dist:.1f} km)")
        if workload > 10:
            factors.append(f"High current workload ({workload} active jobs)")
        if cancel > 0.45:
            factors.append(f"Elevated cancellation rate ({cancel:.2f})")
        if not factors:
            factors.append("Combined operational readiness score below suitability threshold")

    return factors[:4]


def main() -> None:
    imp_df = generate_explainability_reports()
    print("Feature importance saved -> datasets/reports/helper_suitability_feature_importance.csv")
    print(imp_df.to_string(index=False))


if __name__ == "__main__":
    main()
