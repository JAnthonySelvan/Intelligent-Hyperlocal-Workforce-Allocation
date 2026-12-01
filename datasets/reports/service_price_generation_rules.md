# Service Price Synthetic Generation Rules (Model 4)

> **Simulation Disclaimer**: All rates and multipliers below are configurable simulation assumptions for generating synthetic training data. They do **not** represent verified real-world market prices in India or Tamil Nadu.

## 1. Target Price Definition
- **Target (`final_price`, INR)**: Agreed service/labour charge in INR before taxes, platform fees, discounts, or separately billed materials.
- Excluded from `final_price`: GST/taxes, platform commission, promotional discounts, and separately billed customer hardware/materials.

## 2. Pricing Formula
```text
labour_core = base_hourly_rate(category)
            * expected_duration_hours
            * (number_of_workers ** 0.94)
            * experience_rate_factor * efficiency_factor
            * workflow_multiplier * complexity_multiplier
            * urgency_multiplier * demand_multiplier
            * location_zone_multiplier * time_of_day_multiplier * day_type_multiplier

travel_charge = max(0, distance_km - 2.0) * 12.0 * (1 + 0.25 * (number_of_workers - 1))
setup_charge  = 75.0 if material_required == 1 else 0.0
final_price   = max(150.0, (labour_core + travel_charge + setup_charge) * N(1.0, 0.06))
```

## 3. Simulation Base Hourly Rates (INR/hr)
| Service Category | Base Hourly Rate (INR) |
|---|---:|
| Electrician | 320.00 |
| Plumber | 310.00 |
| Carpenter | 330.00 |
| Painter | 280.00 |
| AC Technician | 380.00 |
| Cleaning Service | 260.00 |
| Furniture Moving | 220.00 |
| Loading and Unloading | 200.00 |
| Packing Assistance | 195.00 |
| Construction Assistance | 210.00 |
| Gardening | 190.00 |
| Event Setup | 215.00 |
| General Labour | 180.00 |
| Cleaning Assistance | 185.00 |
| Painting Assistance | 205.00 |

## 4. Context Multipliers
- **Workflow**: {'customer_to_provider': 1.12, 'customer_to_helper': 1.0, 'provider_to_helper': 0.92}
- **Complexity**: {'Low': 0.9, 'Medium': 1.0, 'High': 1.25}
- **Urgency**: {'Normal': 1.0, 'Urgent': 1.18, 'Emergency': 1.38}
- **Demand**: {'Low': 0.94, 'Medium': 1.0, 'High': 1.15}
- **Location Zone**: {'Urban': 1.12, 'Semi-Urban': 1.0, 'Rural': 0.88}
- **Time of Day**: {'Morning': 1.0, 'Afternoon': 1.0, 'Evening': 1.06, 'Night': 1.18}
- **Day Type**: {'Weekday': 1.0, 'Weekend': 1.08}
