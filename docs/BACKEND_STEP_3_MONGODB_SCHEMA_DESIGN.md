# Backend Step 3 – MongoDB Database Schema Design

**Project:** Intelligent Hyperlocal Workforce Allocation and Service Recommendation System Using Machine Learning  
**Repository:** `Intelligent-Hyperlocal-Workforce-Allocation`  
**Database & Driver:** MongoDB Atlas (`hyperlocal_workforce`) via PyMongo Async API (`pymongo.AsyncMongoClient`)  
**Status:** Design Specification Only *(Refined Post-Review; no database collections created; no Python models, repositories, services, or routes modified)*  
**Grounded In:** `backend/` implementation (`config.py`, `db/connection.py`, `main.py`), `docs/PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md`, `docs/WORKFORCE_RECOMMENDATION_DESIGN_REFERENCE.md`, `docs/COMPLETE_ML_MODEL_STATUS_REPORT.md`, `ml-service/app/schemas/`, `ml-service/app/ml/price_prediction/pricing_rules.py`, `ml-service/app/ml/helper_suitability/generate_data.py`, and `datasets/metadata/category_definitions.json`

---

## 1. Architecture Overview

All persistence, business logic, authorization, and orchestration reside exclusively in the **Main FastAPI Backend**, following the repository's layered architecture. Older project documents that reference Node.js/Express or Mongoose are superseded by the verified FastAPI + PyMongo Async design.

```mermaid
flowchart LR
    ReactUI["React + Vite Frontend (Planned)"] -->|"HTTPS / REST JSON"| FastAPIRouter["Main FastAPI Router (backend/app/api)"]
    FastAPIRouter --> FastAPIService["Service Layer (backend/app/services)"]
    FastAPIService --> FastAPIRepo["Repository Layer (backend/app/repositories)"]
    FastAPIRepo -->|"PyMongo AsyncMongoClient"| MongoAtlas[("MongoDB Atlas: hyperlocal_workforce")]
    FastAPIService -->|"Async HTTP (httpx)"| MLService["Stateless ML FastAPI Service (ml-service)"]
```

### Architectural Boundaries
1. **Main FastAPI Backend (`backend/`)**:
   - Owns all MongoDB Atlas connectivity via lifecycle-managed `MongoDatabaseManager` (`pymongo.AsyncMongoClient` created once in `lifespan`, closed on shutdown, accessed in repositories via dependency injection).
   - Owns authentication, RBAC authorization, schema/business validation, transactions, workflow transitions, notifications, chat persistence, and deterministic ML feature assembly (`skill_match`, Haversine/`distance_km`, `time_of_day`, `day_type`, schedule availability).
   - Never places business or database logic in `backend/app/main.py`.
2. **Separate ML FastAPI Service (`ml-service/`)**:
   - Strictly stateless HTTP inference engine for **Model 1** (`POST /api/ml/classify`), **Model 3** (`POST /api/v1/ml/helper-suitability/predict`), and **Model 4** (`POST /api/v1/ml/price-prediction/predict`).
   - **Never connects directly to MongoDB** and remains unmodified.
   - **Model 2 (Workforce Recommendation Engine)** is not implemented yet; the backend schema is explicitly designed to supply its hard pre-filter attributes, canonical skills, geospatial coordinates, reliability metrics, and future sparse feedback logs.
3. **Database Layer (`hyperlocal_workforce`)**:
   - Uses 12 focused collections organized around a hybrid relational-document model: normalized `ObjectId` references across high-cardinality or independently queried entities (`users`, `bookings`, `reviews`, `messages`), and targeted embedded subdocuments for strictly bounded per-entity state (`location`, `weekly_schedule`, `last_message_preview`, point-in-time ML snapshots).

---

## 2. Collection Design

The initial database schema comprises **12 collections**:

1. **`users`** — Single authentication and core identity collection across all MVP roles (`customer`, `provider`, `helper`, `admin`).
2. **`service_provider_profiles`** — Specialized trade capability, GeoJSON home/base location, availability, workload limits, and reliability aggregates for `provider` accounts (`1:1` with `users`).
3. **`helper_profiles`** — Helper capability profile aligned with canonical helper task skills, GeoJSON base location, Model 3 operational features, workload limits, and reliability metrics (`1:1` with `users`).
4. **`service_categories`** — Data-driven master catalog implementing the Phase B canonical service/skill taxonomy, workflow eligibility, Model 1/3/4 adapter labels, and ESCO references.
5. **`service_requests`** — Customer intake requests (especially free-text inputs routed through Model 1 classification, clarification gating, and candidate/booking initiation for `customer_to_provider`, plus optional classification origin for `customer_to_helper`).
6. **`bookings`** — Atomic individual work engagements linking one requester (`customer` or `provider`) to one assigned worker (`provider` or `helper`) across all three workflows (`customer_to_provider`, `customer_to_helper`, `provider_to_helper`).
7. **`helper_requirements`** — Multi-worker task postings (`number_of_workers` `1..50`) created by customers (`customer_to_helper`) or service providers (`provider_to_helper`), tracking open slots, schedule, location, and helper matching inputs.
8. **`helper_applications`** — Helper applications (`helper_applied`) and direct hiring invitations (`requester_invited`) tied to a `helper_requirement_id`, preventing duplicate applications and enabling transactional slot selection.
9. **`reviews`** — Completed-booking ratings and written feedback tied strictly to a finished `booking_id` (`1` review per `(booking_id, reviewer_id)`), backing worker ratings and future collaborative filtering.
10. **`notifications`** — Persistent per-user real-time/inbox alerts (new requests, applications, invitations, acceptance/rejection, booking status changes, new messages, review prompts).
11. **`conversations`** — Booking-scoped or requirement-scoped 1:1 messaging channels between participants, embedding only bounded last-message preview metadata and unread counters.
12. **`messages`** — Unbounded append-only chat message timeline belonging to a `conversation_id`, stored independently to avoid MongoDB's 16 MB BSON limit.

### Why Hybrid Referencing Instead of Full Embedding

| Relationship | Chosen Pattern | Reason |
|---|---|---|
| `users` ↔ `service_provider_profiles` / `helper_profiles` | **1:1 `ObjectId` reference (`user_id`)** | Keeps authentication separate from heavy trade/skill/geo profile documents; supports role-specific `2dsphere` + skill indexes without sparse nulls. |
| `service_categories` ↔ requests / profiles | **Canonical string key (`canonical_key`) + optional `ObjectId`** | Canonical keys (`electrician`, `cleaning_service`, `furniture_moving`) keep taxonomy readable in queries while allowing `service_categories` metadata updates without massive migrations. |
| `helper_requirements` ↔ `bookings` (multi-helper hiring) | **Separate `bookings` doc per assigned helper (`helper_requirement_id` ref)** | Enables atomic double-booking detection, independent check-in/completion/cancellation, and per-worker reviews without array lock contention. |
| `bookings` ↔ `reviews` | **Independent `reviews` collection (`booking_id` ref)** | Reviews grow indefinitely; avoids bloating worker profiles and enforces one review per `(booking_id, reviewer_id)` via unique index. |
| `conversations` ↔ `messages` | **Independent `messages` collection (`conversation_id` ref)** + bounded `last_message_preview` embedded | Prevents hitting BSON 16 MB document cap while keeping conversation inbox rendering single-query. |
| `service_requests` / `bookings` ↔ ML predictions | **Bounded embedded snapshot subdocument** | Point-in-time ML inputs/outputs (`ml_classification`, `price_estimate_snapshot`) belong exclusively to that request/booking for auditability without polluting worker profiles. |

---

## 3. Field-Level Schema Tables

> **BSON Type Conventions**: `ObjectId` (`bson.ObjectId`), `String`, `Int32` (`int`), `Double` (`float`), `Boolean` (`bool`), `Date` (UTC `datetime`), `Array[T]`, `Object` (embedded subdocument). All timestamps are stored in UTC. Every collection enforces `created_at` and `updated_at` (except append-only events where `created_at` suffices alongside optional `updated_at`).

### 3.1 `users`
- **Purpose**: Core identity, credentials, role assignment, account lifecycle, and baseline user metadata for customers, service providers, and helpers.
- **Relationships**: Referenced (`1:1`) by `service_provider_profiles.user_id` or `helper_profiles.user_id`, and (`1:N`) across `service_requests`, `helper_requirements`, `bookings`, `helper_applications`, `reviews`, `notifications`, `conversations`, `messages`.
- **Validation Rules**:
  - `email` required for initial Email + Password authentication, normalized lowercase + trimmed (`^[^@\s]+@[^@\s]+\.[^@\s]+$`), enforced via a global unique index `{ email: 1, unique: true }`; soft-deleted users' emails remain permanently reserved with no re-registration or email reuse allowed.
  - `phone` optional for MVP, normalized E.164 when provided (`+91...`), enforced unique only when present via valid partial filter `{ phone: { $type: "string" } }`.
  - `password_hash` mandatory (`Argon2id` or `bcrypt`); plain-text password must never enter MongoDB or logs.
  - `role` strictly a single scalar value per account for MVP in `["customer", "provider", "helper", "admin"]`.
  - Soft delete via `account_status = "deleted"` and `deleted_at` timestamp rather than hard deletion, preserving booking/review referential integrity and keeping the deleted account's `email` reserved.

| Field | Data Type | Required | Description & Validation Rules |
|---|---|---|---|
| `_id` | `ObjectId` | Required | Primary user identifier. |
| `role` | `String` | Required | Single scalar role for MVP. Enum: `"customer"`, `"provider"`, `"helper"`, `"admin"`. Immutable after registration. |
| `full_name` | `String` | Required | Trimmed display name (`2..100` chars). |
| `email` | `String` | Required | Normalized lowercase email (initial MVP auth uses Email + Password). Unique index. |
| `phone` | `String` | Optional | Optional in MVP. Normalized E.164 phone number (e.g., `"+919876543210"`). Unique partial index `{ phone: { $type: "string" } }`. |
| `password_hash` | `String` | Required | Salted cryptographic password hash (`Argon2id` or `bcrypt`). Never projected to API responses or logs. |
| `email_verified` | `Boolean` | Required | Default `false`. |
| `phone_verified` | `Boolean` | Required | Default `false`. |
| `account_status` | `String` | Required | Enum: `"active"`, `"suspended"`, `"deactivated"`, `"deleted"`. Default `"active"`. |
| `default_location` | `Object` | Optional | Optional default customer/user GeoJSON Point (`type: "Point"`, `coordinates: [lon, lat]`) + `city`, `locality`, `postal_code` for prefilling booking forms. |
| `profile_completed` | `Boolean` | Required | Tracks whether worker onboarding (`service_provider_profiles` / `helper_profiles`) is complete; `false` for new `provider`/`helper`, `true` for `customer`/`admin`. |
| `last_login_at` | `Date` | Optional | Last successful authentication UTC timestamp. |
| `deleted_at` | `Date` | Optional | Soft-deletion UTC timestamp (`null` when active). |
| `created_at` | `Date` | Required | Creation UTC timestamp. |
| `updated_at` | `Date` | Required | Last modification UTC timestamp. |

---

### 3.2 `service_provider_profiles`
- **Purpose**: Skilled trade profile (`customer_to_provider` requester targets) storing trades, base location (`2dsphere`), service radius, availability schedule, workload limits, and reliability metrics for **Model 2** pre-filtering/ranking and **Model 4** pricing (`worker_experience_years`).
- **Relationships**: `user_id` → `users._id` (`1:1`, unique); `primary_category_key` / `category_keys` → `service_categories.canonical_key`; referenced by `bookings.worker_profile_id` and `helper_requirements` (indirectly via `requester_id`).
- **Embedded vs Referenced**: Embeds `location`, `weekly_schedule`, and reliability/workload summary fields so a single geo-filtered MongoDB query can return ready candidate profiles without joins.
- **Validation Rules**:
  - `user_id` must correspond to a `users` document with `role == "provider"`.
  - `category_keys` items must exist in `service_categories` with `worker_type == "service_provider"` (supported trades: `electrician`, `plumber`, `carpenter`, `painter`, `ac_technician`, `cleaning_service`).
  - `location.type == "Point"` and `coordinates == [longitude, latitude]` (`lon` in `[-180, 180]`, `lat` in `[-90, 90]`).
  - `experience_years` in `[0.0, 50.0]`, `service_radius_km` in `[1.0, 100.0]`, `current_workload >= 0`, `max_active_workload >= 1` (`<= 50`), `current_workload <= max_active_workload` during slot assignment.

| Field | Data Type | Required | Description & Validation Rules |
|---|---|---|---|
| `_id` | `ObjectId` | Required | Provider profile primary key. |
| `user_id` | `ObjectId` | Required | Unique ref → `users._id` (`role == "provider"`). |
| `primary_category_key` | `String` | Required | Canonical key from `service_categories` (e.g., `"electrician"`). |
| `category_keys` | `Array[String]` | Required | Non-empty list of offered trade category keys (`worker_type == "service_provider"`). |
| `skills` | `Array[String]` | Required | Normalized skill labels / trade tags (aligned with `category_definitions.json` & ESCO terminology) for future Model 2 cosine similarity. |
| `bio` | `String` | Optional | Short trade summary (`<= 1000` chars). |
| `experience_years` | `Double` | Required | Verified/declared years of experience (`0.0..50.0`); feeds Model 4 `worker_experience_years`. |
| `verification_status` | `String` | Required | Enum: `"pending"`, `"verified"`, `"rejected"`, `"suspended"`. Default `"pending"`. |
| `location` | `Object` | Required | GeoJSON Point: `{ "type": "Point", "coordinates": [longitude, latitude] }`. Indexed `2dsphere`. |
| `city` | `String` | Required | Service city name for coarse display/filtering (exact coordinates stay private until booking acceptance). |
| `locality` | `String` | Optional | Neighborhood/locality label for masked location display. |
| `location_zone` | `String` | Required | Enum: `"Urban"`, `"Semi-Urban"`, `"Rural"` (contextual zone alignment). |
| `service_radius_km` | `Double` | Required | Maximum travel radius in km (`1.0..100.0`, default e.g. `15.0`). |
| `is_available` | `Boolean` | Required | Real-time online/accepting-jobs toggle. Default `true`. |
| `weekly_schedule` | `Array[Object]` | Optional | Embedded schedule slots: `[{ day_of_week: 0..6, start_time: "HH:MM", end_time: "HH:MM", is_off: bool }]`. |
| `current_workload` | `Int32` | Required | Active non-completed accepted bookings (`>= 0`). Atomically incremented/decremented. |
| `max_active_workload` | `Int32` | Required | Concurrent job cap (`1..50`, e.g., `2` for skilled trades). |
| `completed_jobs_count` | `Int32` | Required | Cached count of `completed` bookings (`>= 0`). Default `0`. |
| `cancelled_jobs_count` | `Int32` | Required | Cached count of worker-caused cancellations (`>= 0`). Default `0`. |
| `rating_average` | `Double` | Optional | Cached mean rating (`1.0..5.0`) when `rating_count > 0`; `null` before first review (never `0.0`). |
| `rating_count` | `Int32` | Required | Cached count of `reviews` (`>= 0`). Default `0`. |
| `completion_rate` | `Double` | Optional | Cached `completed / (completed + worker_cancelled)` in `[0.0, 1.0]`; `null` when zero historical resolved jobs. |
| `cancellation_rate` | `Double` | Required | Cached cancellation ratio in `[0.0, 1.0]`. Default `0.0` at onboarding. |
| `avg_response_time_minutes` | `Double` | Optional | Cached rolling average acceptance/rejection latency (`0.0..1440.0`); `null` when zero responses yet. |
| `reliability_score` | `Double` | Optional | Cached operational reliability metric in `[0.0, 1.0]` computed deterministically from observed completion, punctuality/cancellations, and response track record (`null` or neutral cold-start prior until observed history exists). |
| `is_deleted` | `Boolean` | Required | Soft-delete flag synced with user deactivation. Default `false`. |
| `created_at` | `Date` | Required | Creation UTC timestamp. |
| `updated_at` | `Date` | Required | Last modification UTC timestamp. |

---

### 3.3 `helper_profiles`
- **Purpose**: Worker profile for general/task-based helpers serving `customer_to_helper` and `provider_to_helper`, storing all profile attributes required by **Model 2**, **Model 3 (`HelperSuitabilityRequest`)**, and **Model 4 (`worker_experience_years`)**.
- **Relationships**: `user_id` → `users._id` (`1:1`, unique); `skill_keys` / `skills` align with `service_categories` (`worker_type == "helper"`); referenced by `helper_applications.helper_profile_id` and `bookings.worker_profile_id`.
- **Validation Rules**:
  - `user_id` must belong to a `users` document with `role == "helper"`.
  - `skills` must contain at least `1` non-empty canonical helper display label (matching `HelperSuitabilityRequest.helper_skills min_length=1`), paired with `skill_keys` for canonical indexing.
  - Operational bounds match Model 3 Pydantic validation: `experience_years` (`0.0..50.0`), `cancellation_rate` (`0.0..1.0`), `avg_response_time_minutes` (`0.0..1440.0`), `reliability_score` (`0.0..1.0`), `current_workload` (`0..50`, `<= max_active_workload`).

| Field | Data Type | Required | Description & Validation Rules |
|---|---|---|---|
| `_id` | `ObjectId` | Required | Helper profile primary key. |
| `user_id` | `ObjectId` | Required | Unique ref → `users._id` (`role == "helper"`). |
| `skills` | `Array[String]` | Required | Non-empty display skill labels (`min_length=1`, e.g., `["Furniture Moving", "Loading and Unloading"]`) matching Model 3 `helper_skills`. |
| `skill_keys` | `Array[String]` | Required | Non-empty canonical keys from `service_categories` (e.g., `["furniture_moving", "loading_and_unloading"]`) for indexed queries. |
| `preferred_workflows` | `Array[String]` | Required | Subset of `["customer_to_helper", "provider_to_helper"]`. Default both. |
| `experience_years` | `Double` | Required | Experience years (`0.0..50.0`); feeds Model 3 & Model 4. |
| `verification_status` | `String` | Required | Enum: `"pending"`, `"verified"`, `"rejected"`, `"suspended"`. |
| `location` | `Object` | Required | GeoJSON Point: `{ "type": "Point", "coordinates": [longitude, latitude] }`. Indexed `2dsphere`. |
| `city` | `String` | Required | City name for coarse discovery. |
| `locality` | `String` | Optional | Neighborhood label. |
| `location_zone` | `String` | Required | Enum: `"Urban"`, `"Semi-Urban"`, `"Rural"`. |
| `service_radius_km` | `Double` | Required | Max travel distance (`1.0..100.0`). |
| `is_available` | `Boolean` | Required | Instant availability flag (`1`/`0` mapped to Model 3 `availability`). Default `true`. |
| `weekly_schedule` | `Array[Object]` | Optional | Embedded schedule windows `[{ day_of_week: 0..6, start_time: "HH:MM", end_time: "HH:MM", is_off: bool }]`. |
| `current_workload` | `Int32` | Required | Active non-completed helper bookings (`0..50`). |
| `max_active_workload` | `Int32` | Required | Max concurrent helper engagements (`1..50`, Model 3 labeling gate notes `<= 10`). |
| `completed_jobs_count` | `Int32` | Required | Cached completed job count (`>= 0`). Default `0`. |
| `cancelled_jobs_count` | `Int32` | Required | Cached helper-initiated cancellation count (`>= 0`). Default `0`. |
| `rating_average` | `Double` | Optional | Mean rating (`1.0..5.0`) when `rating_count > 0`; **`null` when `rating_count == 0`** (Model 3 cold-start default supplied by separate adapter config, subject to validation). |
| `rating_count` | `Int32` | Required | Count of completed-booking reviews (`>= 0`). Default `0`. |
| `completion_rate` | `Double` | Optional | Cached `completed / (completed + cancelled_by_worker)` in `[0.0, 1.0]`; `null` before first resolved job. |
| `cancellation_rate` | `Double` | Required | Cached cancellation rate (`0.0..1.0`). Default `0.0`. |
| `avg_response_time_minutes` | `Double` | Optional | Rolling average response time (`0.0..1440.0`); `null` before first booking response (cold-start prior configured in ML adapter, subject to validation). |
| `reliability_score` | `Double` | Optional | Operational reliability score (`0.0..1.0`); `null` before first resolved booking (cold-start prior configured in ML adapter, subject to validation). |
| `is_deleted` | `Boolean` | Required | Soft-delete flag. Default `false`. |
| `created_at` | `Date` | Required | Creation UTC timestamp. |
| `updated_at` | `Date` | Required | Last modification UTC timestamp. |

---

### 3.4 `service_categories`
- **Purpose**: Authoritative metadata catalog encoding the Phase B canonical service/skill taxonomy, workflow eligibility, exact ML model adapter mappings (`model1_label`, `model3_task_skill`, `model4_category`), support flags, and ESCO v1.2.1 alignment.
- **Relationships**: Referenced via `canonical_key` from `service_provider_profiles`, `helper_profiles`, `service_requests`, `helper_requirements`, and `bookings`.
- **Embedded vs Referenced**: Small reference collection (`~16–20` records); embeds `esco_reference` metadata directly.
- **Validation Rules**:
  - `canonical_key` unique lowercase snake_case slug (e.g., `"cleaning_service"`, `"cleaning_assistance"`, `"furniture_moving"`).
  - `worker_type` strictly `"service_provider"` or `"helper"`.
  - `model4_supported_workflows` strictly enforces `WORKFLOW_CATEGORIES` compatibility (prevents HTTP `422` errors such as passing `"Cleaning"` instead of `"Cleaning Service"`, or `"Construction Assistance"` into `customer_to_helper`).

| Field | Data Type | Required | Description & Validation Rules |
|---|---|---|---|
| `_id` | `ObjectId` | Required | Category primary key. |
| `canonical_key` | `String` | Required | Unique lowercase identifier (e.g., `"electrician"`, `"cleaning_service"`, `"furniture_moving"`). |
| `display_name` | `String` | Required | User-facing category title (e.g., `"Cleaning Service"`, `"Furniture Moving"`). |
| `worker_type` | `String` | Required | Enum: `"service_provider"`, `"helper"`. |
| `description` | `String` | Required | Domain boundary summary (sourced from `category_definitions.json`). |
| `supported_workflows` | `Array[String]` | Required | Valid hiring workflows (`customer_to_provider`, `customer_to_helper`, `provider_to_helper`). |
| `model1_label` | `String` | Optional | Mapped Model 1 category (`"Electrician"`, `"Cleaning"`, `"Helper"`, etc., or `null` for p2h sub-skills). |
| `model3_task_skill` | `String` | Optional | Exact string in Model 3 `TASK_SKILLS` if supported (`null` for trades or unsupported helper tasks like `"Event Setup"` / `"Packing Assistance"`). |
| `model4_category` | `String` | Optional | Exact Model 4 `service_category` string (`null` if unsupported by Model 4, e.g., `"Electrical Assistance"`, `"Plumbing Assistance"`). |
| `model4_supported_workflows` | `Array[String]` | Required | Subset of `WORKFLOW_TYPES` accepted by Model 4 without HTTP `422` (empty `[]` if M4 unsupported). |
| `esco_reference` | `Object` | Optional | Embedded `{ occupations: Array[String], skill_groups: Array[String] }` grounded in `category_definitions.json` / `esco_terminology.json`. |
| `is_active` | `Boolean` | Required | Soft disable toggle. Default `true`. |
| `created_at` | `Date` | Required | Creation UTC timestamp. |
| `updated_at` | `Date` | Required | Last modification UTC timestamp. |

---

### 3.5 `service_requests`
- **Purpose**: Customer demand intake record storing free-text description, Model 1 classification output, clarification resolution state, confirmed canonical category, GeoJSON job location, schedule preferences, and Model 4 Stage 1/Stage 2 quote estimates (primarily for `customer_to_provider`, and also captures Model 1-originating `customer_to_helper` text triage before spawning a `helper_requirements` record).
- **Relationships**: `requester_id` → `users._id`; `canonical_category_key` → `service_categories.canonical_key`; links forward to `selected_booking_id` (`bookings._id`) or `linked_helper_requirement_id` (`helper_requirements._id`).
- **Validation Rules**:
  - `request_text` trimmed (`2..2000` chars when provided, matching Model 1 `ClassificationRequest`).
  - `expected_duration_hours` in `(0.0, 72.0]`, `number_of_workers` in `1..50`, `task_complexity` in `["Low", "Medium", "High"]`, `urgency` in `["Normal", "Urgent", "Emergency"]`.
  - If `ml_classification.needs_clarification == true`, status must hold at `"needs_clarification"` or `"out_of_scope"` before candidate matching proceeds.

| Field | Data Type | Required | Description & Validation Rules |
|---|---|---|---|
| `_id` | `ObjectId` | Required | Service request primary key. |
| `requester_id` | `ObjectId` | Required | Ref → `users._id` (`role == "customer"`). |
| `workflow_type` | `String` | Required | Enum: `"customer_to_provider"`, `"customer_to_helper"`. *(Note: `provider_to_helper` creates `helper_requirements` directly.)* |
| `request_text` | `String` | Optional | Free-text customer description (`2..2000` chars) passed to Model 1 when NLP classification is used. |
| `ml_classification` | `Object` | Optional | Embedded Model 1 snapshot: `{ predicted_category, confidence, probabilities, status, needs_clarification, secondary_categories, clarification_reason, model_version, classified_at }`. |
| `canonical_category_key` | `String` | Optional | Resolved canonical key (`service_categories.canonical_key`) after adapter mapping / user confirmation. Required before matching (`status == "open"`). |
| `selected_service_category` | `String` | Optional | Exact resolved display/taxonomy label (e.g., `"Cleaning Service"`, `"Electrician"`). |
| `task_complexity` | `String` | Required | Enum: `"Low"`, `"Medium"`, `"High"`. |
| `expected_duration_hours` | `Double` | Required | `> 0.0` and `<= 72.0`. |
| `number_of_workers` | `Int32` | Required | `1..50` (typically `1` for `customer_to_provider`). |
| `urgency` | `String` | Required | Enum: `"Normal"`, `"Urgent"`, `"Emergency"`. |
| `material_required` | `Boolean` | Required | Stored as boolean; mapped to `0`/`1` when calling Model 4. |
| `location` | `Object` | Required | GeoJSON Point `{ "type": "Point", "coordinates": [longitude, latitude] }`. Indexed `2dsphere`. |
| `address` | `Object` | Required | `{ city, locality, postal_code, street_line, location_zone }` (`location_zone` in `["Urban", "Semi-Urban", "Rural"]`). Kept private from non-selected candidates. |
| `scheduled_start` | `Date` | Required | Requested start time UTC (`scheduled_end = scheduled_start + expected_duration_hours`). |
| `scheduled_end` | `Date` | Required | Computed/expected end time UTC for overlap queries. |
| `status` | `String` | Required | Enum: `"draft"`, `"needs_clarification"`, `"out_of_scope"`, `"open"`, `"provider_selected"`, `"booked"`, `"cancelled"`, `"expired"`. |
| `price_range_estimate` | `Object` | Optional | Bounded Stage 1 preliminary INR estimate range: `{ min_inr, max_inr, currency: "INR", model_version, data_provenance, calculated_at }` *(note: never binding quote)*. |
| `selected_booking_id` | `ObjectId` | Optional | Ref → `bookings._id` once a provider is selected. |
| `linked_helper_requirement_id` | `ObjectId` | Optional | Ref → `helper_requirements._id` if customer intent routed from `"Helper"` to `customer_to_helper`. |
| `is_deleted` | `Boolean` | Required | Soft-delete flag. Default `false`. |
| `created_at` | `Date` | Required | Creation UTC timestamp. |
| `updated_at` | `Date` | Required | Last modification UTC timestamp. |

---

### 3.6 `bookings`
- **Purpose**: Unified atomic execution & assignment contract connecting **one requester** (`customer` or `provider`) to **one assigned worker** (`provider` or `helper`) across all three workflows (`customer_to_provider`, `customer_to_helper`, `provider_to_helper`). Tracks acceptance lifecycle, schedule window, response timestamps, completion, cancellations, and point-in-time price snapshot.
- **Relationships**: `requester_id` & `worker_id` → `users._id`; `worker_profile_id` → `service_provider_profiles._id` or `helper_profiles._id`; optional `service_request_id` → `service_requests._id`; optional `helper_requirement_id` → `helper_requirements._id`; optional `helper_application_id` → `helper_applications._id`; optional `parent_booking_id` → `bookings._id` (`provider_to_helper` linked to provider's main trade booking).
- **Validation Rules**:
  - `requester_id != worker_id` (cannot book oneself).
  - If `workflow_type == "customer_to_provider"`, `service_request_id` is required, `requester_role == "customer"`, `worker_role == "provider"`.
  - If `workflow_type in ["customer_to_helper", "provider_to_helper"]`, `helper_requirement_id` is required and `worker_role == "helper"`.
  - Only valid forward state transitions are permitted (`pending_acceptance` → `accepted`/`rejected`/`cancelled_by_requester`/`expired`; `accepted` → `in_progress`/`cancelled_by_requester`/`cancelled_by_worker`; `in_progress` → `completed`).
  - Terminal statuses (`completed`, `rejected`, `cancelled_by_requester`, `cancelled_by_worker`, `expired`) allow zero backward or further workload-mutating transitions.

| Field | Data Type | Required | Description & Validation Rules |
|---|---|---|---|
| `_id` | `ObjectId` | Required | Booking primary key. |
| `booking_code` | `String` | Required | Unique human-readable reference code (e.g., `"BK-20261206-0042"`). |
| `workflow_type` | `String` | Required | Enum: `"customer_to_provider"`, `"customer_to_helper"`, `"provider_to_helper"`. |
| `service_request_id` | `ObjectId` | Optional | Ref → `service_requests._id` (`customer_to_provider`, or triage origin). |
| `helper_requirement_id` | `ObjectId` | Optional | Ref → `helper_requirements._id` (`customer_to_helper`, `provider_to_helper`). |
| `helper_application_id` | `ObjectId` | Optional | Ref → `helper_applications._id` if hired via application/invitation. |
| `parent_booking_id` | `ObjectId` | Optional | Ref → `bookings._id` when a provider hires helpers for an active customer-to-provider job. |
| `requester_id` | `ObjectId` | Required | Ref → `users._id`. |
| `requester_role` | `String` | Required | Enum: `"customer"`, `"provider"`. |
| `worker_id` | `ObjectId` | Required | Ref → `users._id`. |
| `worker_role` | `String` | Required | Enum: `"provider"`, `"helper"`. |
| `worker_profile_id` | `ObjectId` | Required | Ref → `service_provider_profiles._id` or `helper_profiles._id`. |
| `canonical_category_key` | `String` | Required | Canonical service/task key from `service_categories`. |
| `scheduled_start` | `Date` | Required | Planned job start UTC. |
| `scheduled_end` | `Date` | Required | Planned job end UTC (`> scheduled_start`). |
| `expected_duration_hours` | `Double` | Required | `> 0.0` and `<= 72.0`. |
| `service_location` | `Object` | Required | Bounded snapshot `{ location: GeoJSON Point, city, locality, location_zone, address_unlocked: bool }`; full street address unlocked only after `accepted`. |
| `status` | `String` | Required | Enum: `"pending_acceptance"`, `"accepted"`, `"in_progress"`, `"completed"`, `"rejected"`, `"cancelled_by_requester"`, `"cancelled_by_worker"`, `"expired"`. |
| `status_history` | `Array[Object]` | Required | Bounded lifecycle log: `[{ status, changed_by, reason, changed_at }]` (typically `<= 6` transitions per booking). |
| `requested_at` | `Date` | Required | Time booking offer/assignment was created (baseline for response time calculation). |
| `responded_at` | `Date` | Optional | Timestamp worker accepted or rejected (`responded_at - requested_at` updates `avg_response_time_minutes`). |
| `started_at` | `Date` | Optional | Actual start timestamp. |
| `completed_at` | `Date` | Optional | Actual completion timestamp (required gate before `reviews` submission). |
| `cancelled_at` | `Date` | Optional | Cancellation timestamp. |
| `cancellation_reason` | `String` | Optional | Optional reason string (`<= 500` chars). |
| `price_estimate_snapshot` | `Object` | Optional | Stage 2 Model 4 output snapshot (if supported): `{ estimated_price_inr, currency: "INR", distance_km, model_version, data_provenance: "synthetic_training_data", is_preliminary_estimate: true, estimated_at }`. |
| `agreed_price_inr` | `Double` | Optional | Agreed labour price (`>= 0.0`, excluding separately settled taxes/materials). |
| `reviewed_by_requester` | `Boolean` | Required | Fast flag indicating requester submitted a review. Default `false`. |
| `idempotency_key` | `String` | Optional | Optional client/request retry key for idempotent booking creation/acceptance (`unique` partial index with `requester_id`). |
| `created_at` | `Date` | Required | Creation UTC timestamp. |
| `updated_at` | `Date` | Required | Last modification UTC timestamp. |

---

### 3.7 `helper_requirements`
- **Purpose**: Task posting for hiring one or more helpers (`number_of_workers` `1..50`) in either `customer_to_helper` or `provider_to_helper`, tracking required skills, open slots (`filled_workers_count` vs `number_of_workers`), geospatial target, schedule, and ML helper-matching inputs.
- **Relationships**: `requester_id` → `users._id`; optional `source_service_request_id` → `service_requests._id`; optional `parent_booking_id` → `bookings._id`; referenced by `helper_applications.requirement_id` and `bookings.helper_requirement_id`.
- **Validation Rules**:
  - `workflow_type` strictly in `["customer_to_helper", "provider_to_helper"]`.
  - If `workflow_type == "customer_to_helper"`, `requester_role == "customer"`; if `"provider_to_helper"`, `requester_role == "provider"`.
  - `required_skill_key` must be valid for `workflow_type` in `service_categories`.
  - `number_of_workers` in `1..50`; `0 <= filled_workers_count <= number_of_workers`.

| Field | Data Type | Required | Description & Validation Rules |
|---|---|---|---|
| `_id` | `ObjectId` | Required | Requirement primary key. |
| `workflow_type` | `String` | Required | Enum: `"customer_to_helper"`, `"provider_to_helper"`. |
| `requester_id` | `ObjectId` | Required | Ref → `users._id`. |
| `requester_role` | `String` | Required | Enum: `"customer"`, `"provider"`. |
| `source_service_request_id` | `ObjectId` | Optional | Ref → `service_requests._id` if routed from customer free-text Model 1 triage. |
| `parent_booking_id` | `ObjectId` | Optional | Ref → `bookings._id` when created by a provider for an existing trade booking. |
| `title` | `String` | Required | Short task title (`5..150` chars). |
| `description` | `String` | Required | Detailed helper task scope (`10..2000` chars). |
| `required_skill_key` | `String` | Required | Canonical skill key from `service_categories` (e.g., `"furniture_moving"`, `"painting_assistance"`). |
| `required_skill_label` | `String` | Required | Exact display/Model 3/Model 4 string (e.g., `"Furniture Moving"`). |
| `additional_skill_keys` | `Array[String]` | Optional | Optional secondary helper skills. |
| `number_of_workers` | `Int32` | Required | Helpers needed (`1..50`, matching Model 4 `number_of_workers`). |
| `filled_workers_count` | `Int32` | Required | Accepted/assigned helper count (`0 <= filled_workers_count <= number_of_workers`). Default `0`. |
| `task_complexity` | `String` | Required | Enum: `"Low"`, `"Medium"`, `"High"`. |
| `expected_duration_hours` | `Double` | Required | `> 0.0` and `<= 72.0`. |
| `urgency` | `String` | Required | Enum: `"Normal"`, `"Urgent"`, `"Emergency"`. |
| `material_required` | `Boolean` | Required | Mapped to `0`/`1` when invoking Model 4. |
| `location` | `Object` | Required | GeoJSON Point `{ "type": "Point", "coordinates": [longitude, latitude] }`. Indexed `2dsphere`. |
| `address` | `Object` | Required | `{ city, locality, postal_code, street_line, location_zone }` (full `street_line` masked until acceptance). |
| `scheduled_start` | `Date` | Required | Job start UTC. |
| `scheduled_end` | `Date` | Required | Job end UTC (`> scheduled_start`). |
| `application_deadline` | `Date` | Optional | Optional cutoff UTC (`<= scheduled_start`). |
| `status` | `String` | Required | Enum: `"open"`, `"partially_filled"`, `"filled"`, `"in_progress"`, `"completed"`, `"cancelled"`, `"expired"`. |
| `price_range_estimate` | `Object` | Optional | Preliminary INR labour quote snapshot when `(workflow_type, required_skill_label)` is supported by Model 4 (`null` + `"estimate_unavailable"` reason for unsupported pairs like `"Electrical Assistance"` or `"Furniture Moving"` in `p2h`). |
| `is_deleted` | `Boolean` | Required | Soft-delete flag. Default `false`. |
| `created_at` | `Date` | Required | Creation UTC timestamp. |
| `updated_at` | `Date` | Required | Last modification UTC timestamp. |

---

### 3.8 `helper_applications`
- **Purpose**: Tracks helper interest (`helper_applied`) and direct requester invitations (`requester_invited`) for a `helper_requirements` document before booking confirmation.
- **Relationships**: `requirement_id` → `helper_requirements._id`; `helper_id` → `users._id`; `helper_profile_id` → `helper_profiles._id`; optional `booking_id` → `bookings._id` upon acceptance.
- **Validation Rules**:
  - Unique compound index on `(requirement_id, helper_id)` ensures a helper holds at most one application/invitation document per requirement (unless re-applied via updating a withdrawn/rejected record only if business rules allow — by default, one lifecycle per `(requirement_id, helper_id)`).
  - `helper_id` must belong to a user with `role == "helper"`.
  - Pre-acceptance statuses (`pending`, `invited`, `shortlisted`, `rejected`, `withdrawn`, `expired`) never increment `filled_workers_count` or `helper_profiles.current_workload`.
  - Transition to `"accepted"` must happen inside an atomic transaction confirming `filled_workers_count < number_of_workers`, helper capacity (`current_workload < max_active_workload`), zero overlapping active `bookings`, and inserting one linked `bookings` document.
  - If a post-acceptance `bookings` is cancelled (`cancelled_by_requester` or `cancelled_by_worker`), the corresponding `helper_applications.status` transitions to `"cancelled"` (keeping `booking_id` for audit) and `filled_workers_count` is decremented atomically so the slot reopens.

| Field | Data Type | Required | Description & Validation Rules |
|---|---|---|---|
| `_id` | `ObjectId` | Required | Application primary key. |
| `requirement_id` | `ObjectId` | Required | Ref → `helper_requirements._id`. |
| `requester_id` | `ObjectId` | Required | Ref → `users._id` (denormalized from requirement for fast requester inbox queries). |
| `helper_id` | `ObjectId` | Required | Ref → `users._id` (`role == "helper"`). |
| `helper_profile_id` | `ObjectId` | Required | Ref → `helper_profiles._id`. |
| `initiator_type` | `String` | Required | Enum: `"helper_applied"`, `"requester_invited"`. |
| `cover_note` | `String` | Optional | Optional helper message (`<= 500` chars). |
| `status` | `String` | Required | Enum: `"pending"`, `"invited"`, `"shortlisted"`, `"accepted"`, `"rejected"`, `"withdrawn"`, `"cancelled"`, `"expired"`. |
| `match_snapshot` | `Object` | Optional | Point-in-time recommendation telemetry at apply/invite time: `{ deterministic_skill_match, distance_km, suitability_probability, suitability_label, explanation_factors, model3_version }`. Never reused as permanent profile state. |
| `responded_at` | `Date` | Optional | Timestamp when helper replied to invitation or requester decided. |
| `booking_id` | `ObjectId` | Optional | Ref → `bookings._id` created when status moves to `"accepted"`. |
| `created_at` | `Date` | Required | Creation UTC timestamp. |
| `updated_at` | `Date` | Required | Last modification UTC timestamp. |

---

### 3.9 `reviews`
- **Purpose**: Stores verified ratings and comments strictly after job completion (`bookings.status == "completed"`), enforcing one review per `(booking_id, reviewer_id)` and driving worker reputation aggregates and future Model 2 sparse collaborative filtering (`scipy.sparse.csr_matrix`).
- **Relationships**: `booking_id` → `bookings._id`; `reviewer_id` & `reviewee_id` → `users._id`; `worker_profile_id` → `service_provider_profiles._id` or `helper_profiles._id`.
- **Validation Rules**:
  - Booking must exist with `status == "completed"`, and `reviewer_id == booking.requester_id` and `reviewee_id == booking.worker_id`.
  - `rating` strictly integer or half/decimal `1..5` (recommended integer `1..5`).
  - Unique compound index `{ booking_id: 1, reviewer_id: 1 }` (`unique: true`) enforces one review per `(booking_id, reviewer_id)` at the database level.

| Field | Data Type | Required | Description & Validation Rules |
|---|---|---|---|
| `_id` | `ObjectId` | Required | Review primary key. |
| `booking_id` | `ObjectId` | Required | Ref → `bookings._id` (`status == "completed"`). |
| `workflow_type` | `String` | Required | Enum: `"customer_to_provider"`, `"customer_to_helper"`, `"provider_to_helper"`. |
| `canonical_category_key` | `String` | Required | Service/skill key from booking (enables category-context CF). |
| `reviewer_id` | `ObjectId` | Required | Ref → `users._id` (`booking.requester_id`). |
| `reviewee_id` | `ObjectId` | Required | Ref → `users._id` (`booking.worker_id`). |
| `worker_role` | `String` | Required | Enum: `"provider"`, `"helper"`. |
| `worker_profile_id` | `ObjectId` | Required | Ref → worker's profile document. |
| `rating` | `Int32` | Required | Integer `1..5`. |
| `comment` | `String` | Optional | Written feedback (`<= 1500` chars). |
| `tags` | `Array[String]` | Optional | Structured quality tags (e.g., `["punctual", "clean_work"]`). |
| `is_visible` | `Boolean` | Required | Moderation/soft-hide toggle. Default `true`. |
| `created_at` | `Date` | Required | Creation UTC timestamp. |
| `updated_at` | `Date` | Required | Last modification UTC timestamp. |

---

### 3.10 `notifications`
- **Purpose**: Persistent per-user alert feed for hiring lifecycle transitions, job opportunities, chat activity, and completed-job review reminders.
- **Relationships**: `recipient_id` → `users._id`; polymorphic typed reference `(reference_type, reference_id)` pointing to `booking`, `helper_requirement`, `helper_application`, `service_request`, `conversation`, or `review`.
- **Validation Rules**: `title` (`1..150` chars), `body` (`1..500` chars), `is_read` boolean, optional `expires_at` TTL index for automatic housekeeping of old read alerts.

| Field | Data Type | Required | Description & Validation Rules |
|---|---|---|---|
| `_id` | `ObjectId` | Required | Notification primary key. |
| `recipient_id` | `ObjectId` | Required | Ref → `users._id`. |
| `notification_type` | `String` | Required | Enum: `"booking_created"`, `"booking_accepted"`, `"booking_rejected"`, `"booking_completed"`, `"booking_cancelled"`, `"requirement_opportunity"`, `"application_received"`, `"invitation_received"`, `"message_received"`, `"review_reminder"`. |
| `title` | `String` | Required | Short alert headline (`<= 150` chars). |
| `body` | `String` | Required | Human-readable notification text (`<= 500` chars); must never contain secrets/full home addresses unnecessarily. |
| `reference_type` | `String` | Optional | Enum: `"service_request"`, `"booking"`, `"helper_requirement"`, `"helper_application"`, `"conversation"`, `"review"`. |
| `reference_id` | `ObjectId` | Optional | Target entity `_id`. |
| `is_read` | `Boolean` | Required | Read status. Default `false`. |
| `read_at` | `Date` | Optional | Timestamp when marked read (`null` if unread). |
| `expires_at` | `Date` | Optional | Optional future expiry date for MongoDB TTL auto-cleanup (e.g., `90` days). |
| `created_at` | `Date` | Required | Creation UTC timestamp. |

---

### 3.11 `conversations`
- **Purpose**: Chat thread header between two participants (`requester` and `worker` / `applicant`) scoped to a booking or helper requirement, holding participant membership for fast authorization and bounded preview metadata.
- **Relationships**: `participant_ids` (`Array[ObjectId]`) → `users._id`; optional `booking_id` → `bookings._id`; optional `helper_requirement_id` → `helper_requirements._id`.
- **Validation Rules**: `participant_ids` sorted deterministic pair of `2` distinct `ObjectId`s; unique partial index per `(booking_id, participant_ids)` or `(helper_requirement_id, participant_ids)` prevents duplicate chat threads.

| Field | Data Type | Required | Description & Validation Rules |
|---|---|---|---|
| `_id` | `ObjectId` | Required | Conversation primary key. |
| `participant_ids` | `Array[ObjectId]` | Required | Exactly `2` distinct sorted `users._id` values. |
| `context_type` | `String` | Required | Enum: `"booking"`, `"helper_requirement"`. |
| `booking_id` | `ObjectId` | Optional | Ref → `bookings._id` when `context_type == "booking"`. |
| `helper_requirement_id` | `ObjectId` | Optional | Ref → `helper_requirements._id` when `context_type == "helper_requirement"`. |
| `status` | `String` | Required | Enum: `"active"`, `"archived"`, `"closed"`. |
| `last_message_preview` | `Object` | Optional | Embedded bounded preview: `{ message_id, sender_id, text_preview (<=120 chars), sent_at }`. |
| `unread_counts` | `Object` | Required | Keyed by `str(user_id)` → `Int32` (`>= 0`), reset to `0` on read. |
| `last_message_at` | `Date` | Required | Sort timestamp (defaults to `created_at` until first message). |
| `created_at` | `Date` | Required | Creation UTC timestamp. |
| `updated_at` | `Date` | Required | Last modification UTC timestamp. |

---

### 3.12 `messages`
- **Purpose**: Append-only individual chat messages within a `conversations` thread. Stored separately to guarantee unbounded chat scalability and indexed cursor pagination.
- **Relationships**: `conversation_id` → `conversations._id`; `sender_id` → `users._id`.
- **Validation Rules**: `sender_id` must exist in `conversations.participant_ids`; `body` trimmed (`1..2000` chars) unless attachment/system event; no plain-text secrets.

| Field | Data Type | Required | Description & Validation Rules |
|---|---|---|---|
| `_id` | `ObjectId` | Required | Message primary key. |
| `conversation_id` | `ObjectId` | Required | Ref → `conversations._id`. |
| `sender_id` | `ObjectId` | Required | Ref → `users._id` (validated member of `conversations.participant_ids`). |
| `message_type` | `String` | Required | Enum: `"text"`, `"system"`. Default `"text"`. |
| `body` | `String` | Required | Message body (`1..2000` chars). |
| `read_by_user_ids` | `Array[ObjectId]` | Required | Participants who have viewed this message (`[sender_id]` on send). |
| `is_deleted` | `Boolean` | Required | Soft-delete flag (`body` redacted if deleted). Default `false`. |
| `created_at` | `Date` | Required | Creation UTC timestamp (used for timeline ordering). |

---

## 4. Example Documents

> All `_id`, names, emails, phones, and coordinates below are fictional illustration templates (`password_hash` shown as synthetic hash format label only — never real secrets or tokens).

### `users`
```json
{
  "_id": { "$oid": "67501a000000000000000101" },
  "role": "provider",
  "full_name": "Karthik Subramanian",
  "email": "karthik.elec@example.invalid",
  "phone": "+919800000101",
  "password_hash": "$argon2id$v=19$m=65536,t=3,p=4$<salt>$<hash>",
  "email_verified": true,
  "phone_verified": true,
  "account_status": "active",
  "default_location": {
    "type": "Point",
    "coordinates": [80.2707, 13.0827],
    "city": "Chennai",
    "locality": "Adyar",
    "postal_code": "600020"
  },
  "profile_completed": true,
  "last_login_at": { "$date": "2026-12-03T10:15:00Z" },
  "deleted_at": null,
  "created_at": { "$date": "2026-11-10T08:00:00Z" },
  "updated_at": { "$date": "2026-12-03T10:15:00Z" }
}
```

### `service_provider_profiles`
```json
{
  "_id": { "$oid": "67501b000000000000000201" },
  "user_id": { "$oid": "67501a000000000000000101" },
  "primary_category_key": "electrician",
  "category_keys": ["electrician"],
  "skills": ["MCB repair", "Ceiling fan installation", "Inverter wiring"],
  "bio": "Licensed residential electrician for fault finding and appliance points.",
  "experience_years": 6.5,
  "verification_status": "verified",
  "location": {
    "type": "Point",
    "coordinates": [80.2565, 13.0067]
  },
  "city": "Chennai",
  "locality": "Adyar",
  "location_zone": "Urban",
  "service_radius_km": 12.0,
  "is_available": true,
  "weekly_schedule": [
    { "day_of_week": 1, "start_time": "08:00", "end_time": "20:00", "is_off": false },
    { "day_of_week": 6, "start_time": "09:00", "end_time": "17:00", "is_off": false }
  ],
  "current_workload": 1,
  "max_active_workload": 3,
  "completed_jobs_count": 42,
  "cancelled_jobs_count": 1,
  "rating_average": 4.7,
  "rating_count": 35,
  "completion_rate": 0.9767,
  "cancellation_rate": 0.0233,
  "avg_response_time_minutes": 7.5,
  "reliability_score": 0.94,
  "is_deleted": false,
  "created_at": { "$date": "2026-11-10T08:10:00Z" },
  "updated_at": { "$date": "2026-12-03T09:00:00Z" }
}
```

### `helper_profiles`
```json
{
  "_id": { "$oid": "67501c000000000000000301" },
  "user_id": { "$oid": "67501a000000000000000102" },
  "skills": ["Furniture Moving", "Loading and Unloading", "General Labour"],
  "skill_keys": ["furniture_moving", "loading_and_unloading", "general_labour"],
  "preferred_workflows": ["customer_to_helper", "provider_to_helper"],
  "experience_years": 3.0,
  "verification_status": "verified",
  "location": {
    "type": "Point",
    "coordinates": [80.2206, 13.0358]
  },
  "city": "Chennai",
  "locality": "T. Nagar",
  "location_zone": "Urban",
  "service_radius_km": 15.0,
  "is_available": true,
  "weekly_schedule": [
    { "day_of_week": 0, "start_time": "07:00", "end_time": "19:00", "is_off": false }
  ],
  "current_workload": 1,
  "max_active_workload": 4,
  "completed_jobs_count": 19,
  "cancelled_jobs_count": 1,
  "rating_average": 4.5,
  "rating_count": 14,
  "completion_rate": 0.95,
  "cancellation_rate": 0.05,
  "avg_response_time_minutes": 11.0,
  "reliability_score": 0.89,
  "is_deleted": false,
  "created_at": { "$date": "2026-11-12T07:00:00Z" },
  "updated_at": { "$date": "2026-12-03T11:00:00Z" }
}
```

### `service_categories`
```json
{
  "_id": { "$oid": "67501d000000000000000401" },
  "canonical_key": "cleaning_service",
  "display_name": "Cleaning Service",
  "worker_type": "service_provider",
  "description": "Residential and commercial deep cleaning, sanitization, and surface washing.",
  "supported_workflows": ["customer_to_provider"],
  "model1_label": "Cleaning",
  "model3_task_skill": null,
  "model4_category": "Cleaning Service",
  "model4_supported_workflows": ["customer_to_provider"],
  "esco_reference": {
    "occupations": ["domestic cleaner", "building cleaner", "furniture cleaner"],
    "skill_groups": ["S6.11", "S6.11.0", "S6.11.1"]
  },
  "is_active": true,
  "created_at": { "$date": "2026-12-03T00:00:00Z" },
  "updated_at": { "$date": "2026-12-03T00:00:00Z" }
}
```

### `service_requests`
```json
{
  "_id": { "$oid": "67501e000000000000000501" },
  "requester_id": { "$oid": "67501a000000000000000100" },
  "workflow_type": "customer_to_provider",
  "request_text": "Main MCB keeps tripping whenever the kitchen switchboard is turned on.",
  "ml_classification": {
    "predicted_category": "Electrician",
    "confidence": 0.9621,
    "probabilities": {
      "Electrician": 0.9621,
      "AC Technician": 0.021,
      "Plumber": 0.008
    },
    "status": "classified",
    "needs_clarification": false,
    "secondary_categories": [],
    "clarification_reason": null,
    "model_version": "1.0.0",
    "classified_at": { "$date": "2026-12-03T12:00:02Z" }
  },
  "canonical_category_key": "electrician",
  "selected_service_category": "Electrician",
  "task_complexity": "Medium",
  "expected_duration_hours": 2.0,
  "number_of_workers": 1,
  "urgency": "Urgent",
  "material_required": true,
  "location": {
    "type": "Point",
    "coordinates": [80.2496, 13.0102]
  },
  "address": {
    "city": "Chennai",
    "locality": "Guindy",
    "postal_code": "600032",
    "street_line": "14 Sample Cross Street",
    "location_zone": "Urban"
  },
  "scheduled_start": { "$date": "2026-12-04T04:30:00Z" },
  "scheduled_end": { "$date": "2026-12-04T06:30:00Z" },
  "status": "booked",
  "price_range_estimate": {
    "min_inr": 690.0,
    "max_inr": 840.0,
    "currency": "INR",
    "model_version": "1.0.0",
    "data_provenance": "synthetic_training_data",
    "calculated_at": { "$date": "2026-12-03T12:00:10Z" }
  },
  "selected_booking_id": { "$oid": "67501f000000000000000601" },
  "linked_helper_requirement_id": null,
  "is_deleted": false,
  "created_at": { "$date": "2026-12-03T12:00:00Z" },
  "updated_at": { "$date": "2026-12-03T12:06:00Z" }
}
```

### `bookings`
```json
{
  "_id": { "$oid": "67501f000000000000000601" },
  "booking_code": "BK-20261203-0001",
  "workflow_type": "customer_to_provider",
  "service_request_id": { "$oid": "67501e000000000000000501" },
  "helper_requirement_id": null,
  "helper_application_id": null,
  "parent_booking_id": null,
  "requester_id": { "$oid": "67501a000000000000000100" },
  "requester_role": "customer",
  "worker_id": { "$oid": "67501a000000000000000101" },
  "worker_role": "provider",
  "worker_profile_id": { "$oid": "67501b000000000000000201" },
  "canonical_category_key": "electrician",
  "scheduled_start": { "$date": "2026-12-04T04:30:00Z" },
  "scheduled_end": { "$date": "2026-12-04T06:30:00Z" },
  "expected_duration_hours": 2.0,
  "service_location": {
    "location": { "type": "Point", "coordinates": [80.2496, 13.0102] },
    "city": "Chennai",
    "locality": "Guindy",
    "location_zone": "Urban",
    "address_unlocked": true
  },
  "status": "completed",
  "status_history": [
    { "status": "pending_acceptance", "changed_by": { "$oid": "67501a000000000000000100" }, "reason": "Booking requested", "changed_at": { "$date": "2026-12-03T12:02:00Z" } },
    { "status": "accepted", "changed_by": { "$oid": "67501a000000000000000101" }, "reason": "Provider accepted", "changed_at": { "$date": "2026-12-03T12:06:00Z" } },
    { "status": "completed", "changed_by": { "$oid": "67501a000000000000000101" }, "reason": "Work finished", "changed_at": { "$date": "2026-12-04T06:20:00Z" } }
  ],
  "requested_at": { "$date": "2026-12-03T12:02:00Z" },
  "responded_at": { "$date": "2026-12-03T12:06:00Z" },
  "started_at": { "$date": "2026-12-04T04:35:00Z" },
  "completed_at": { "$date": "2026-12-04T06:20:00Z" },
  "cancelled_at": null,
  "cancellation_reason": null,
  "price_estimate_snapshot": {
    "estimated_price_inr": 765.0,
    "currency": "INR",
    "distance_km": 0.85,
    "model_version": "1.0.0",
    "data_provenance": "synthetic_training_data",
    "is_preliminary_estimate": true,
    "estimated_at": { "$date": "2026-12-03T12:01:55Z" }
  },
  "agreed_price_inr": 780.0,
  "reviewed_by_requester": true,
  "created_at": { "$date": "2026-12-03T12:02:00Z" },
  "updated_at": { "$date": "2026-12-04T06:45:00Z" }
}
```

### `helper_requirements`
```json
{
  "_id": { "$oid": "675020000000000000000701" },
  "workflow_type": "provider_to_helper",
  "requester_id": { "$oid": "67501a000000000000000101" },
  "requester_role": "provider",
  "source_service_request_id": null,
  "parent_booking_id": { "$oid": "67501f000000000000000601" },
  "title": "Need 2 helpers for conduit cable loading and site support",
  "description": "Load electrical cable rolls and assist during residential rewiring.",
  "required_skill_key": "loading_and_unloading",
  "required_skill_label": "Loading and Unloading",
  "additional_skill_keys": ["general_labour"],
  "number_of_workers": 2,
  "filled_workers_count": 1,
  "task_complexity": "Medium",
  "expected_duration_hours": 4.0,
  "urgency": "Normal",
  "material_required": false,
  "location": {
    "type": "Point",
    "coordinates": [80.2496, 13.0102]
  },
  "address": {
    "city": "Chennai",
    "locality": "Guindy",
    "postal_code": "600032",
    "street_line": "14 Sample Cross Street",
    "location_zone": "Urban"
  },
  "scheduled_start": { "$date": "2026-12-05T03:30:00Z" },
  "scheduled_end": { "$date": "2026-12-05T07:30:00Z" },
  "application_deadline": { "$date": "2026-12-04T18:00:00Z" },
  "status": "partially_filled",
  "price_range_estimate": {
    "min_inr": 1480.0,
    "max_inr": 1720.0,
    "currency": "INR",
    "model_version": "1.0.0",
    "data_provenance": "synthetic_training_data",
    "calculated_at": { "$date": "2026-12-03T15:00:00Z" }
  },
  "is_deleted": false,
  "created_at": { "$date": "2026-12-03T15:00:00Z" },
  "updated_at": { "$date": "2026-12-03T16:15:00Z" }
}
```

### `helper_applications`
```json
{
  "_id": { "$oid": "675021000000000000000801" },
  "requirement_id": { "$oid": "675020000000000000000701" },
  "requester_id": { "$oid": "67501a000000000000000101" },
  "helper_id": { "$oid": "67501a000000000000000102" },
  "helper_profile_id": { "$oid": "67501c000000000000000301" },
  "initiator_type": "helper_applied",
  "cover_note": "Available from 9 AM; experienced in heavy loading and site support.",
  "status": "accepted",
  "match_snapshot": {
    "deterministic_skill_match": 1.0,
    "distance_km": 4.2,
    "suitability_probability": 0.91,
    "suitability_label": 1,
    "explanation_factors": ["Exact required skill match", "Within 5 km radius"],
    "model3_version": "1.0.0"
  },
  "responded_at": { "$date": "2026-12-03T16:15:00Z" },
  "booking_id": { "$oid": "67501f000000000000000602" },
  "created_at": { "$date": "2026-12-03T15:40:00Z" },
  "updated_at": { "$date": "2026-12-03T16:15:00Z" }
}
```

### `reviews`
```json
{
  "_id": { "$oid": "675022000000000000000901" },
  "booking_id": { "$oid": "67501f000000000000000601" },
  "workflow_type": "customer_to_provider",
  "canonical_category_key": "electrician",
  "reviewer_id": { "$oid": "67501a000000000000000100" },
  "reviewee_id": { "$oid": "67501a000000000000000101" },
  "worker_role": "provider",
  "worker_profile_id": { "$oid": "67501b000000000000000201" },
  "rating": 5,
  "comment": "Diagnosed the MCB short quickly and left the switchboard clean.",
  "tags": ["punctual", "clean_work"],
  "is_visible": true,
  "created_at": { "$date": "2026-12-04T06:45:00Z" },
  "updated_at": { "$date": "2026-12-04T06:45:00Z" }
}
```

### `notifications`
```json
{
  "_id": { "$oid": "675023000000000000001001" },
  "recipient_id": { "$oid": "67501a000000000000000101" },
  "notification_type": "application_received",
  "title": "New helper application",
  "body": "A verified helper applied for Loading and Unloading in Guindy.",
  "reference_type": "helper_requirement",
  "reference_id": { "$oid": "675020000000000000000701" },
  "is_read": false,
  "read_at": null,
  "expires_at": { "$date": "2027-03-03T15:40:00Z" },
  "created_at": { "$date": "2026-12-03T15:40:01Z" }
}
```

### `conversations`
```json
{
  "_id": { "$oid": "675024000000000000001101" },
  "participant_ids": [
    { "$oid": "67501a000000000000000100" },
    { "$oid": "67501a000000000000000101" }
  ],
  "context_type": "booking",
  "booking_id": { "$oid": "67501f000000000000000601" },
  "helper_requirement_id": null,
  "status": "active",
  "last_message_preview": {
    "message_id": { "$oid": "675025000000000000001201" },
    "sender_id": { "$oid": "67501a000000000000000101" },
    "text_preview": "Arriving in 15 minutes at the main gate.",
    "sent_at": { "$date": "2026-12-04T04:15:00Z" }
  },
  "unread_counts": {
    "67501a000000000000000100": 1,
    "67501a000000000000000101": 0
  },
  "last_message_at": { "$date": "2026-12-04T04:15:00Z" },
  "created_at": { "$date": "2026-12-03T12:06:05Z" },
  "updated_at": { "$date": "2026-12-04T04:15:00Z" }
}
```

### `messages`
```json
{
  "_id": { "$oid": "675025000000000000001201" },
  "conversation_id": { "$oid": "675024000000000000001101" },
  "sender_id": { "$oid": "67501a000000000000000101" },
  "message_type": "text",
  "body": "Arriving in 15 minutes at the main gate.",
  "read_by_user_ids": [{ "$oid": "67501a000000000000000101" }],
  "is_deleted": false,
  "created_at": { "$date": "2026-12-04T04:15:00Z" }
}
```

---

## 5. Workflow Relationships & State Transitions

```mermaid
erDiagram
    USERS ||--o| SERVICE_PROVIDER_PROFILES : "has provider profile"
    USERS ||--o| HELPER_PROFILES : "has helper profile"
    USERS ||--o{ SERVICE_REQUESTS : "creates"
    USERS ||--o{ HELPER_REQUIREMENTS : "posts (customer or provider)"
    SERVICE_REQUESTS ||--o| BOOKINGS : "spawns c2p booking"
    SERVICE_REQUESTS ||--o| HELPER_REQUIREMENTS : "routes c2h helper intent"
    HELPER_REQUIREMENTS ||--o{ HELPER_APPLICATIONS : "receives applications/invites"
    HELPER_APPLICATIONS ||--o| BOOKINGS : "confirms per-helper booking"
    HELPER_REQUIREMENTS ||--o{ BOOKINGS : "tracks assigned helpers"
    BOOKINGS ||--o| HELPER_REQUIREMENTS : "spawns p2h requirement"
    BOOKINGS ||--o{ REVIEWS : "receives rating upon completion"
    BOOKINGS ||--o| CONVERSATIONS : "scopes chat"
    CONVERSATIONS ||--o{ MESSAGES : "contains messages"
    USERS ||--o{ NOTIFICATIONS : "receives"
```

### Workflow 1: `customer_to_provider`
1. **Request Intake**: Customer creates a `service_requests` document (`status = "draft"` or classified immediately). If free text is submitted, FastAPI calls Model 1 (`POST /api/ml/classify`).
   - If `needs_clarification == true` (`ambiguous` / `potential_multi_service`) → `service_requests.status = "needs_clarification"` (wait for customer confirmation).
   - If `status == "out_of_scope"` → `service_requests.status = "out_of_scope"` (pipeline halts cleanly).
   - If `"Helper"` → `service_requests.workflow_type = "customer_to_helper"`, prompting customer to pick canonical helper sub-skill before spawning `helper_requirements` (`linked_helper_requirement_id`).
   - If skilled trade (`"Cleaning"` mapped via `service_categories` → `"Cleaning Service"`) → `service_requests.status = "open"`.
2. **Candidate Discovery & Selection**: Backend filters `service_provider_profiles` (`category_keys`, `is_available`, `current_workload < max_active_workload`, `location` `$nearSphere`, no overlapping active `bookings`), runs Model 2 ranking (Model 3 skipped), and calls Model 4 Stage 1 for candidate INR ranges. Customer picks a provider → creates `bookings` (`status = "pending_acceptance"`, `worker_role = "provider"`), `service_requests.status = "provider_selected"`.
3. **Acceptance, Execution & Review**:
   - Provider accepts (`bookings.status`: `pending_acceptance` → `accepted`, `service_requests.status` → `booked`, `current_workload += 1` atomically) or rejects (`rejected`, reopening `service_requests.status = "open"`).
   - Provider completes work (`accepted` → `in_progress` → `completed`, updating workload & response/completion metrics).
   - Customer posts a `reviews` document linked to `booking_id`, updating `service_provider_profiles.rating_average` / `rating_count`.

### Workflow 2: `customer_to_helper`
1. **Requirement Creation**: Either directly via canonical helper selector or after Model 1 `"Helper"` clarification (`source_service_request_id` saved when originating from text triage), backend creates `helper_requirements` (`workflow_type = "customer_to_helper"`, `requester_role = "customer"`, `number_of_workers`, `filled_workers_count = 0`, `status = "open"`).
2. **Discovery & Advisory Suitability**:
   - Nearby available `helper_profiles` receive `notifications` or search `helper_requirements` via `location` (`2dsphere`).
   - Backend calculates deterministic `skill_match` (`1.0` / `0.0`), calls Model 3 (only if `service_categories.model3_task_skill` is non-null), and calls Model 4 Stage 1 (only if `"customer_to_helper"` is in `model4_supported_workflows`).
3. **Apply / Invite & Multi-Worker Assignment**:
   - Helper creates `helper_applications` (`initiator_type = "helper_applied"`, `status = "pending"`) OR customer sends invitation (`initiator_type = "requester_invited"`, `status = "invited"`).
   - When customer selects helper(s), a MongoDB transaction checks `filled_workers_count < number_of_workers` and helper capacity, inserts **one `bookings` document per selected helper** (`status = "accepted"` directly when helper applied and customer accepts, or `"pending_acceptance"` if helper must confirm a customer invite), increments `filled_workers_count` and `helper_profiles.current_workload`, and sets `helper_requirements.status` to `"partially_filled"` or `"filled"`.
4. **Completion & Per-Worker Review**: Helpers complete their respective `bookings`; customer submits per-booking `reviews`.

### Workflow 3: `provider_to_helper`
1. **Requirement Creation**: Authenticated provider posts `helper_requirements` (`workflow_type = "provider_to_helper"`, `requester_role = "provider"`, optional `parent_booking_id` tying back to the provider's ongoing `c2p` booking). Per Phase B design, **Model 1 is bypassed** when choosing from `provider_to_helper` categories in `service_categories`.
2. **Matching, Assignment & Tracking**: Reuses identical `helper_profiles` filtering, Model 3 (`TASK_SKILLS`), Model 4 (`WORKFLOW_CATEGORIES["provider_to_helper"]` where supported), `helper_applications`, and per-helper `bookings` creation/completion/reviews — with zero redundant helper-assignment tables or schema duplication.

### Core Booking & Requirement Status Transitions

```mermaid
stateDiagram-v2
    [*] --> pending_acceptance: Offer created (c2p)
    [*] --> accepted: Applicant accepted (c2h/p2h)
    pending_acceptance --> accepted: Worker accepts
    pending_acceptance --> rejected: Worker rejects
    pending_acceptance --> cancelled_by_requester: Requester cancels offer
    pending_acceptance --> expired: Acceptance SLA elapsed
    accepted --> in_progress: Work started
    accepted --> cancelled_by_requester: Requester cancels
    accepted --> cancelled_by_worker: Worker cancels
    in_progress --> completed: Work finished
```

### Booking Lifecycle & Exact Workload/Metrics Accounting

To guarantee **`current_workload` is incremented and decremented strictly once**, every workload transition runs inside a MongoDB transaction using a conditional source-status filter (`{"_id": booking_id, "status": expected_prior_status}`) before updating the worker profile. Pending unaccepted offers never hold workload capacity locks indefinitely; schedule conflict checks are re-verified at acceptance time.

| Transition (`from` → `to`) | Allowed Actor | Worker `current_workload` | `helper_requirements` Slot Effect (`c2h`/`p2h`) | Worker Metrics Updated | Parent / Application Sync |
|---|---|---|---|---|---|
| `[*] → pending_acceptance` | Requester (`c2p`) | `0` (not counted yet) | N/A | Records `requested_at` | `service_requests.status = "provider_selected"` |
| `pending_acceptance → accepted` | Worker (`provider` in `c2p`) | **`+1`** (conditional `< max`) | N/A | Sets `responded_at`; updates rolling `avg_response_time_minutes` | `service_requests.status = "booked"` |
| `[*] → accepted` (via application/invite accept) | Requester (accepting `helper_applied`) or Helper (accepting `requester_invited`) | **`+1`** (conditional `< max`) | **`filled_workers_count += 1`** (`< number_of_workers`) | Records `requested_at` & `responded_at` (`avg_response_time_minutes` updated when helper responds to invite) | `helper_applications.status = "accepted"`, `booking_id` set; requirement `"partially_filled"` or `"filled"` |
| `pending_acceptance → rejected` | Worker (`provider`) | `0` | N/A | Sets `responded_at`; updates `avg_response_time_minutes` (`cancelled_jobs_count` unchanged) | `service_requests.status = "open"` (can pick another provider) |
| `pending_acceptance → cancelled_by_requester` | Requester | `0` | N/A | Sets `cancelled_at`; zero worker penalty | `service_requests.status` → `"open"` or `"cancelled"` |
| `pending_acceptance → expired` | System scheduler / TTL job | `0` | N/A | None (`cancelled_jobs_count` unchanged) | `service_requests.status = "open"` |
| `accepted → in_progress` | Worker (or verified check-in) | `0` (already `+1`) | Requirement moves to `"in_progress"` if not already | Sets `started_at` | Unlocks exact site check-in timestamps |
| `accepted → cancelled_by_requester` | Requester | **`-1`** (`>= 0`) | **`filled_workers_count -= 1`** (`>= 0`) | Sets `cancelled_at`; **zero penalty** to worker `cancelled_jobs_count` / `cancellation_rate` | `service_requests` / `helper_requirements` reopens slot; `helper_applications.status = "cancelled"` |
| `accepted → cancelled_by_worker` | Worker | **`-1`** (`>= 0`) | **`filled_workers_count -= 1`** (`>= 0`) | Sets `cancelled_at`; **`cancelled_jobs_count += 1`**; recalculates `cancellation_rate`, `completion_rate`, `reliability_score` | `service_requests` / `helper_requirements` reopens slot; `helper_applications.status = "cancelled"` |
| `in_progress → completed` | Worker (confirmed by completion workflow) | **`-1`** (`>= 0`) | Keeps `filled_workers_count`; marks requirement `"completed"` once all linked bookings are `"completed"` | Sets `completed_at`; **`completed_jobs_count += 1`**; recalculates `completion_rate`, `cancellation_rate`, `reliability_score` | Enables `reviews` submission (`reviewed_by_requester` starts `false`) |

*(Note: Direct cancellation from `in_progress` is disallowed unless an admin-mediated dispute resolution workflow is approved later; this prevents inconsistent half-worked metrics.)*

### Helper Application-to-Booking Consistency Rules

| `helper_applications.status` | Initiator & Meaning | Linked `bookings` Created? | Impact on `filled_workers_count` & Available Slots |
|---|---|---|---|
| `pending` | Helper applied (`helper_applied`) | **No** | Zero impact; multiple helpers may apply concurrently (`open` slots unchanged). |
| `invited` | Requester invited helper (`requester_invited`) | **No** | Zero impact until helper accepts (multiple invitations may be sent without locking slots prematurely). |
| `shortlisted` | Requester shortlisted applicant | **No** | Zero impact; optional pre-selection stage. |
| `accepted` | Requester accepted applicant **OR** Helper accepted invite | **Yes (`1` active `bookings` doc at `"accepted"`)** | Atomically increments `filled_workers_count += 1`; once `filled_workers_count == number_of_workers`, remaining open `pending`/`invited`/`shortlisted` applications auto-transition to `"expired"`. |
| `rejected` | Requester declined applicant | **No** | Zero impact on slots; helper cannot duplicate active application unless business policy allows re-apply (blocked by `(requirement_id, helper_id)` index). |
| `withdrawn` | Helper withdrew before acceptance | **No** | Zero impact on slots. |
| `expired` | Deadline passed, requirement cancelled, or all `number_of_workers` slots filled by other helpers | **No** | Zero impact on slots; gracefully resolves unchosen applicants/invitees without orphaned bookings. |
| `cancelled` | Post-acceptance linked `bookings` was cancelled (`cancelled_by_requester` / `cancelled_by_worker`) | **Retained (`booking_id` kept for audit)** | Linked transaction decrements `filled_workers_count -= 1`, reopens `helper_requirements` (`"partially_filled"` or `"open"`), and releases `helper_profiles.current_workload -= 1`. Active partial index on `bookings` excludes cancelled statuses so a fresh replacement helper can be assigned cleanly. |

---

## 6. Location and Geospatial Design

### GeoJSON Format
All geospatial documents follow MongoDB's strict **GeoJSON Point** specification:
```json
{
  "type": "Point",
  "coordinates": [80.2565, 13.0067]
}
```
- **Strict order**: `[longitude, latitude]` (`longitude` in `[-180.0, 180.0]`, `latitude` in `[-90.0, 90.0]`). Pydantic request/repository schemas must explicitly validate `[lon, lat]` order and reject swapped coordinates (`|lat| > 90`) so hyperlocal queries never corrupt radius filters.

### `2dsphere` Index Placement
- `service_provider_profiles.location` (`2dsphere`) — primary query surface for `customer_to_provider`.
- `helper_profiles.location` (`2dsphere`) — primary query surface for `customer_to_helper` and `provider_to_helper`.
- `helper_requirements.location` (`2dsphere`) — enables helpers to discover open nearby requirements (`status` + location).
- `service_requests.location` (`2dsphere`) — supports area demand aggregation (`demand_level` computation for Model 4) and regional operations.
- *(Note: `bookings.service_location.location` can optionally carry a `2dsphere` index only if spatial analytics on completed/active bookings require it; avoiding an unindexed/redundant geo index at MVP lowers booking write amplification — see Index Strategy.)*

### Nearby Worker Aggregation Query Pattern (`$geoNear`)
Using `$geoNear` as the first pipeline stage both enforces the maximum search radius and computes exact `distance_km` for Model 2/3/4 and worker-specific `service_radius_km` enforcement:

```javascript
db.helper_profiles.aggregate([
  {
    $geoNear: {
      near: { type: "Point", coordinates: [reqLon, reqLat] },
      distanceField: "distance_meters",
      maxDistance: 25000, // platform cap in meters (e.g., 25 km, <= Model 3/4 100 km bound)
      spherical: true,
      query: {
        is_deleted: false,
        verification_status: "verified",
        is_available: true,
        skill_keys: requiredSkillKey,
        preferred_workflows: workflowType
      }
    }
  },
  {
    $addFields: {
      distance_km: { $divide: ["$distance_meters", 1000.0] }
    }
  },
  {
    $match: {
      $expr: {
        $and: [
          { $lt: ["$current_workload", "$max_active_workload"] },
          { $lte: ["$distance_km", "$service_radius_km"] }
        ]
      }
    }
  },
  { $limit: 50 }
])
```

- **Why this satisfies bidirectional distance**: Even if the platform sets `maxDistance: 25000` (25 km), `$expr: { $lte: ["$distance_km", "$service_radius_km"] }` ensures a worker who only travels `8 km` is never surfaced for a `15 km` job.
- **Privacy rule**: Candidate queries return `distance_km`, `city`, and `locality` ONLY; customer/worker exact `[longitude, latitude]` and `street_line` are never sent to unaccepted parties.

---

## 7. Index Strategy & Validity Verification

Every index below balances query latency against write overhead and memory footprint on MongoDB Atlas tiers and has been audited against MongoDB index constraints (no `$ne` in `partialFilterExpression`, no combining `sparse` with `partialFilterExpression`, no parallel array fields in compound indexes, and keeping `2dsphere` separate from multikey array fields).

| Collection | Index Specification | Index Options (Valid MongoDB Syntax) | Purpose & Query Pattern |
|---|---|---|---|
| `users` | `{ email: 1 }` | `unique: true` *(see Soft-Delete Email Policy below)* | Fast Email+Password login lookup & duplicate registration prevention without partial-filter query mismatch. |
| `users` | `{ phone: 1 }` | `unique: true`, `partialFilterExpression: { phone: { $type: "string" } }` | Optional phone lookup & duplicate prevention across populated phone numbers without failing on `null`/missing phones. |
| `users` | `{ role: 1, account_status: 1 }` | Standard compound | Role-based admin/analytics queries (`active` customers/providers/helpers/admins). |
| `service_provider_profiles` | `{ user_id: 1 }` | `unique: true` | Enforces `1:1` provider profile per user. |
| `service_provider_profiles` | `{ location: "2dsphere" }` | `2dsphere` | Geospatial nearby provider search (`$geoNear`). Kept standalone because MongoDB disallows combining multikey arrays with `2dsphere`. |
| `service_provider_profiles` | `{ category_keys: 1, is_available: 1, verification_status: 1, is_deleted: 1 }` | Compound (single multikey `category_keys`) | Fast candidate pre-filtering (`category_keys` is the only array field). |
| `service_provider_profiles` | `{ skills: 1 }` | Multikey | Sub-trade/skill lookup for future Model 2 matching (kept separate from `category_keys` to prevent parallel-array indexing error). |
| `helper_profiles` | `{ user_id: 1 }` | `unique: true` | Enforces `1:1` helper profile per user. |
| `helper_profiles` | `{ location: "2dsphere" }` | `2dsphere` | Geospatial nearby helper search (`$geoNear`). |
| `helper_profiles` | `{ skill_keys: 1, is_available: 1, verification_status: 1, is_deleted: 1 }` | Compound (single multikey `skill_keys`) | Fast helper pre-filter by required canonical skill and availability (`preferred_workflows` excluded from this index to avoid MongoDB's parallel-array prohibition). |
| `service_categories` | `{ canonical_key: 1 }` | `unique: true` | Authoritative taxonomy lookup. |
| `service_categories` | `{ worker_type: 1, is_active: 1 }` | Compound | Populates workflow-valid UI selectors. |
| `service_requests` | `{ requester_id: 1, status: 1, created_at: -1 }` | Compound | Customer "My Requests" dashboard sorted newest first. |
| `service_requests` | `{ location: "2dsphere" }` | `2dsphere` | Regional active-demand density lookup. |
| `bookings` | `{ booking_code: 1 }` | `unique: true` | Human-readable booking reference lookup. |
| `bookings` | `{ service_request_id: 1 }` | `unique: true`, `partialFilterExpression: { workflow_type: "customer_to_provider", service_request_id: { $type: "objectId" }, status: { $in: ["pending_acceptance", "accepted", "in_progress", "completed"] } }` | Guarantees at most one active/completed booking per `customer_to_provider` request while allowing re-selection after rejection/cancellation. |
| `bookings` | `{ helper_requirement_id: 1, worker_id: 1 }` | `unique: true`, `partialFilterExpression: { helper_requirement_id: { $type: "objectId" }, status: { $in: ["pending_acceptance", "accepted", "in_progress", "completed"] } }` | Database-level guard blocking duplicate active/completed helper assignment on the same `helper_requirement_id`. |
| `bookings` | `{ requester_id: 1, idempotency_key: 1 }` | `unique: true`, `partialFilterExpression: { idempotency_key: { $type: "string" } }` | Protects booking creation against duplicate client retries. |
| `bookings` | `{ worker_id: 1, status: 1, scheduled_start: 1, scheduled_end: 1 }` | Compound | Worker active jobs dashboard + fast time-window double-booking overlap checks. |
| `bookings` | `{ requester_id: 1, status: 1, created_at: -1 }` | Compound | Customer or hiring-provider booking history & active tracking. |
| `bookings` | `{ helper_requirement_id: 1, status: 1 }` | Partial (`{ helper_requirement_id: { $type: "objectId" } }`) | Lists all assigned helpers under a multi-worker `helper_requirements` record. |
| `helper_requirements` | `{ location: "2dsphere" }` | `2dsphere` | Geospatial feed for helpers browsing nearby opportunities. |
| `helper_requirements` | `{ status: 1, workflow_type: 1, required_skill_key: 1, scheduled_start: 1 }` | Compound | Filtering open helper postings paired with `$geoNear` (all scalar fields). |
| `helper_requirements` | `{ requester_id: 1, status: 1, created_at: -1 }` | Compound | Customer/provider posted requirements dashboard. |
| `helper_applications` | `{ requirement_id: 1, helper_id: 1 }` | `unique: true` | Prevents duplicate application/invitation for the same `(requirement, helper)`. |
| `helper_applications` | `{ helper_id: 1, status: 1, created_at: -1 }` | Compound | Helper's "My Applications & Invitations" view. |
| `helper_applications` | `{ requirement_id: 1, status: 1, created_at: -1 }` | Compound | Requester reviewing candidates on a requirement. |
| `reviews` | `{ booking_id: 1, reviewer_id: 1 }` | `unique: true` | Enforces one review per booking per reviewer (`(booking_id, reviewer_id)`) at the database level. |
| `reviews` | `{ reviewee_id: 1, is_visible: 1, created_at: -1 }` | Compound | Paginated worker review history & rating audit. |
| `reviews` | `{ reviewer_id: 1, reviewee_id: 1, canonical_category_key: 1 }` | Compound | Future Model 2 sparse collaborative filtering ingestion. |
| `notifications` | `{ recipient_id: 1, is_read: 1, created_at: -1 }` | Compound | Unread badge count (`count_documents`) and inbox pagination. |
| `notifications` | `{ expires_at: 1 }` | TTL (`expireAfterSeconds: 0`) | Automatic background eviction of expired notifications (`expires_at != null`). |
| `conversations` | `{ participant_ids: 1, last_message_at: -1 }` | Compound multikey (non-unique) | Authenticated user's inbox sorted by latest message. Kept non-unique because multikey arrays cannot be uniquely scoped across distinct threads for one requester. |
| `conversations` | `{ booking_id: 1 }` | `unique: true`, `partialFilterExpression: { booking_id: { $type: "objectId" } }` | One conversation per booking thread. |
| `messages` | `{ conversation_id: 1, created_at: 1 }` | Compound | Ordered chronological message history / reverse cursor pagination. |

### Index Validity & Soft-Delete Email Policy (`OPEN-1` Finalized)
- **Global unique email index (`{ email: 1 }`, `unique: true`)**: MongoDB does **not** support `$ne` inside `partialFilterExpression`. Under finalized MVP decision **OPEN-1**, soft-deleted users' email addresses remain permanently reserved (`account_status = "deleted"`, no email anonymization and no re-registration with the same email). Using an unconditional global unique index `{ email: 1, unique: true }` guarantees uniqueness across both active and soft-deleted accounts and lets `{ email: normalized_email }` login queries hit the unique index directly, while the auth layer rejects `account_status == "deleted"`.
- **Parallel-array & Geo index constraints verified**: `service_provider_profiles` separates `category_keys` and `skills`; `helper_profiles` keeps `skill_keys` out of `{ location: "2dsphere" }` and excludes `preferred_workflows` from the `skill_keys` compound index; `users.phone` uses `partialFilterExpression: { phone: { $type: "string" } }` without mixing `sparse: true`.

### Index Trade-Offs & Indexes Deliberately Avoided
- **Avoided separate redundant single-field indexes** when covered as prefixes of compound indexes (e.g., `{ booking_id: 1 }` on `reviews` is covered by `{ booking_id: 1, reviewer_id: 1 }`).
- **Avoided `2dsphere` index on `bookings` and `users.default_location` at initial launch**: Geospatial discovery queries run on `service_provider_profiles`, `helper_profiles`, `helper_requirements`, and `service_requests`; indexing `bookings` geo points adds write overhead to status transitions unless spatial booking heatmaps are later needed.
- **Avoided indexing `password_hash`, `comment`, or `body` text** at MVP to minimize Atlas index RAM pressure.

---

## 8. Security, Validation, and ML Feature Mapping

### Security & Data Integrity Rules
1. **Password Security**: `users.password_hash` stores only a salted strong hash (`Argon2id` or `bcrypt`). Repository/service serializers must explicitly project out `password_hash`; auth failures never echo passwords, hashes, or MongoDB URIs (`redact_mongodb_uri()` rule).
2. **Role & Ownership Enforcement**: FastAPI dependency guards must verify both `user.role` and resource ownership (`requester_id == current_user.id` for cancellation/selection, `worker_id == current_user.id` for booking acceptance/completion, `current_user.id in conversation.participant_ids` for chat).
3. **ObjectId & Input Validation**: All path/body IDs must validate cleanly as 24-hex BSON `ObjectId` (HTTP `422`/`400` on invalid format) before repository queries; cross-collection writes verify referenced entities exist and match expected roles.
4. **Duplicate Prevention**: Unique indexes on `users.email`, `users.phone` (partial), `service_provider_profiles.user_id`, `helper_profiles.user_id`, `helper_applications.(requirement_id, helper_id)`, `reviews.(booking_id, reviewer_id)`, and `conversations.booking_id` (partial).
5. **Geolocation Privacy**: API DTOs must redact exact `[longitude, latitude]` and `street_line` of requesters and workers in discovery/recommendation feeds (`distance_km`, `city`, `locality` only). Exact coordinates/address unlock strictly to confirmed parties after `bookings.status == "accepted"`.
6. **Review Integrity**: Service layer enforces `bookings.status == "completed"` and `reviewer_id == booking.requester_id` before inserting `reviews`, and enforces one review per `(booking_id, reviewer_id)` via `reviewed_by_requester` and the unique compound index `{ booking_id: 1, reviewer_id: 1 }`.
7. **Deletion Strategy**: **Soft delete** (`account_status: "deleted"` / `is_deleted: true` / `deleted_at`) on `users`, worker profiles, `service_requests`, `helper_requirements`, and `messages` preserves financial/booking audit trails, prevents broken `ObjectId` references in historical `bookings` and `reviews`, and keeps soft-deleted user email addresses permanently reserved under `{ email: 1, unique: true }` (no email reuse after soft deletion). Unbound old `notifications` use a TTL index.
8. **Sensitive Data Never Logged**: Passwords, `password_hash`, `MONGODB_URI`, JWT/session tokens, unmasked personal phone numbers, exact residential street lines, and unredacted home coordinates must never appear in application logs.

---

### ML Feature Mapping & Stored vs. Calculated Metrics

#### Where Worker Profile Fields Map to ML Models

| Feature / Field | Stored Collection & Field | Persisted or Calculated? | Consumed By | Notes |
|---|---|---|---|---|
| Canonical Skills | `helper_profiles.skills` (`skill_keys`), `service_provider_profiles.skills` (`category_keys`) | **Stored** (source profile) | Planned Model 2, Model 3 (`helper_skills`) | Feeds deterministic `skill_match` (`1.0`/`0.0`) & cosine similarity. |
| Experience Years | `*.experience_years` | **Stored** | Planned Model 2, Model 3 (`experience_years`), Model 4 (`worker_experience_years`) | Bound `[0.0, 50.0]`. |
| Coordinates & Radius | `*.location` (`[lon, lat]`), `*.service_radius_km` | **Stored** | Planned Model 2, Model 3/4 (`distance_km`) | Exact `distance_km` is **computed dynamically per `(job, candidate)`**. |
| Availability & Schedule | `*.is_available`, `*.weekly_schedule` | **Stored** | Planned Model 2, Model 3 (`availability`) | Final `availability` (`0`/`1`) is **calculated at runtime** by combining `is_available`, schedule window, `current_workload < max_active_workload`, and `bookings` overlap query. |
| Current & Max Workload | `*.current_workload`, `*.max_active_workload` | **Stored cached counter** + reconciled via `bookings` | Planned Model 2, Model 3 (`current_workload`) | Updated atomically in booking lifecycle transactions; periodic count over active `bookings` reconciles drift. |
| Rating Average & Count | `*.rating_average`, `*.rating_count` | **Stored cached aggregate** (source of truth: `reviews`) | Planned Model 2 (Bayesian prior), Model 3 (`rating`) | `null` when `rating_count == 0`. Cold-start Model 3 adapter must translate `null` cleanly to agreed prior within `[1.0, 5.0]`! |
| Completed Jobs | `*.completed_jobs_count` | **Stored cached counter** (source: `bookings`) | Planned Model 2, Model 3 (`completed_jobs`) | Incremented atomically on `bookings` transition to `"completed"`. |
| Cancellation Rate | `*.cancelled_jobs_count`, `*.cancellation_rate` | **Stored cached aggregate** (source: `bookings`) | Planned Model 2, Model 3 (`cancellation_rate`) | Derived only from worker-fault cancellations over total accepted/resolved worker bookings. |
| Completion Rate | `*.completion_rate` | **Stored cached aggregate** (source: `bookings`) | Planned Model 2 | `completed / (completed + cancelled_by_worker)`. |
| Response Time | `*.avg_response_time_minutes` | **Stored rolling aggregate** (source: `bookings.responded_at - requested_at`) | Planned Model 2, Model 3 (`response_time_minutes`) | `null` when zero responses exist; Model 3 cold-start default supplied by separate adapter config, subject to validation. |
| Reliability Score | `*.reliability_score` | **Stored cached composite** (source: `bookings` & response track record) | Planned Model 2, Model 3 (`reliability_score`) | `null` until observed history exists; Model 3 cold-start default supplied by separate adapter config, subject to validation. |
| `skill_match`, `distance_km`, `suitability_probability` | **NOT stored on profile** (optional snapshot in `helper_applications.match_snapshot`) | **Dynamically computed** per `(requirement, candidate)` | Model 2, Model 3 | Depends on task + candidate pair; persisting on profile would be invalid. |
| `demand_level`, `time_of_day`, `day_type`, `location_zone`, `estimated_price` | **NOT stored on profile** (snapshot in `service_requests` / `helper_requirements` / `bookings`) | **Dynamically computed** per request/booking time & zone | Model 4 | Derived via configurable backend rules (no invented static thresholds); output tagged `data_provenance: "synthetic_training_data"` (`is_preliminary_estimate: true`). |

### Reconciling Cached Workload, Rating & Response Aggregates
Because `service_provider_profiles` and `helper_profiles` cache summary counters/averages (`current_workload`, `completed_jobs_count`, `cancelled_jobs_count`, `rating_average`, `rating_count`, `avg_response_time_minutes`) for fast `$geoNear` + ML ranking reads:
- **Primary path (incremental atomic update)**: Transitions in `bookings` and insertions/visibility-edits in `reviews` update the cached profile fields atomically inside MongoDB multi-document transactions.
- **Authoritative reconciliation path (drift recovery)**: Periodic background maintenance or admin-triggered reconciliation recomputes exact ground truth directly from `bookings` and `reviews`:
  - `current_workload` ← `bookings.count_documents({ worker_id, status: { $in: ["accepted", "in_progress"] } })`
  - `completed_jobs_count` ← `bookings.count_documents({ worker_id, status: "completed" })`
  - `cancelled_jobs_count` ← `bookings.count_documents({ worker_id, status: "cancelled_by_worker" })`
  - `rating_average`, `rating_count` ← `$match: { reviewee_id: worker_id, is_visible: true }` → `$group: { avg: { $avg: "$rating" }, count: { $sum: 1 } }` (setting `rating_average = null` when `count == 0`).
  - `avg_response_time_minutes` ← mean of `(responded_at - requested_at) / 60000` over bookings with `responded_at != null`.

> **Important ML Caveat Preserved**: Models 1, 3, and 4 are currently trained on synthetic/AI-generated data (`docs/COMPLETE_ML_MODEL_STATUS_REPORT.md`), and **Model 2 remains unimplemented**. Persisted `price_estimate_snapshot` and `match_snapshot` objects must carry `model_version` and `data_provenance` so live UI surfaces estimates transparently and future observed outcomes in `bookings` and `reviews` remain cleanly separable for real-world retraining.

---

## 9. Concurrency, Double-Booking Protection & MVP Decisions

### Critical Design Decisions Evaluated

1. **Shared `users` collection vs. 3 separate role collections**: Shared `users` chosen because auth, credentials, unique email/phone validation, JWT identity, and messaging/notification `recipient_id` references become unified without cross-collection user lookups.
2. **Separate `service_provider_profiles` and `helper_profiles` collections**: Separate collections chosen because trades (`customer_to_provider`) and helper roles (`customer_to_helper`, `provider_to_helper`) carry distinct canonical taxonomies, different ML pipelines (Model 3 helper suitability applies strictly to `helper_profiles`), and clean `2dsphere` index selectivity.
3. **Multiple helpers stored as individual `bookings` documents vs. an array inside one booking**: **One `bookings` document per assigned helper (grouped by `helper_requirement_id`)** chosen. An embedded `assigned_helpers[]` array inside one booking creates concurrent update hazards when helpers check in/complete/cancel at different times, complicates time-overlap conflict queries across all workflows, and blocks clean 1:1 `reviews.booking_id` linking.
4. **Embedded `weekly_schedule` vs. separate schedule collection**: Embedded bounded `weekly_schedule` (`<= 7` weekday templates) on worker profiles enables single-query candidate retrieval; per-date slot conflict protection uses `bookings` time-window queries. *(If granular holiday/hourly calendar exceptions become complex later, a `worker_calendar_exceptions` collection can be added cleanly.)*

### Double-Booking Protection & Concurrency Control Strategy

1. **Concurrent Acceptance Risks Addressed**:
   - **Worker capacity race**: A worker (or two requesters inviting/accepting the same helper) accepts two jobs simultaneously when `current_workload == max_active_workload - 1`.
   - **Time-overlap race**: Two non-cancelled acceptances target overlapping `[scheduled_start, scheduled_end]` intervals for the same `worker_id`.
   - **Multi-helper slot overfill race (`c2h`/`p2h`)**: Two requests attempt to accept candidates when `filled_workers_count == number_of_workers - 1`.
   - **Duplicate network submission / double-click**: Retried `POST /accept` or `POST /bookings` calls mutating workload or creating duplicate bookings.
2. **Worker-Level Conditional Reservation (Serialized via WiredTiger Write Conflicts)**:
   - Every acceptance/assignment executes inside a MongoDB Atlas **multi-document ACID transaction** (`async with await client.start_session() as session:` with `await session.with_transaction(callback)`):
     1. **Step 1 — Worker lock & capacity check first**: Run conditional `find_one_and_update` on `service_provider_profiles` or `helper_profiles` matching `{ user_id: worker_id, is_deleted: false, verification_status: "verified", is_available: true, $expr: { $lt: ["$current_workload", "$max_active_workload"] } }` with `{"$inc": {"current_workload": 1}}`. Because both competing transactions attempt to write the exact same worker profile document first, MongoDB WiredTiger detects any concurrent `WriteConflict` immediately and aborts/retries the losing transaction cleanly.
     2. **Step 2 — Time-window overlap check inside transaction**: Query `bookings` inside the same `session` for `{ worker_id, status: { $in: ["accepted", "in_progress"] }, scheduled_start: { $lt: target_end }, scheduled_end: { $gt: target_start } }` (indexed via `{ worker_id: 1, status: 1, scheduled_start: 1, scheduled_end: 1 }`). If any conflict exists, abort transaction and return **HTTP `409 Conflict`** (`current_workload` rolls back automatically).
     3. **Step 3 — Conditional slot / booking transition**:
        - In `c2p`: Conditionally update `bookings` filtering `{ _id: booking_id, worker_id, status: "pending_acceptance" }` → `"accepted"`. If `matched_count == 0`, abort transaction (prevents double acceptance or accepting a cancelled offer).
        - In `c2h`/`p2h`: Conditionally update `helper_requirements` filtering `{ _id: req_id, status: { $in: ["open", "partially_filled"] }, $expr: { $lt: ["$filled_workers_count", "$number_of_workers"] } }` with `{"$inc": {"filled_workers_count": 1}}`, update `helper_applications` (`status` in `["pending", "invited", "shortlisted"]` → `"accepted"`), and insert the `bookings` doc guarded by unique partial index `{ helper_requirement_id: 1, worker_id: 1 }`.
3. **Transaction Retry & Idempotency Handling**:
   - PyMongo's `session.with_transaction(...)` automatically retries transient transaction errors (`TransientTransactionError` / `UnknownTransactionCommitResult`, including WiredTiger write conflicts on concurrent booking attempts). Because Step 1–3 enforce strict source-state preconditions inside the callback, retries are safe and never double-increment `current_workload`.
   - `bookings.idempotency_key` (scoped uniquely per `(requester_id, idempotency_key)` when supplied) and conditional `status` preconditions ensure duplicate HTTP retries either return the already committed booking idempotently or fail safely with `409 Conflict`.

---

### Finalized MVP Decisions (`UD-1`–`UD-6`, `OPEN-1`)

| ID | Topic | Finalized Decision for MVP | Schema Impact |
|---|---|---|---|
| **UD-1** | **Account role model** | **Single role per account for MVP.** | `users.role` stored as a single scalar enum value; simplifies auth/authorization and profile `1:1` links cleanly. |
| **UD-2** | **Admin / moderation role** | **Include `"admin"` role.** | `users.role` enum set to `["customer", "provider", "helper", "admin"]`; `admin` accounts skip worker profile onboarding (`profile_completed: true`). |
| **UD-3** | **Cold-start missing ratings** | **Store missing rating as `null`; define neutral Model 3 defaults in a separate adapter config, subject to validation.** | `rating_average`, `completion_rate`, `avg_response_time_minutes`, `reliability_score` stored as `null` when history is absent; ML adapter translates `null` to validated priors before calling Model 3 (`rating >= 1.0`). |
| **UD-4** | **Canonical taxonomy & unsupported pairs** | **Follow existing canonical taxonomy (`PHASE_B_STEP_2_CANONICAL_TAXONOMY_DESIGN.md`) strictly; never invent aliases.** | `service_categories` mirrors Model 1/3/4 workflow flags directly (`model3_task_skill`, `model4_supported_workflows`); unsupported categories omit the unsupported ML call gracefully. |
| **UD-5** | **Model 4 context derivation** | **Keep `demand_level`, `location_zone`, `time_of_day`, `task_complexity` derivation configurable; do not invent thresholds.** | Schema stores raw timestamps, GeoJSON/address metadata, and request complexity without hardcoding unverified threshold rules. |
| **UD-6** | **Authentication method** | **Email + password authentication initially; phone optional.** | `users.email` required (`unique: true`), `password_hash` required; `users.phone` optional (`partialFilterExpression: { phone: { $type: "string" } }`). |
| **OPEN-1** *(Finalized)* | **Soft-deleted `users.email` policy** | **Soft-deleted users' email addresses remain permanently reserved; re-registration with the same email is not allowed.** | `users` uses an unconditional global unique index `{ email: 1, unique: true }` (no partial filter, no email reuse or anonymization after soft deletion). |

### Remaining Unresolved Decisions (Marked Explicit Instead of Guessing)

| ID | Unresolved Technical / Domain Decision | Impact Before Implementation |
|---|---|---|
| **OPEN-2** | **Validated numeric Model 3 cold-start prior values**: Adapter configuration schema can store neutral priors (`rating`, `response_time_minutes`, `reliability_score`), but exact numeric constants require validation against intended Model 3 behavior. | Needed when implementing ML adapter (Step 5+). |
| **OPEN-3** | **Model 4 context derivation rules**: Exact density cutoffs for `demand_level`, Tamil Nadu/local zone mapping table for `location_zone`, hour boundaries for `time_of_day`, and whether `task_complexity` is user-selected or rule-derived. | Needed when configuring domain settings in `backend/app/core/` before Model 4 wiring. |
| **OPEN-4** | **Offer expiration SLA (`pending_acceptance → expired`) & pre-booking conversation uniqueness**: Confirm default pending offer timeout window (e.g., minutes/hours before expiry) and whether pre-booking helper-requirement chats need a `participant_pair_key` unique index. | Needed before background expiry task and chat endpoint implementation. |

---

## 10. Final Recommended Database Structure

```text
Database: hyperlocal_workforce (MongoDB Atlas)
│
├── users                       # Core auth (email+password MVP, global unique email kept reserved on soft-delete, optional phone), single role (customer|provider|helper|admin)
├── service_provider_profiles   # 1:1 skilled trades, 2dsphere geo, radius, schedule, workload, reliability
├── helper_profiles             # 1:1 helper skills (Model 3 aligned), 2dsphere geo, schedule, workload, null cold-start metrics
├── service_categories          # Phase B canonical taxonomy, M1/M3/M4 adapter mapping, ESCO metadata
│
├── service_requests            # Customer intake, Model 1 NLP snapshot, clarification gate, Stage 1 INR quote
├── helper_requirements         # Multi-helper tasks (c2h & p2h), slot tracking, 2dsphere geo, schedule
├── helper_applications         # Helper applications & requester invitations (unique per requirement+helper; cancelled syncs with bookings)
├── bookings                    # Unified atomic 1-requester/1-worker engagement across all 3 workflows (with active uniqueness + idempotency guards)
│
├── reviews                     # Post-completion verified ratings (1 per booking+reviewer), Model 2 CF source
├── notifications               # User alerts (unread/read, polymorphic ref, optional TTL cleanup)
├── conversations               # Thread header between 2 participants (bounded last_message_preview)
└── messages                    # Unbounded append-only chat timeline (indexed by conversation_id + created_at)
```

### Summary of Scope Preserved
- **Design only**: Zero Python source modifications, zero `.env` changes, zero collections or sample records created, and zero ML service or frontend changes performed.
- **Next Phase Ready**: Pending resolution of **OPEN-2 through OPEN-4**, Backend Step 4 can implement validated Pydantic models, startup index creation, and PyMongo repositories in `backend/app/`.
