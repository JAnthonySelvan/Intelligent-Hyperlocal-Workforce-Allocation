"""Final evaluation on untouched validation and test splits for Model 3."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.metrics import classification_report, confusion_matrix

from app.ml.helper_suitability.preprocessing import extract_features_and_target
from app.ml.helper_suitability.train import compute_binary_metrics, simple_heuristic_predict


def evaluate_model3(
    processed_dir: Path = Path("datasets/processed"),
    artifacts_dir: Path = Path("models/helper_suitability"),
    reports_dir: Path = Path("datasets/reports"),
) -> dict[str, Any]:
    train_df = pd.read_csv(processed_dir / "helper_suitability_train.csv")
    val_df = pd.read_csv(processed_dir / "helper_suitability_validation.csv")
    test_df = pd.read_csv(processed_dir / "helper_suitability_test.csv")

    X_train, y_train = extract_features_and_target(train_df)
    X_val, y_val = extract_features_and_target(val_df)
    X_test, y_test = extract_features_and_target(test_df)

    pipe = joblib.load(artifacts_dir / "helper_suitability_pipeline.joblib")

    # Baselines on test
    dummy = DummyClassifier(strategy="most_frequent", random_state=42).fit(X_train, y_train)
    dummy_test_pred = dummy.predict(X_test)
    dummy_test_prob = dummy.predict_proba(X_test)[:, 1]
    dummy_test = compute_binary_metrics(y_test, dummy_test_pred, dummy_test_prob)

    heur_test_pred = simple_heuristic_predict(X_test)
    heur_test = compute_binary_metrics(y_test, heur_test_pred, None)

    # Random Forest on val & test
    rf_val_pred = pipe.predict(X_val)
    rf_val_prob = pipe.predict_proba(X_val)[:, 1]
    rf_val = compute_binary_metrics(y_val, rf_val_pred, rf_val_prob)

    rf_test_pred = pipe.predict(X_test)
    rf_test_prob = pipe.predict_proba(X_test)[:, 1]
    rf_test = compute_binary_metrics(y_test, rf_test_pred, rf_test_prob)

    cm = confusion_matrix(y_test, rf_test_pred, labels=[0, 1])
    tn, fp, fn, tp = int(cm[0, 0]), int(cm[0, 1]), int(cm[1, 0]), int(cm[1, 1])
    cls_report_text = classification_report(
        y_test,
        rf_test_pred,
        labels=[0, 1],
        target_names=["Unsuitable (0)", "Suitable (1)"],
        digits=4,
        zero_division=0,
    )

    reports_dir.mkdir(parents=True, exist_ok=True)
    cm_df = pd.DataFrame(
        cm,
        index=["True_Unsuitable_0", "True_Suitable_1"],
        columns=["Pred_Unsuitable_0", "Pred_Suitable_1"],
    )
    cm_df.to_csv(reports_dir / "helper_suitability_confusion_matrix.csv")

    results = {
        "positive_class": "1 (Suitable)",
        "split_sizes": {"train": len(train_df), "validation": len(val_df), "test": len(test_df)},
        "baselines_test": {
            "dummy_most_frequent": dummy_test,
            "simple_heuristic": heur_test,
        },
        "random_forest_validation": rf_val,
        "random_forest_test": rf_test,
        "confusion_matrix": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
        "classification_report_text": cls_report_text,
    }
    (reports_dir / "helper_suitability_metrics.json").write_text(
        json.dumps(results, indent=2), encoding="utf-8"
    )

    # Update model_metadata.json with test metrics
    meta_path = artifacts_dir / "model_metadata.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["test_metrics"] = rf_test
        meta["test_confusion_matrix"] = {"tn": tn, "fp": fp, "fn": fn, "tp": tp}
        meta["baselines_test"] = results["baselines_test"]
        meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    report_lines = [
        "# Helper Suitability Evaluation Report (Model 3)",
        "",
        "> **Preliminary Synthetic-Data Implementation**: All metrics below were measured on a synthetic rule-labeled dataset. They do **not** prove real-world workforce suitability performance.",
        "",
        "## 1. Split Summary",
        f"- **Train**: {len(train_df):,} records",
        f"- **Validation**: {len(val_df):,} records",
        f"- **Test (Untouched until final evaluation)**: {len(test_df):,} records",
        "- **Positive Class**: `1` (`Suitable`)",
        "",
        "## 2. Baseline vs. Random Forest (Test Set)",
        "| Model | Accuracy | Precision | Recall | F1-Score | ROC-AUC |",
        "|---|---:|---:|---:|---:|---:|",
        f"| Dummy (Most Frequent) | {dummy_test['accuracy']:.4f} | {dummy_test['precision']:.4f} | {dummy_test['recall']:.4f} | {dummy_test['f1']:.4f} | {dummy_test['roc_auc']} |",
        f"| Simple Heuristic | {heur_test['accuracy']:.4f} | {heur_test['precision']:.4f} | {heur_test['recall']:.4f} | {heur_test['f1']:.4f} | N/A |",
        f"| **Random Forest (Val)** | {rf_val['accuracy']:.4f} | {rf_val['precision']:.4f} | {rf_val['recall']:.4f} | {rf_val['f1']:.4f} | {rf_val['roc_auc']} |",
        f"| **Random Forest (Test)** | **{rf_test['accuracy']:.4f}** | **{rf_test['precision']:.4f}** | **{rf_test['recall']:.4f}** | **{rf_test['f1']:.4f}** | **{rf_test['roc_auc']}** |",
        "",
        "## 3. Test Confusion Matrix & Error Analysis",
        f"- **True Negatives (TN)**: {tn} — Unsuitable helpers correctly rejected.",
        f"- **True Positives (TP)**: {tp} — Suitable helpers correctly identified.",
        f"- **False Positives (FP)**: {fp} — Helpers predicted suitable despite failing task constraints (highest operational risk: poor service quality or cancellation).",
        f"- **False Negatives (FN)**: {fn} — Capable helpers incorrectly excluded (reduces worker opportunity and matching pool).",
        "",
        "## 4. Test Classification Report",
        "```text",
        cls_report_text.strip(),
        "```",
    ]
    (reports_dir / "helper_suitability_evaluation_report.md").write_text(
        "\n".join(report_lines) + "\n", encoding="utf-8"
    )
    return results


def main() -> None:
    res = evaluate_model3()
    print("Evaluation complete:")
    print(f"  Test RF -> {res['random_forest_test']}")
    print(f"  Confusion Matrix -> {res['confusion_matrix']}")


if __name__ == "__main__":
    main()
