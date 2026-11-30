"""Preprocessing module for MovieLens 100K dataset (Model 2 demonstration).

Parses raw u.data, u.item, u.user, u.genre, and official u1..u5 splits without
modifying the original files, validates schemas and ranges, builds the multi-hot
genre feature matrix, and exports clean tables to datasets/processed/movielens/.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

RATING_COLUMNS = ["user_id", "item_id", "rating", "timestamp"]
USER_COLUMNS = ["user_id", "age", "gender", "occupation", "zip_code"]
GENRE_COLUMNS = ["genre_name", "genre_id"]


@dataclass
class ProcessedMovieLens:
    ratings: pd.DataFrame
    movies: pd.DataFrame
    users: pd.DataFrame
    genres: pd.DataFrame
    genre_cols: list[str]
    genre_matrix: np.ndarray
    summary: dict[str, Any]


def load_genres(raw_dir: Path) -> pd.DataFrame:
    df = pd.read_csv(
        raw_dir / "u.genre",
        sep="|",
        names=GENRE_COLUMNS,
        encoding="latin-1",
    )
    df = df.dropna(subset=["genre_name", "genre_id"]).copy()
    df["genre_id"] = df["genre_id"].astype(int)
    df["genre_name"] = df["genre_name"].astype(str).str.strip()
    return df.sort_values("genre_id").reset_index(drop=True)


def load_ratings(file_path: Path) -> pd.DataFrame:
    df = pd.read_csv(
        file_path,
        sep="\t",
        names=RATING_COLUMNS,
        dtype={"user_id": int, "item_id": int, "rating": int, "timestamp": int},
    )
    return df


def load_items(raw_dir: Path, genre_names: list[str]) -> pd.DataFrame:
    item_cols = [
        "movie_id",
        "movie_title",
        "release_date",
        "video_release_date",
        "imdb_url",
    ] + genre_names
    df = pd.read_csv(
        raw_dir / "u.item",
        sep="|",
        names=item_cols,
        encoding="latin-1",
    )
    df["movie_id"] = df["movie_id"].astype(int)
    df["movie_title"] = df["movie_title"].astype(str).str.strip()
    df["release_date"] = df["release_date"].fillna("").astype(str).str.strip()
    # video_release_date is entirely empty in ml-100k; preserve as empty string / drop null risk
    df["video_release_date"] = df["video_release_date"].fillna("").astype(str).str.strip()
    df["imdb_url"] = df["imdb_url"].fillna("").astype(str).str.strip()
    for g in genre_names:
        df[g] = df[g].fillna(0).astype(int)
    return df.sort_values("movie_id").reset_index(drop=True)


def load_users(raw_dir: Path) -> pd.DataFrame:
    df = pd.read_csv(
        raw_dir / "u.user",
        sep="|",
        names=USER_COLUMNS,
        encoding="latin-1",
    )
    df["user_id"] = df["user_id"].astype(int)
    df["age"] = df["age"].astype(int)
    df["gender"] = df["gender"].astype(str).str.strip()
    df["occupation"] = df["occupation"].astype(str).str.strip()
    df["zip_code"] = df["zip_code"].astype(str).str.strip()
    return df.sort_values("user_id").reset_index(drop=True)


def preprocess_movielens(
    raw_dir: Path,
    processed_dir: Path | None = None,
) -> ProcessedMovieLens:
    """Load, validate, and clean MovieLens 100K without modifying raw files."""
    genres = load_genres(raw_dir)
    genre_names = genres["genre_name"].tolist()

    ratings = load_ratings(raw_dir / "u.data")
    movies = load_items(raw_dir, genre_names)
    users = load_users(raw_dir)

    # Validate rating range [1, 5]
    invalid_ratings = int(((ratings["rating"] < 1) | (ratings["rating"] > 5)).sum())
    ratings = ratings[(ratings["rating"] >= 1) & (ratings["rating"] <= 5)].copy()

    # Validate referential integrity
    valid_users = set(users["user_id"].tolist())
    valid_movies = set(movies["movie_id"].tolist())
    ratings = ratings[
        ratings["user_id"].isin(valid_users) & ratings["item_id"].isin(valid_movies)
    ].copy()

    # Check duplicate (user_id, item_id) interactions
    dup_count = int(ratings.duplicated(subset=["user_id", "item_id"]).sum())
    if dup_count > 0:
        ratings = (
            ratings.sort_values("timestamp")
            .drop_duplicates(subset=["user_id", "item_id"], keep="last")
            .reset_index(drop=True)
        )

    # Convert timestamp to UTC ISO for readability alongside raw unix timestamp
    ratings["rated_at_utc"] = pd.to_datetime(
        ratings["timestamp"], unit="s", utc=True
    ).dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    genre_matrix = movies[genre_names].to_numpy(dtype=np.float32)

    summary = {
        "num_ratings": int(len(ratings)),
        "num_users": int(ratings["user_id"].nunique()),
        "num_movies": int(ratings["item_id"].nunique()),
        "total_movies_in_catalog": int(len(movies)),
        "total_users_in_catalog": int(len(users)),
        "num_genres": int(len(genre_names)),
        "invalid_ratings_removed": invalid_ratings,
        "duplicate_interactions_removed": dup_count,
        "missing_release_dates": int((movies["release_date"] == "").sum()),
        "missing_imdb_urls": int((movies["imdb_url"] == "").sum()),
        "missing_video_release_dates": int((movies["video_release_date"] == "").sum()),
    }

    if processed_dir is not None:
        processed_dir.mkdir(parents=True, exist_ok=True)
        ratings.to_csv(processed_dir / "ratings.csv", index=False)
        movies.to_csv(processed_dir / "movies.csv", index=False)
        users.to_csv(processed_dir / "users.csv", index=False)
        genres.to_csv(processed_dir / "genres.csv", index=False)
        np.save(processed_dir / "movie_genre_matrix.npy", genre_matrix)

    return ProcessedMovieLens(
        ratings=ratings,
        movies=movies,
        users=users,
        genres=genres,
        genre_cols=genre_names,
        genre_matrix=genre_matrix,
        summary=summary,
    )
