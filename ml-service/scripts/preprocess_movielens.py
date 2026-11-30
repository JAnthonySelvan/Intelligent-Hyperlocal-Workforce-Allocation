"""CLI wrapper to preprocess MovieLens 100K into datasets/processed/movielens/."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ML_SERVICE_ROOT = Path(__file__).resolve().parents[1]
if str(ML_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_SERVICE_ROOT))

from src.preprocessing.recommendation_preprocessing import preprocess_movielens


def main() -> None:
    raw_dir = Path("datasets/external/movielens/ml-100k")
    processed_dir = Path("datasets/processed/movielens")
    result = preprocess_movielens(raw_dir, processed_dir)
    print("Preprocessing complete:")
    print(json.dumps(result.summary, indent=2))


if __name__ == "__main__":
    main()
