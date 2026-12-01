# Model 3: Helper Suitability Prediction (Random Forest Classifier)

> **Important Research Disclaimer**: This is a **preliminary synthetic-data implementation**. All training, validation, and test metrics reported below were measured on a controlled synthetic dataset (`datasets/raw/helper_suitability_synthetic.csv`) labeled by predefined operational rules. These metrics do **not** prove real-world workforce suitability performance; real-world validation requires consent-based application outcomes.

---

## 1. Model Overview
Model 3 predicts whether a helper is suitable (`1`) or unsuitable (`0`) for a specific task within the hyperlocal workforce allocation pipeline:
`Service Requirement -> Candidate Filtering (Location + Skills + Availability) -> Random Forest Suitability Prediction -> Context-Aware Re-ranking -> Top-K Suitable Helpers + Explanation`.

## 2. Why Random Forest Is Used
- Handles mixed numerical and one-hot encoded categorical features without requiring feature scaling.
- Captures non-linear interactions and hard operational thresholds (e.g., availability gates, distance bounds, workload limits) naturally.
- Provides calibrated class probabilities (`predict_proba`) for downstream context-aware re-ranking and supports global impurity & permutation importance analysis.
- *Note*: The standard scikit-learn `RandomForestClassifier` algorithm is used unmodified; the research contribution lies in the workforce context framework, feature engineering, candidate filtering, re-ranking, and evaluation.

## 3. Problem Definition
Given a `(task, helper)` pair and pre-task operational features, predict binary suitability `suitability_label` (`1 = Suitable`, `0 = Unsuitable`) and suitability probability.

## 4. Input Features (11 Pre-Task Features)
- **Numerical (10)**: `skill_match`, `distance_km`, `availability`, `experience_years`, `rating`, `completed_jobs`, `cancellation_rate`, `response_time_minutes`, `reliability_score`, `current_workload`.
- **Categorical (1)**: `required_skill` (9 task categories).
- **Excluded Identifiers & Provenance**: `record_id`, `task_id`, `helper_id`, `helper_skills`, `label_source`, `suitability_label`.
- **No Sensitive Attributes**: No caste, religion, gender, or protected attributes are included.
- **No Post-Outcome Leakage**: `completed_jobs`, `rating`, `reliability_score`, and `cancellation_rate` strictly represent pre-task historical statistics.

## 5. Target Definition
- `suitability_label = 1` (Suitable) vs `0` (Unsuitable), clearly distinguished from *eligibility* (hard gate satisfaction), *selection* (customer choice), and *successful completion* (post-task outcome).

## 6. Synthetic Data Generation Process
Implemented in `ml-service/app/ml/helper_suitability/generate_data.py`:
- Generated **5,000** unique `(task_id, helper_id)` records across 600 synthetic tasks and 400 synthetic helpers (`seed=42`).
- `skill_match` is computed from the domain relationship between `required_skill` and `helper_skills` (exact match, adjacent skill transfer, or unrelated).
- Covers 10 diverse scenario types (ideal match, unavailable, too far, low skill/close, experienced/overloaded, new capable helper, high rating/low reliability, moderate rating/strong history, high cancellation, mixed competing factors).

## 7. Labeling Methodology
Implemented in `ml-service/app/ml/helper_suitability/labeling.py` and documented in `datasets/reports/helper_suitability_labeling_report.md`:
- Hard gates: `availability == 1`, `skill_match >= 0.45`, `distance_km <= 20.0`, `current_workload <= 10`, `cancellation_rate <= 0.45`.
- Composite readiness score `>= 0.50` (new helpers with `completed_jobs == 0` receive a neutral `0.65` rating prior so they are not unfairly penalized).
- Class distribution: **2,083 Suitable (41.66%)**, **2,917 Unsuitable (58.34%)**.

## 8. Data Validation
Implemented in `ml-service/app/ml/helper_suitability/data_validation.py` (`datasets/reports/helper_suitability_validation_report.md`):
- Executed 12 quality checks (missing values, duplicate `record_id`, duplicate `(task_id, helper_id)` pairs, numeric types, infinities, ranges, valid skill categories, skill-match consistency, target domain).
- Result: **PASSED** — 5,000 valid records, 0 invalid records, 0 duplicates, 0 missing values.

## 9. Preprocessing
Implemented in `ml-service/app/ml/helper_suitability/preprocessing.py`:
- `ColumnTransformer` with `SimpleImputer(strategy="median")` on numerical features and `SimpleImputer(strategy="most_frequent")` + `OneHotEncoder(handle_unknown="ignore")` on `required_skill`.
- Saved inside `helper_suitability_pipeline.joblib` so training and FastAPI inference use identical transformations.

## 10. Train / Validation / Test Split
- **70% / 15% / 15% grouped by `helper_id`** (`seed=42`) to prevent helper-level profile memorization across splits:
  - **Train**: 3,430 records (`datasets/processed/helper_suitability_train.csv`)
  - **Validation**: 788 records (`datasets/processed/helper_suitability_validation.csv`)
  - **Test (untouched until final evaluation)**: 782 records (`datasets/processed/helper_suitability_test.csv`)

## 11–15. Baselines, Training, Hyperparameter Tuning & Experimental Results
Implemented in `train.py` and `evaluate.py` (`datasets/reports/helper_suitability_evaluation_report.md`):
- Tuned 4 Random Forest configurations on the validation split only; selected `n_estimators=300, max_depth=None, min_samples_split=4, min_samples_leaf=2, class_weight="balanced"` (`val_f1 = 0.9929`, `val_auc = 0.9997`).

| Model (Test Split, n=782) | Accuracy | Precision | Recall | F1-Score | ROC-AUC |
|---|---:|---:|---:|---:|---:|
| Dummy (Most Frequent) | 0.6355 | 0.0000 | 0.0000 | 0.0000 | 0.5000 |
| Simple Heuristic | 0.8133 | 0.6936 | 0.8737 | 0.7733 | N/A |
| **Random Forest (Test)** | **0.9872** | **0.9893** | **0.9754** | **0.9823** | **0.9995** |

## 16. Confusion Matrix Interpretation (Test Split)
- **TN = 494**, **TP = 278**, **FP = 3**, **FN = 7**.
- **False Positives (3)**: Helpers predicted suitable despite failing constraints — minimized (`precision = 0.9893`) to protect service reliability.
- **False Negatives (7)**: Capable helpers excluded (`recall = 0.9754`) — low exclusion rate while preserving strict eligibility.

## 17. Feature Importance
Saved in `datasets/reports/helper_suitability_feature_importance.csv` and `datasets/reports/helper_suitability_feature_importance.png`:
- Top held-out test permutation importances (F1 drop): `skill_match` (`0.21574`), `availability` (`0.20020`), `distance_km` (`0.17935`), `cancellation_rate` (`0.16951`), `current_workload` (`0.11072`).
- *Caveat*: Feature importance reflects predictive contribution under the synthetic labeling rules and does **not** prove causal effects.

## 18. FastAPI Integration
- `GET /api/v1/ml/helper-suitability/health`
- `POST /api/v1/ml/helper-suitability/predict`
- Implemented in `ml-service/app/api/routes/helper_suitability.py`, `ml-service/app/schemas/helper_suitability.py`, `ml-service/app/services/helper_suitability_service.py`, and registered in `ml-service/app/main.py` alongside Model 1.

## 19. Testing
Automated `pytest` suite in `tests/ml/test_helper_suitability.py` covering dataset generation, reproducibility, validation error detection, grouped split leakage prevention, training, artifact loading, API health/predict, invalid input rejection, and Model 1 non-regression.

## 20. Limitations
- Synthetic rule-derived labels cause tree models to recover deterministic thresholds, yielding high offline accuracy (`0.9872`) that must not be extrapolated to real-world performance.
- Fixed distance and workload thresholds do not yet adapt to city-specific density or urgency tiers.

## 21. Future Real-Data Validation Plan
1. Collect consent-based booking, acceptance, arrival, and completion logs from the live application.
2. Replace synthetic labels with observed pre-task suitability & completion outcomes.
3. Re-evaluate fairness across geographic zones and new vs. experienced helpers, and re-tune decision thresholds using real validation data.
