"""Grounded recommendation explanations reflecting actual model signals."""

from __future__ import annotations


def build_recommendation_reason(
    *,
    is_cold_start_user: bool,
    used_explicit_genres: bool,
    is_cold_start_item: bool,
    content_score: float,
    collaborative_score: float,
    matching_genres: list[str],
    neighbor_support: int = 0,
) -> str:
    """Build a truthful explanation strictly from observed model signals."""
    if is_cold_start_user:
        if used_explicit_genres and matching_genres:
            return (
                f"Recommended from your selected genres ({', '.join(matching_genres)}) "
                "for a new user profile"
            )
        return "Popular recommendation (cold-start fallback: no rating history)"

    if is_cold_start_item:
        if matching_genres:
            return (
                f"Matches your preferred genres ({', '.join(matching_genres)}); "
                "no prior collaborative interactions for this item"
            )
        return "Recommended via content metadata (no prior collaborative interactions)"

    has_content = content_score >= 0.35 and len(matching_genres) > 0
    has_collab = collaborative_score >= 0.35 and neighbor_support > 0

    if has_content and has_collab:
        return (
            f"Supported by both your preferred genres ({', '.join(matching_genres)}) "
            f"and similar rating patterns ({neighbor_support} neighbor signals)"
        )
    if has_collab:
        return (
            f"Recommended because similar rating patterns support this item "
            f"({neighbor_support} neighbor signals)"
        )
    if has_content:
        return f"Recommended because it matches your preferred genres: {', '.join(matching_genres)}"
    if matching_genres:
        return f"Blended content ({', '.join(matching_genres)}) and collaborative signals"
    return "Recommended by blended collaborative and popularity signals"
