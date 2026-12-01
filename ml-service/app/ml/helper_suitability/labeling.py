"""Configurable, documented rule-based synthetic labeling for Model 3.

Distinction of concepts:
- Eligibility: Whether a helper satisfies hard task constraints (skills, availability, distance, workload, cancellation).
- Predicted suitability: Model-supported probability/label estimated from pre-task features.
- Selection: Whether a customer or service provider chooses a helper (not modeled here).
- Successful completion: Post-task outcome (not used as a pre-task input feature).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


@dataclass(frozen=True)
class LabelingPolicy:
    """Documented thresholds for synthetic helper suitability labeling."""

    min_skill_match: float = 0.45
    require_availability: int = 1
    max_distance_km: float = 20.0
    max_current_workload: int = 10
    max_cancellation_rate: float = 0.45
    min_composite_score: float = 0.50
    label_source: str = "synthetic_rule_policy_v1"


def compute_composite_score(row: dict[str, Any], policy: LabelingPolicy) -> float:
    """Compute pre-task operational readiness score in [0, 1]."""
    skill_match = float(row["skill_match"])
    distance_km = float(row["distance_km"])
    reliability = float(row["reliability_score"])
    rating = float(row["rating"])
    completed_jobs = int(row["completed_jobs"])
    cancellation_rate = float(row["cancellation_rate"])
    response_time = float(row["response_time_minutes"])
    experience_years = float(row["experience_years"])
    workload = int(row["current_workload"])

    dist_score = max(0.0, 1.0 - (distance_km / policy.max_distance_km))
    # New helpers (0 completed jobs) receive a neutral rating prior (0.65) so they are not penalized
    rating_score = 0.65 if completed_jobs == 0 else max(0.0, min(1.0, (rating - 1.0) / 4.0))
    cancel_score = max(0.0, 1.0 - (cancellation_rate / policy.max_cancellation_rate))
    resp_score = max(0.0, 1.0 - (response_time / 180.0))
    exp_score = min(1.0, experience_years / 10.0)

    score = (
        0.35 * skill_match
        + 0.20 * dist_score
        + 0.15 * reliability
        + 0.10 * rating_score
        + 0.10 * cancel_score
        + 0.05 * resp_score
        + 0.05 * exp_score
    )
    if workload > 5:
        score -= 0.08 * min(1.0, (workload - 5) / 5.0)
    return float(max(0.0, min(1.0, score)))


def label_record(row: dict[str, Any], policy: LabelingPolicy = LabelingPolicy()) -> int:
    """Assign binary synthetic suitability_label (1 = suitable, 0 = unsuitable)."""
    if int(row["availability"]) != policy.require_availability:
        return 0
    if float(row["skill_match"]) < policy.min_skill_match:
        return 0
    if float(row["distance_km"]) > policy.max_distance_km:
        return 0
    if int(row["current_workload"]) > policy.max_current_workload:
        return 0
    if float(row["cancellation_rate"]) > policy.max_cancellation_rate:
        return 0

    score = compute_composite_score(row, policy)
    return 1 if score >= policy.min_composite_score else 0


def apply_labeling_policy(
    df: pd.DataFrame,
    policy: LabelingPolicy = LabelingPolicy(),
) -> pd.DataFrame:
    """Apply documented labeling policy to a synthetic feature DataFrame."""
    out = df.copy()
    records = out.to_dict(orient="records")
    out["suitability_label"] = [label_record(r, policy) for r in records]
    out["label_source"] = policy.label_source
    return out


def write_labeling_report(
    df: pd.DataFrame,
    report_path: Path,
    policy: LabelingPolicy = LabelingPolicy(),
) -> None:
    """Generate markdown report documenting synthetic labeling rules and biases."""
    report_path.parent.mkdir(parents=True, exist_ok=True)
    counts = df["suitability_label"].value_counts().to_dict()
    pos = int(counts.get(1, 0))
    neg = int(counts.get(0, 0))
    total = len(df)

    lines = [
        "# Helper Suitability Synthetic Labeling Report (Model 3)",
        "",
        "> **Research Limitation**: This dataset uses synthetic rule-based labels generated from input features. Evaluation metrics reflect how well the model learns this synthetic policy and do **not** prove real-world workforce suitability performance.",
        "",
        "## 1. Target Definition",
        "- **Binary Target (`suitability_label`)**: `1` = Suitable for immediate task assignment; `0` = Unsuitable.",
        "- **Concept Distinction**:",
        "  - *Eligibility*: Satisfying hard task gates (availability, minimum skill compatibility, travel distance, workload capacity, cancellation risk).",
        "  - *Predicted Suitability*: Model-estimated probability/label from pre-task features.",
        "  - *Selection & Completion*: Downstream customer choice and post-task outcomes (excluded from pre-task features and never conflated with suitability).",
        "",
        "## 2. Labeling Rules & Rationale",
        f"1. **Immediate Availability (`availability == {policy.require_availability}`)**: Unavailable helpers cannot accept immediate hyperlocal tasks.",
        f"2. **Minimum Skill Compatibility (`skill_match >= {policy.min_skill_match}`)**: Prevents assigning helpers who lack core or adjacent task skills.",
        f"3. **Distance Constraint (`distance_km <= {policy.max_distance_km}`)**: Hyperlocal tasks require practical travel distance.",
        f"4. **Workload Capacity (`current_workload <= {policy.max_current_workload}`)**: Overloaded helpers risk delays or non-fulfillment.",
        f"5. **Cancellation Risk (`cancellation_rate <= {policy.max_cancellation_rate}`)**: High historical cancellations indicate unreliability.",
        f"6. **Composite Operational Readiness (`score >= {policy.min_composite_score}`)**: Weighted blend of skill match (0.35), distance proximity (0.20), reliability (0.15), rating (0.10, with 0.65 neutral prior for new helpers with 0 completed jobs), low cancellation (0.10), response speed (0.05), and experience (0.05), minus overload penalty above 5 active jobs.",
        "",
        "## 3. Label Distribution",
        f"- **Total Records**: {total:,}",
        f"- **Suitable (`1`)**: {pos:,} ({pos / max(total, 1) * 100:.2f}%)",
        f"- **Unsuitable (`0`)**: {neg:,} ({neg / max(total, 1) * 100:.2f}%)",
        f"- **Label Provenance**: `{policy.label_source}`",
        "",
        "## 4. Limitations & Potential Rule Bias",
        "- Because labels are derived deterministically from input features, tree-based models can achieve artificially high accuracy by recovering the rule boundaries.",
        "- Fixed thresholds (e.g., `distance_km <= 20.0`) may not reflect city-specific density or task-specific travel tolerance.",
        "- Real-world deployment requires replacing synthetic labels with consent-based historical assignment and completion outcomes.",
    ]
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
