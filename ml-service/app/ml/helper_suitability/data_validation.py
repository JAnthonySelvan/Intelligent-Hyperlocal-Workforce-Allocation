"""Data quality validation for Model 3 helper suitability dataset."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from app.ml.helper_suitability.generate_data import TASK_SKILLS

REQUIRED_COLUMNS = [
    "record_id",
    "task_id",
    "helper_id",
    "required_skill",
    "helper_skills",
    "skill_match",
    "distance_km",
    "availability",
    "experience_years",
    "rating",
    "completed_jobs",
    "cancellation_rate",
    "response_time_minutes",
    "reliability_score",
    "current_workload",
    "suitability_label",
    "label_source",
]

NUMERIC_COLUMNS = [
    "skill_match",
    "distance_km",
    "availability",
    "experience_years",
    "rating",
    "completed_jobs",
    "cancellation_rate",
    "response_time_minutes",
    "reliability_score",
    "current_workload",
    "suitability_label",
]


@dataclass
class ValidationResult:
    is_valid: bool
    total_records: int
    valid_records: int
    invalid_records: int
    duplicate_record_ids: int
    duplicate_task_helper_pairs: int
    missing_values: dict[str, int]
    class_counts: dict[int, int]
    errors: list[str]


def validate_helper_suitability_df(
    df: pd.DataFrame,
    report_path: Path | None = Path("datasets/reports/helper_suitability_validation_report.md"),
) -> ValidationResult:
    """Run all 12 data quality checks without silently dropping invalid rows."""
    errors: list[str] = []

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        errors.append(f"Missing required columns: {missing_cols}")
        return ValidationResult(
            is_valid=False,
            total_records=len(df),
            valid_records=0,
            invalid_records=len(df),
            duplicate_record_ids=0,
            duplicate_task_helper_pairs=0,
            missing_values={},
            class_counts={},
            errors=errors,
        )

    total_records = len(df)
    missing_values = {c: int(df[c].isna().sum()) for c in REQUIRED_COLUMNS}
    total_missing = sum(missing_values.values())
    if total_missing > 0:
        errors.append(f"Missing values detected: { {k: v for k, v in missing_values.items() if v > 0} }")

    dup_record_ids = int(df["record_id"].duplicated().sum())
    if dup_record_ids > 0:
        errors.append(f"Duplicate record_id count: {dup_record_ids}")

    dup_pairs = int(df.duplicated(subset=["task_id", "helper_id"]).sum())
    if dup_pairs > 0:
        errors.append(f"Duplicate (task_id, helper_id) pairs: {dup_pairs}")

    # Numeric type & finite checks
    invalid_row_mask = pd.Series(False, index=df.index)
    for col in NUMERIC_COLUMNS:
        series = pd.to_numeric(df[col], errors="coerce")
        bad_num = series.isna() | ~np.isfinite(series.fillna(0.0))
        if bad_num.any():
            errors.append(f"Non-numeric or infinite values in {col}: {int(bad_num.sum())}")
            invalid_row_mask |= bad_num

    # Range checks
    range_rules = [
        ("skill_match", (df["skill_match"] < 0.0) | (df["skill_match"] > 1.0)),
        ("distance_km", (df["distance_km"] < 0.0) | (df["distance_km"] > 100.0)),
        ("availability", ~df["availability"].isin([0, 1])),
        ("experience_years", (df["experience_years"] < 0.0) | (df["experience_years"] > 50.0)),
        ("rating", (df["rating"] < 1.0) | (df["rating"] > 5.0)),
        ("completed_jobs", df["completed_jobs"] < 0),
        ("cancellation_rate", (df["cancellation_rate"] < 0.0) | (df["cancellation_rate"] > 1.0)),
        ("response_time_minutes", df["response_time_minutes"] < 0.0),
        ("reliability_score", (df["reliability_score"] < 0.0) | (df["reliability_score"] > 1.0)),
        ("current_workload", df["current_workload"] < 0),
        ("suitability_label", ~df["suitability_label"].isin([0, 1])),
    ]
    for col, bad_mask in range_rules:
        n_bad = int(bad_mask.sum())
        if n_bad > 0:
            errors.append(f"Range/domain violation in {col}: {n_bad} rows")
            invalid_row_mask |= bad_mask

    # Category & consistency checks
    bad_skill_cat = ~df["required_skill"].isin(TASK_SKILLS)
    if bad_skill_cat.any():
        errors.append(f"Invalid required_skill values: {int(bad_skill_cat.sum())}")
        invalid_row_mask |= bad_skill_cat

    empty_helper_skills = df["helper_skills"].astype(str).str.strip() == ""
    if empty_helper_skills.any():
        errors.append(f"Empty helper_skills rows: {int(empty_helper_skills.sum())}")
        invalid_row_mask |= empty_helper_skills

    # Consistency: if required_skill is in helper_skills, skill_match must be >= 0.5
    inconsistent_skill = df.apply(
        lambda r: (str(r["required_skill"]) in str(r["helper_skills"]).split("|"))
        and float(r["skill_match"]) < 0.5,
        axis=1,
    )
    if inconsistent_skill.any():
        errors.append(
            f"Skill consistency violation (exact match with skill_match < 0.5): {int(inconsistent_skill.sum())}"
        )
        invalid_row_mask |= inconsistent_skill

    invalid_records = int(invalid_row_mask.sum())
    valid_records = total_records - invalid_records
    class_counts = {int(k): int(v) for k, v in df["suitability_label"].value_counts().to_dict().items()}
    is_valid = len(errors) == 0

    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        lines = [
            "# Helper Suitability Dataset Validation Report (Model 3)",
            "",
            f"- **Validation Status**: {'PASSED' if is_valid else 'FAILED'}",
            f"- **Total Records**: {total_records:,}",
            f"- **Valid Records**: {valid_records:,}",
            f"- **Invalid Records**: {invalid_records:,}",
            f"- **Duplicate `record_id`**: {dup_record_ids}",
            f"- **Duplicate `(task_id, helper_id)` Pairs**: {dup_pairs}",
            f"- **Total Missing Values**: {total_missing}",
            f"- **Class Counts**: Suitable (`1`) = {class_counts.get(1, 0):,}, Unsuitable (`0`) = {class_counts.get(0, 0):,}",
            "",
            "## Validation Errors",
        ]
        if errors:
            lines.extend([f"- {e}" for e in errors])
        else:
            lines.append("- None (all 12 data quality checks passed).")
        report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return ValidationResult(
        is_valid=is_valid,
        total_records=total_records,
        valid_records=valid_records,
        invalid_records=invalid_records,
        duplicate_record_ids=dup_record_ids,
        duplicate_task_helper_pairs=dup_pairs,
        missing_values=missing_values,
        class_counts=class_counts,
        errors=errors,
    )
