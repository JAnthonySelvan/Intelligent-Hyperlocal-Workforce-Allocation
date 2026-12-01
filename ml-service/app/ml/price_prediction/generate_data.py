"""Controlled synthetic dataset generator for Model 4 (Service Price Prediction)."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from app.ml.price_prediction.price_generation import (
    compute_synthetic_price,
    write_generation_rules_report,
)
from app.ml.price_prediction.pricing_rules import (
    DAY_TYPES,
    DEMAND_LEVELS,
    LOCATION_ZONES,
    TASK_COMPLEXITIES,
    TIME_OF_DAY_LEVELS,
    URGENCY_LEVELS,
    WORKFLOW_CATEGORIES,
    WORKFLOW_TYPES,
    PricingAssumptions,
)


def generate_service_price_dataset(
    n_records: int = 5000,
    seed: int = 42,
    out_csv: Path | None = Path("datasets/raw/service_price_synthetic.csv"),
    rules_report_path: Path | None = Path("datasets/reports/service_price_generation_rules.md"),
) -> pd.DataFrame:
    """Generate ~5,000 synthetic task pricing records across all 3 workflows."""
    rng = np.random.default_rng(seed)
    assumptions = PricingAssumptions()

    # ~1,250 scenario templates so grouped splitting prevents template leakage
    n_templates = max(250, n_records // 4)
    templates: list[dict[str, object]] = []
    for t_idx in range(1, n_templates + 1):
        wf = str(rng.choice(WORKFLOW_TYPES, p=[0.42, 0.34, 0.24]))
        cat = str(rng.choice(WORKFLOW_CATEGORIES[wf]))
        comp = str(rng.choice(TASK_COMPLEXITIES, p=[0.35, 0.45, 0.20]))
        zone = str(rng.choice(LOCATION_ZONES, p=[0.55, 0.30, 0.15]))
        templates.append(
            {
                "booking_scenario_id": f"SCN{t_idx:04d}",
                "workflow_type": wf,
                "service_category": cat,
                "task_complexity": comp,
                "location_zone": zone,
            }
        )

    rows: list[dict[str, object]] = []
    for idx in range(1, n_records + 1):
        tpl = templates[int(rng.integers(0, len(templates)))]
        wf = str(tpl["workflow_type"])
        comp = str(tpl["task_complexity"])

        # Realistic duration by complexity
        if comp == "Low":
            duration = round(float(rng.uniform(0.5, 2.5)), 2)
        elif comp == "Medium":
            duration = round(float(rng.uniform(1.5, 5.5)), 2)
        else:
            duration = round(float(rng.uniform(3.0, 10.0)), 2)

        # Realistic worker count by workflow
        if wf == "customer_to_provider":
            workers = int(rng.choice([1, 2], p=[0.82, 0.18]))
        elif wf == "customer_to_helper":
            workers = int(rng.choice([1, 2, 3, 4], p=[0.35, 0.40, 0.18, 0.07]))
        else:  # provider_to_helper
            workers = int(rng.choice([1, 2, 3, 4, 5, 6], p=[0.15, 0.30, 0.25, 0.15, 0.10, 0.05]))

        distance = round(float(rng.uniform(0.3, 25.0)), 2)
        urgency = str(rng.choice(URGENCY_LEVELS, p=[0.65, 0.25, 0.10]))
        demand = str(rng.choice(DEMAND_LEVELS, p=[0.28, 0.48, 0.24]))
        exp = round(float(rng.uniform(0.0, 18.0)), 2)
        tod = str(rng.choice(TIME_OF_DAY_LEVELS, p=[0.35, 0.35, 0.22, 0.08]))
        day_type = str(rng.choice(DAY_TYPES, p=[0.68, 0.32]))
        mat_req = int(rng.choice([0, 1], p=[0.60, 0.40]))

        rec: dict[str, object] = {
            "record_id": f"SP{idx:05d}",
            "booking_scenario_id": tpl["booking_scenario_id"],
            "workflow_type": wf,
            "service_category": tpl["service_category"],
            "task_complexity": comp,
            "expected_duration_hours": duration,
            "distance_km": distance,
            "number_of_workers": workers,
            "urgency": urgency,
            "demand_level": demand,
            "worker_experience_years": exp,
            "time_of_day": tod,
            "day_type": day_type,
            "location_zone": tpl["location_zone"],
            "material_required": mat_req,
        }
        rec["final_price"] = compute_synthetic_price(rec, rng, assumptions)
        rec["data_source"] = assumptions.data_source
        rows.append(rec)

    df = pd.DataFrame(rows)

    if out_csv is not None:
        out_csv.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(out_csv, index=False)

    if rules_report_path is not None:
        write_generation_rules_report(rules_report_path, assumptions)

    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Model 4 synthetic price dataset.")
    parser.add_argument("--n-records", type=int, default=5000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    df = generate_service_price_dataset(n_records=args.n_records, seed=args.seed)
    print(f"Generated {len(df)} records -> datasets/raw/service_price_synthetic.csv")
    print(f"Workflow counts: {df['workflow_type'].value_counts().to_dict()}")
    print(f"Price range (INR): min={df['final_price'].min():.2f}, mean={df['final_price'].mean():.2f}, max={df['final_price'].max():.2f}")


if __name__ == "__main__":
    main()
