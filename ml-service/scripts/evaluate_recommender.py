"""Run 5-fold evaluation, baseline comparison, and generate charts & metrics JSON."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ML_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(ML_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_SERVICE_ROOT))

from src.evaluation.baseline_comparison import generate_evaluation_charts
from src.evaluation.cross_validation import run_five_fold_evaluation
from src.preprocessing.recommendation_preprocessing import preprocess_movielens


def main() -> None:
    raw_dir = Path("datasets/external/movielens/ml-100k")
    processed_dir = Path("datasets/processed/movielens")
    artifacts_dir = Path("ml-service/models/recommendation")
    charts_dir = Path("ml-service/reports/charts")
    eval_json_path = Path("ml-service/reports/recommendation_evaluation_metrics.json")

    hybrid_cfg = json.loads((artifacts_dir / "hybrid_config.json").read_text(encoding="utf-8"))
    selected_alpha = float(hybrid_cfg["alpha"])
    selected_cf_mode = str(hybrid_cfg["cf_mode"])

    processed = preprocess_movielens(raw_dir, processed_dir)
    movies_df = processed.movies
    item_ids = movies_df["movie_id"].astype(int).tolist()
    item_titles = dict(zip(movies_df["movie_id"].astype(int), movies_df["movie_title"].astype(str)))

    print(
        f"Running 5-fold evaluation (alpha={selected_alpha}, cf_mode={selected_cf_mode})..."
    )
    cv_results = run_five_fold_evaluation(
        raw_dir=raw_dir,
        item_ids=item_ids,
        genre_matrix=processed.genre_matrix,
        genre_names=processed.genre_cols,
        item_titles=item_titles,
        selected_alpha=selected_alpha,
        selected_cf_mode=selected_cf_mode,
    )

    charts = generate_evaluation_charts(
        cv_results=cv_results,
        tuning_results=hybrid_cfg["tuning_summary"],
        charts_dir=charts_dir,
    )

    payload = {
        "selected_alpha": selected_alpha,
        "selected_cf_mode": selected_cf_mode,
        "tuning_summary": hybrid_cfg["tuning_summary"],
        "five_fold_evaluation": cv_results,
        "charts": [str(c) for c in charts],
    }
    eval_json_path.parent.mkdir(parents=True, exist_ok=True)
    eval_json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    print("\n=== 5-Fold Mean Results ===")
    for name, m in cv_results["five_fold_mean"].items():
        print(
            f"  {name:15s} | P@5={m['precision@5']:.4f} R@5={m['recall@5']:.4f} NDCG@5={m['ndcg@5']:.4f} | "
            f"P@10={m['precision@10']:.4f} R@10={m['recall@10']:.4f} NDCG@10={m['ndcg@10']:.4f} | Cov={m['coverage']:.4f}"
        )
    print(f"Saved metrics -> {eval_json_path}")


if __name__ == "__main__":
    main()
