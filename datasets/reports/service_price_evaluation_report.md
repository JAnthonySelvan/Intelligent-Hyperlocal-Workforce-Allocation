# Service Price Prediction Evaluation Report (Model 4)

> **Preliminary Synthetic-Data Implementation**: All metrics below were measured on synthetic pricing data and do **not** represent verified real-world market pricing accuracy.

## 1. Split Summary
- **Train**: 3,401 records
- **Validation**: 771 records
- **Test (Untouched until final evaluation)**: 828 records

## 2. Baseline vs. XGBoost Regressor (Test Set, INR)
| Model | MAE (INR) | RMSE (INR) | Median AE (INR) | R² |
|---|---:|---:|---:|---:|
| Dummy (Mean) | 1409.50 | 1894.18 | 1242.28 | -0.0151 |
| Ridge Regression | 487.81 | 734.24 | 345.44 | 0.8475 |
| **XGBoost (Validation)** | 172.00 | 313.71 | 93.54 | 0.9779 |
| **XGBoost (Test)** | **165.83** | **280.99** | **100.03** | **0.9777** |

## 3. Metric Interpretation
- **MAE (165.83 INR)**: Average absolute difference between predicted and synthetic target price.
- **RMSE (280.99 INR)**: Penalizes large errors more heavily; higher than MAE due to high-price multi-worker/long-duration tasks.
- **R² (0.9777)**: Proportion of target variance explained relative to the mean baseline.
- **Mean Actual vs. Mean Predicted**: 2128.64 INR vs. 2132.69 INR.

## 4. Test Performance by Workflow
| Workflow | Count | MAE (INR) | RMSE (INR) | R² |
|---|---:|---:|---:|---:|
| customer_to_helper | 250 | 181.23 | 294.76 | 0.9731 |
| customer_to_provider | 413 | 148.78 | 251.77 | 0.9818 |
| provider_to_helper | 165 | 185.20 | 325.42 | 0.9740 |

## 5. Test Performance by Service Category
| Category | Count | MAE (INR) | RMSE (INR) | R² |
|---|---:|---:|---:|---:|
| AC Technician | 62 | 149.92 | 239.51 | 0.9811 |
| Carpenter | 71 | 138.54 | 201.08 | 0.9859 |
| Cleaning Assistance | 71 | 138.44 | 178.15 | 0.9857 |
| Cleaning Service | 53 | 234.68 | 339.62 | 0.9825 |
| Construction Assistance | 12 | 160.27 | 223.63 | 0.9560 |
| Electrician | 92 | 143.22 | 316.09 | 0.9698 |
| Event Setup | 67 | 264.97 | 451.24 | 0.9564 |
| Furniture Moving | 20 | 152.84 | 210.98 | 0.9730 |
| Gardening | 56 | 156.13 | 228.68 | 0.9865 |
| General Labour | 65 | 154.96 | 217.55 | 0.9684 |
| Loading and Unloading | 90 | 200.52 | 390.21 | 0.9706 |
| Packing Assistance | 21 | 226.70 | 284.67 | 0.9639 |
| Painter | 83 | 118.46 | 178.52 | 0.9901 |
| Painting Assistance | 13 | 129.10 | 174.85 | 0.9947 |
| Plumber | 52 | 132.08 | 186.13 | 0.9598 |
