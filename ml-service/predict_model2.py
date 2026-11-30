"""Interactive / CLI inference script for Model 2 (Hybrid Recommendation System)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ML_SERVICE_ROOT = Path(__file__).resolve().parent
if str(ML_SERVICE_ROOT) not in sys.path:
    sys.path.insert(0, str(ML_SERVICE_ROOT))

from app.services.recommendation_service import RecommendationService


def display_recommendations(service: RecommendationService, user_id: int, top_k: int, genres: list[str] | None) -> None:
    res = service.recommend(user_id=user_id, top_k=top_k, preferred_genres=genres)
    print(f"\nUser ID         : {res['user_id']} (cold_start={res['is_cold_start_user']})")
    print(f"Top-K           : {res['top_k']}")
    print("-" * 72)
    for rank, item in enumerate(res["recommendations"], start=1):
        print(
            f"{rank:2d}. [{item['item_id']:4d}] {item['item_title']}\n"
            f"    Hybrid={item['hybrid_score']:.4f} | Content={item['content_score']:.4f} | "
            f"Collab={item['collaborative_score']:.4f}\n"
            f"    Reason: {item['reason']}"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Test Model 2 Hybrid Recommender with your input.")
    parser.add_argument("--user-id", type=int, help="User ID (1-943 for known users, or any new ID for cold-start).")
    parser.add_argument("--top-k", type=int, default=5, help="Number of recommendations (default: 5).")
    parser.add_argument("--genres", nargs="*", default=None, help="Optional preferred genres for cold-start users.")
    parser.add_argument(
        "--artifacts-dir",
        type=Path,
        default=Path("ml-service/models/recommendation"),
        help="Path to Model 2 artifacts directory.",
    )
    args = parser.parse_args()

    service = RecommendationService(args.artifacts_dir)
    service.load()

    if args.user_id is not None:
        display_recommendations(service, args.user_id, args.top_k, args.genres)
        return

    print(f"Loaded Model 2 from {args.artifacts_dir}")
    print("Enter a User ID (e.g. 196, or 999999 for cold-start) and press Enter (type 'exit' to quit).")
    while True:
        try:
            raw_uid = input("\nUser ID> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not raw_uid or raw_uid.lower() in {"exit", "quit"}:
            break
        if not raw_uid.isdigit() or int(raw_uid) < 1:
            print("Please enter a positive integer User ID.")
            continue
        raw_k = input("Top K (default 5)> ").strip()
        top_k = int(raw_k) if raw_k.isdigit() and int(raw_k) >= 1 else 5
        raw_genres = input("Preferred genres for cold-start (comma-separated, optional)> ").strip()
        genres = [g.strip() for g in raw_genres.split(",") if g.strip()] if raw_genres else None
        display_recommendations(service, int(raw_uid), top_k, genres)


if __name__ == "__main__":
    main()
