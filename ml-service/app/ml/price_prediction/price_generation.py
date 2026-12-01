"""Synthetic price generation engine and documentation writer for Model 4."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from app.ml.price_prediction.pricing_rules import PricingAssumptions


def compute_synthetic_price(
    record: dict[str, Any],
    rng: np.random.Generator,
    assumptions: PricingAssumptions = PricingAssumptions(),
) -> float:
    """Compute a realistic synthetic INR service/labour price from task context.

    Does not charge distance twice and does not include separately billed
    material costs, platform fees, or taxes.
    """
    cat = str(record["service_category"])
    wf = str(record["workflow_type"])
    comp = str(record["task_complexity"])
    urg = str(record["urgency"])
    dem = str(record["demand_level"])
    zone = str(record["location_zone"])
    tod = str(record["time_of_day"])
    day = str(record["day_type"])

    duration = float(record["expected_duration_hours"])
    distance = float(record["distance_km"])
    workers = int(record["number_of_workers"])
    exp = float(record["worker_experience_years"])
    mat_req = int(record["material_required"])

    base_rate = assumptions.base_hourly_rates[cat]

    # Experience raises hourly skill premium slightly, but for Low/Medium tasks
    # experienced workers can finish slightly faster (non-monotonic total effect).
    exp_rate_factor = 1.0 + 0.014 * min(exp, 15.0)
    efficiency_factor = 0.94 if (exp >= 8.0 and comp in ("Low", "Medium")) else 1.0

    # Slight bulk efficiency for multi-worker teams
    effective_workers = float(workers) ** 0.94

    labour_core = (
        base_rate
        * duration
        * effective_workers
        * exp_rate_factor
        * efficiency_factor
        * assumptions.workflow_multipliers[wf]
        * assumptions.complexity_multipliers[comp]
        * assumptions.urgency_multipliers[urg]
        * assumptions.demand_multipliers[dem]
        * assumptions.location_zone_multipliers[zone]
        * assumptions.time_of_day_multipliers[tod]
        * assumptions.day_type_multipliers[day]
    )

    # Single travel charge beyond free radius (scaled mildly for multi-worker mobilization)
    billable_km = max(0.0, distance - assumptions.free_distance_km)
    travel_charge = billable_km * assumptions.travel_rate_per_km * (1.0 + 0.25 * max(0, workers - 1))

    # Small tool/consumable readiness allowance when worker brings basic setup
    setup_charge = assumptions.basic_setup_allowance_inr if mat_req == 1 else 0.0

    raw_total = labour_core + travel_charge + setup_charge
    noise_factor = float(np.clip(1.0 + rng.normal(0.0, assumptions.noise_std_ratio), 0.82, 1.18))
    final_price = max(assumptions.min_price_inr, raw_total * noise_factor)
    return round(float(final_price), 2)


def write_generation_rules_report(
    report_path: Path,
    assumptions: PricingAssumptions = PricingAssumptions(),
) -> None:
    """Document synthetic pricing assumptions and target definition."""
    report_path.parent.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Service Price Synthetic Generation Rules (Model 4)",
        "",
        "> **Simulation Disclaimer**: All rates and multipliers below are configurable simulation assumptions for generating synthetic training data. They do **not** represent verified real-world market prices in India or Tamil Nadu.",
        "",
        "## 1. Target Price Definition",
        f"- **Target (`final_price`, {assumptions.currency})**: {assumptions.target_definition}",
        "- Excluded from `final_price`: GST/taxes, platform commission, promotional discounts, and separately billed customer hardware/materials.",
        "",
        "## 2. Pricing Formula",
        "```text",
        "labour_core = base_hourly_rate(category)",
        "            * expected_duration_hours",
        "            * (number_of_workers ** 0.94)",
        "            * experience_rate_factor * efficiency_factor",
        "            * workflow_multiplier * complexity_multiplier",
        "            * urgency_multiplier * demand_multiplier",
        "            * location_zone_multiplier * time_of_day_multiplier * day_type_multiplier",
        "",
        "travel_charge = max(0, distance_km - 2.0) * 12.0 * (1 + 0.25 * (number_of_workers - 1))",
        "setup_charge  = 75.0 if material_required == 1 else 0.0",
        "final_price   = max(150.0, (labour_core + travel_charge + setup_charge) * N(1.0, 0.06))",
        "```",
        "",
        "## 3. Simulation Base Hourly Rates (INR/hr)",
        "| Service Category | Base Hourly Rate (INR) |",
        "|---|---:|",
    ]
    for cat, rate in assumptions.base_hourly_rates.items():
        lines.append(f"| {cat} | {rate:.2f} |")

    lines.extend(
        [
            "",
            "## 4. Context Multipliers",
            f"- **Workflow**: {assumptions.workflow_multipliers}",
            f"- **Complexity**: {assumptions.complexity_multipliers}",
            f"- **Urgency**: {assumptions.urgency_multipliers}",
            f"- **Demand**: {assumptions.demand_multipliers}",
            f"- **Location Zone**: {assumptions.location_zone_multipliers}",
            f"- **Time of Day**: {assumptions.time_of_day_multipliers}",
            f"- **Day Type**: {assumptions.day_type_multipliers}",
        ]
    )
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
