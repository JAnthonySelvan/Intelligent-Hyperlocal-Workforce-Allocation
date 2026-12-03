# Phase B – Step 1: Complete Existing ML Taxonomy & Workflow Audit

**Project:** Intelligent Hyperlocal Workforce Allocation and Service Recommendation System Using Machine Learning  
**Repository:** `Intelligent-Hyperlocal-Workforce-Allocation`  
**Branch / Base Commit:** `main` @ `e386b3c` (with Phase A stabilization modifications in 9 tracked ML/test files and pre-existing untracked `docs/COMPLETE_ML_MODEL_STATUS_REPORT.md`)  
**Audit Date:** 2026-12-03  
**Mode:** Strictly Read-Only Audit (no source code, schemas, datasets, model artifacts, or existing reports modified)

---

## 1. Executive Summary

Direct inspection of the repository's FastAPI schemas, services, preprocessing pipelines, training scripts, datasets, and serialized `.joblib` model pipelines confirms that **Models 1, 3, and 4 use incompatible category/skill taxonomies and operate at different levels of task granularity**:

1. **Model 1 (`Service Request Classification`)** predicts **7 coarse domain labels** (`"Electrician"`, `"Plumber"`, `"Carpenter"`, `"Cleaning"`, `"Helper"`, `"Painter"`, `"AC Technician"`) plus rule-gated `"Out-of-Scope"`. It does **not** extract helper sub-skills, task complexity, intent type, or `workflow_type`.
2. **Model 3 (`Helper Suitability Prediction`)** expects **`required_skill` from 9 helper-only categories** (`"Cleaning Assistance"`, `"Construction Assistance"`, `"Electrical Assistance"`, `"Furniture Moving"`, `"Gardening"`, `"General Labour"`, `"Loading and Unloading"`, `"Painting Assistance"`, `"Plumbing Assistance"`) alongside a precomputed float `skill_match` and 9 operational/reputation features. It **ignores `helper_skills`** during inference, **lacks schema enum validation on `required_skill`** (silently zeroing unknown categories via `OneHotEncoder(handle_unknown="ignore")`), and has **no training coverage for skilled primary trades**.
3. **Model 4 (`Service Price Prediction`)** predicts labour price in `INR` across all **3 platform workflows** (`customer_to_provider`, `customer_to_helper`, `provider_to_helper`) using **15 workflow-scoped `service_category` strings** and **13 required inputs**. Unlike Model 3, Model 4 enforces **strict HTTP `422` validation** against `WORKFLOW_CATEGORIES[workflow_type]`.
4. **Model 2 (`Workforce Recommendation Engine`), `backend/` (Express/MongoDB), and `frontend/` are not implemented** (`backend/.gitkeep`, `frontend/.gitkeep`, and design note `docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md` only).

**Core Conclusion:** Model 1 cannot be chained directly into Model 3 or Model 4. A dedicated canonical taxonomy adapter, deterministic `skill_match` calculator, requester-role/workflow resolver, and booking-context collector are mandatory before ML-to-backend integration.

---

## 2. Model 1 – Service Request Classification (`TF-IDF + Logistic Regression`)

### 2.1 Supported Categories & Exact Strings
Verified identically across `config/dataset_config.yaml` (lines 7–14), `models/model1/model1_metadata.json` (lines 6–14), `datasets/processed/service_requests_cleaned.csv`, and `models/model1/model1_tfidf_logreg.joblib` (`model.classes_`):

1. `"Electrician"`
2. `"Plumber"`
3. `"Carpenter"`
4. `"Cleaning"`
5. `"Helper"`
6. `"Painter"`
7. `"AC Technician"`

Rule-generated non-trained fallback label returned by `ClassificationService.predict()` (`ml-service/app/services/classification_service.py:122`):
- `"Out-of-Scope"`

### 2.2 API Request & Response Contract
- **Endpoint**: `POST /api/ml/classify` (`ml-service/app/api/routes/classification.py:12-18`)
- **Request Schema (`ClassificationRequest`, `ml-service/app/schemas/classification_schema.py:10-18`)**:
  - `request_text: str` (`min_length=2`, `max_length=2000`, pre-validator strips leading/trailing whitespace).
- **Response Schema (`ClassificationResponse`, `ml-service/app/schemas/classification_schema.py:21-30`)**:
  - `success: bool = True`
  - `predicted_category: str`
  - `confidence: float` (`round(float(top1_prob), 4)`)
  - `probabilities: dict[str, float]` (all 7 trained categories rounded to 4 decimals)
  - `status: Literal["classified", "ambiguous", "potential_multi_service", "out_of_scope"] = "classified"`
  - `needs_clarification: bool = False`
  - `secondary_categories: list[str]`
  - `clarification_reason: Optional[str] = None`
  - `model_version: str` (loaded from `model1_metadata.json` -> `"1.0.0"`)

### 2.3 Classification Statuses, Secondary Categories & Clarification Rules
Implemented inside `ClassificationService.predict()` (`ml-service/app/services/classification_service.py:24-196`):

1. **`out_of_scope`** (`needs_clarification = True`):
   - Triggered when (`_OUT_OF_SCOPE_PATTERNS` matches AND `_IN_DOMAIN_OVERRIDE_PATTERN` does NOT match) OR (`word_nnz == 0` AND `top1_prob < 0.38`).
   - Returns `predicted_category = "Out-of-Scope"`, `secondary_categories = []`, plus clarification prompt naming the 7 supported categories.
2. **`potential_multi_service`** (`needs_clarification = True`):
   - Triggered when `_MULTI_SERVICE_CONNECTOR_PATTERN` (`and`, `also`, `along with`, `as well as`, `plus`, `additionally`, `ooda serthu`, `appuram`) matches AND `top1_prob >= 0.38` AND `top2_prob >= 0.12` (`MULTI_SERVICE_SECONDARY_THRESHOLD`).
   - `secondary_categories`: all remaining classes ordered descending with probability `>= 0.12`.
3. **`ambiguous`** (`needs_clarification = True`):
   - Triggered when `top1_prob < 0.38` (`CONFIDENCE_THRESHOLD`) OR `(top1_prob - top2_prob) < 0.15` (`MARGIN_THRESHOLD`).
   - `secondary_categories`: classes ordered descending with probability `>= 0.18` (`SECONDARY_PROB_THRESHOLD`); if none reach `0.18` and `margin < 0.15`, falls back to `[top2_cat]`.
4. **`classified`** (`needs_clarification = False`):
   - All confident single-service predictions. `secondary_categories` still populates any other class with probability `>= 0.18` (and `clarification_reason = None`).

### 2.4 Capability Boundaries (Verified)
- **Sub-skill identification**: **NOT supported.** Outputs only the 7 top-level categories. (Note: `complexity` and `intent_type` exist in `service_requests_cleaned.csv`, `datasets/metadata/category_definitions.json`, and `esco_terminology.json`, **but are not predicted or returned by Model 1**.)
- **Workflow type identification**: **NOT supported.** Model 1 has no `workflow_type` concept and cannot tell whether `"Helper"` is requested by a Customer (`customer_to_helper`) or a Service Provider (`provider_to_helper`).

---

## 3. Model 3 – Helper Suitability Prediction (`RandomForestClassifier`)

### 3.1 Accepted `required_skill` Values
Verified identically across `TASK_SKILLS` (`ml-service/app/ml/helper_suitability/generate_data.py:17-27`), `models/helper_suitability/feature_names.json` (lines 26–34), `datasets/raw/helper_suitability_synthetic.csv`, and `OneHotEncoder.categories_` inside `models/helper_suitability/helper_suitability_pipeline.joblib`:

1. `"Cleaning Assistance"`
2. `"Construction Assistance"`
3. `"Electrical Assistance"`
4. `"Furniture Moving"`
5. `"Gardening"`
6. `"General Labour"`
7. `"Loading and Unloading"`
8. `"Painting Assistance"`
9. `"Plumbing Assistance"`

### 3.2 Feature Breakdown & Preprocessing
Verified in `ml-service/app/ml/helper_suitability/preprocessing.py` (lines 15–54):
- **Numerical Input Features (`10`)**:
  1. `skill_match` (`float`, `[0.0, 1.0]`)
  2. `distance_km` (`float`, `[0.0, 100.0]`)
  3. `availability` (`int`, `0` or `1`)
  4. `experience_years` (`float`, `[0.0, 50.0]`)
  5. `rating` (`float`, `[1.0, 5.0]`)
  6. `completed_jobs` (`int`, `>= 0`)
  7. `cancellation_rate` (`float`, `[0.0, 1.0]`)
  8. `response_time_minutes` (`float`, `[0.0, 1440.0]`)
  9. `reliability_score` (`float`, `[0.0, 1.0]`)
  10. `current_workload` (`int`, `[0, 50]`)
- **Categorical Input Features (`1`)**:
  - `required_skill` (`str`), imputed (`most_frequent`) and encoded with `OneHotEncoder(handle_unknown="ignore", sparse_output=False)` → `19` total transformed features.
- **Excluded / Ignored Columns**: `record_id`, `task_id`, `helper_id`, `helper_skills`, `label_source`, `suitability_label`.

### 3.3 Exact API Input & Output Schemas
- **Endpoints** (`ml-service/app/api/routes/helper_suitability.py`):
  - `GET /api/v1/ml/helper-suitability/health` → `HelperSuitabilityHealthResponse` (`status`, `model_loaded`, `model_version`, `data_provenance`)
  - `POST /api/v1/ml/helper-suitability/predict` → `HelperSuitabilityResponse`
- **Input Schema (`HelperSuitabilityRequest`, `ml-service/app/schemas/helper_suitability.py:10-30`)**:
  - Requires all `10` numeric fields + `required_skill: str` (`min_length=2`, `max_length=100`) + `helper_skills: list[str]` (`min_length=1`, validator strips whitespace and requires at least one non-empty skill string).
- **Output Schema (`HelperSuitabilityResponse`, `ml-service/app/schemas/helper_suitability.py:43-50`)**:
  - `success: bool = True`, `model: str = "Random Forest"`, `model_version: str`, `prediction: {suitability_label: Literal[0, 1], suitability: Literal["Suitable", "Unsuitable"], suitability_probability: float}`, `explanation: {important_factors: list[str]}`, `data_provenance: str = "synthetic_training_data"`, `research_note: str`.

### 3.4 `skill_match`, `helper_skills`, Unknown Skills & Workflow Scope
- **How `skill_match` is handled at inference**: Caller must compute and send `skill_match` (`0.0–1.0`). `HelperSuitabilityService.predict()` (`helper_suitability_service.py:44`) constructs `pd.DataFrame([{col: payload[col] for col in INPUT_FEATURES}])`. Therefore:
  - **`helper_skills` is NOT used by the model or explainability module at inference time.** It is validated at Pydantic ingress and immediately dropped (`remainder="drop"`).
  - The synthetic training `compute_skill_match()` function in `generate_data.py:48-67` injects `rng.uniform(...)` random noise and is **not** wired into runtime inference.
- **Unknown / invalid skills**:
  - Empty `helper_skills` or blank strings or `required_skill` length `< 2` / `> 100` → HTTP `422`.
  - **Gap**: `HelperSuitabilityRequest.required_skill` has **no Literal/Enum check against `TASK_SKILLS`**. Passing `"Helper"`, `"Electrician"`, or `"Invalid"` passes API validation and silently produces an all-zero one-hot vector (`OneHotEncoder(handle_unknown="ignore")`) instead of raising `422`.
- **Workflow applicability**: Designed exclusively for helper assignments (`customer_to_helper` and `provider_to_helper`). Skilled trades in `customer_to_provider` (`"Electrician"`, `"AC Technician"`, etc.) are out of distribution for Model 3.

---

## 4. Model 4 – Service Price Prediction (`XGBRegressor`)

### 4.1 Supported Workflows & `service_category` Taxonomy
Verified identically across `ml-service/app/ml/price_prediction/pricing_rules.py` (lines 18–55), `datasets/raw/service_price_synthetic.csv`, and `OneHotEncoder.categories_` inside `models/price_prediction/xgboost_price_pipeline.joblib`:

1. **`customer_to_provider`** (`6` allowed categories):
   - `"Electrician"`
   - `"Plumber"`
   - `"Carpenter"`
   - `"Painter"`
   - `"AC Technician"`
   - `"Cleaning Service"`
2. **`customer_to_helper`** (`7` allowed categories):
   - `"Furniture Moving"`
   - `"Loading and Unloading"`
   - `"Packing Assistance"`
   - `"Gardening"`
   - `"Event Setup"`
   - `"General Labour"`
   - `"Cleaning Assistance"`
3. **`provider_to_helper`** (`6` allowed categories):
   - `"Construction Assistance"`
   - `"Painting Assistance"`
   - `"Loading and Unloading"`
   - `"General Labour"`
   - `"Event Setup"`
   - `"Cleaning Assistance"`

Total distinct `service_category` strings (`ALL_SERVICE_CATEGORIES`): **15** (exact case-sensitive strings above).

### 4.2 All 13 Input Features, Types, Allowed Values & Encoding
Verified across `PricePredictionRequest` (`ml-service/app/schemas/price_prediction.py:22-46`), `preprocessing.py` (lines 16–55), and `pricing_rules.py` (lines 57–63):

- **Numeric Features (`5`, imputed with median)**:
  1. `expected_duration_hours`: `float` (`gt=0.0, le=72.0`)
  2. `distance_km`: `float` (`ge=0.0, le=100.0`)
  3. `number_of_workers`: `int` (`ge=1, le=50`)
  4. `worker_experience_years`: `float` (`ge=0.0, le=50.0`)
  5. `material_required`: `int` (`ge=0, le=1`, binary flag `0` or `1`)
- **Categorical Features (`8`, imputed with `most_frequent`, encoded via `OneHotEncoder(handle_unknown="ignore", sparse_output=False)` → `41` total transformed features)**:
  6. `workflow_type`: `Literal["customer_to_provider", "customer_to_helper", "provider_to_helper"]`
  7. `service_category`: `str` (`min_length=2, max_length=100`, validated against `ALL_SERVICE_CATEGORIES` & `WORKFLOW_CATEGORIES[workflow_type]`)
  8. `task_complexity`: `Literal["Low", "Medium", "High"]`
  9. `urgency`: `Literal["Normal", "Urgent", "Emergency"]`
  10. `demand_level`: `Literal["Low", "Medium", "High"]`
  11. `time_of_day`: `Literal["Morning", "Afternoon", "Evening", "Night"]`
  12. `day_type`: `Literal["Weekday", "Weekend"]`
  13. `location_zone`: `Literal["Urban", "Semi-Urban", "Rural"]`
- **Required vs. Optional Inputs**: **All 13 fields are strictly required (`...`)** in `PricePredictionRequest`. None are optional.

### 4.3 Output Structure & Invalid Category Handling
- **Endpoints** (`ml-service/app/api/routes/price_prediction.py`):
  - `GET /api/v1/ml/price-prediction/health` → `PricePredictionHealthResponse`
  - `POST /api/v1/ml/price-prediction/predict` → `PricePredictionResponse`
- **Output (`PricePredictionResponse`, `price_prediction.py:49-67`)**:
  - `success: bool = True`, `model: str = "XGBoost Regressor"`, `prediction: {estimated_price: float, currency: "INR"}` (`round(max(0.0, raw_pred), 2)` in `INR` — agreed service/labour charge excluding taxes, platform fees, discounts, and separately billed materials per `pricing_rules.py:9-11`), `model_metadata: {model_version: str, data_provenance: "synthetic_training_data"}`, `research_note: str`.
- **Invalid / Unknown Categories**: Rejected at schema validation via `@model_validator(mode="after")` (`validate_category_and_workflow`) returning **HTTP `422 Unprocessable Entity`**, including valid categories used under the wrong `workflow_type` (e.g., `"AC Technician"` under `"customer_to_helper"` → `422`).

---

## 5. Three-Workflow Analysis

> Note: `backend/`, `frontend/`, and the Workforce Recommendation Engine (`Model 2`) are not implemented yet; Express/MongoDB and booking-form input sources below represent target application integration requirements against current ML contracts.

### Workflow 1: `customer_to_provider`
- **Requester Role**: Customer
- **Recipient Worker Role**: Skilled Service Provider (`Electrician`, `Plumber`, `Carpenter`, `Painter`, `AC Technician`, `Cleaning Service`)
- **Expected Service/Task Info**: Free-text issue description + structured booking duration, worker count, urgency, material readiness, scheduled window, and service address.
- **Participating ML Models**:
  - **Model 1** (classifies free-text request)
  - **Planned Model 2 / Workforce Recommendation Engine** (not implemented — ranks eligible providers)
  - **Model 4** (estimates INR labour charge)
  - **Model 3 does NOT participate** (Model 3 has no skilled-trade training categories).
- **Direct Inputs Available from Model 1**: Trade category for 5 exact matches (`Electrician`, `Plumber`, `Carpenter`, `Painter`, `AC Technician`); `"Cleaning"` requires translation to `"Cleaning Service"`.
- **Inputs Required from Express / MongoDB**: Requester role (`"customer"`), `workflow_type = "customer_to_provider"`, candidate provider geolocation (`distance_km`), candidate `worker_experience_years`, live `demand_level`, `location_zone`, derived `time_of_day` and `day_type` from `job_start`, plus provider availability/capacity/rating telemetry for planned Model 2.
- **Inputs Required from Booking Form**: Free-text `request_text`, address/coordinates, `job_start`, `expected_duration_hours`, `task_complexity`, `urgency`, `number_of_workers` (typically 1–2), `material_required`.
- **Missing / Ambiguous Mappings**:
  - `"Cleaning"` → `"Cleaning Service"` requires an adapter map.
  - Multi-service Model 1 outputs (e.g., `Plumber` + `Electrician`) or `"Helper"` cannot enter `customer_to_provider` without clarification/workflow branching.
  - `NEEDS DECISION`: Whether `customer_to_provider` supports a pre-selection price range (using zone averages for `distance_km` and `worker_experience_years`) vs. quoting only after candidate matching/selection.

### Workflow 2: `customer_to_helper`
- **Requester Role**: Customer
- **Recipient Worker Role**: General Helper
- **Expected Service/Task Info**: Moving, loading/unloading, packing, gardening, event setup, cleaning assistance, or general manual labour.
- **Participating ML Models**:
  - **Model 1** (predicts `"Helper"` from free text — unless user explicitly picks a helper subcategory)
  - **Model 3** (predicts helper suitability for `required_skill`)
  - **Planned Model 2 / Workforce Recommendation Engine** (not implemented)
  - **Model 4** (estimates INR labour charge)
- **Direct Inputs Available from Model 1**: Only `"Helper"` (or `needs_clarification=True`). **No helper subcategory or `required_skill` is produced by Model 1.**
- **Inputs Required from Express / MongoDB**: Requester role (`"customer"`), `workflow_type = "customer_to_helper"`, helper profile (`helper_skills`, `experience_years`, `rating`, `completed_jobs`, `cancellation_rate`, `response_time_minutes`, `reliability_score`, `availability`, `current_workload`), geospatial `distance_km`, deterministic `skill_match`, `demand_level`, `location_zone`, `time_of_day`, `day_type`.
- **Inputs Required from Booking Form**: Helper sub-task selection (or text for sub-skill extraction), address, `job_start`, `expected_duration_hours`, `task_complexity`, `number_of_workers`, `urgency`, `material_required`.
- **Missing / Ambiguous Mappings (`NEEDS DECISION`)**:
  - How coarse Model 1 `"Helper"` maps to Model 3 (`9` `TASK_SKILLS`) vs Model 4 `customer_to_helper` (`7` categories).
  - Model 4 `customer_to_helper` includes `"Event Setup"` and `"Packing Assistance"` (absent from Model 3 `TASK_SKILLS`), while Model 3 includes `"Construction Assistance"`, `"Electrical Assistance"`, `"Painting Assistance"`, and `"Plumbing Assistance"` (all 4 rejected with `422` by Model 4 `customer_to_helper`!).

### Workflow 3: `provider_to_helper`
- **Requester Role**: Verified Service Provider (Electrician, Plumber, Carpenter, Painter, AC Technician, Cleaner/Contractor)
- **Recipient Worker Role**: Helper assisting the service provider on a multi-person job
- **Expected Service/Task Info**: Trade assistance (e.g., construction/painting/cleaning assistance, heavy loading/unloading, event setup, general site labour), team headcount, duration, location, and schedule.
- **Participating ML Models**:
  - **Model 1**: Usually bypassed if provider selects a structured helper sub-skill directly; if free text is entered, Model 1 would likely classify `"Helper"` (or possibly the provider's underlying trade like `"Electrician"` / `"Painter"`, creating ambiguity!).
  - **Model 3**: Evaluates helper candidates on `required_skill`.
  - **Planned Model 2 / Workforce Recommendation Engine** (not implemented).
  - **Model 4**: Estimates helper hiring cost in `INR` under `workflow_type = "provider_to_helper"` (`0.92` workflow multiplier).
- **Direct Inputs Available from ML**: None without structured provider task input or Model 1 + adapter.
- **Inputs Required from Express / MongoDB**: Authenticated provider role + parent trade, helper profiles, deterministic `skill_match`, `distance_km`, live `demand_level`, `location_zone`, `time_of_day`, `day_type`.
- **Inputs Required from Booking Form**: Required helper skill/role, `number_of_workers` (1–6+), `expected_duration_hours`, `task_complexity`, `urgency`, `material_required`, site coordinates, `job_start`.
- **Missing / Ambiguous Mappings (`NEEDS DECISION`)**:
  - Model 3 supports `"Electrical Assistance"` and `"Plumbing Assistance"`, **neither of which exists in Model 4** under `provider_to_helper` (or any Model 4 workflow). If an Electrician or Plumber hires a helper via Model 3 `"Electrical Assistance"` / `"Plumbing Assistance"`, calling Model 4 with that string throws HTTP `422`.
  - Model 4 `provider_to_helper` supports `"Event Setup"` which does not exist in Model 3 `TASK_SKILLS`.
  - Model 3 supports `"Furniture Moving"` and `"Gardening"` which are valid in Model 4 `customer_to_helper` but **invalid (`422`) in Model 4 `provider_to_helper`**.

---

## 6. Taxonomy Compatibility Matrix

Sources compared:
- **M1**: `models/model1/model1_tfidf_logreg.joblib` & `classification_service.py`
- **M3**: `TASK_SKILLS` (`ml-service/app/ml/helper_suitability/generate_data.py:17-27`) & `models/helper_suitability/feature_names.json`
- **M4**: `WORKFLOW_CATEGORIES` (`ml-service/app/ml/price_prediction/pricing_rules.py:25-51`) & `PricePredictionRequest`

| Model 1 Category | Model 3 `required_skill` | Model 4 `service_category` (`workflow_type`) | Compatibility Classification | Source Evidence & Notes |
|---|---|---|---|---|
| `"Electrician"` | *(Not in M3)* *(nearest: `"Electrical Assistance"`)* | `"Electrician"` (`customer_to_provider`) | **M1↔M4 Exact Match**; **M1↔M3 Not Direct** | `pricing_rules.py:27`. Skilled trade workflow does not use Model 3; provider hiring an electrician's helper maps to M3 `"Electrical Assistance"` (`NEEDS DECISION` for M4 `provider_to_helper`). |
| `"Plumber"` | *(Not in M3)* *(nearest: `"Plumbing Assistance"`)* | `"Plumber"` (`customer_to_provider`) | **M1↔M4 Exact Match**; **M1↔M3 Not Direct** | `pricing_rules.py:28`. Same gap: Model 4 has no `"Plumbing Assistance"`. |
| `"Carpenter"` | *(Not in M3)* *(nearest: `"Construction Assistance"` / `"Furniture Moving"`?)* | `"Carpenter"` (`customer_to_provider`) | **M1↔M4 Exact Match**; **M1↔M3 Missing** | `pricing_rules.py:29`. No `"Carpentry Assistance"` exists in M3 or M4. `NEEDS DECISION` if a carpenter hires a helper. |
| `"Painter"` | *(Not in M3)* *(nearest: `"Painting Assistance"`)* | `"Painter"` (`customer_to_provider`) | **M1↔M4 Exact Match**; **M1↔M3 Not Direct** | `pricing_rules.py:30`. Provider hiring a painting helper maps to `"Painting Assistance"` (`customer_to_provider` → M1 `"Painter"`; `provider_to_helper` → M3 & M4 `"Painting Assistance"`). |
| `"AC Technician"` | *(Not in M3)* | `"AC Technician"` (`customer_to_provider`) | **M1↔M4 Exact Match**; **M3 Not Applicable** | `pricing_rules.py:31`. Skilled HVAC trade only; no M3 or helper equivalent exists. |
| `"Cleaning"` | *(Nearest: `"Cleaning Assistance"`)* | `"Cleaning Service"` (`c2p`) / `"Cleaning Assistance"` (`c2h`, `p2h`) | **Naming Mismatch (M1↔M4 `422`)**; **One-to-Many** | `pricing_rules.py:32,41,49`. Model 1 `"Cleaning"` is rejected by Model 4 (`422`); requires workflow-aware mapping (`customer_to_provider` → `"Cleaning Service"`, helper workflows → `"Cleaning Assistance"`). |
| `"Helper"` | *(Maps 1-to-9 across all `TASK_SKILLS`)* | *(Maps 1-to-7 `c2h` / 1-to-6 `p2h`)* | **One-to-Many / Missing Sub-Skill Mapping** | `generate_data.py:17-27`, `pricing_rules.py:34-50`. `"Helper"` is invalid (`422`) in M4 and unseen (`all-zero` OHE) in M3. Must be refined via UI/sub-classifier before M3/M4. |
| `"Out-of-Scope"` | *(Not applicable)* | *(Not applicable)* | **Do Not Map Automatically** | `classification_service.py:122`. Must reject/clarify immediately after Model 1. |
| *(No M1 equivalent — under `"Helper"`)* | `"Furniture Moving"` | `"Furniture Moving"` (`customer_to_helper` ONLY) | **M3↔M4 Exact in `c2h`; Invalid (`422`) in `p2h`** | `generate_data.py:19`, `pricing_rules.py:35` (absent in lines 43–50). |
| *(No M1 equivalent — under `"Helper"`)* | `"Loading and Unloading"` | `"Loading and Unloading"` (`c2h`, `p2h`) | **M3↔M4 Exact Match (Helper Workflows)** | `generate_data.py:18`, `pricing_rules.py:36,46`. |
| *(No M1 equivalent — under `"Helper"`)* | `"Cleaning Assistance"` | `"Cleaning Assistance"` (`c2h`, `p2h`) | **M3↔M4 Exact Match (Helper Workflows)** | `generate_data.py:20`, `pricing_rules.py:41,49`. |
| *(No M1 equivalent — under `"Helper"`)* | `"General Labour"` | `"General Labour"` (`c2h`, `p2h`) | **M3↔M4 Exact Match (Helper Workflows)** | `generate_data.py:26`, `pricing_rules.py:40,47`. |
| *(No M1 equivalent — under `"Helper"`)* | `"Gardening"` | `"Gardening"` (`customer_to_helper` ONLY) | **M3↔M4 Exact in `c2h`; Invalid (`422`) in `p2h`** | `generate_data.py:23`, `pricing_rules.py:38` (absent in lines 43–50). |
| *(No M1 equivalent — under `"Helper"`)* | `"Construction Assistance"` | `"Construction Assistance"` (`provider_to_helper` ONLY) | **M3↔M4 Exact in `p2h`; Invalid (`422`) in `c2h`** | `generate_data.py:21`, `pricing_rules.py:44` (absent in lines 34–42). |
| *(No M1 equivalent — under `"Helper"`)* | `"Painting Assistance"` | `"Painting Assistance"` (`provider_to_helper` ONLY) | **M3↔M4 Exact in `p2h`; Invalid (`422`) in `c2h`** | `generate_data.py:22`, `pricing_rules.py:45` (absent in lines 34–42). |
| *(No M1 equivalent — under `"Helper"`)* | `"Electrical Assistance"` | *(Not in M4 at all)* | **Missing in M4 (`422` across all workflows)** | `generate_data.py:25`; absent in `pricing_rules.py:25-51`. `NEEDS DECISION`. |
| *(No M1 equivalent — under `"Helper"`)* | `"Plumbing Assistance"` | *(Not in M4 at all)* | **Missing in M4 (`422` across all workflows)** | `generate_data.py:24`; absent in `pricing_rules.py:25-51`. `NEEDS DECISION`. |
| *(No M1 equivalent — under `"Helper"`)* | *(Not in M3)* | `"Event Setup"` (`c2h`, `p2h`) | **Missing in M3 (Silent zero OHE)** | `pricing_rules.py:39,48`; absent from `TASK_SKILLS` in `generate_data.py:17-27`. `NEEDS DECISION`. |
| *(No M1 equivalent — under `"Helper"`)* | *(Not in M3)* | `"Packing Assistance"` (`customer_to_helper` ONLY) | **Missing in M3 (Silent zero OHE); Invalid in `p2h`** | `pricing_rules.py:37`; absent from `TASK_SKILLS` in `generate_data.py:17-27`. `NEEDS DECISION`. |

---

## 7. Integration Gaps and Risks

### 7.1 Model 1 Outputs That Cannot Pass Directly to Model 3 or Model 4
- **To Model 3**: None of Model 1's 7 category strings match Model 3's 9 `TASK_SKILLS`. Because Model 3 lacks schema-level category validation, passing `"Helper"` or `"Electrician"` silently triggers unknown-category zero-encoding instead of raising an error.
- **To Model 4**:
  - `"Cleaning"` → HTTP `422` (Model 4 requires `"Cleaning Service"` for `customer_to_provider` or `"Cleaning Assistance"` for helper workflows).
  - `"Helper"` → HTTP `422` (not in `ALL_SERVICE_CATEGORIES`).
  - `"Out-of-Scope"` → HTTP `422`.
  - Multiple categories (`secondary_categories` under `potential_multi_service`) → Model 4 only prices a single `service_category` per call.

### 7.2 Model 3 Inputs That Express Must Calculate
- **`skill_match` (`float`, `[0.0, 1.0]`)**: Must be computed deterministically from task `required_skill` + helper `helper_skills` (`HelperSuitabilityService` ignores `helper_skills`).
- **Operational/reputation metrics (`9` fields)**: `distance_km` (geospatial Haversine/`2dsphere`), `availability` (`0`/`1`), `experience_years`, `rating`, `completed_jobs`, `cancellation_rate`, `response_time_minutes`, `reliability_score`, and `current_workload` must be computed/fetched from MongoDB worker profiles and job history.

### 7.3 Model 4 Inputs Requiring Booking or Worker Context
- **Worker-dependent**: `distance_km` and `worker_experience_years` (only known accurately per matched worker or approximated via pre-selection range).
- **Booking-form dependent**: `expected_duration_hours`, `task_complexity`, `number_of_workers`, `urgency`, `material_required`.
- **Context/telemetry dependent**: `workflow_type`, mapped `service_category`, `demand_level`, `location_zone`, `time_of_day`, `day_type`.

### 7.4 Clarification Cases That Must Stop Downstream Processing
Per `ClassificationService.predict()`, any response with **`needs_clarification == True`** must halt candidate retrieval, Model 3, and Model 4 until resolved:
1. `status == "out_of_scope"` → reject/inform user (request outside supported home-service domain).
2. `status == "ambiguous"` → prompt user to choose between `predicted_category` and `secondary_categories`.
3. `status == "potential_multi_service"` → prompt user to confirm primary service or split into separate requests (each needing its own workflow/suitability/price calculation).

### 7.5 Duplicate Scoring & Conflicting Business Logic Risks
1. **Model 3 vs. Planned Recommendation Engine Feature Overlap**: `labeling.py:51-62` blends `skill_match`, `distance_km`, `reliability_score`, `rating`, `cancellation_rate`, `response_time_minutes`, `experience_years`, and `current_workload` — the same context signals planned for the Workforce Recommendation Engine (`WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md:43-46`). Combining both unadjusted double-counts those features.
2. **Hard Eligibility Gate Duplication & Synthetic Threshold Conflict**: Model 3's labeler hard-codes `availability==1`, `skill_match>=0.45`, `distance_km<=20.0`, `current_workload<=10`, and `cancellation_rate<=0.45` (`labeling.py:67-76`). If Express/Model 2 uses different city radius or peak-concurrent schedule capacity rules, Model 3 could contradict backend eligibility.
3. **Cold-Start Rating Inconsistency**: `labeling.py:46` applies a `0.65` normalized rating step when `completed_jobs == 0`, while the RF pipeline receives raw `rating` (`3.2–4.6` in synthetic data), whereas `WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md:36-38` calls for Bayesian shrinkage (`c_w/(c_w+m)*r_bar + m/(c_w+m)*mu_global`).
4. **Silent Failure vs. Strict Schema Enforcement**: Model 4 rejects unknown categories (`422`), whereas Model 3 silently zero-encodes unknown `required_skill` strings.

---

## 8. Decisions Requiring Developer Confirmation (`NEEDS DECISION`)

1. **Helper Sub-Category Resolution Flow (`M1 → M3/M4`)**: When Model 1 classifies a request as `"Helper"` (or a provider opens `provider_to_helper`), should sub-category selection be (a) chosen by the user on the booking form (`required_skill` / `service_category` dropdown), or (b) inferred by a rule/keyword extractor from `request_text` with UI confirmation?
2. **Canonical Bridge for Non-Overlapping M3 ↔ M4 Categories**:
   - How should Model 3's `"Electrical Assistance"` and `"Plumbing Assistance"` map into Model 4 (since Model 4 rejects both with `422` — e.g., map to `"Construction Assistance"` or `"General Labour"` in `provider_to_helper`)?
   - How should Model 4's `"Event Setup"` and `"Packing Assistance"` map into Model 3 (since Model 3 lacks both — e.g., map `"Event Setup"` → `"General Labour"` or `"Loading and Unloading"`, and `"Packing Assistance"` → `"Loading and Unloading"`), or should an adapter avoid Model 3 / fall back gracefully?
   - How should `"Furniture Moving"` and `"Gardening"` be handled if requested in `provider_to_helper` (accepted by Model 3, rejected `422` by Model 4 `provider_to_helper`)?
3. **Carpenter Helper Sub-Skill**: There is no `"Carpentry Assistance"` in Model 3 or Model 4. Should a carpenter hiring a helper map to `"Construction Assistance"` or `"General Labour"`?
4. **Price Prediction Timing (`Model 4`)**: Should Model 4 be invoked (a) *after* worker ranking/selection using actual candidate `distance_km` and `worker_experience_years`, (b) across the Top-K workers to display a min–max quote band, or (c) both (initial estimate + final worker-specific quote)?
5. **Model 3 Validation Strictness & Role in Ranking**: Should `HelperSuitabilityRequest.required_skill` be tightened to validate against the 9 known `TASK_SKILLS` (returning `422` instead of silent zero OHE), and should Model 3 act purely as an auxiliary score/explanation or part of the blended helper ranking weight?
6. **Deterministic Production `skill_match` Formula**: Confirm the exact formula (e.g., exact match `1.0`, ESCO/adjacent overlap partial weight, `0.0` unrelated — without random noise) to replace `generate_data.py`'s stochastic helper during live inference.
7. **Unimplemented Components Scope**: Confirm whether the taxonomy adapter belongs inside `ml-service` (e.g., behind a unified `/api/ml/recommend-workers` / orchestration module) or inside the future Express `backend/` (or both).

---

## 9. Exact Source File References

| Component / Finding | Exact File Path & Lines |
|---|---|
| Model 1 Config & Categories | `config/dataset_config.yaml` (L7–14, L16–50) |
| Model 1 Schemas | `ml-service/app/schemas/classification_schema.py` (L10–30) |
| Model 1 Service, Thresholds & OOS/Multi Rules | `ml-service/app/services/classification_service.py` (L16–196) |
| Model 1 Route | `ml-service/app/api/routes/classification.py` (L12–18) |
| Model 1 Metadata & Pipeline Classes | `models/model1/model1_metadata.json` (L6–14), `models/model1/model1_tfidf_logreg.joblib` |
| Domain Taxonomy & ESCO Mapping | `datasets/metadata/category_definitions.json` (L1–333), `datasets/metadata/esco_terminology.json` |
| Model 3 Synthetic Skills & Match Generator | `ml-service/app/ml/helper_suitability/generate_data.py` (L17–67, L95–96) |
| Model 3 Labeling Rules & Cold-Start Prior | `ml-service/app/ml/helper_suitability/labeling.py` (L19–80) |
| Model 3 Features & Preprocessing | `ml-service/app/ml/helper_suitability/preprocessing.py` (L15–54), `models/helper_suitability/feature_names.json` |
| Model 3 Data Quality Skill Validation | `ml-service/app/ml/helper_suitability/data_validation.py` (L128–149) |
| Model 3 Schemas, Service & Route | `ml-service/app/schemas/helper_suitability.py` (L10–57), `ml-service/app/services/helper_suitability_service.py` (L20–67), `ml-service/app/api/routes/helper_suitability.py` (L16–40) |
| Model 4 Workflows, Categories & Multipliers | `ml-service/app/ml/price_prediction/pricing_rules.py` (L18–157) |
| Model 4 Pricing Calculation | `ml-service/app/ml/price_prediction/price_generation.py` (L13–74) |
| Model 4 Features & Preprocessing | `ml-service/app/ml/price_prediction/preprocessing.py` (L16–55), `models/price_prediction/feature_names.json` |
| Model 4 Data Validation | `ml-service/app/ml/price_prediction/data_validation.py` (L118–141) |
| Model 4 Schemas, Service & Route | `ml-service/app/schemas/price_prediction.py` (L22–74), `ml-service/app/services/price_prediction_service.py` (L18–62), `ml-service/app/api/routes/price_prediction.py` (L16–40) |
| Workforce Recommendation Design Note | `docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md` (L1–59) |
| FastAPI Lifespan & Health Check | `ml-service/app/main.py` (L29–87) |
