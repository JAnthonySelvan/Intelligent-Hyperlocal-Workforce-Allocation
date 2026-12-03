# Complete Machine Learning Model Inventory and Status Report

**Project:** Intelligent Hyperlocal Workforce Allocation and Service Recommendation System Using Machine Learning  
**Repository:** `Intelligent-Hyperlocal-Workforce-Allocation`  
**Git Base Commit & State:** `main` @ `e386b3c` + **Phase A Stabilization Working Tree** (`10` modified tracked files under `ml-service/` and `tests/ml/`, uncommitted)  
**Updated:** 2026-12-03 (Post-Phase A Verification)  

> **Scope & Accuracy Notice:** This report reflects actual source code, datasets, saved artifacts, dependency state, and executed test results after Phase A ML service stabilization. Existing trained model artifacts (`models/*.joblib`), datasets (`datasets/`), and checked-in validation reports were preserved unmodified without retraining.

---

## Executive Environment & Verification Snapshot

- **Python Environment (`.venv`)**: Python `3.13.14`
- **Installed Key Packages**: `fastapi 0.165.0`, `uvicorn 0.55.0`, `pydantic 2.14.4`, `numpy 2.5.5`, `pandas 3.1.2`, `scipy 1.18.1`, `scikit-learn 1.8.0` (pinned `==1.8.0` in `ml-service/requirements.txt`), `xgboost 3.4.1` (`xgboost>=2.0.0` in `ml-service/requirements.txt`), `joblib 1.6.0`, `matplotlib 3.11.2`, `PyYAML 6.0.4`, `pytest 9.2.0`, `httpx 0.29.0`.
- **FastAPI Startup & Fault-Isolated Loading**: `ml-service/app/main.py` loads **Model 1**, **Model 3**, and **Model 4** independently via `_load_model_service(...)` during `lifespan`. All three models load cleanly at startup. If any model fails artifact loading or metadata validation, sibling healthy models still initialize and serve, `GET /health` reports `"status": "degraded"` alongside `"model_errors"`, and calls to an unavailable prediction endpoint strictly return **HTTP `503`**.
- **Atomic Model Loading & Metadata Validation**: `ClassificationService`, `HelperSuitabilityService`, and `PricePredictionService` reset state on `load()` entry, load `.joblib` artifacts and parse/validate `dict` JSON metadata into local variables first, and assign instance attributes only after all checks pass—preventing partial loads.
- **Latest Observed Verification Results**:
  - `.\.venv\Scripts\python.exe -m pytest ml-service/tests tests/ml -v` → **`20 passed, 1 warning in 36.27s`** (`6/6` Model 1 & isolation tests, `7/7` Model 3 tests, `7/7` Model 4 tests; single `StarletteDeprecationWarning` on `httpx` in `TestClient`).
  - `.\.venv\Scripts\python.exe ml-service/predict_model1.py "My kitchen tap is leaking"` → **Passed** (`Plumber`, `94.45%` confidence).
  - *Note*: Loading `models/price_prediction/xgboost_price_pipeline.joblib` under `xgboost 3.4.1` succeeds and predicts accurately, though standalone unpickling emits an XGBoost cross-version pickle `UserWarning` (the Phase A constraint preserved existing artifacts without retraining).
- **Validation Report Protection**: `train_and_tune()` in Model 3 and Model 4 accepts `validation_report_path`, and automated tests pass `validation_report_path=None`, ensuring pytest runs never overwrite checked-in files under `datasets/reports/`.
- **Application Tiers Outside Active ML Models**: **Model 2 (Workforce Recommendation Engine)** (`Design/documentation only`), **Express backend** (`backend/.gitkeep`), **MongoDB integration**, and **React frontend** (`frontend/.gitkeep`) are **not yet implemented**.

---

## SECTION 1 – COMPLETE MODEL INVENTORY

### Inventory Summary Matrix

| ID / Slot | Model Name | Algorithm / Approach | Status Classification | Blocking Caveats |
|---|---|---|---|---|
| **Model 1** | Service Request Classification | Word + Char TF-IDF (`FeatureUnion`) + `LogisticRegression` + rule-based post-processing | **Fully implemented and tested (offline & API suite)** | All `6/6` automated tests pass (including atomic load, degraded isolation & CWD-independence); trained on 100% AI-generated / AI-assisted text (no real-world production validation yet) |
| **Model 2 (Former — Removed)** | Movie Recommendation Model (MovieLens) | SVD + Item-Item Collaborative Filtering | **Removed from active project** | Cleanly deleted in commit `5a3fbf0`; `/api/ml/recommendations` returns `404` |
| **Workforce Recommendation Engine (Planned Model 2 Slot)** | Hyperlocal Worker Matching & Hybrid Ranking Engine | Hybrid Content-Based Skill Similarity + Hard Pre-Filtering + Bayesian Prior + Context Re-Ranking | **Design/documentation only** | Only `docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md` (plus Phase B taxonomy design docs) exist; zero Model 2 code, API routes, datasets, artifacts, or tests are implemented |
| **Model 3** | Helper Suitability Prediction | `RandomForestClassifier` (scikit-learn `Pipeline` + `ColumnTransformer`) | **Fully implemented and tested (synthetic-data suite)** | All `7/7` unit & API tests pass (including `REPO_ROOT` path resolution, env override, atomic metadata validation & `503` degradation); trained 100% on synthetic rule-labeled data (not validated on live outcomes) |
| **Model 4** | Service Price Prediction | `XGBRegressor` (XGBoost + `ColumnTransformer`) | **Fully implemented and tested (synthetic-data suite)** | All `7/7` unit & API tests pass (`xgboost 3.4.1` installed; atomic metadata validation, `REPO_ROOT` path & `503` verified); trained 100% on synthetic pricing rules (not calibrated on real market wages) |
| **Post-Launch Feedback Loop & App Stack** | Sparse Collaborative Filtering, Rating/Review Loop, Express Backend, MongoDB & React Frontend | Observed-only sparse matrix + Express/Mongoose + React UI | **Not implemented** | `backend/.gitkeep` and `frontend/.gitkeep` only; no MongoDB schemas, Express APIs, or React frontend implemented |

---

### Detailed Inventory Entries

#### 1. Model 1 – Service Request Classification
- **Model Name and Number**: Model 1 — Service Request Classification (`TF-IDF + Logistic Regression`).
- **Purpose**: Automatically classify free-text customer home-service requests (English and code-mixed Tanglish) into one of 7 service categories and flag out-of-scope, ambiguous, or multi-service requests for clarification.
- **Problem It Solves**: Eliminates manual category selection errors and routes unstructured user requests to the correct hyperlocal service trade (`Electrician`, `Plumber`, `Carpenter`, `Cleaning`, `Helper`, `Painter`, `AC Technician`).
- **Algorithm Used**: `scikit-learn` `Pipeline` combining `FeatureUnion` (`word_tfidf` + `char_tfidf`) and multiclass `LogisticRegression(C=1.0, max_iter=1000, class_weight="balanced", random_state=42)`, wrapped with calibrated confidence/margin/regex gating in `ClassificationService`.
- **Input Features**: Single raw text string `request_text` (2 to 2,000 characters after whitespace trimming).
- **Expected Output**: `ClassificationResponse` JSON with `predicted_category`, `confidence`, `probabilities` across all 7 categories, `status` (`classified` | `ambiguous` | `potential_multi_service` | `out_of_scope`), `needs_clarification`, `secondary_categories`, `clarification_reason`, and `model_version`.
- **Dataset Used**:
  - `datasets/raw/service_requests_generated.csv` (`8,947` raw rows; `8,947` marked `Pending` in raw export)
  - `datasets/processed/service_requests_cleaned.csv` (`5,530` cleaned rows: `5,063` English, `467` Tanglish; `100%` `AI-generated` and `AI-assisted`)
  - Splits: `service_requests_train.csv` (`3,868`), `service_requests_validation.csv` (`831`), `service_requests_test.csv` (`831`).
  - Domain taxonomy reference: ESCO v1.2.1 CSVs in `datasets/model 1/` (`19` files, extracted from `datasets/ESCO dataset - v1.2.1 - classification - en - csv.zip`) and `datasets/metadata/{category_definitions.json,esco_terminology.json}`.
- **Training Script Location**: `ml-service/train_model1.py` (CLI testing script: `ml-service/predict_model1.py`).
- **Saved Model Artifact Location**:
  - `models/model1/model1_tfidf_logreg.joblib` (`2,749,588` bytes)
  - `models/model1/model1_metadata.json` (`9,164` bytes)
  - `models/model1/model1_classification_report.txt` (`1,472` bytes)
  - `models/model1/model1_confusion_matrix.png` (`76,004` bytes)
- **API Endpoint**: `POST /api/ml/classify` (plus shared `GET /health`).
- **Current Implementation Status**: **Fully implemented and tested (offline & API suite)** *(CLI inference, atomic `ClassificationService` loading with `REPO_ROOT` + `MODEL1_PATH`/`MODEL1_METADATA_PATH` env overrides, and all `6/6` tests in `ml-service/tests/test_classification_api.py` pass; remaining caveat is that the training corpus consists of AI-generated / AI-assisted text without human-reviewed or real-world production requests).*

---

#### 2. Historical Model 2 (Removed) & Planned Workforce Recommendation Engine
- **Former Model 2 (MovieLens Recommendation — Removed)**:
  - Previously implemented movie recommendation (`TruncatedSVD` + `NearestNeighbors` on MovieLens) in commit `b16cb20`. Completely removed in commit `5a3fbf0` (`Remove MovieLens recommendation model`) because MovieLens movies were unrelated to hyperlocal workforce allocation. Confirmed inactive via `ml-service/tests/test_classification_api.py` (`"model2_loaded"` removed from `/health`, `POST /api/ml/recommendations` returns `404`).
- **Planned Model 2 Slot — Workforce Recommendation Engine**:
  - **Model Name and Number**: Workforce Recommendation Engine (Planned Core Matching & Ranking Engine; occupies the vacated Model 2 domain role).
  - **Purpose**: Rank eligible hyperlocal workers for three workflows: `Customer -> Service Provider`, `Customer -> Helper`, and `Service Provider -> Helper`.
  - **Problem It Solves**: Selects and explains Top-K feasible, skilled, available, nearby, and reliable workers using operational constraints and domain skill matching rather than generic item popularity.
  - **Algorithm Used (Planned)**: Hard pre-filtering (category/role, availability & capacity, Haversine/`2dsphere` radius) + L2-normalized ESCO/trade skill cosine similarity + Bayesian-damped cold-start quality prior + hybrid context-aware re-ranking + post-launch sparse observed-only collaborative filtering (`scipy.sparse.csr_matrix`).
  - **Input Features (Planned)**: Task category/skills (`esco_terminology.json`, `category_definitions.json`), worker verified skills, location distance, live availability/schedule & workload, experience, rating, completion rate, response time.
  - **Expected Output (Planned)**: Ordered Top-K worker recommendations with calibrated scores and grounded observed explanations.
  - **Dataset Used**: None (no worker profile or booking interaction datasets exist in `datasets/`).
  - **Training Script Location**: None.
  - **Saved Model Artifact Location**: None.
  - **API Endpoint**: None implemented in `ml-service/app/`.
  - **Current Implementation Status**: **Design/documentation only** (`docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md` and note in `ml-service/README.md`).

---

#### 3. Model 3 – Helper Suitability Prediction
- **Model Name and Number**: Model 3 — Helper Suitability Prediction (`RandomForestClassifier`).
- **Purpose**: Binary classification predicting whether a candidate helper is `Suitable` (`1`) or `Unsuitable` (`0`) for a given helper task, accompanied by probability score and rule-derived factor explanations.
- **Problem It Solves**: Filters/evaluates `(task, helper)` compatibility across skill overlap, hyperlocal proximity, immediate availability, workload capacity, reliability, and cancellation risk before assignment.
- **Algorithm Used**: `RandomForestClassifier` (`n_estimators=300`, `max_depth=None`, `min_samples_split=4`, `min_samples_leaf=2`, `class_weight="balanced"`, `random_state=42`) inside a `scikit-learn` `Pipeline` with `ColumnTransformer`.
- **Input Features**: `11` model features (`10` numeric + `1` categorical) plus `helper_skills` (`list[str]`) validated at the API schema boundary (`12` fields total in `HelperSuitabilityRequest`). Note: `helper_skills` is accepted/validated by Pydantic but excluded (`remainder="drop"`) by `ColumnTransformer`—the model consumes precomputed `skill_match` instead.
- **Expected Output**: `HelperSuitabilityResponse` JSON with `prediction.suitability_label` (`0` or `1`), `prediction.suitability` (`"Suitable"` | `"Unsuitable"`), `prediction.suitability_probability`, `explanation.important_factors` (up to 4 rule-based strings), `data_provenance="synthetic_training_data"`, and a `research_note` caveat.
- **Dataset Used**:
  - `datasets/raw/helper_suitability_synthetic.csv` (`5,000` synthetic records across `600` tasks and `400` helpers, `seed=42`, labeled deterministically via `synthetic_rule_policy_v1`).
  - Splits (grouped by `helper_id`): `helper_suitability_train.csv` (`3,430`), `helper_suitability_validation.csv` (`788`), `helper_suitability_test.csv` (`782`).
- **Training Script Location**: `ml-service/app/ml/helper_suitability/train.py` (orchestrated with `generate_data.py`, `labeling.py`, `data_validation.py`, `preprocessing.py`, `evaluate.py`, `explainability.py`).
- **Saved Model Artifact Location**:
  - `models/helper_suitability/helper_suitability_pipeline.joblib` (`6,241,723` bytes)
  - `models/helper_suitability/model_metadata.json` (`3,790` bytes)
  - `models/helper_suitability/feature_names.json` (`1,026` bytes)
  - `models/helper_suitability/class_names.json` (`45` bytes)
- **API Endpoints**: `GET /api/v1/ml/helper-suitability/health` and `POST /api/v1/ml/helper-suitability/predict`.
- **Current Implementation Status**: **Fully implemented and tested (synthetic-data suite)** *(All `7/7` tests in `tests/ml/test_helper_suitability.py` pass; `HelperSuitabilityService` uses `REPO_ROOT` + `MODEL3_ARTIFACTS_DIR` env override, atomic loading with dict-validated metadata, explicit `FileNotFoundError`, and `503` unavailability handling; training data remains 100% synthetic rule-labeled).*

---

#### 4. Model 4 – Service Price Prediction
- **Model Name and Number**: Model 4 — Service Price Prediction (`XGBRegressor`).
- **Purpose**: Predict the agreed service/labour price in **Indian Rupees (INR)** before taxes (GST), platform fees, discounts, or separately billed hardware/materials across all three workflows (`customer_to_provider`, `customer_to_helper`, `provider_to_helper`).
- **Problem It Solves**: Provides pre-booking price estimation accounting for non-linear multiplicative interactions between task duration, worker count, trade base rates, complexity, urgency, demand, location zone, time of day, and weekend pricing.
- **Algorithm Used**: `XGBRegressor` (`n_estimators=400`, `max_depth=4`, `learning_rate=0.05`, `subsample=0.85`, `colsample_bytree=0.85`, `min_child_weight=3`, `reg_alpha=0.1`, `reg_lambda=1.0`, `objective="reg:squarederror"`) inside a `scikit-learn` `Pipeline` with `ColumnTransformer`.
- **Input Features**: `13` pre-booking features (`5` numeric: `expected_duration_hours`, `distance_km`, `number_of_workers`, `worker_experience_years`, `material_required`; `8` categorical: `workflow_type`, `service_category`, `task_complexity`, `urgency`, `demand_level`, `time_of_day`, `day_type`, `location_zone`).
- **Expected Output**: `PricePredictionResponse` JSON containing `prediction.estimated_price` (INR rounded to 2 decimals, clamped `>= 0.0`), `prediction.currency="INR"`, `model_metadata` (`model_version`, `data_provenance="synthetic_training_data"`), and `research_note`.
- **Dataset Used**:
  - `datasets/raw/service_price_synthetic.csv` (`5,000` synthetic records across `1,250` `booking_scenario_id` templates, `seed=42`, generated via `PricingAssumptions` + multiplicative formula with `±6%` Gaussian noise).
  - Splits (via `GroupShuffleSplit` on `booking_scenario_id`): `service_price_train.csv` (`3,401`), `service_price_validation.csv` (`771`), `service_price_test.csv` (`828`).
- **Training Script Location**: `ml-service/app/ml/price_prediction/train.py` (with `pricing_rules.py`, `price_generation.py`, `generate_data.py`, `data_validation.py`, `preprocessing.py`, `evaluate.py`, `explainability.py`, `error_analysis.py`).
- **Saved Model Artifact Location**:
  - `models/price_prediction/xgboost_price_pipeline.joblib` (`685,337` bytes)
  - `models/price_prediction/model_metadata.json` (`5,073` bytes)
  - `models/price_prediction/feature_names.json` (`2,298` bytes)
  - `models/price_prediction/preprocessing_metadata.json` (`269` bytes)
- **API Endpoints**: `GET /api/v1/ml/price-prediction/health` and `POST /api/v1/ml/price-prediction/predict`.
- **Current Implementation Status**: **Fully implemented and tested (synthetic-data suite)** *(`xgboost 3.4.1` is installed in `.venv`; all `7/7` tests in `tests/ml/test_price_prediction.py` pass; `PricePredictionService` uses `REPO_ROOT` + `MODEL4_ARTIFACTS_DIR` env override, atomic loading with dict-validated metadata, explicit `FileNotFoundError`, and `503` unavailability handling; training prices remain 100% synthetic rule-derived estimates).*

---

## SECTION 2 – MODEL-WISE TECHNICAL ANALYSIS

### A. Model 1 – Service Request Classification (`TF-IDF + Logistic Regression`)

1. **How the Model Works**:
   - The trained scikit-learn `Pipeline` transforms raw input text into a combined sparse vector of word 1–2 grams and boundary-aware character 3–5 grams (`char_wb`), then applies L2-regularized multinomial Logistic Regression to produce probability estimates across 7 service categories.
   - At inference time, `ClassificationService.predict()` wraps model probabilities with decision rules:
     - Checks explicit out-of-scope regexes (`_OUT_OF_SCOPE_PATTERNS`, e.g., medical, legal, food delivery, software/laptops, automotive) unless overridden by strong home-service cues (`_IN_DOMAIN_OVERRIDE_PATTERN`), plus checks zero word-vocabulary overlap (`word_nnz == 0` with `top1_prob < 0.38`) → returns `status = "out_of_scope"`, `predicted_category = "Out-of-Scope"`.
     - Checks multi-service connectors (`and`, `also`, `along with`, `as well as`, `plus`, `additionally`, `ooda serthu`, `appuram`) when `top1_prob >= 0.38` and `top2_prob >= 0.12` → returns `status = "potential_multi_service"`.
     - Checks `top1_prob < 0.38` (`CONFIDENCE_THRESHOLD`) or `top1_prob - top2_prob < 0.15` (`MARGIN_THRESHOLD`) → returns `status = "ambiguous"`.
     - Otherwise returns `status = "classified"` with optional `secondary_categories` (`prob >= 0.18`).
2. **Why This Algorithm Was Selected**:
   - Word + character n-grams handle domain keywords alongside misspellings, transliterations, and Tamil-English (`Tanglish`) morphology without needing heavy transformer inference or GPUs.
   - Logistic Regression provides calibrated probability scores (`predict_proba`) suitable for margin-based ambiguity detection, low-latency CPU serving, and small artifact size (`~2.75 MB`).
3. **Data Preprocessing**:
   - Input CSVs loaded with `dtype=str, keep_default_na=False` in `train_model1.py`.
   - API input trimmed via Pydantic `ClassificationRequest.strip_request_text` validator (`min_length=2, max_length=2000`).
   - Built-in vectorizer normalization: `lowercase=True`, `strip_accents="unicode"` (on `word_tfidf`).
   - Upstream deduplication & leak prevention documented in `datasets/metadata/split_metadata.json`: `8,947` raw generated requests → `5,530` cleaned records (`342` rejected / `3,072` rows in `datasets/review/pending_review.csv`), clustered into `5,499` atomic paraphrase/template families (`char_wb` 3–5 gram TF-IDF cosine `>= 0.72` or identical slot-masked skeleton) before splitting.
4. **Feature Engineering**:
   - `FeatureUnion` (`ml-service/train_model1.py:42-67`):
     - `word_tfidf`: `TfidfVectorizer(lowercase=True, strip_accents="unicode", ngram_range=(1, 2), min_df=2, max_features=25000, sublinear_tf=True)`
     - `char_tfidf`: `TfidfVectorizer(lowercase=True, analyzer="char_wb", ngram_range=(3, 5), min_df=3, max_features=30000, sublinear_tf=True)`
5. **Training Procedure**:
   - Group-aware 70/15/15 split stratified by `(category, language)` (`random_seed=42`): Train `3,868`, Validation `831`, Test `831`.
   - Grid search over `C in [0.25, 0.5, 1.0, 2.0, 4.0, 8.0]` evaluated on the validation split only (`max_iter=1000`, `class_weight="balanced"`).
   - Selected `C = 1.0` (first candidate achieving peak `val_accuracy = 0.9964`, `val_macro_f1 = 0.9962`; `C = 2.0, 4.0, 8.0` tied).
6. **Validation and Testing**:
   - Tuning/threshold calibration performed strictly on `validation` (`CONFIDENCE_THRESHOLD = 0.38`, `MARGIN_THRESHOLD = 0.15` calibrated against `validation` clean p01 and Tanglish minima noted in `classification_service.py:20-23`).
   - Automated test suite in `ml-service/tests/test_classification_api.py` (**`6/6` passed**):
     - `test_health_and_classification_endpoint` & `test_model1_validation_and_edge_cases`: verifies `/health`, MovieLens route removal (`404`), whitespace/empty `422` rejection, all 7 English categories, Tanglish input, OOS rejection, ambiguous flagging, and multi-service detection.
     - `test_path_resolution_from_ml_service_dir_and_no_sklearn_warnings`: loads `ClassificationService` from `ml-service/` without `InconsistentVersionWarning` and verifies explicit `FileNotFoundError` when missing.
     - `test_isolated_model_failure_degraded_health_and_strict_503`, `test_malformed_metadata_json_leaves_model1_unloaded_and_degraded`, & `test_health_reports_degraded_even_if_partial_model_object_present`: verify atomic loading, dict-validated metadata, degraded `/health` when errors exist, `503` on unloaded prediction routes, and unaffected sibling models.
   - Standalone CLI `ml-service/predict_model1.py` → **Verified passing** (`"My kitchen tap is leaking"` → `Plumber`, `94.45%`).
7. **Evaluation Metrics** *(from `models/model1/model1_metadata.json` & `model1_classification_report.txt`)*:
   - **Train (`n=3,868`)**: Accuracy `1.0000`, Macro-F1 `1.0000`, Weighted-F1 `1.0000`.
   - **Validation (`n=831`)**: Accuracy `0.9964`, Macro-F1 `0.9962`, Weighted-F1 `0.9964`.
   - **Test (`n=831`, isolated)**: Accuracy `0.9988`, Macro-F1 `0.9987`, Weighted-F1 `0.9988` (`830/831` correct; 1 `Plumber` test sample misclassified as `Helper`).
   - **Test by Language**:
     - `English (n=760)`: Accuracy `0.9987`, Macro-F1 `0.9987`, Weighted-F1 `0.9987`.
     - `Tanglish (n=71)`: Accuracy `1.0000`, Macro-F1 `1.0000`, Weighted-F1 `1.0000`.
8. **Saved Artifacts**:
   - `models/model1/model1_tfidf_logreg.joblib` (`2,749,588` bytes)
   - `models/model1/model1_metadata.json` (`9,164` bytes)
   - `models/model1/model1_classification_report.txt` (`1,472` bytes)
   - `models/model1/model1_confusion_matrix.png` (`76,004` bytes)
9. **API Integration Status**:
   - Route `POST /api/ml/classify` (`ml-service/app/api/routes/classification.py`) and atomic `ClassificationService` (`REPO_ROOT` absolute path resolution, `MODEL1_PATH`/`MODEL1_METADATA_PATH` env overrides, dict-validated metadata, unloaded state reset on error) are wired cleanly into `ml-service/app/main.py` and verified (`6/6` tests passing).
   - If Model 1 fails to load, `GET /health` reports `status: "degraded"` with `model1_loaded: False` and `POST /api/ml/classify` returns HTTP `503`, without crashing Models 3 or 4.
   - Minor existing detail: `classification.py` relies on Pydantic (`min_length=2` + `strip_request_text`) to return `422` for empty/whitespace strings; CLI `predict_model1.py` still uses relative `Path("models/model1/model1_tfidf_logreg.joblib")` when invoked manually from the CLI.
10. **Known Limitations**:
    - `100%` of `service_requests_cleaned.csv` (`5,530` rows) has `generation_source = "AI-generated"` and `labeling_source = "AI-assisted"` — `0` real customer messages and `0` human-reviewed labels (`3,072` rows remain in `datasets/review/pending_review.csv`). Near-perfect accuracy (`99.88%`) reflects clean synthetic/LLM templates rather than noisy real-world user inputs.
    - No out-of-scope (`Out-of-Scope`) class in training data; OOS and multi-service detection depend on hardcoded English/Tanglish regex lists rather than learned decision boundaries.

---

### B. Planned Model 2 Slot – Workforce Recommendation Engine *(Design / Documentation Only)*

1. **How It Is Intended to Work** *(per `docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md`)*:
   - Serve three matching workflows (`Customer -> Service Provider`, `Customer -> Helper`, `Service Provider -> Helper`) via staged filtering and ranking: hard operational feasibility filtering → L2-normalized ESCO/trade skill cosine similarity → Bayesian-damped cold-start quality prior (`c_w/(c_w+m) * r_bar + m/(c_w+m) * mu_global`) → context-aware hybrid re-ranking (distance decay, availability, workload balance, experience, rating, completion rate, response time) → grounded observed explanations.
   - Post-launch collaborative filtering using a sparse observed-only `scipy.sparse.csr_matrix` with per-requester mean centering and confidence shrinkage.
2. **Implementation Reality**:
   - **Not implemented in code**: zero Python modules, schemas, endpoints, scripts, datasets, model artifacts, or tests exist under `ml-service/`, `models/`, `datasets/`, or `tests/`.

---

### C. Model 3 – Helper Suitability Prediction (`RandomForestClassifier`)

1. **How the Model Works**:
   - Supervised binary classifier predicting `suitability_label` (`1 = Suitable`, `0 = Unsuitable`) for a `(task, helper)` candidate pair using 11 pre-task operational and compatibility features.
   - Returns predicted binary class, `Suitable`/`Unsuitable` label, `predict_proba` probability for class `1`, and up to 4 rule-based human-readable factor explanations (`explain_single_prediction()` in `explainability.py`).
2. **Why This Algorithm Was Selected**:
   - Captures non-linear threshold interactions (availability gates, distance bounds, workload caps, cancellation cutoffs) without feature scaling, handles mixed numerical + one-hot categorical inputs, and outputs class probabilities for downstream ranking.
3. **Data Preprocessing**:
   - `ColumnTransformer` (`ml-service/app/ml/helper_suitability/preprocessing.py`):
     - Numerical (`10` features): `SimpleImputer(strategy="median")`
     - Categorical (`required_skill`): `SimpleImputer(strategy="most_frequent")` + `OneHotEncoder(handle_unknown="ignore", sparse_output=False)`
     - `remainder="drop"` explicitly excludes identifiers (`record_id`, `task_id`, `helper_id`), `helper_skills`, `label_source`, and `suitability_label`.
   - Leakage-free splitting (`grouped_stratified_split`): `70/15/15` greedy balanced allocation grouped strictly by `helper_id` (`seed=42`), ensuring zero overlap of helpers across Train (`3,430`), Validation (`788`), and Test (`782`).
4. **Feature Engineering**:
   - `11` pre-task model features: `skill_match`, `distance_km`, `availability`, `experience_years`, `rating`, `completed_jobs`, `cancellation_rate`, `response_time_minutes`, `reliability_score`, `current_workload`, and one-hot `required_skill` (`9` helper categories → `19` transformed columns).
   - Cold-start neutrality handled inside synthetic label generation (`labeling.py:46`): helpers with `completed_jobs == 0` receive a `0.65` rating prior in the composite score formula.
   - No post-task outcome leakage and no protected demographic attributes.
   - Note: API request schema (`HelperSuitabilityRequest`) requires `helper_skills: list[str]`, yet `HelperSuitabilityService.predict()` filters strictly to `INPUT_FEATURES` (`helper_skills` is neither converted to `skill_match` nor passed to the model; caller must precompute `skill_match`).
5. **Training Procedure**:
   - Generated `5,000` synthetic `(task_id, helper_id)` records (`600` tasks, `400` helpers, `seed=42`), labeled deterministically by `LabelingPolicy` (`availability==1`, `skill_match>=0.45`, `distance_km<=20.0`, `current_workload<=10`, `cancellation_rate<=0.45`, `composite_score>=0.50`) yielding `2,083` Suitable (`41.66%`) and `2,917` Unsuitable (`58.34%`).
   - Tuned `4` Random Forest parameter combinations on Validation against Dummy (`most_frequent`) and Simple Heuristic baselines; selected `n_estimators=300, max_depth=None, min_samples_split=4, min_samples_leaf=2, class_weight="balanced"`.
6. **Validation and Testing**:
   - Data quality checks (`data_validation.py`): `12` checks on synthetic dataset (ranges, nulls, duplicate IDs/pairs, valid categories, skill-match consistency).
   - **Validation Report Protection**: `train_and_tune()` accepts `validation_report_path` (defaulting to `datasets/reports/helper_suitability_validation_report.md` for CLI runs), and unit tests pass `validation_report_path=None` so running pytest never overwrites checked-in files under `datasets/reports/`. *(Note: the pre-Phase-A report committed in `e386b3c` on disk reflects a 300-row validation snapshot and was preserved untouched per Phase A read-only artifact/report rules.)*
   - Pytest (`tests/ml/test_helper_suitability.py`): **`7/7` passed** (`test_dataset_generation_and_reproducibility`, `test_dataset_validation_catches_invalid_ranges`, `test_preprocessing_and_grouped_split_no_helper_leakage`, `test_model_training_and_artifact_loading`, `test_api_health_and_predictions`, `test_path_resolution_from_ml_service_dir_and_no_sklearn_warnings`, `test_malformed_metadata_json_leaves_model3_unloaded_and_degraded`).
7. **Evaluation Metrics** *(from `models/helper_suitability/model_metadata.json` & `helper_suitability_evaluation_report.md`)*:
   - **Validation (`n=788`)**:
     - Dummy (`most_frequent`): Acc `0.6447`, Prec `0.0000`, Rec `0.0000`, F1 `0.0000`, ROC-AUC `0.5000`
     - Simple Heuristic: Acc `0.7868`, Prec `0.6497`, Rec `0.8679`, F1 `0.7431`
     - **Random Forest (Val)**: Acc `0.9949`, Prec `0.9894`, Rec `0.9964`, F1 `0.9929`, ROC-AUC `0.9997`
   - **Test (`n=782`, isolated by `helper_id`)**:
     - Dummy (`most_frequent`): Acc `0.6355`, Prec `0.0000`, Rec `0.0000`, F1 `0.0000`, ROC-AUC `0.5000`
     - Simple Heuristic: Acc `0.8133`, Prec `0.6936`, Rec `0.8737`, F1 `0.7733`
     - **Random Forest (Test)**: Accuracy `0.9872`, Precision `0.9893`, Recall `0.9754`, F1 `0.9823`, ROC-AUC `0.9995`
     - **Test Confusion Matrix**: `TN=494`, `FP=3`, `FN=7`, `TP=278` (Support: `497` Unsuitable, `285` Suitable).
   - **Top Held-Out Test Permutation Importances (F1 drop, `helper_suitability_feature_importance.csv`)**: `skill_match` (`0.21574`), `availability` (`0.20020`), `distance_km` (`0.17935`), `cancellation_rate` (`0.16951`), `current_workload` (`0.11072`).
8. **Saved Artifacts**:
   - `models/helper_suitability/helper_suitability_pipeline.joblib` (`6,241,723` bytes)
   - `models/helper_suitability/model_metadata.json` (`3,790` bytes)
   - `models/helper_suitability/feature_names.json` (`1,026` bytes)
   - `models/helper_suitability/class_names.json` (`45` bytes)
   - Reports/charts in `datasets/reports/`: `helper_suitability_{confusion_matrix.csv,evaluation_report.md,feature_importance.csv,feature_importance.png,labeling_report.md,metrics.json,validation_report.md}`.
9. **API Integration Status**:
   - Routes registered in `ml-service/app/main.py`: `GET /api/v1/ml/helper-suitability/health` and `POST /api/v1/ml/helper-suitability/predict`.
   - `HelperSuitabilityService` uses `REPO_ROOT = Path(__file__).resolve().parents[3]` (`DEFAULT_ARTIFACTS_DIR`) with `MODEL3_ARTIFACTS_DIR` env override, atomic `.joblib` + dict-validated metadata loading, and explicit `FileNotFoundError` when missing (verified from `ml-service/` working directory in pytest).
   - If Model 3 fails to load, `GET /health` reports `status: "degraded"` (`model3_loaded: False`), Model 3 `/health` reports `unavailable`, and `/predict` strictly returns HTTP `503`.
10. **Known Limitations**:
    - Trained exclusively on synthetic rule-labeled records (`synthetic_rule_policy_v1`); tree ensembles recover deterministic labeling boundaries, inflating offline Accuracy (`0.9872`) and ROC-AUC (`0.9995`). Must not be presented as real-world workforce suitability performance.
    - Fixed thresholds (`distance_km <= 20.0`, `current_workload <= 10`) do not adapt to city density or task urgency.
    - `helper_skills` is accepted/validated by `HelperSuitabilityRequest` but dropped before model inference unless the backend computes deterministic `skill_match` externally.
    - `required_skill` is validated only as a length-bounded string (`2..100`) at the API schema boundary, whereas the trained classifier supports only the 9 `TASK_SKILLS` categories.

---

### D. Model 4 – Service Price Prediction (`XGBRegressor`)

1. **How the Model Works**:
   - Supervised gradient-boosted tree regression predicting `final_price` in INR from `13` pre-booking task, workforce, demand, and location context features across 3 workflows (`customer_to_provider`, `customer_to_helper`, `provider_to_helper`), clamped at `>= 0.0` INR and rounded to 2 decimal places during API inference.
2. **Why This Algorithm Was Selected**:
   - `XGBRegressor` captures multiplicative interactions (`duration × workers^0.94 × base_rate × complexity × urgency × demand × zone × time × day`) natively, outperforming linear `Ridge` regression (`R2 = 0.9777` vs `0.8475`), without manual cross-feature expansion.
3. **Data Preprocessing**:
   - `ColumnTransformer` (`ml-service/app/ml/price_prediction/preprocessing.py`):
     - Numerical (`5`): `SimpleImputer(strategy="median")`
     - Categorical (`8`): `SimpleImputer(strategy="most_frequent")` + `OneHotEncoder(handle_unknown="ignore", sparse_output=False)` → `41` transformed columns total (`feature_names.json`).
     - `remainder="drop"` excludes `record_id`, `booking_scenario_id`, `data_source`, `final_price`.
   - Scenario-grouped `70/15/15` split (`GroupShuffleSplit` on `booking_scenario_id`, `seed=42`) yielding Train `3,401` (`68.02%`), Validation `771` (`15.42%`), Test `828` (`16.56%`) with zero scenario leakage.
4. **Feature Engineering**:
   - `5` numeric inputs: `expected_duration_hours`, `distance_km`, `number_of_workers`, `worker_experience_years`, `material_required`.
   - `8` categorical inputs: `workflow_type` (`3`), `service_category` (`15` valid workflow-scoped categories), `task_complexity` (`3`), `urgency` (`3`), `demand_level` (`3`), `time_of_day` (`4`), `day_type` (`2`), `location_zone` (`3`).
   - Strict schema cross-validation in `PricePredictionRequest` ensures `service_category` belongs to `WORKFLOW_CATEGORIES[workflow_type]`.
5. **Training Procedure**:
   - Generated `5,000` synthetic records (`1,250` scenario templates, `seed=42`) using configurable `PricingAssumptions` + travel surcharge beyond 2 km (`12 INR/km`) + `75 INR` setup fee + `±6%` Gaussian noise (`min 150 INR`).
   - Tuned `4` `XGBRegressor` configurations (`early_stopping_rounds=30`, `eval_metric="rmse"`, `objective="reg:squarederror"`) on Validation against `DummyRegressor(strategy="mean")` and `Ridge(alpha=1.0)`.
   - Selected `n_estimators=400, max_depth=4, learning_rate=0.05, subsample=0.85, colsample_bytree=0.85, min_child_weight=3, reg_alpha=0.1, reg_lambda=1.0` (`effective_n_estimators=400`); then cleared `early_stopping_rounds=None` and saved combined `[preprocessor, regressor]` pipeline.
6. **Validation and Testing**:
   - Data validation (`data_validation.py`): `16` checks passed on generated synthetic data.
   - **Validation Report Protection**: `train_and_tune()` accepts `validation_report_path`, and tests pass `validation_report_path=None` so running pytest does not modify `datasets/reports/service_price_validation_report.md`. *(The pre-Phase-A 300-row report committed in `e386b3c` remains untouched on disk.)*
   - Pytest (`tests/ml/test_price_prediction.py`): **`7/7` passed** under `.venv` (`xgboost 3.4.1`), covering synthetic generation reproducibility, validation rejection, grouped splitting, training/artifact loading, API health/predict/`422` workflow checks, CWD-independence from `ml-service/`, and malformed metadata atomic failure isolation (`503` + degraded health).
7. **Evaluation Metrics** *(offline recorded in `models/price_prediction/model_metadata.json` & `service_price_evaluation_report.md`)*:
   - **Validation (`n=771`)**:
     - Dummy (Mean): MAE `1489.04 INR`, RMSE `2114.26 INR`, Median AE `1257.28 INR`, R² `-0.0021`
     - Ridge Regression: MAE `532.87 INR`, RMSE `868.86 INR`, Median AE `334.67 INR`, R² `0.8308`
     - **XGBoost (Val)**: MAE `172.00 INR`, RMSE `313.71 INR`, Median AE `93.54 INR`, R² `0.9779`
   - **Test (`n=828`, isolated by `booking_scenario_id`)**:
     - Dummy (Mean): MAE `1409.50 INR`, RMSE `1894.18 INR`, Median AE `1242.28 INR`, R² `-0.0151`
     - Ridge Regression: MAE `487.81 INR`, RMSE `734.24 INR`, Median AE `345.44 INR`, R² `0.8475`
     - **XGBoost (Test)**: MAE `165.83 INR`, RMSE `280.99 INR`, Median AE `100.03 INR`, R² `0.9777` (Mean Actual `2128.64 INR` vs Mean Predicted `2132.69 INR`, bias `+4.05 INR`).
   - **Test Performance by Workflow**: `customer_to_provider` (`n=413`, MAE `148.78`, R² `0.9818`), `customer_to_helper` (`n=250`, MAE `181.23`, R² `0.9731`), `provider_to_helper` (`n=165`, MAE `185.20`, R² `0.9740`).
   - **Top Validation Permutation Importances (RMSE increase in INR, `service_price_feature_importance.csv`)**: `expected_duration_hours` (`1860.67`), `number_of_workers` (`1432.05`), `workflow_type` (`446.96`), `task_complexity` (`262.77`), `urgency` (`223.07`).
8. **Saved Artifacts**:
   - `models/price_prediction/xgboost_price_pipeline.joblib` (`685,337` bytes)
   - `models/price_prediction/model_metadata.json` (`5,073` bytes)
   - `models/price_prediction/feature_names.json` (`2,298` bytes)
   - `models/price_prediction/preprocessing_metadata.json` (`269` bytes)
   - Reports/charts in `datasets/reports/`: `service_price_{actual_vs_predicted.png,error_analysis.md,evaluation_report.md,feature_importance.csv,feature_importance.png,generation_rules.md,metrics.json,residuals.png,validation_report.md}`.
9. **API Integration Status**:
   - Routes `GET /api/v1/ml/price-prediction/health` and `POST /api/v1/ml/price-prediction/predict` are registered in `ml-service/app/main.py` using `REPO_ROOT`-resolved `DEFAULT_ARTIFACTS_DIR` (`MODEL4_ARTIFACTS_DIR` env override supported).
   - `PricePredictionService.load()` performs atomic artifact + dict-validated metadata loading, resets state on failure, and raises `FileNotFoundError` explicitly if missing. If Model 4 fails at startup, `GET /health` reports `status: "degraded"` (`model4_loaded: False`), Model 4 `/health` reports `unavailable`, and `/predict` returns HTTP `503`.
10. **Known Limitations**:
    - Trained 100% on synthetic pricing rules (`PricingAssumptions`); explicitly not calibrated on real-world Indian / Tamil Nadu wages, negotiation, or market seasonality, and all predictions must be treated as preliminary estimates.
    - Larger absolute errors on high-price multi-worker/long-duration tasks (`long_duration_gt_5h` MAE `347.36 INR`; `multi_worker` MAE `222.62 INR`; max single test error `-2831.43 INR` on a 6-worker 8.4h job).
    - `ml-service/requirements.txt` uses `xgboost>=2.0.0` (unbounded upper version); loading the pre-Phase-A pickle artifact under `xgboost 3.4.1` works cleanly (`7/7` tests pass) while emitting a cross-version XGBoost pickle `UserWarning`.
    - Cross-model taxonomy mismatch: Model 1 uses `"Cleaning"` and `"Helper"`, whereas Model 4 enforces 15 workflow-scoped `service_category` values (`"Cleaning Service"`, helper subcategories) via HTTP `422`, requiring a canonical adapter layer (documented in `docs/PHASE_B_STEP_1_TAXONOMY_AUDIT.md` and `docs/PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md`).

---

## SECTION 3 – WORKFORCE RECOMMENDATION & INTEGRATION READINESS

### 1. Genuineness & Integration Readiness Assessment

| Component | Ready for Dev/Prototype Integration? | Ready for Real-World Production? | Reason / Remaining Gap |
|---|---|---|---|
| **Model 1 (Request Classification)** | **Yes** (`6/6` automated tests pass; atomic loading + `503` degradation verified) | **No** | Trained on `100%` AI-generated / AI-assisted data (`0` human-reviewed labels); lacks live customer text calibration |
| **Workforce Recommendation Engine (Model 2)** | **No (0% implemented)** | **No** | Core matching/ranking engine (`Customer->Provider`, `Customer->Helper`, `Provider->Helper`) exists only in `docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md` |
| **Model 3 (Helper Suitability)** | **Yes** (`7/7` automated tests pass; `REPO_ROOT` path + atomic loading + `503` verified) | **No** | Trained purely on synthetic rule labels (`5,000` records); caller/backend must supply deterministic `skill_match` and valid `required_skill` |
| **Model 4 (Price Prediction)** | **Yes** (`7/7` automated tests pass under `xgboost 3.4.1`; atomic loading + `503` verified) | **No** | Trained purely on synthetic INR pricing rules; all prices are preliminary estimates rather than real market wages |
| **Express Backend, MongoDB & React Frontend** | **No (`0%` implemented)** | **No** | `backend/.gitkeep` and `frontend/.gitkeep` only; no Mongoose schemas, auth, Express routes, or React frontend exist yet |

### 2. Phase A Stabilizations Completed vs. Remaining Gaps

#### Resolved in Phase A (Verified: `20 passed, 1 warning in 36.27s`)
1. **Dependency Alignment**: `xgboost 3.4.1` installed in `.venv` (`xgboost>=2.0.0`) and `scikit-learn==1.8.0` pinned in `ml-service/requirements.txt`.
2. **Atomic Model Loading & Metadata Validation**: All three services (`ClassificationService`, `HelperSuitabilityService`, `PricePredictionService`) load artifacts and parse/validate `dict` JSON metadata into local variables before committing state, leaving the service cleanly unloaded (`None`) on any failure.
3. **Fault-Isolated Startup & Accurate Health/Error Contracts**: `ml-service/app/main.py` loads Models 1, 3, and 4 independently, requires `not load_errors` for `GET /health` `"status": "ok"`, reports `"degraded"` + `"model_errors"` on failure, keeps healthy sibling models serving `200`, and returns HTTP `503` for unavailable endpoints.
4. **CWD-Independent Paths & Env Overrides**: All three services resolve defaults via `REPO_ROOT = Path(__file__).resolve().parents[3]` with `MODEL1_PATH`/`MODEL1_METADATA_PATH`, `MODEL3_ARTIFACTS_DIR`, and `MODEL4_ARTIFACTS_DIR`.
5. **Validation Report Protection**: Unit tests pass `validation_report_path=None` into `train_and_tune()` so pytest does not overwrite `datasets/reports/*_validation_report.md`.

#### Remaining Integration & Production Gaps
1. **Unimplemented Core Components**: **Model 2 Workforce Recommendation Engine**, **Express backend**, **MongoDB schemas/persistence**, and **React frontend** are not yet implemented.
2. **Cross-Model Taxonomy & Feature Wiring**: Express / orchestration layer must implement the canonical taxonomy mapping and deterministic `skill_match` calculation designed in `docs/PHASE_B_STEP_1_TAXONOMY_AUDIT.md` and `docs/PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md` before chaining Models 1 → 2/3 → 4.
3. **Zero Real-World Data Across All Models**: All trained ML models (`Model 1`, `Model 3`, `Model 4`) are trained and evaluated exclusively on synthetic/AI-generated data; consent-based live data collection and retraining remain required prior to real-world deployment.
4. **XGBoost Pickle Warning**: Unbounded `xgboost>=2.0.0` with the pre-Phase-A `.joblib` artifact emits a non-fatal XGBoost cross-version pickle `UserWarning` under `xgboost 3.4.1` (safe today; future updates should pin `xgboost` and export boosters via `.ubj`/`.json`).

### 3. Could Not Be Verified in Current Repository State

- End-to-end Express-to-FastAPI, MongoDB geospatial/booking persistence, and React UI flows could **not** be verified because `backend/`, `frontend/`, and the Model 2 Workforce Recommendation Engine have not yet been built.
- Standalone real-world predictive accuracy on live customer requests, helper assignments, or real Tamil Nadu service pricing could **not** be verified because all current datasets are synthetic.
