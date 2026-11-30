"""Model 1 Training & Evaluation: TF-IDF + Logistic Regression.

Trains a multi-class service request classifier on the group-stratified
train/validation/test splits in ``datasets/processed/`` and exports the
trained scikit-learn Pipeline and evaluation artifacts to ``models/model1/``.
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
)
from sklearn.pipeline import FeatureUnion, Pipeline


def load_config(config_path: Path) -> dict[str, Any]:
    with config_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def build_pipeline(c_value: float, seed: int) -> Pipeline:
    """Build a word + char_wb TF-IDF + Logistic Regression pipeline."""
    features = FeatureUnion(
        transformer_list=[
            (
                "word_tfidf",
                TfidfVectorizer(
                    lowercase=True,
                    strip_accents="unicode",
                    ngram_range=(1, 2),
                    min_df=2,
                    max_features=25000,
                    sublinear_tf=True,
                ),
            ),
            (
                "char_tfidf",
                TfidfVectorizer(
                    lowercase=True,
                    analyzer="char_wb",
                    ngram_range=(3, 5),
                    min_df=3,
                    max_features=30000,
                    sublinear_tf=True,
                ),
            ),
        ]
    )
    clf = LogisticRegression(
        C=c_value,
        max_iter=1000,
        class_weight="balanced",
        random_state=seed,
    )
    return Pipeline([("features", features), ("classifier", clf)])


def save_confusion_matrix_plot(
    cm: np.ndarray,
    labels: list[str],
    out_path: Path,
    title: str,
) -> None:
    fig, ax = plt.subplots(figsize=(8.5, 7))
    im = ax.imshow(cm, interpolation="nearest", cmap="Blues")
    fig.colorbar(im, ax=ax, fraction=0.046, pad=0.04)

    ax.set(
        xticks=np.arange(len(labels)),
        yticks=np.arange(len(labels)),
        xticklabels=labels,
        yticklabels=labels,
        ylabel="True Category",
        xlabel="Predicted Category",
        title=title,
    )
    plt.setp(ax.get_xticklabels(), rotation=25, ha="right", rotation_mode="anchor")

    thresh = cm.max() / 2.0 if cm.size else 0.0
    for i in range(cm.shape[0]):
        for j in range(cm.shape[1]):
            ax.text(
                j,
                i,
                format(cm[i, j], "d"),
                ha="center",
                va="center",
                color="white" if cm[i, j] > thresh else "black",
                fontsize=9,
            )

    plt.tight_layout()
    fig.savefig(out_path, dpi=150)
    plt.close(fig)


def evaluate_split(
    model: Pipeline,
    df: pd.DataFrame,
    labels: list[str],
) -> dict[str, Any]:
    y_true = df["category"].tolist()
    y_pred = model.predict(df["request_text"].tolist())
    acc = float(accuracy_score(y_true, y_pred))
    macro_f1 = float(f1_score(y_true, y_pred, average="macro", zero_division=0))
    weighted_f1 = float(f1_score(y_true, y_pred, average="weighted", zero_division=0))
    report_dict = classification_report(
        y_true, y_pred, labels=labels, output_dict=True, zero_division=0
    )
    report_text = classification_report(
        y_true, y_pred, labels=labels, digits=4, zero_division=0
    )
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    return {
        "count": int(len(df)),
        "accuracy": round(acc, 4),
        "macro_f1": round(macro_f1, 4),
        "weighted_f1": round(weighted_f1, 4),
        "classification_report": report_dict,
        "classification_report_text": report_text,
        "confusion_matrix": cm.tolist(),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Train Model 1 (TF-IDF + LogReg).")
    parser.add_argument(
        "--config",
        type=Path,
        default=Path("config/dataset_config.yaml"),
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=Path("models/model1"),
    )
    args = parser.parse_args()

    cfg = load_config(args.config)
    seed = int(cfg["project"]["random_seed"])
    categories: list[str] = list(cfg["categories"])

    train_df = pd.read_csv(cfg["paths"]["train_csv"], dtype=str, keep_default_na=False)
    val_df = pd.read_csv(cfg["paths"]["validation_csv"], dtype=str, keep_default_na=False)
    test_df = pd.read_csv(cfg["paths"]["test_csv"], dtype=str, keep_default_na=False)

    print(
        f"Loaded splits -> train: {len(train_df)}, val: {len(val_df)}, test: {len(test_df)}"
    )

    # Hyperparameter tuning on validation split only
    c_candidates = [0.25, 0.5, 1.0, 2.0, 4.0, 8.0]
    tuning_results: list[dict[str, Any]] = []
    best_c = c_candidates[0]
    best_val_f1 = -1.0
    best_model: Pipeline | None = None

    for c_val in c_candidates:
        pipe = build_pipeline(c_val, seed)
        pipe.fit(train_df["request_text"].tolist(), train_df["category"].tolist())
        val_pred = pipe.predict(val_df["request_text"].tolist())
        val_acc = float(accuracy_score(val_df["category"].tolist(), val_pred))
        val_f1 = float(
            f1_score(val_df["category"].tolist(), val_pred, average="macro", zero_division=0)
        )
        tuning_results.append(
            {"C": c_val, "val_accuracy": round(val_acc, 4), "val_macro_f1": round(val_f1, 4)}
        )
        print(f"  C={c_val:<4} | val_acc={val_acc:.4f} | val_macro_f1={val_f1:.4f}")
        if val_f1 > best_val_f1:
            best_val_f1 = val_f1
            best_c = c_val
            best_model = pipe

    assert best_model is not None

    train_metrics = evaluate_split(best_model, train_df, categories)
    val_metrics = evaluate_split(best_model, val_df, categories)
    test_metrics = evaluate_split(best_model, test_df, categories)

    # Per-language breakdown on test split
    test_lang_metrics: dict[str, Any] = {}
    for lang, sub_df in test_df.groupby("language"):
        if len(sub_df) > 0:
            test_lang_metrics[str(lang)] = evaluate_split(best_model, sub_df, categories)

    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    model_path = out_dir / "model1_tfidf_logreg.joblib"
    joblib.dump(best_model, model_path)

    cm_path = out_dir / "model1_confusion_matrix.png"
    save_confusion_matrix_plot(
        np.array(test_metrics["confusion_matrix"]),
        categories,
        cm_path,
        f"Model 1 Test Confusion Matrix (Acc={test_metrics['accuracy']:.4f}, Macro-F1={test_metrics['macro_f1']:.4f})",
    )

    report_path = out_dir / "model1_classification_report.txt"
    with report_path.open("w", encoding="utf-8") as fh:
        fh.write(f"Model 1: TF-IDF + Logistic Regression (Best C={best_c})\n")
        fh.write(f"Trained at (UTC): {datetime.now(timezone.utc).isoformat()}\n\n")
        fh.write("=== Validation Split ===\n")
        fh.write(
            f"Accuracy: {val_metrics['accuracy']:.4f} | Macro-F1: {val_metrics['macro_f1']:.4f}\n"
        )
        fh.write(val_metrics["classification_report_text"] + "\n\n")
        fh.write("=== Test Split ===\n")
        fh.write(
            f"Accuracy: {test_metrics['accuracy']:.4f} | Macro-F1: {test_metrics['macro_f1']:.4f}\n"
        )
        fh.write(test_metrics["classification_report_text"] + "\n")

    metadata = {
        "model_name": cfg["project"]["model_scope"],
        "version": cfg["project"]["version"],
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "random_seed": seed,
        "categories": categories,
        "best_hyperparameters": {"C": best_c},
        "tuning_history": tuning_results,
        "splits": {
            "train": {k: v for k, v in train_metrics.items() if k != "classification_report_text"},
            "validation": {k: v for k, v in val_metrics.items() if k != "classification_report_text"},
            "test": {k: v for k, v in test_metrics.items() if k != "classification_report_text"},
        },
        "test_by_language": {
            lang: {
                "count": m["count"],
                "accuracy": m["accuracy"],
                "macro_f1": m["macro_f1"],
                "weighted_f1": m["weighted_f1"],
            }
            for lang, m in test_lang_metrics.items()
        },
        "artifacts": {
            "model_joblib": str(model_path),
            "confusion_matrix_png": str(cm_path),
            "classification_report_txt": str(report_path),
        },
    }

    meta_path = out_dir / "model1_metadata.json"
    with meta_path.open("w", encoding="utf-8") as fh:
        json.dump(metadata, fh, indent=2)

    print(f"\nBest C={best_c}")
    print(
        f"Train -> Acc: {train_metrics['accuracy']:.4f} | Macro-F1: {train_metrics['macro_f1']:.4f}"
    )
    print(
        f"Val   -> Acc: {val_metrics['accuracy']:.4f} | Macro-F1: {val_metrics['macro_f1']:.4f}"
    )
    print(
        f"Test  -> Acc: {test_metrics['accuracy']:.4f} | Macro-F1: {test_metrics['macro_f1']:.4f}"
    )
    print(f"\nTest Classification Report:\n{test_metrics['classification_report_text']}")
    print(f"Saved model & artifacts -> {out_dir}")


if __name__ == "__main__":
    main()

