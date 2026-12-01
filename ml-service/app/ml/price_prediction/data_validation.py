"""Data quality validation for Model 4 (Service Price Prediction)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from app.ml.price_prediction.pricing_rules import (
    ALL_SERVICE_CATEGORIES,
    DAY_TYPES,
    DEMAND_LEVELS,
    LOCATION_ZONES,
    TASK_COMPLEXITIES,
    TIME_OF_DAY_LEVELS,
    URGENCY_LEVELS,
    WORKFLOW_CATEGORIES,
    WORKFLOW_TYPES,
)

REQUIRED_COLUMNS = [
    "record_id",
    "booking_scenario_id",
    "workflow_type",
    "service_category",
    "task_complexity",
    "expected_duration_hours",
    "distance_km",
    "number_of_workers",
    "urgency",
    "demand_level",
    "worker_experience_years",
    "time_of_day",
    "day_type",
    "location_zone",
    "material_required",
    "final_price",
    "data_source",
]

NUMERIC_COLUMNS = [
    "expected_duration_hours",
    "distance_km",
    "number_of_workers",
    "worker_experience_years",
    "material_required",
    "final_price",
]


@dataclass
class PriceValidationResult:
    is_valid: bool
    total_records: int
    valid_records: int
    invalid_records: int
    duplicate_records: int
    missing_values: dict[str, int]
    errors: list[str]


def validate_service_price_df(
    df: pd.DataFrame,
    report_path: Path | None = Path("datasets/reports/service_price_validation_report.md"),
) -> PriceValidationResult:
    """Validate synthetic service price dataset without silently dropping invalid rows."""
    errors: list[str] = []
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        errors.append(f"Missing required columns: {missing_cols}")
        return PriceValidationResult(
            is_valid=False,
            total_records=len(df),
            valid_records=0,
            invalid_records=len(df),
            duplicate_records=0,
            missing_values={},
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

    invalid_mask = pd.Series(False, index=df.index)

    # Numeric type & finite checks
    for col in NUMERIC_COLUMNS:
        s = pd.to_numeric(df[col], errors="coerce")
        bad = s.isna() | ~np.isfinite(s.fillna(0.0))
        if bad.any():
            errors.append(f"Non-numeric or infinite values in {col}: {int(bad.sum())}")
            invalid_mask |= bad

    # Numeric range checks
    range_checks = [
        ("expected_duration_hours", df["expected_duration_hours"] <= 0),
        ("distance_km", df["distance_km"] < 0),
        ("number_of_workers", df["number_of_workers"] < 1),
        ("worker_experience_years", df["worker_experience_years"] < 0),
        ("material_required", ~df["material_required"].isin([0, 1])),
        ("final_price", df["final_price"] <= 0),
    ]
    for col, bad in range_checks:
        if bad.any():
            errors.append(f"Range violation in {col}: {int(bad.sum())} rows")
            invalid_mask |= bad

    # Categorical checks
    cat_checks = [
        ("workflow_type", ~df["workflow_type"].isin(WORKFLOW_TYPES)),
        ("service_category", ~df["service_category"].isin(ALL_SERVICE_CATEGORIES)),
        ("task_complexity", ~df["task_complexity"].isin(TASK_COMPLEXITIES)),
        ("urgency", ~df["urgency"].isin(URGENCY_LEVELS)),
        ("demand_level", ~df["demand_level"].isin(DEMAND_LEVELS)),
        ("time_of_day", ~df["time_of_day"].isin(TIME_OF_DAY_LEVELS)),
        ("day_type", ~df["day_type"].isin(DAY_TYPES)),
        ("location_zone", ~df["location_zone"].isin(LOCATION_ZONES)),
    ]
    for col, bad in cat_checks:
        if bad.any():
            errors.append(f"Invalid category values in {col}: {int(bad.sum())} rows")
            invalid_mask |= bad

    # Workflow <-> category consistency check
    bad_wf_cat = df.apply(
        lambda r: str(r["service_category"]) not in WORKFLOW_CATEGORIES.get(str(r["workflow_type"]), ()),
        axis=1,
    )
    if bad_wf_cat.any():
        errors.append(f"Workflow-category mismatch rows: {int(bad_wf_cat.sum())}")
        invalid_mask |= bad_wf_cat

    invalid_records = int(invalid_mask.sum())
    valid_records = total_records - invalid_records
    is_valid = len(errors) == 0

    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        wf_counts = df["workflow_type"].value_counts().to_dict()
        cat_counts = df["service_category"].value_counts().to_dict()
        lines = [
            "# Service Price Dataset Validation Report (Model 4)",
            "",
            f"- **Validation Status**: {'PASSED' if is_valid else 'FAILED'}",
            f"- **Total Records**: {total_records:,}",
            f"- **Valid Records**: {valid_records:,}",
            f"- **Invalid Records**: {invalid_records:,}",
            f"- **Duplicate `record_id`**: {dup_record_ids}",
            f"- **Total Missing Values**: {total_missing}",
            "",
            "## Feature & Target Ranges",
            f"- `expected_duration_hours`: {df['expected_duration_hours'].min():.2f} – {df['expected_duration_hours'].max():.2f} hrs",
            f"- `distance_km`: {df['distance_km'].min():.2f} – {df['distance_km'].max():.2f} km",
            f"- `number_of_workers`: {int(df['number_of_workers'].min())} – {int(df['number_of_workers'].max())}",
            f"- `worker_experience_years`: {df['worker_experience_years'].min():.2f} – {df['worker_experience_years'].max():.2f} yrs",
            f"- `final_price` (INR): min={df['final_price'].min():.2f}, median={df['final_price'].median():.2f}, mean={df['final_price'].mean():.2f}, max={df['final_price'].max():.2f}",
            "",
            "## Workflow Distribution",
            "| Workflow | Count |",
            "|---|---:|",
        ]
        for k, v in wf_counts.items():
            lines.append(f"| {k} | {v:,} |")

        lines.extend(["", "## Service Category Distribution", "| Category | Count |", "|---|---:|"])
        for k, v in cat_counts.items():
            lines.append(f"| {k} | {v:,} |")

        lines.extend(["", "## Validation Errors"])
        if errors:
            lines.extend([f"- {e}" for e in errors])
        else:
            lines.append("- None (all 16 validation checks passed).")

        report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    return PriceValidationResult(
        is_valid=is_valid,
        total_records=total_records,
        valid_records=valid_records,
        invalid_records=invalid_records,
        duplicate_records=dup_record_ids,
        missing_values=missing_values,
        errors=errors,
    )
