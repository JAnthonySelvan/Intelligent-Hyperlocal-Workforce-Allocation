# Phase B – Step 2: Canonical Taxonomy & Cross-Model Integration Design

**Project:** Intelligent Hyperlocal Workforce Allocation and Service Recommendation System Using Machine Learning  
**Repository:** `Intelligent-Hyperlocal-Workforce-Allocation`  
**Status:** Design Specification (Pre-Implementation — Zero Code / Artifact Modifications)  
**Grounded In:** `docs/PHASE_B_STEP_1_TAXONOMY_AUDIT.md`, existing schemas/pipelines across Models 1, 3, and 4, and `docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md`  
**Date:** 2026-12-03

> **Design Constraints:** All existing trained `.joblib` artifacts, category strings, schemas, datasets, and training pipelines are preserved unmodified. Unsupported cross-model combinations are documented explicitly rather than forced into approximate categories. Where business or input-source decisions remain open, they are marked **UNRESOLVED (Requires Approval)**.

---

## SECTION 1 – CANONICAL SERVICE TAXONOMY

Every service category and helper skill present in the codebase is mapped below without altering trained model labels.

### Canonical Key & Source Mapping Table

| Canonical Service / Skill Name | Source Model | Supported Workflow(s) | Exact Source Category | Mapping Status | Explanation |
|---|---|---|---|---|---|
| `electrician` | Model 1 | `customer_to_provider` | `"Electrician"` | **Direct** | Identical string accepted by Model 1 and Model 4 (`customer_to_provider`). |
| `electrician` | Model 4 | `customer_to_provider` | `"Electrician"` | **Direct** | Matches `WORKFLOW_CATEGORIES["customer_to_provider"]` (`pricing_rules.py:27`). Model 3 does not apply. |
| `plumber` | Model 1 | `customer_to_provider` | `"Plumber"` | **Direct** | Identical string accepted by Model 1 and Model 4 (`customer_to_provider`). |
| `plumber` | Model 4 | `customer_to_provider` | `"Plumber"` | **Direct** | Matches `WORKFLOW_CATEGORIES["customer_to_provider"]` (`pricing_rules.py:28`). Model 3 does not apply. |
| `carpenter` | Model 1 | `customer_to_provider` | `"Carpenter"` | **Direct** | Identical string accepted by Model 1 and Model 4 (`customer_to_provider`). |
| `carpenter` | Model 4 | `customer_to_provider` | `"Carpenter"` | **Direct** | Matches `WORKFLOW_CATEGORIES["customer_to_provider"]` (`pricing_rules.py:29`). Model 3 does not apply. |
| `painter` | Model 1 | `customer_to_provider` | `"Painter"` | **Direct** | Identical string accepted by Model 1 and Model 4 (`customer_to_provider`). |
| `painter` | Model 4 | `customer_to_provider` | `"Painter"` | **Direct** | Matches `WORKFLOW_CATEGORIES["customer_to_provider"]` (`pricing_rules.py:30`). Model 3 does not apply. |
| `ac_technician` | Model 1 | `customer_to_provider` | `"AC Technician"` | **Direct** | Identical string accepted by Model 1 and Model 4 (`customer_to_provider`). |
| `ac_technician` | Model 4 | `customer_to_provider` | `"AC Technician"` | **Direct** | Matches `WORKFLOW_CATEGORIES["customer_to_provider"]` (`pricing_rules.py:31`). Model 3 does not apply. |
| `cleaning_service` | Model 1 | `customer_to_provider` | `"Cleaning"` | **Workflow-Specific** | Model 1 predicts `"Cleaning"`; must be translated to `"Cleaning Service"` when `workflow_type == "customer_to_provider"`. |
| `cleaning_service` | Model 4 | `customer_to_provider` | `"Cleaning Service"` | **Workflow-Specific** | Exact string in `WORKFLOW_CATEGORIES["customer_to_provider"]` (`pricing_rules.py:32`). Passing `"Cleaning"` causes HTTP `422`. |
| `helper_unspecified` | Model 1 | `customer_to_helper`, `provider_to_helper` | `"Helper"` | **Unresolved (Needs Sub-Skill)** | Model 1 identifies helper intent only. Cannot pass directly to Model 3 (`TASK_SKILLS`) or Model 4 (`422`); user must confirm a canonical helper task. |
| `out_of_scope` | Model 1 | None | `"Out-of-Scope"` | **Unsupported** | Rule-gated non-home-service output (`classification_service.py:122`); stops all downstream workflows immediately. |
| `cleaning_assistance` | Model 3 | `customer_to_helper`, `provider_to_helper` | `"Cleaning Assistance"` | **Direct** | Exact string in `TASK_SKILLS` (`generate_data.py:20`) and Model 4 (`customer_to_helper`, `provider_to_helper`). Distinct from `cleaning_service`. |
| `cleaning_assistance` | Model 4 | `customer_to_helper`, `provider_to_helper` | `"Cleaning Assistance"` | **Direct** | Exact match across `WORKFLOW_CATEGORIES["customer_to_helper"]` (`pricing_rules.py:41`) and `WORKFLOW_CATEGORIES["provider_to_helper"]` (`pricing_rules.py:49`). |
| `loading_and_unloading` | Model 3 | `customer_to_helper`, `provider_to_helper` | `"Loading and Unloading"` | **Direct** | Exact match in `TASK_SKILLS` (`generate_data.py:18`). |
| `loading_and_unloading` | Model 4 | `customer_to_helper`, `provider_to_helper` | `"Loading and Unloading"` | **Direct** | Exact match in both helper workflows (`pricing_rules.py:36,46`). |
| `general_labour` | Model 3 | `customer_to_helper`, `provider_to_helper` | `"General Labour"` | **Direct** | Exact match in `TASK_SKILLS` (`generate_data.py:26`). |
| `general_labour` | Model 4 | `customer_to_helper`, `provider_to_helper` | `"General Labour"` | **Direct** | Exact match in both helper workflows (`pricing_rules.py:40,47`). |
| `furniture_moving` | Model 3 | `customer_to_helper` *(Model 4 `p2h` unsupported)* | `"Furniture Moving"` | **Workflow-Specific** | Exact match in `TASK_SKILLS` (`generate_data.py:19`). Model 3 has no workflow flag, but downstream Model 4 accepts it **only** in `customer_to_helper`. |
| `furniture_moving` | Model 4 | `customer_to_helper` ONLY | `"Furniture Moving"` | **Workflow-Specific** | Accepted in `WORKFLOW_CATEGORIES["customer_to_helper"]` (`pricing_rules.py:35`); **unsupported** (`422`) in `provider_to_helper`. |
| `gardening` | Model 3 | `customer_to_helper` *(Model 4 `p2h` unsupported)* | `"Gardening"` | **Workflow-Specific** | Exact match in `TASK_SKILLS` (`generate_data.py:23`). Downstream Model 4 supports it **only** in `customer_to_helper`. |
| `gardening` | Model 4 | `customer_to_helper` ONLY | `"Gardening"` | **Workflow-Specific** | Accepted in `WORKFLOW_CATEGORIES["customer_to_helper"]` (`pricing_rules.py:38`); **unsupported** (`422`) in `provider_to_helper`. |
| `construction_assistance` | Model 3 | `provider_to_helper` *(Model 4 `c2h` unsupported)* | `"Construction Assistance"` | **Workflow-Specific** | Exact match in `TASK_SKILLS` (`generate_data.py:21`). Downstream Model 4 accepts it **only** in `provider_to_helper`. |
| `construction_assistance` | Model 4 | `provider_to_helper` ONLY | `"Construction Assistance"` | **Workflow-Specific** | Accepted in `WORKFLOW_CATEGORIES["provider_to_helper"]` (`pricing_rules.py:44`); **unsupported** (`422`) in `customer_to_helper`. |
| `painting_assistance` | Model 3 | `provider_to_helper` *(Model 4 `c2h` unsupported)* | `"Painting Assistance"` | **Workflow-Specific** | Exact match in `TASK_SKILLS` (`generate_data.py:22`). Downstream Model 4 accepts it **only** in `provider_to_helper`. |
| `painting_assistance` | Model 4 | `provider_to_helper` ONLY | `"Painting Assistance"` | **Workflow-Specific** | Accepted in `WORKFLOW_CATEGORIES["provider_to_helper"]` (`pricing_rules.py:45`); **unsupported** (`422`) in `customer_to_helper`. |
| `electrical_assistance` | Model 3 | Helper suitability only (`c2h` / `p2h`) | `"Electrical Assistance"` | **Unresolved / M4 Unsupported** | Valid in Model 3 `TASK_SKILLS` (`generate_data.py:25`), **absent from Model 4** (HTTP `422` in all Model 4 workflows). |
| `plumbing_assistance` | Model 3 | Helper suitability only (`c2h` / `p2h`) | `"Plumbing Assistance"` | **Unresolved / M4 Unsupported** | Valid in Model 3 `TASK_SKILLS` (`generate_data.py:24`), **absent from Model 4** (HTTP `422` in all Model 4 workflows). |
| `event_setup` | Model 4 | `customer_to_helper`, `provider_to_helper` | `"Event Setup"` | **Unresolved / M3 Unsupported** | Valid in Model 4 (`pricing_rules.py:39,48`), **absent from Model 3 `TASK_SKILLS`** (would silently zero-encode in OHE). |
| `packing_assistance` | Model 4 | `customer_to_helper` ONLY | `"Packing Assistance"` | **Unresolved / M3 Unsupported** | Valid in Model 4 `customer_to_helper` (`pricing_rules.py:37`), **unsupported** in Model 4 `provider_to_helper` (`422`) and **absent from Model 3 `TASK_SKILLS`**. |
| `carpentry_assistance` *(candidate)* | None | *(None)* | *(None in M1, M3, or M4)* | **Unsupported** | Neither Model 3 nor Model 4 contains `"Carpentry Assistance"`. Do not force into `"Construction Assistance"` without approval. |

---

## SECTION 2 – WORKFLOW-SPECIFIC MAPPING

### A. Customer to Provider (`workflow_type = "customer_to_provider"`)
- **Initiator**: Authenticated Customer submitting `request_text` (or selecting a trade directly).
- **Model 1 Classification → Adapter → Model 4 Category**:

| Model 1 `predicted_category` | Action / Adapter Translation | Model 4 `service_category` | Model 3 Used? |
|---|---|---|---|
| `"Electrician"` | Direct pass-through (`status == "classified"`) | `"Electrician"` | No |
| `"Plumber"` | Direct pass-through (`status == "classified"`) | `"Plumber"` | No |
| `"Carpenter"` | Direct pass-through (`status == "classified"`) | `"Carpenter"` | No |
| `"Painter"` | Direct pass-through (`status == "classified"`) | `"Painter"` | No |
| `"AC Technician"` | Direct pass-through (`status == "classified"`) | `"AC Technician"` | No |
| `"Cleaning"` | **Rename** `"Cleaning"` → `"Cleaning Service"` | `"Cleaning Service"` | No |
| `"Helper"` | Route away from `customer_to_provider` to `customer_to_helper` | *(Reject from `c2p`)* | Route to `c2h` |
| `"Out-of-Scope"` | Stop pipeline; return clarification message (`needs_clarification=True`) | *(Not called)* | No |

- **Supported skilled trades (`6`)**: `"Electrician"`, `"Plumber"`, `"Carpenter"`, `"Painter"`, `"AC Technician"`, `"Cleaning Service"`.
- **Unsupported in `customer_to_provider`**:
  - Any helper subcategory (`"Furniture Moving"`, `"General Labour"`, `"Cleaning Assistance"`, etc.) → Model 4 rejects with `422`.
  - Model 3 (`HelperSuitabilityService`) is never called for skilled trades.
- **Handling of `Out-of-Scope`**: Requests classified with `status == "out_of_scope"` (`predicted_category == "Out-of-Scope"`) must terminate immediately after Model 1 with a user-facing domain guidance response. No candidate retrieval, Model 3, or Model 4 calls are permitted.

---

### B. Customer to Helper (`workflow_type = "customer_to_helper"`)
- **Initiator**: Authenticated Customer.
- **Model 1 Output `"Helper"`**:
  - Model 1 outputs only `"Helper"` (with `status == "classified"`) and **cannot determine** whether the customer needs `"Furniture Moving"`, `"Loading and Unloading"`, `"Packing Assistance"`, `"Gardening"`, `"Event Setup"`, `"General Labour"`, or `"Cleaning Assistance"`.
- **Mandatory User Confirmation Gate**:
  - Whenever Model 1 predicts `"Helper"` in a customer flow, the UI/booking flow **must require the customer to select/confirm a specific canonical helper task** before running Model 3 suitability or Model 4 price prediction.
- **Model 3 & Model 4 Compatibility Matrix (`customer_to_helper`)**:

| Confirmed Helper Task | Model 3 `required_skill` | Model 4 `service_category` (`c2h`) | Pipeline Status |
|---|---|---|---|
| Furniture Moving | `"Furniture Moving"` | `"Furniture Moving"` | **Fully Supported (M3 + M4)** |
| Loading and Unloading | `"Loading and Unloading"` | `"Loading and Unloading"` | **Fully Supported (M3 + M4)** |
| Gardening | `"Gardening"` | `"Gardening"` | **Fully Supported (M3 + M4)** |
| General Labour | `"General Labour"` | `"General Labour"` | **Fully Supported (M3 + M4)** |
| Cleaning Assistance | `"Cleaning Assistance"` | `"Cleaning Assistance"` | **Fully Supported (M3 + M4)** |
| Event Setup | **Unsupported** (not in `TASK_SKILLS`) | `"Event Setup"` | **Partial / Unresolved (M4 only; cannot call M3)** |
| Packing Assistance | **Unsupported** (not in `TASK_SKILLS`) | `"Packing Assistance"` | **Partial / Unresolved (M4 only; cannot call M3)** |
| Electrical Assistance | `"Electrical Assistance"` | **Unsupported** (`422`) | **Partial / Unresolved (M3 only; cannot call M4)** |
| Plumbing Assistance | `"Plumbing Assistance"` | **Unsupported** (`422`) | **Partial / Unresolved (M3 only; cannot call M4)** |
| Construction Assistance | `"Construction Assistance"` | **Unsupported** (`422`) | **Unsupported combo for `c2h` in M4** |
| Painting Assistance | `"Painting Assistance"` | **Unsupported** (`422`) | **Unsupported combo for `c2h` in M4** |

---

### C. Provider to Helper (`workflow_type = "provider_to_helper"`)
- **Initiator**: Authenticated Service Provider hiring temporary helper(s) for an ongoing or scheduled trade job.
- **Model 1 Classification Bypass**:
  - When a service provider uses the structured "Hire Helper" workflow and chooses a task from the canonical helper-task selector, **Model 1 classification SHOULD be bypassed** (Model 1 is designed for unstructured free-text customer requests, and free text from a trade provider risks misclassifying into the provider's trade rather than `"Helper"`).
  - If optional free text is ever classified first and returns `"Helper"`, the same mandatory structured sub-skill confirmation applies.
- **Model 3 & Model 4 Compatibility Matrix (`provider_to_helper`)**:

| Confirmed Helper Task | Model 3 `required_skill` | Model 4 `service_category` (`p2h`) | Pipeline Status |
|---|---|---|---|
| Construction Assistance | `"Construction Assistance"` | `"Construction Assistance"` | **Fully Supported (M3 + M4)** |
| Painting Assistance | `"Painting Assistance"` | `"Painting Assistance"` | **Fully Supported (M3 + M4)** |
| Loading and Unloading | `"Loading and Unloading"` | `"Loading and Unloading"` | **Fully Supported (M3 + M4)** |
| General Labour | `"General Labour"` | `"General Labour"` | **Fully Supported (M3 + M4)** |
| Cleaning Assistance | `"Cleaning Assistance"` | `"Cleaning Assistance"` | **Fully Supported (M3 + M4)** |
| Event Setup | **Unsupported** (not in `TASK_SKILLS`) | `"Event Setup"` | **Partial / Unresolved (M4 only; cannot call M3)** |
| Electrical Assistance | `"Electrical Assistance"` | **Unsupported** (`422`) | **Partial / Unresolved (M3 only; cannot call M4)** |
| Plumbing Assistance | `"Plumbing Assistance"` | **Unsupported** (`422`) | **Partial / Unresolved (M3 only; cannot call M4)** |
| Furniture Moving | `"Furniture Moving"` | **Unsupported** (`422`) | **Unsupported in M4 `p2h`** |
| Gardening | `"Gardening"` | **Unsupported** (`422`) | **Unsupported in M4 `p2h`** |
| Packing Assistance | **Unsupported** (not in `TASK_SKILLS`) | **Unsupported** (`422`) | **Unsupported in both M3 and M4 `p2h`** |
| Carpenter helper task | **Unsupported** | **Unsupported** | **Unsupported / Needs Domain Confirmation** |

---

## SECTION 3 – EXPLICIT UNSUPPORTED COMBINATIONS & GAPS

All gaps from Step 1 are classified strictly below without modifying trained categories:

| Gap / Term | Model 1 | Model 3 | Model 4 (`c2p`) | Model 4 (`c2h`) | Model 4 (`p2h`) | Classification & Rule |
|---|---|---|---|---|---|---|
| **Electrical Assistance** | Not a class | **Supported** | Unsupported (`422`) | Unsupported (`422`) | Unsupported (`422`) | **Requires Domain Confirmation.** M3 supports it; M4 rejects it across all workflows. Do not silently rename to `"Construction Assistance"` or `"General Labour"` without explicit approval; if unmapped, disable M4 pricing for `"Electrical Assistance"` tasks. |
| **Plumbing Assistance** | Not a class | **Supported** | Unsupported (`422`) | Unsupported (`422`) | Unsupported (`422`) | **Requires Domain Confirmation.** Same as above: supported in M3 only; unsupported in M4 (`422`). |
| **Event Setup** | Under `"Helper"` | **Unsupported** (OHE unseen) | Unsupported (`422`) | **Supported** | **Supported** | **Requires Domain Confirmation.** Supported by M4 in both helper workflows; unsupported in M3 (`TASK_SKILLS`). Skip Model 3 scoring for `"Event Setup"` (rely on Model 2 / hard filters) unless approved to retrain M3 or add fallback handling. |
| **Packing Assistance** | Under `"Helper"` | **Unsupported** (OHE unseen) | Unsupported (`422`) | **Supported** | Unsupported (`422`) | **Requires Domain Confirmation (M3) / Unsupported (`p2h`).** Supported in M4 `customer_to_helper` only; unsupported in M3 and in M4 `provider_to_helper`. |
| **Furniture Moving** | Under `"Helper"` | **Supported** | Unsupported (`422`) | **Supported** | Unsupported (`422`) | **Supported in `c2h`; Unsupported in `p2h` (M4 `422`).** Do not pass `"Furniture Moving"` to Model 4 when `workflow_type == "provider_to_helper"`. |
| **Gardening** | Under `"Helper"` | **Supported** | Unsupported (`422`) | **Supported** | Unsupported (`422`) | **Supported in `c2h`; Unsupported in `p2h` (M4 `422`).** Disallow Model 4 calls for `"Gardening"` under `provider_to_helper` (or exclude `"Gardening"` from `p2h` selector). |
| **Carpenter-related helper tasks** | No helper sub-label | **Unsupported** | Unsupported | Unsupported | Unsupported | **Unsupported / Requires Domain Confirmation.** Neither `"Carpentry Assistance"` nor `"Woodwork Assistance"` exists in M3 or M4. Carpenters hiring helpers must explicitly choose an existing supported task (e.g., `"Loading and Unloading"`, `"Construction Assistance"`, or `"General Labour"`) if offered; backend must not auto-translate `"Carpenter"` → `"Construction Assistance"`. |
| **Construction Assistance** | Not a class | **Supported** | Unsupported (`422`) | Unsupported (`422`) | **Supported** | **Supported in `p2h`; Unsupported in `c2h` (M4 `422`).** Exclude `"Construction Assistance"` from `customer_to_helper` M4 pricing or restrict it to `provider_to_helper`. |
| **Cleaning Service vs. Cleaning Assistance** | `"Cleaning"` (ambiguous granularity) | `"Cleaning Assistance"` (helper) | `"Cleaning Service"` | `"Cleaning Assistance"` | `"Cleaning Assistance"` | **Workflow-Specific Split (Do Not Conflate).** `"Cleaning"` in `customer_to_provider` maps to `"Cleaning Service"` (trained professional deep cleaning). `"Cleaning Assistance"` applies only when booking a helper in `c2h` or `p2h`. Mixing them causes M4 `422` errors or mispriced quotes (`260 INR/hr` vs `185 INR/hr` base rate in `pricing_rules.py:84,92`). |

*(Note: `"Painting Assistance"` follows the same pattern as `"Construction Assistance"` — supported in Model 3 and Model 4 `provider_to_helper`, **unsupported (`422`)** in Model 4 `customer_to_helper`.)*

---

## SECTION 4 – SKILL MATCHING CONTRACT

Because `HelperSuitabilityService` ignores `helper_skills` (`helper_suitability_service.py:44`) and `generate_data.py`'s `compute_skill_match()` contains random uniform jitter, the backend/orchestration layer must implement the **approved deterministic matching contract**:

### 4.1 Deterministic Matching Rules
1. **Normalization**:
   - Trim leading and trailing whitespace.
   - Collapse repeated internal whitespace characters into a single ASCII space (`" "`).
   - Convert to lowercase (`norm(s) = " ".join(s.strip().lower().split())`).
2. **Exact Normalized Match (`1.0`)**:
   - If `norm(required_skill)` equals `norm(worker_skill)` for any entry in `worker_skills`, `skill_match = 1.0`.
3. **Explicitly Approved Aliases Only (`1.0` or approved weight — UNRESOLVED until any alias table is approved)**:
   - Aliases are permitted **only** when explicitly listed in a reviewed, version-controlled alias dictionary (default: **empty `{}`**).
4. **No Match (`0.0`)**:
   - If neither exact normalized match nor an approved alias matches, `skill_match = 0.0`.
5. **Strictly Prohibited**:
   - No fuzzy string matching (Levenshtein, Jaro-Winkler, difflib).
   - No random jitter (`np.random` / `rng.uniform`).
   - No inferred equivalence between distinct skills (e.g., `"General Labour"` MUST NOT auto-match `"Furniture Moving"` or `"Electrical Assistance"`).

### 4.2 Utility Interface Specification
- **Inputs**:
  - `required_skill: str` (non-empty canonical required skill string)
  - `worker_skills: list[str]` (verified skills stored on the helper/worker profile)
  - `approved_aliases: Mapping[str, frozenset[str]] | None = None` *(default: `None` / empty — no implicit aliases)*
- **Output (`SkillMatchResult`)**:
  - `skill_match: float` (`1.0` or `0.0` under default exact-only rule; bounded strictly within `[0.0, 1.0]`)
  - `matched_via: Literal["exact", "approved_alias", "none"]`
  - `matched_skill: str | None` (the normalized/original `worker_skill` that satisfied the match, or `None`)

---

## SECTION 5 – MODEL RESPONSIBILITIES

### Model 1 – Service Request Classification
- **Scope**: Classifies unstructured free-text service requests (`request_text`, English and Tanglish) into 7 top-level categories (`Electrician`, `Plumber`, `Carpenter`, `Cleaning`, `Helper`, `Painter`, `AC Technician`) or rule-detected `"Out-of-Scope"`.
- **Limits**: Does **not** extract helper sub-skills, complexity, duration, worker count, or `workflow_type`.
- **Gatekeeping Role**: Any clarification status (`ambiguous`, `potential_multi_service`, `out_of_scope` where `needs_clarification == True`) **must halt downstream matching, Model 3, and Model 4** until the user clarifies or splits the request.

### Model 2 – Workforce Recommendation Engine *(Not Implemented Yet)*
- **Current Status**: Design/documentation only (`docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md`); no active code, endpoint, or trained artifacts exist in the repository.
- **Intended Scope**: Must perform deterministic hard operational eligibility filtering (category/role alignment, live availability/schedule & concurrent workload capacity, geospatial radius) followed by contextual candidate ranking across all three workflows.
- **Boundary**: Must not be confused with or replaced by Model 3; Model 2 handles cross-workflow eligibility filtering and ranking, whereas Model 3 scores only pre-task helper suitability.

### Model 3 – Helper Suitability Prediction (`RandomForestClassifier`)
- **Scope**: **Helper workflows only** (`customer_to_helper`, `provider_to_helper`) and **only** when `required_skill` belongs to the 9 trained `TASK_SKILLS`.
- **Role**: Provides an **advisory suitability probability and factor explanation**, **not** the sole hard eligibility gate (hard gates remain deterministic in Express/Model 2).
- **Input Ownership**: Backend must deterministically compute `skill_match` and supply all `10` operational/profile numeric features + `required_skill`; `helper_skills` passed to Model 3 is not used internally by the classifier.
- **Exclusion**: **Must never be used for skilled primary trades** (`customer_to_provider`: Electrician, Plumber, Carpenter, Painter, AC Technician, Cleaning Service).

### Model 4 – Service Price Prediction (`XGBRegressor`)
- **Scope**: Predicts service/labour price in **INR** (before taxes, platform fees, discounts, and separately billed materials) across supported `(workflow_type, service_category)` pairs.
- **Strict Contract**: Requires **all 13 features** defined in `PricePredictionRequest`; enforces valid `(workflow_type, service_category)` pairs via HTTP `422`. Backend must block or skip Model 4 calls for unsupported pairs (e.g., `"Electrical Assistance"`, `"Plumbing Assistance"`, `"Furniture Moving"` in `p2h`).
- **Provenance Disclaimer**: Currently trained exclusively on synthetic rule-generated data (`service_price_synthetic.csv`, `data_provenance="synthetic_training_data"`). All outputs must be surfaced clearly as **preliminary estimates**, not guaranteed binding quotes.

---

## SECTION 6 – CLARIFICATION AND VALIDATION RULES

| Condition / State | Downstream Action | System / API Handling Rule |
|---|---|---|
| Model 1 `status == "classified"` (`Electrician`, `Plumber`, `Carpenter`, `Painter`, `AC Technician`, `Cleaning`) | **Proceed** *(customer flow)* | Map `"Cleaning"` → `"Cleaning Service"` if `customer_to_provider`; proceed to booking details, Model 2 candidate filtering/ranking, and Model 4 pricing. *(Model 3 skipped.)* |
| Model 1 `status == "classified"` and `predicted_category == "Helper"` without selected sub-skill | **Stop & Prompt** | Halt before candidate ranking/Model 3/Model 4. Present customer with canonical helper task selector (`WORKFLOW_CATEGORIES["customer_to_helper"]` / supported `TASK_SKILLS`). Proceed only after concrete task selection. |
| Model 1 `status == "ambiguous"` (`needs_clarification == True`) | **Stop & Prompt** | Return `predicted_category`, `secondary_categories`, and `clarification_reason` to UI. Do not invoke Express candidate retrieval, Model 3, or Model 4 until customer picks one category. |
| Model 1 `status == "potential_multi_service"` (`needs_clarification == True`) | **Stop & Prompt** | Ask requester to confirm a single primary service or split into separate service requests (`predicted_category` + `secondary_categories`). Each resulting request runs its own workflow. |
| Model 1 `status == "out_of_scope"` (`needs_clarification == True`) | **Stop & Reject/Inform** | Terminate flow cleanly; inform customer request is outside supported home services. Do not call candidate retrieval, Model 3, or Model 4. |
| Unsupported `(workflow_type, service_category)` combination (e.g., `"Gardening"` in `p2h`, `"Electrical Assistance"` in M4, `"Cleaning"` in M4) | **Stop ML Call / Return Validation Error** | Adapter must detect unsupported pair *before* calling Model 4 (either block selection at booking UI or skip Model 4 with explicit `"estimate_unavailable"` notice rather than letting FastAPI fail with unhandled `422`). Direct Model 4 endpoint calls with invalid pairs fail with HTTP `422`. |
| Invalid Model 3 `required_skill` (outside the 9 `TASK_SKILLS`, e.g., `"Event Setup"`, `"Helper"`) | **Do Not Call Model 3** | Currently `HelperSuitabilityRequest` accepts arbitrary `str` (`len 2..100`) and silently zero-encodes unknown strings (`handle_unknown="ignore"`). Adapter must **skip Model 3** for non-`TASK_SKILLS` categories until a future schema enum lock (`422`) or retrain is approved. |
| Missing any of the 13 Model 4 input features (or out-of-range numeric/enum value) | **Stop Model 4 Call** | Model 4 Pydantic schema rejects with HTTP `422`. Express/orchestrator must collect all required booking + context + candidate inputs before calling Model 4, or withhold price prediction until fields are complete (never fabricate missing values silently). |

---

## SECTION 7 – PRICE PREDICTION INPUT COLLECTION (`13` Model 4 Features)

Schema source: `ml-service/app/schemas/price_prediction.py:22-46` and `pricing_rules.py:57-63`.

| # | Feature Name | Data Type & Validation Bounds | Source Category | User-Supplied vs. Backend-Derived | Notes & Unresolved Source Items |
|---|---|---|---|---|---|
| 1 | `workflow_type` | `Literal["customer_to_provider", "customer_to_helper", "provider_to_helper"]` | `requester_context` | **Backend-derived** | Determined from authenticated role (`customer` vs `provider`) + resolved workflow intent. |
| 2 | `service_category` | `str` (`min_len=2, max_len=100`, must belong to `WORKFLOW_CATEGORIES[workflow_type]`) | `booking_form` + `requester_context` | **Adapter-mapped / User-confirmed** | From Model 1 + adapter (`"Cleaning"` → `"Cleaning Service"`) or confirmed helper subcategory. |
| 3 | `task_complexity` | `Literal["Low", "Medium", "High"]` | `booking_form` *(or **UNRESOLVED**)* | **UNRESOLVED** *(User-selected vs. backend rubric)* | **UNRESOLVED**: Confirm whether booking UI asks user to select `Low/Medium/High` (or size tier) or backend maps task attributes into these 3 levels. Must not invent a silent default without approval. |
| 4 | `expected_duration_hours` | `float` (`> 0.0` and `<= 72.0`) | `booking_form` | **User-supplied** | Entered on booking form by customer/provider (`estimated job hours`). Required `> 0`. |
| 5 | `distance_km` | `float` (`>= 0.0` and `<= 100.0`) | `worker_profile` + `booking_form` (coords) | **Backend-derived** | Haversine / geospatial distance from worker's location to job coordinates. *(In Stage 1 pre-selection pricing, derived over candidate pool; in Stage 2, exact selected worker distance.)* |
| 6 | `number_of_workers` | `int` (`>= 1` and `<= 50`) | `booking_form` | **User-supplied** | Entered by customer/provider (`workers needed`). **UNRESOLVED**: Confirm whether `customer_to_provider` form fixes `1` by default or allows `>= 1`. |
| 7 | `urgency` | `Literal["Normal", "Urgent", "Emergency"]` | `booking_form` | **User-supplied** | Selected by requester on booking form (`Standard/Normal` vs `Urgent` vs `Emergency`). |
| 8 | `demand_level` | `Literal["Low", "Medium", "High"]` | `backend_operational` | **Backend-derived** | Computed from active open requests vs available workers in the area/time window. **UNRESOLVED**: Exact threshold formula (ratio cutoffs for `Low`/`Medium`/`High`) not yet defined in Express. |
| 9 | `worker_experience_years` | `float` (`>= 0.0` and `<= 50.0`) | `worker_profile` | **Backend-derived** | Read from candidate/selected worker profile in MongoDB. **UNRESOLVED**: Exact value choice if computing an aggregate estimate before individual candidates are evaluated (see Two-Stage approach below). |
| 10 | `time_of_day` | `Literal["Morning", "Afternoon", "Evening", "Night"]` | `booking_form` (`job_start`) → `backend_operational` | **Backend-derived** | Derived deterministically from requested `job_start` local timestamp. **UNRESOLVED**: Exact hour boundaries (e.g., `06-12` Morning, `12-17` Afternoon, `17-21` Evening, `21-06` Night) need confirmation. |
| 11 | `day_type` | `Literal["Weekday", "Weekend"]` | `booking_form` (`job_start`) → `backend_operational` | **Backend-derived** | Derived deterministically from requested `job_start` day-of-week (Mon–Fri → `Weekday`, Sat–Sun → `Weekend`). |
| 12 | `location_zone` | `Literal["Urban", "Semi-Urban", "Rural"]` | `booking_form` (address/pin) → `backend_operational` | **Backend-derived** | Mapped from service address pin code / service city zone lookup table. **UNRESOLVED**: Zone lookup dataset/rules not yet defined in backend. |
| 13 | `material_required` | `int` (`0` or `1`) | `booking_form` | **User-supplied** | Checkbox/toggle indicating whether worker brings basic consumable setup (`1`) or customer supplies (`0`). (`pricing_rules.py:155`, `price_generation.py:67-68`.) |

### Two-Stage Pricing Approach (Because Worker Features `distance_km` & `worker_experience_years` Are Required)
Since Model 4 strictly requires `distance_km` and `worker_experience_years` (`None` is rejected with `422`) and we must **not invent arbitrary fake defaults**, Express should apply a two-stage flow:
1. **Stage 1 – Candidate-Level Estimated Price Range (Post-Retrieval / Ranking)**:
   - After candidate filtering/ranking produces the Top-K eligible workers (`K` candidates, each having real `distance_km` and `worker_experience_years`), Express evaluates Model 4 across those real Top-K candidate profiles (when `service_category` is supported by Model 4) to present a grounded **estimated range (`min_inr` – `max_inr`)** alongside each candidate's individual estimate.
   - *(Note: If zero eligible candidates exist, Stage 1 does not run Model 4; return "No available workers nearby" without fabricating worker stats.)*
2. **Stage 2 – Selected-Worker Price Estimate (Final Booking Confirmation)**:
   - When the requester selects a specific worker from the Top-K list, Model 4 is invoked (or read from the Stage 1 result for that worker) using that chosen worker's exact `distance_km` and `worker_experience_years`, displayed with a clear disclaimer that the `INR` figure is a **preliminary synthetic-model labour estimate** (excluding GST, platform fees, and separately billed materials).

---

## SECTION 8 – FINAL CONTRACT SUMMARY & ILLUSTRATIVE FLOWS

### Backend Implementation Checklist Contract
1. **Determine requester context**: Auth session gives `requester_role` (`"customer"` | `"provider"`).
2. **Identify service & halt on clarification**:
   - Customers with free text call `POST /api/ml/classify`. If `needs_clarification == True`, return prompt and **stop**.
   - If `"Helper"` (customer) or structured `provider_to_helper`, require explicit selection from canonical workflow-valid categories before proceeding.
3. **Apply canonical taxonomy validation**:
   - Translate `"Cleaning"` → `"Cleaning Service"` in `customer_to_provider`.
   - Record support flags per target model: `supports_model3 = task_label in TASK_SKILLS and workflow != "customer_to_provider"`; `supports_model4 = task_label in WORKFLOW_CATEGORIES[workflow]`.
4. **Compute deterministic `skill_match`** (for helper matching / Model 3): Exact normalized lowercase-whitespace match = `1.0` (`0.0` otherwise; optional approved alias map).
5. **Filter & Rank Candidates (Planned Model 2 + Optional Advisory Model 3)**:
   - Filter strictly in backend (`role`, `availability`, `schedule/capacity`, `radius`).
   - Call `POST /api/v1/ml/helper-suitability/predict` **only** when `supports_model3 == True` (as an advisory suitability signal + explanation, never for skilled trades).
6. **Compute Two-Stage Price Estimate (Model 4)**:
   - Call `POST /api/v1/ml/price-prediction/predict` **only** when `supports_model4 == True` AND all `13` validated inputs exist (using actual candidate `distance_km` and `worker_experience_years`).

---

### Illustrative Workflow Examples *(Examples Only — Not Actual Production Predictions)*

#### Example 1: `customer_to_provider`
- **User Input**: Free text `"Bathroom tiles have heavy stains and need deep scrubbing"`, `job_start = "2026-12-06T10:00:00"` (Sunday morning), `expected_duration_hours = 3.0`, `number_of_workers = 1`, `urgency = "Normal"`, `task_complexity = "Medium"`, `material_required = 1`, customer urban coordinates.
- **Step 1 (Model 1)**: `POST /api/ml/classify` → illustrative result `predicted_category = "Cleaning"`, `status = "classified"`, `needs_clarification = False`.
- **Step 2 (Taxonomy Adapter)**: `requester_role = "customer"` + `"Cleaning"` → `workflow_type = "customer_to_provider"`, Model 4 `service_category = "Cleaning Service"`, `supports_model3 = False`, `supports_model4 = True`.
- **Step 3 (Express / Planned Model 2)**: Retrieve & rank available Cleaning Service providers (say Candidate A: `distance_km = 2.4`, `worker_experience_years = 5.0`; Candidate B: `distance_km = 6.1`, `worker_experience_years = 2.0`). *Model 3 skipped.*
- **Step 4 (Model 4 Two-Stage Pricing)**:
  - Derive context: `time_of_day = "Morning"`, `day_type = "Weekend"`, `location_zone = "Urban"`, `demand_level = "Medium"`.
  - Stage 1 calls `POST /api/v1/ml/price-prediction/predict` for Candidate A & B → shows ranked providers with illustrative candidate price range (e.g., `~950–1,080 INR` label *"Estimated labour charge; excludes GST/materials"*).
  - Stage 2 upon picking Candidate A locks Candidate A's exact estimate.

#### Example 2: `customer_to_helper`
- **User Input**: Free text `"Need two helpers to shift my sofa and wardrobe to another flat"`, `job_start = "2026-12-07T16:00:00"`, `expected_duration_hours = 4.0`, `number_of_workers = 2`, `urgency = "Normal"`, `task_complexity = "Medium"`, `material_required = 0`.
- **Step 1 (Model 1)**: `POST /api/ml/classify` → illustrative result `predicted_category = "Helper"`, `status = "classified"`, `needs_clarification = False`.
- **Step 2 (User Sub-Skill Confirmation + Adapter)**: Because `"Helper"` is coarse, UI prompts confirmation and customer selects `"Furniture Moving"`.
  - Adapter resolves: `workflow_type = "customer_to_helper"`, Model 3 `required_skill = "Furniture Moving"` (`supports_model3 = True`), Model 4 `service_category = "Furniture Moving"` (`supports_model4 = True`).
- **Step 3 (Deterministic `skill_match` + Model 3 + Planned Model 2)**:
  - Helper H1 has `helper_skills = ["Furniture Moving", "Loading and Unloading"]` → deterministic `skill_match = 1.0`.
  - Helper H2 has `helper_skills = ["General Labour"]` → deterministic `skill_match = 0.0` (no unapproved fuzzy inference).
  - Backend sends H1 & H2 features to `POST /api/v1/ml/helper-suitability/predict`; advisory suitability probabilities + explanations inform Model 2 re-ranking.
- **Step 4 (Model 4 Two-Stage Pricing)**: Backend invokes `POST /api/v1/ml/price-prediction/predict` using Top-K helpers' `distance_km` & `worker_experience_years`, returning estimated INR labour charge range and selected helper quote.

#### Example 3: `provider_to_helper`
- **User Input**: Verified Painter selects `"Hire Helper"` in app → picks `"Painting Assistance"` from structured helper task list (`number_of_workers = 2`, `expected_duration_hours = 5.0`, `task_complexity = "Medium"`, `urgency = "Urgent"`, `material_required = 1`, `job_start = "2026-12-08T09:00:00"`).
- **Step 1 (Model 1)**: **Bypassed** (structured helper task selected directly by authenticated service provider).
- **Step 2 (Taxonomy Adapter)**: `workflow_type = "provider_to_helper"`, `"Painting Assistance"` verified in both `TASK_SKILLS` (`supports_model3 = True`) and `WORKFLOW_CATEGORIES["provider_to_helper"]` (`supports_model4 = True`).
- **Step 3 (Deterministic `skill_match` + Model 3 + Planned Model 2)**: Helpers with `"Painting Assistance"` get `skill_match = 1.0`; others get `0.0`. Hard filters + Model 3 advisory score + Model 2 ranking return Top-K site helpers.
- **Step 4 (Model 4 Two-Stage Pricing)**: Model 4 estimates helper cost under `workflow_type = "provider_to_helper"` and `service_category = "Painting Assistance"` for the ranked/selected helpers.
