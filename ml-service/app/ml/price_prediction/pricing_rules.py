"""Configurable synthetic pricing assumptions and taxonomy for Model 4.

IMPORTANT:
All rates, multipliers, and ranges in this module are configurable simulation
assumptions for generating synthetic training data. They are NOT observed real-world
market prices from India or Tamil Nadu.

Target Definition:
``final_price`` = agreed service/labour charge in INR for the requested task,
before separately accounted taxes (GST), platform fees, discounts, or
separately billed hardware/materials.
"""

from __future__ import annotations

from dataclasses import dataclass, field

WORKFLOW_TYPES = (
    "customer_to_provider",
    "customer_to_helper",
    "provider_to_helper",
)

# Logically valid service categories per workflow
WORKFLOW_CATEGORIES: dict[str, tuple[str, ...]] = {
    "customer_to_provider": (
        "Electrician",
        "Plumber",
        "Carpenter",
        "Painter",
        "AC Technician",
        "Cleaning Service",
    ),
    "customer_to_helper": (
        "Furniture Moving",
        "Loading and Unloading",
        "Packing Assistance",
        "Gardening",
        "Event Setup",
        "General Labour",
        "Cleaning Assistance",
    ),
    "provider_to_helper": (
        "Construction Assistance",
        "Painting Assistance",
        "Loading and Unloading",
        "General Labour",
        "Event Setup",
        "Cleaning Assistance",
    ),
}

ALL_SERVICE_CATEGORIES: tuple[str, ...] = tuple(
    sorted({cat for cats in WORKFLOW_CATEGORIES.values() for cat in cats})
)

TASK_COMPLEXITIES = ("Low", "Medium", "High")
URGENCY_LEVELS = ("Normal", "Urgent", "Emergency")
DEMAND_LEVELS = ("Low", "Medium", "High")
TIME_OF_DAY_LEVELS = ("Morning", "Afternoon", "Evening", "Night")
DAY_TYPES = ("Weekday", "Weekend")
LOCATION_ZONES = ("Urban", "Semi-Urban", "Rural")


@dataclass(frozen=True)
class PricingAssumptions:
    """Configurable simulation parameters for synthetic INR labour pricing."""

    currency: str = "INR"
    data_source: str = "synthetic_rule_based"
    target_definition: str = (
        "Agreed service/labour charge in INR before taxes, platform fees, "
        "discounts, or separately billed materials."
    )

    # Simulation base hourly labour rates per worker (INR/hour)
    base_hourly_rates: dict[str, float] = field(
        default_factory=lambda: {
            "Electrician": 320.0,
            "Plumber": 310.0,
            "Carpenter": 330.0,
            "Painter": 280.0,
            "AC Technician": 380.0,
            "Cleaning Service": 260.0,
            "Furniture Moving": 220.0,
            "Loading and Unloading": 200.0,
            "Packing Assistance": 195.0,
            "Construction Assistance": 210.0,
            "Gardening": 190.0,
            "Event Setup": 215.0,
            "General Labour": 180.0,
            "Cleaning Assistance": 185.0,
            "Painting Assistance": 205.0,
        }
    )

    workflow_multipliers: dict[str, float] = field(
        default_factory=lambda: {
            "customer_to_provider": 1.12,
            "customer_to_helper": 1.00,
            "provider_to_helper": 0.92,
        }
    )

    complexity_multipliers: dict[str, float] = field(
        default_factory=lambda: {
            "Low": 0.90,
            "Medium": 1.00,
            "High": 1.25,
        }
    )

    urgency_multipliers: dict[str, float] = field(
        default_factory=lambda: {
            "Normal": 1.00,
            "Urgent": 1.18,
            "Emergency": 1.38,
        }
    )

    demand_multipliers: dict[str, float] = field(
        default_factory=lambda: {
            "Low": 0.94,
            "Medium": 1.00,
            "High": 1.15,
        }
    )

    location_zone_multipliers: dict[str, float] = field(
        default_factory=lambda: {
            "Urban": 1.12,
            "Semi-Urban": 1.00,
            "Rural": 0.88,
        }
    )

    time_of_day_multipliers: dict[str, float] = field(
        default_factory=lambda: {
            "Morning": 1.00,
            "Afternoon": 1.00,
            "Evening": 1.06,
            "Night": 1.18,
        }
    )

    day_type_multipliers: dict[str, float] = field(
        default_factory=lambda: {
            "Weekday": 1.00,
            "Weekend": 1.08,
        }
    )

    free_distance_km: float = 2.0
    travel_rate_per_km: float = 12.0
    basic_setup_allowance_inr: float = 75.0
    min_price_inr: float = 150.0
    noise_std_ratio: float = 0.06
