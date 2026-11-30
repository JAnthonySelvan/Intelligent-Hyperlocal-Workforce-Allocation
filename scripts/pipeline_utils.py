"""Shared utilities for the Model 1 dataset preparation pipeline."""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

SCHEMA_COLUMNS: list[str] = [
    "request_id",
    "request_text",
    "category",
    "language",
    "complexity",
    "intent_type",
    "generation_source",
    "labeling_source",
    "validation_status",
    "ambiguity_flag",
    "duplicate_flag",
]

VALID_CATEGORIES: list[str] = [
    "Electrician",
    "Plumber",
    "Carpenter",
    "Cleaning",
    "Helper",
    "Painter",
    "AC Technician",
]


def load_config(config_path: Path) -> dict[str, Any]:
    """Load YAML pipeline configuration."""
    return yaml.safe_load(config_path.read_text(encoding="utf-8"))


def load_category_definitions(path: Path) -> dict[str, Any]:
    """Load category definitions JSON."""
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_text(text: str) -> str:
    """Normalize text for exact/near duplicate comparisons."""
    cleaned = str(text or "").lower().strip()
    cleaned = re.sub(r"[^\w\s]", " ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.strip()


def contains_pii(text: str, pii_patterns: list[str]) -> bool:
    """Return True if any configured PII pattern matches the text."""
    for pattern in pii_patterns:
        if re.search(pattern, text):
            return True
    return False


def ensure_safe_to_overwrite(
    output_path: Path,
    allow_overwrite_approved: bool,
    force: bool,
) -> None:
    """Prevent silently overwriting datasets containing Human-reviewed rows."""
    if force or allow_overwrite_approved or not output_path.exists():
        return
    if output_path.suffix.lower() != ".csv":
        return
    try:
        df = pd.read_csv(output_path, dtype=str, keep_default_na=False)
    except Exception:
        return
    if "labeling_source" in df.columns:
        human_count = int((df["labeling_source"] == "Human-reviewed").sum())
        if human_count > 0:
            raise RuntimeError(
                f"Refusing to overwrite {output_path}: contains {human_count} "
                f"'Human-reviewed' records. Pass --force to override."
            )


def append_pipeline_log(log_path: Path, stage: str, details: dict[str, Any]) -> None:
    """Append a structured JSONL event to the pipeline run log."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        **details,
    }
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def write_csv_strict(df: pd.DataFrame, path: Path, columns: list[str] | None = None) -> None:
    """Write DataFrame to UTF-8 CSV with deterministic column ordering."""
    path.parent.mkdir(parents=True, exist_ok=True)
    out_df = df.copy()
    if columns is not None:
        out_df = out_df[columns]
    out_df.to_csv(path, index=False, encoding="utf-8", quoting=csv.QUOTE_MINIMAL)

