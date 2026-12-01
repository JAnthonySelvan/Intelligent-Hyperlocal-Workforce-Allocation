# Model 4: Service Price Prediction (XGBoost Regressor)

> **Preliminary Synthetic-Data Implementation**: All training, validation, and test metrics reported below were measured on a controlled synthetic dataset (`datasets/raw/service_price_synthetic.csv`). The model currently learns the configured synthetic pricing assumptions and does **not** represent verified real-world market prices in India or Tamil Nadu.

---

## 1. Model Overview
Model 4 estimates the agreed service/labour price in **Indian Rupees (INR)** for a requested task across all three platform workflows:
1. `customer_to_provider`
2. `customer_to_helper`
3. `provider_to_helper`

## 2. Problem Definition
Supervised regression predicting `final_price` (INR) from pre-booking task, workforce, location, demand, and time context features.

## 3. Why XGBoost Regressor Is Used
- Captures multiplicative interactions (e.g., `duration × workers × category_rate × complexity × urgency`) that linear models cannot represent directly without manual interaction terms.
- Handles mixed numerical and one-hot encoded categorical features cleanly and supports early stopping on validation data.
- *Note*: Standard `XGBRegressor` is used unmodified; the research contribution lies in the domain-specific feature schema, workflow taxonomy, pricing context, FastAPI integration, and experimental evaluation.

## 4. Target Definition
`final_price` = agreed service/labour charge in INR for the requested task, **before** separately accounted GST/taxes, platform fees, discounts, or separately billed hardware/materials.

## 5. Pricing Assumptions & Synthetic Generation
Configured in `ml-service/app/ml/price_prediction/pricing_rules.py` and `price_generation.py` (documented in `datasets/reports/service_price_generation_rules.md`):
- Category base hourly rates (simulation assumptions), `(number_of_workers ** 0.94)` team scaling, experience rate + efficiency factor, workflow/complexity/urgency/demand/zone/time-of-day/day-type multipliers, single non-duplicated travel charge beyond 2 km (`12 INR/km`), basic setup allowance (`75 INR` when `material_required=1`), and `±6%` Gaussian noise.
- Generated **5,000** records across 1,250 scenario templates (`booking_scenario_id`, `seed=42`).

## 6–7. Feature Descriptions (13 Pre-Booking Inputs)
- **Numerical (5)**: `expected_duration_hours`, `distance_km`, `number_of_workers`, `worker_experience_years`, `material_required`.
- **Categorical (8)**: `workflow_type`, `service_category`, `task_complexity`, `urgency`, `demand_level`, `time_of_day`, `day_type`, `location_zone`.
- **Excluded**: `record_id`, `booking_scenario_id`, `data_source`, `final_price`.

## 8. Data Validation
Implemented in `data_validation.py` (`datasets/reports/service_price_validation_report.md`):
- **PASSED**: 5,000 valid records, 0 invalid records, 0 duplicates, 0 missing values, 100% workflow–category consistency.

## 9–10. Preprocessing & Grouped Splitting
- `ColumnTransformer` with median numeric imputation + most-frequent categorical imputation + `OneHotEncoder(handle_unknown="ignore")`, saved inside `models/price_prediction/xgboost_price_pipeline.joblib`.
- `GroupShuffleSplit` on `booking_scenario_id` (`seed=42`) to prevent scenario-template leakage:
  - **Train**: 3,401 (68.02%)
  - **Validation**: 771 (15.42%)
  - **Test (untouched until final evaluation)**: 828 (16.56%)
  *(Grouped splitting shifts counts slightly from exact 70/15/15 because all records sharing a `booking_scenario_id` are kept together.)*

## 11–15. Baselines, Tuning & Actual Evaluation Results
Tuned 4 XGBoost configurations on validation with `early_stopping_rounds=30`; selected `max_depth=4, learning_rate=0.05, n_estimators=400, subsample=0.85, colsample_bytree=0.85, min_child_weight=3, reg_alpha=0.1, reg_lambda=1.0` (`val_RMSE = 313.71 INR`, `val_R2 = 0.9779`).

| Model (Test Split, n=828) | MAE (INR) | RMSE (INR) | Median AE (INR) | R² |
|---|---:|---:|---:|---:|
| Dummy (Mean) | 1409.50 | 1894.18 | 1242.28 | -0.0151 |
| Ridge Regression | 487.81 | 734.24 | 345.44 | 0.8475 |
| **XGBoost Regressor** | **165.83** | **280.99** | **100.03** | **0.9777** |

- **MAE (165.83 INR)**: Average absolute difference between predicted and synthetic price.
- **RMSE (280.99 INR)**: Penalizes larger errors on high-value multi-worker/long-duration tasks.
- **R² (0.9777)**: Explains 97.77% of target variance on the held-out test set (vs. 84.75% for linear Ridge Regression).

## 16. Error Analysis
Documented in `datasets/reports/service_price_error_analysis.md`:
- Overall mean signed error (Predicted − Actual): `+4.05 INR` (near-zero bias).
- Low duration (`<= 2h`): `MAE = 80.76 INR`; Long duration (`> 5h`): `MAE = 347.36 INR` (proportional to higher total prices).
- Single-worker tasks: `MAE = 119.06 INR`; Multi-worker tasks: `MAE = 222.62 INR`.

## 17. Feature Importance
Saved in `datasets/reports/service_price_feature_importance.csv` and `.png`, along with `service_price_actual_vs_predicted.png` and `service_price_residuals.png`:
- Top validation permutation importances (RMSE increase in INR when permuted): `expected_duration_hours` (`1860.67`), `number_of_workers` (`1432.05`), `workflow_type` (`446.96`), `task_complexity` (`262.77`), `urgency` (`223.07`).
- *Caveat*: Importance reflects predictive contribution under the synthetic pricing rules, not causal real-world market effects.

## 18. FastAPI Integration & 19. Testing
- `GET /api/v1/ml/price-prediction/health`
- `POST /api/v1/ml/price-prediction/predict`
- Full `pytest -v` suite: **13 passed in 10.04s** (3 Model 1 tests + 5 Model 3 tests + 5 Model 4 tests).

## 20–21. Limitations & Future Real-Data Strategy
- Synthetic pricing assumptions cannot capture regional wage negotiations, seasonal spikes, or unmodeled task subtleties.
- Future deployment requires logging consent-based agreed booking prices and retraining the identical pipeline on observed transactions.
