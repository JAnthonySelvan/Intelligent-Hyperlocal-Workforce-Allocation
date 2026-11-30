"""Baseline comparison formatting & chart generation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np


def generate_evaluation_charts(
    cv_results: dict[str, Any],
    tuning_results: dict[str, Any],
    charts_dir: Path,
) -> list[Path]:
    charts_dir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"figure.dpi": 140, "axes.grid": True, "grid.alpha": 0.25})
    saved: list[Path] = []

    summary = cv_results["five_fold_mean"]
    models = list(summary.keys())
    x = np.arange(len(models))

    # 1. Baseline comparison (NDCG@10 & Precision@10 & Recall@10)
    fig, ax = plt.subplots(figsize=(10, 5.2))
    w = 0.25
    ax.bar(x - w, [summary[m]["precision@10"] for m in models], width=w, label="Precision@10", color="#2B6CB0")
    ax.bar(x, [summary[m]["recall@10"] for m in models], width=w, label="Recall@10", color="#38A169")
    ax.bar(x + w, [summary[m]["ndcg@10"] for m in models], width=w, label="NDCG@10", color="#805AD5")
    ax.set_xticks(x)
    ax.set_xticklabels(models, rotation=15, ha="right")
    ax.set_ylabel("Score (5-Fold Mean)")
    ax.set_title("5-Fold Baseline vs Hybrid Comparison (@10)")
    ax.legend()
    plt.tight_layout()
    p1 = charts_dir / "baseline_comparison.png"
    fig.savefig(p1)
    plt.close(fig)
    saved.append(p1)

    # 2. Hybrid alpha parameter sweep (validation)
    sweep = tuning_results["alpha_validation_sweep"]
    alphas = [r["alpha"] for r in sweep]
    fig, ax = plt.subplots(figsize=(8.5, 4.8))
    ax.plot(alphas, [r["ndcg@10"] for r in sweep], marker="o", label="Val NDCG@10", color="#805AD5", linewidth=2)
    ax.plot(alphas, [r["precision@10"] for r in sweep], marker="s", label="Val Precision@10", color="#2B6CB0", linewidth=2)
    ax.plot(alphas, [r["recall@10"] for r in sweep], marker="^", label="Val Recall@10", color="#38A169", linewidth=2)
    ax.set_xlabel("Alpha (Content Weight)")
    ax.set_ylabel("Validation Score")
    ax.set_title("Hybrid Alpha Parameter Selection (Internal Validation Split)")
    ax.legend()
    plt.tight_layout()
    p2 = charts_dir / "hybrid_parameter_comparison.png"
    fig.savefig(p2)
    plt.close(fig)
    saved.append(p2)

    # 3. Precision@K, Recall@K, NDCG@K charts
    for metric, fname, title in [
        ("precision", "precision_at_k_comparison.png", "Precision@5 vs Precision@10 (5-Fold Mean)"),
        ("recall", "recall_at_k_comparison.png", "Recall@5 vs Recall@10 (5-Fold Mean)"),
        ("ndcg", "ndcg_at_k_comparison.png", "NDCG@5 vs NDCG@10 (5-Fold Mean)"),
    ]:
        fig, ax = plt.subplots(figsize=(9.5, 4.8))
        w = 0.32
        ax.bar(x - w / 2, [summary[m][f"{metric}@5"] for m in models], width=w, label=f"{metric.upper()}@5", color="#4299E1")
        ax.bar(x + w / 2, [summary[m][f"{metric}@10"] for m in models], width=w, label=f"{metric.upper()}@10", color="#2B6CB0")
        ax.set_xticks(x)
        ax.set_xticklabels(models, rotation=15, ha="right")
        ax.set_ylabel(metric.upper())
        ax.set_title(title)
        ax.legend()
        plt.tight_layout()
        p = charts_dir / fname
        fig.savefig(p)
        plt.close(fig)
        saved.append(p)

    return saved
