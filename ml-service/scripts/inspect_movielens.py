"""Inspect MovieLens 100K dataset, generate EDA charts, and write inspection report."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ML_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(ML_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_SERVICE_ROOT))

from src.preprocessing.recommendation_preprocessing import (
    load_genres,
    load_items,
    load_ratings,
    load_users,
)


def main() -> None:
    raw_dir = Path("datasets/external/movielens/ml-100k")
    charts_dir = Path("ml-service/reports/charts")
    charts_dir.mkdir(parents=True, exist_ok=True)
    report_path = Path("ml-service/reports/recommendation_dataset_inspection.md")
    report_path.parent.mkdir(parents=True, exist_ok=True)

    genres = load_genres(raw_dir)
    genre_names = genres["genre_name"].tolist()
    ratings = load_ratings(raw_dir / "u.data")
    movies = load_items(raw_dir, genre_names)
    users = load_users(raw_dir)

    # Basic stats
    n_ratings = len(ratings)
    n_users = ratings["user_id"].nunique()
    n_movies = ratings["item_id"].nunique()
    dup_interactions = int(ratings.duplicated(subset=["user_id", "item_id"]).sum())
    rating_counts = ratings["rating"].value_counts().sort_index()
    user_counts = ratings.groupby("user_id").size()
    movie_counts = ratings.groupby("item_id").size()
    genre_counts = movies[genre_names].sum().sort_values(ascending=False)

    ts_min = datetime.fromtimestamp(int(ratings["timestamp"].min()), tz=timezone.utc)
    ts_max = datetime.fromtimestamp(int(ratings["timestamp"].max()), tz=timezone.utc)

    sparsity = 1.0 - (n_ratings / (n_users * n_movies))

    # Fold stats
    fold_rows = []
    for k in range(1, 6):
        tr = load_ratings(raw_dir / f"u{k}.base")
        te = load_ratings(raw_dir / f"u{k}.test")
        fold_rows.append(
            {
                "fold": f"u{k}",
                "train_ratings": len(tr),
                "test_ratings": len(te),
                "train_users": tr["user_id"].nunique(),
                "test_users": te["user_id"].nunique(),
            }
        )

    # Charts
    plt.rcParams.update({"figure.dpi": 140, "axes.grid": True, "grid.alpha": 0.25})

    # 1. Rating distribution
    fig, ax = plt.subplots(figsize=(7.5, 4.5))
    ax.bar(rating_counts.index.astype(str), rating_counts.values, color="#2B6CB0")
    for idx, val in enumerate(rating_counts.values):
        ax.text(idx, val + 400, f"{val:,}", ha="center", va="bottom", fontsize=9)
    ax.set_xlabel("Rating")
    ax.set_ylabel("Number of Ratings")
    ax.set_title("MovieLens 100K Rating Distribution")
    plt.tight_layout()
    fig.savefig(charts_dir / "rating_distribution.png")
    plt.close(fig)

    # 2. Genre distribution
    fig, ax = plt.subplots(figsize=(10, 5.2))
    ax.barh(genre_counts.index[::-1], genre_counts.values[::-1], color="#38A169")
    ax.set_xlabel("Number of Movies")
    ax.set_title("MovieLens 100K Movie Genre Distribution (Multi-Hot)")
    plt.tight_layout()
    fig.savefig(charts_dir / "genre_distribution.png")
    plt.close(fig)

    # 3. User interaction distribution
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.hist(user_counts.values, bins=35, color="#DD6B20", edgecolor="white")
    ax.set_xlabel("Ratings per User")
    ax.set_ylabel("Number of Users")
    ax.set_title("User Interaction Distribution (Min=20)")
    plt.tight_layout()
    fig.savefig(charts_dir / "user_interaction_distribution.png")
    plt.close(fig)

    # 4. Movie interaction distribution
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.hist(movie_counts.values, bins=40, color="#805AD5", edgecolor="white")
    ax.set_xlabel("Ratings per Movie")
    ax.set_ylabel("Number of Movies")
    ax.set_title("Movie Interaction Distribution (Long-Tail)")
    plt.tight_layout()
    fig.savefig(charts_dir / "movie_interaction_distribution.png")
    plt.close(fig)

    # Markdown report
    lines = [
        "# MovieLens 100K Dataset Inspection Report (Model 2 Demonstration)",
        "",
        "> **Scope Note**: MovieLens 100K contains movie ratings and movie genre metadata. It is used strictly as a methodological demonstration for Model 2 (Hybrid Recommendation System) and does not represent real-world hyperlocal workforce interactions.",
        "",
        "## 1. Source, Attribution & Licensing",
        "- **Source**: GroupLens Research, University of Minnesota (`datasets/external/movielens/ml-100k/`).",
        "- **Citation**: F. Maxwell Harper and Joseph A. Konstan. 2015. *The MovieLens Datasets: History and Context*. ACM TiiS 5, 4, Article 19. DOI: `10.1145/2827872`.",
        "- **License**: Non-commercial research use only; original dataset is not redistributed in generated deliverables.",
        "",
        "## 2. Core Dataset Statistics",
        f"- **Total Ratings (`u.data`)**: {n_ratings:,}",
        f"- **Unique Users**: {n_users:,} (all in `u.user`)",
        f"- **Unique Movies**: {n_movies:,} (all in `u.item`)",
        f"- **Genres (`u.genre`)**: {len(genre_names)} multi-hot labels",
        f"- **Matrix Sparsity**: {sparsity * 100:.2f}%",
        f"- **Rating Range**: {int(ratings['rating'].min())} to {int(ratings['rating'].max())} (mean = {ratings['rating'].mean():.4f}, std = {ratings['rating'].std():.4f})",
        f"- **Duplicate `(user_id, item_id)` Pairs**: {dup_interactions}",
        f"- **Timestamp Range (UTC)**: `{ts_min.isoformat()}` to `{ts_max.isoformat()}`",
        "",
        "## 3. Missing Values & Data Quality",
        f"- `u.data` nulls: {int(ratings.isna().sum().sum())}",
        f"- `u.item` missing `release_date`: {int((movies['release_date'] == '').sum())}",
        f"- `u.item` missing `imdb_url`: {int((movies['imdb_url'] == '').sum())}",
        f"- `u.item` missing `video_release_date`: {int((movies['video_release_date'] == '').sum())} (all rows empty in ml-100k)",
        f"- `u.user` nulls: {int(users.isna().sum().sum())}",
        "",
        "## 4. Rating Distribution",
        "| Rating | Count | Percentage |",
        "|---:|---:|---:|",
    ]
    for r, c in rating_counts.items():
        lines.append(f"| {r} | {c:,} | {c / n_ratings * 100:.2f}% |")

    lines.extend(
        [
            "",
            "## 5. Interaction Distributions",
            f"- **Ratings per User**: min={int(user_counts.min())}, median={float(user_counts.median()):.1f}, mean={float(user_counts.mean()):.2f}, max={int(user_counts.max())}",
            f"- **Ratings per Movie**: min={int(movie_counts.min())}, median={float(movie_counts.median()):.1f}, mean={float(movie_counts.mean()):.2f}, max={int(movie_counts.max())}",
            "",
            "## 6. Genre Distribution",
            "| Genre | Movies |",
            "|---|---:|",
        ]
    )
    for g, c in genre_counts.items():
        lines.append(f"| {g} | {int(c):,} |")

    lines.extend(
        [
            "",
            "## 7. Official 5-Fold Splits (`u1`–`u5`)",
            "| Fold | Train Ratings | Test Ratings | Train Users | Test Users |",
            "|---|---:|---:|---:|---:|",
        ]
    )
    for fr in fold_rows:
        lines.append(
            f"| {fr['fold']} | {fr['train_ratings']:,} | {fr['test_ratings']:,} | {fr['train_users']} | {fr['test_users']} |"
        )

    lines.extend(
        [
            "",
            "## 8. Limitations",
            "- Explicit 1–5 integer ratings only; no implicit views or negative feedback reasons.",
            "- Historical 1997–1998 movie catalog; every user has at least 20 ratings (cold-start users are absent in `u.data` and must be simulated/handled explicitly).",
            "- Movie genres are coarse multi-hot tags and do not capture plot, cast, or worker-specific constraints (distance, availability, skill proficiency).",
            "",
            "## 9. Generated Charts",
            "- `ml-service/reports/charts/rating_distribution.png`",
            "- `ml-service/reports/charts/genre_distribution.png`",
            "- `ml-service/reports/charts/user_interaction_distribution.png`",
            "- `ml-service/reports/charts/movie_interaction_distribution.png`",
        ]
    )

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Inspection report saved -> {report_path}")
    print(f"Charts saved -> {charts_dir}")


if __name__ == "__main__":
    main()
