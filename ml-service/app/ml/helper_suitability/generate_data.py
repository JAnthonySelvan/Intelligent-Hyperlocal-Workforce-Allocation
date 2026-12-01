"""Controlled synthetic task-helper dataset generator for Model 3."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from app.ml.helper_suitability.labeling import (
    LabelingPolicy,
    apply_labeling_policy,
    write_labeling_report,
)

TASK_SKILLS = [
    "Loading and Unloading",
    "Furniture Moving",
    "Cleaning Assistance",
    "Construction Assistance",
    "Painting Assistance",
    "Gardening",
    "Plumbing Assistance",
    "Electrical Assistance",
    "General Labour",
]

# Domain skill adjacency pairs (partial transferability)
ADJACENT_SKILLS: dict[str, set[str]] = {
    "Loading and Unloading": {"Furniture Moving", "General Labour"},
    "Furniture Moving": {"Loading and Unloading", "General Labour"},
    "Cleaning Assistance": {"General Labour", "Gardening"},
    "Construction Assistance": {"General Labour", "Painting Assistance"},
    "Painting Assistance": {"Construction Assistance", "General Labour"},
    "Gardening": {"Cleaning Assistance", "General Labour"},
    "Plumbing Assistance": {"Construction Assistance", "General Labour"},
    "Electrical Assistance": {"Construction Assistance", "General Labour"},
    "General Labour": {
        "Loading and Unloading",
        "Furniture Moving",
        "Cleaning Assistance",
        "Construction Assistance",
    },
}


def compute_skill_match(
    required_skill: str,
    helper_skills: list[str],
    rng: np.random.Generator,
) -> float:
    """Compute meaningful skill compatibility in [0, 1] from skill relationship."""
    if required_skill in helper_skills:
        # Exact skill present: higher when helper is specialized or has strong overlap
        base = 0.82 if len(helper_skills) <= 3 else 0.74
        val = base + float(rng.uniform(0.0, 0.18))
        return round(min(1.0, val), 4)

    adj = ADJACENT_SKILLS.get(required_skill, set())
    overlap = len(adj.intersection(helper_skills))
    if overlap > 0:
        val = 0.38 + 0.12 * min(overlap, 2) + float(rng.uniform(-0.05, 0.12))
        return round(max(0.25, min(0.72, val)), 4)

    return round(float(rng.uniform(0.0, 0.25)), 4)


def generate_synthetic_dataset(
    n_records: int = 5000,
    seed: int = 42,
    out_csv: Path | None = Path("datasets/raw/helper_suitability_synthetic.csv"),
    labeling_report_path: Path | None = Path("datasets/reports/helper_suitability_labeling_report.md"),
) -> pd.DataFrame:
    """Generate ~5,000 diverse synthetic task-helper interaction records."""
    rng = np.random.default_rng(seed)

    n_tasks = 600
    n_helpers = 400
    task_ids = [f"T{idx:04d}" for idx in range(1, n_tasks + 1)]
    helper_ids = [f"H{idx:04d}" for idx in range(1, n_helpers + 1)]

    # Assign each task a required skill
    task_req_skill = {
        tid: str(rng.choice(TASK_SKILLS)) for tid in task_ids
    }

    # Build base helper profiles (without protected attributes)
    helper_profiles: dict[str, dict[str, object]] = {}
    for hid in helper_ids:
        k_skills = int(rng.integers(1, 5))
        skills = sorted(rng.choice(TASK_SKILLS, size=k_skills, replace=False).tolist())
        is_new = float(rng.random()) < 0.12
        exp = round(float(rng.uniform(0.0, 1.0) if is_new else rng.uniform(0.5, 20.0)), 2)
        jobs = 0 if is_new else int(rng.integers(3, 1001))
        rating = round(float(rng.uniform(3.2, 4.6) if is_new else rng.uniform(1.5, 5.0)), 2)
        cancel = round(float(rng.beta(1.5, 8.0)), 4)
        resp = round(float(rng.uniform(1.0, 120.0)), 1)
        rel = round(float(np.clip(1.0 - cancel * 0.7 + rng.normal(0, 0.08), 0.05, 1.0)), 4)
        helper_profiles[hid] = {
            "skills": skills,
            "experience_years": exp,
            "completed_jobs": jobs,
            "rating": rating,
            "cancellation_rate": cancel,
            "response_time_minutes": resp,
            "reliability_score": rel,
        }

    # Sample unique (task_id, helper_id) pairs across diverse scenarios
    pairs: set[tuple[str, str]] = set()
    rows: list[dict[str, object]] = []

    scenario_weights = [
        "high_match_ideal",         # 1. High skill match, short distance, available & reliable
        "high_match_unavailable",   # 2. High skill match but unavailable
        "high_match_far",           # 3. High skill match but very far away
        "low_match_close",          # 4. Low skill match but close
        "experienced_overloaded",   # 5. Experienced but overloaded
        "new_helper_capable",       # 6. New helper with good skills & availability
        "high_rating_low_rel",      # 7. High rating but poor reliability
        "moderate_rating_strong",   # 8. Moderate rating with strong completion history
        "high_cancellation",        # 9. High cancellation rate
        "mixed_competing",          # 10. Multiple competing factors
    ]

    while len(rows) < n_records:
        tid = str(rng.choice(task_ids))
        hid = str(rng.choice(helper_ids))
        if (tid, hid) in pairs:
            continue
        pairs.add((tid, hid))

        req_skill = task_req_skill[tid]
        prof = dict(helper_profiles[hid])
        h_skills = list(prof["skills"])  # type: ignore[arg-type]

        scenario = str(rng.choice(scenario_weights))
        avail = 1
        dist = round(float(rng.uniform(0.3, 18.0)), 2)
        workload = int(rng.integers(0, 7))
        exp = float(prof["experience_years"])  # type: ignore[arg-type]
        jobs = int(prof["completed_jobs"])  # type: ignore[arg-type]
        rating = float(prof["rating"])  # type: ignore[arg-type]
        cancel = float(prof["cancellation_rate"])  # type: ignore[arg-type]
        resp = float(prof["response_time_minutes"])  # type: ignore[arg-type]
        rel = float(prof["reliability_score"])  # type: ignore[arg-type]

        if scenario == "high_match_ideal":
            if req_skill not in h_skills:
                h_skills = sorted(list(set(h_skills[:2] + [req_skill])))
            dist = round(float(rng.uniform(0.2, 6.0)), 2)
            avail = 1
            rel = round(float(rng.uniform(0.75, 0.99)), 4)
            cancel = round(float(rng.uniform(0.0, 0.10)), 4)
            workload = int(rng.integers(0, 4))
        elif scenario == "high_match_unavailable":
            if req_skill not in h_skills:
                h_skills = sorted(list(set(h_skills[:2] + [req_skill])))
            avail = 0
            dist = round(float(rng.uniform(0.5, 8.0)), 2)
        elif scenario == "high_match_far":
            if req_skill not in h_skills:
                h_skills = sorted(list(set(h_skills[:2] + [req_skill])))
            dist = round(float(rng.uniform(20.5, 30.0)), 2)
            avail = 1
        elif scenario == "low_match_close":
            h_skills = [s for s in h_skills if s != req_skill] or ["General Labour"]
            if req_skill == "General Labour":
                h_skills = ["Gardening"]
            dist = round(float(rng.uniform(0.1, 3.5)), 2)
            avail = 1
        elif scenario == "experienced_overloaded":
            if req_skill not in h_skills:
                h_skills = sorted(list(set(h_skills[:2] + [req_skill])))
            exp = round(float(rng.uniform(6.0, 20.0)), 2)
            workload = int(rng.integers(9, 16))
            avail = 1
        elif scenario == "new_helper_capable":
            if req_skill not in h_skills:
                h_skills = sorted(list(set(h_skills[:1] + [req_skill])))
            jobs = int(rng.integers(0, 5))
            exp = round(float(rng.uniform(0.0, 1.5)), 2)
            avail = 1
            dist = round(float(rng.uniform(0.5, 8.0)), 2)
            rel = round(float(rng.uniform(0.70, 0.95)), 4)
            cancel = round(float(rng.uniform(0.0, 0.08)), 4)
            workload = int(rng.integers(0, 3))
        elif scenario == "high_rating_low_rel":
            rating = round(float(rng.uniform(4.4, 5.0)), 2)
            rel = round(float(rng.uniform(0.10, 0.40)), 4)
            cancel = round(float(rng.uniform(0.35, 0.75)), 4)
        elif scenario == "moderate_rating_strong":
            if req_skill not in h_skills:
                h_skills = sorted(list(set(h_skills[:2] + [req_skill])))
            rating = round(float(rng.uniform(3.4, 4.1)), 2)
            jobs = int(rng.integers(150, 900))
            rel = round(float(rng.uniform(0.78, 0.96)), 4)
            cancel = round(float(rng.uniform(0.01, 0.12)), 4)
        elif scenario == "high_cancellation":
            cancel = round(float(rng.uniform(0.45, 0.95)), 4)
            rel = round(float(rng.uniform(0.15, 0.45)), 4)
        else:
            avail = int(rng.choice([0, 1], p=[0.2, 0.8]))
            dist = round(float(rng.uniform(0.2, 26.0)), 2)
            workload = int(rng.integers(0, 12))
            resp = round(float(rng.uniform(1.0, 180.0)), 1)

        skill_match = compute_skill_match(req_skill, h_skills, rng)
        rec_id = f"HS{len(rows) + 1:05d}"
        rows.append(
            {
                "record_id": rec_id,
                "task_id": tid,
                "helper_id": hid,
                "required_skill": req_skill,
                "helper_skills": "|".join(h_skills),
                "skill_match": skill_match,
                "distance_km": dist,
                "availability": avail,
                "experience_years": exp,
                "rating": rating,
                "completed_jobs": jobs,
                "cancellation_rate": cancel,
                "response_time_minutes": resp,
                "reliability_score": rel,
                "current_workload": workload,
            }
        )

    df = pd.DataFrame(rows)
    policy = LabelingPolicy()
    df = apply_labeling_policy(df, policy)

    if out_csv is not None:
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(out_csv, index=False)

    if labeling_report_path is not None:
        write_labeling_report(df, labeling_report_path, policy)

    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Model 3 synthetic dataset.")
    parser.add_argument("--n-records", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    df = generate_synthetic_dataset(n_records=args.n_records, seed=args.seed)
    counts = df["suitability_label"].value_counts().to_dict()
    print(f"Generated {len(df)} synthetic records -> datasets/raw/helper_suitability_synthetic.csv")
    print(f"Label counts: {counts}")


if __name__ == "__main__":
    main()
