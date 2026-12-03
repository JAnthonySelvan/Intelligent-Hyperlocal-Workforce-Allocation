# Intelligent Hyperlocal Workforce Allocation and Service Recommendation System Using Machine Learning

A full-stack hyperlocal services marketplace and intelligent workforce allocation platform connecting **Customers**, **Verified Service Providers** (Electricians, Plumbers, Carpenters, Painters, AC Technicians, Cleaning Services), **General Helpers**, and **Platform Administrators**.

The platform integrates **React + Vite + Axios**, a modular **FastAPI Main Backend**, **MongoDB Atlas (PyMongo Async)**, and a separate **ML FastAPI Inference Service**.

---

## 1. System Architecture

```text
React + Vite Frontend (:5173)
        │  Axios (withCredentials: true, explicit CORS origins)
        ▼
Main FastAPI Backend (:8001)
  ├── API Routes        (backend/app/api/routes/)
  ├── Domain Services   (backend/app/services/)
  └── Repositories      (backend/app/repositories/)
        │                               │
        ▼                               ▼ HTTP JSON
MongoDB Atlas                  Separate ML FastAPI Service (:8000)
(PyMongo Async + 2dsphere)       ├── Model 1: DistilBERT Classifier
                                 ├── Model 3: Random Forest Helper Suitability
                                 └── Model 4: XGBoost Advisory Price Estimator
```

### Design Principles
- **Layered Isolation**: `React Component -> Frontend API Service -> Axios -> FastAPI Route -> Service -> Repository -> MongoDB Atlas`. Route handlers do not run direct MongoDB queries; `main.py` contains only application wiring and lifespan/CORS setup.
- **ML Boundary Separation**: ML models live strictly inside `ml-service/` and are queried by `backend/` over HTTP. Model failures raise explicit `503` errors or deterministic fallbacks without fabricating fake ML scores.
- **Privacy & Trust Controls**: Passwords are hashed with **Argon2id**. Authentication uses signed `HttpOnly` JWT cookies (`hw_access_token`) plus `Authorization: Bearer` header support. Exact customer street addresses and coordinates stay masked from providers and helpers until booking acceptance.

---

## 2. Project Structure

```text
├── frontend/       # React 18 + Vite + Axios multi-role marketplace UI (:5173)
├── backend/        # Main FastAPI backend, schemas, services, repositories (:8001)
├── ml-service/     # Separate ML FastAPI inference service (:8000)
├── datasets/       # Cleaned datasets used in model development
├── notebooks/      # Exploratory data analysis and model training notebooks
├── models/         # Saved trained ML artifacts
├── docs/           # Taxonomy, MongoDB schema, and architecture design documents
├── tests/          # Cross-repo ML regression tests
├── .gitignore      # Excludes .env, .venv, node_modules, dist, caches
├── README.md       # Project documentation and setup guide
└── LICENSE
```

---

## 3. User Roles & Security Model

| Role | Self-Registration | Core Capabilities |
| :--- | :---: | :--- |
| `customer` | Yes | Submit natural-language service requests (Model 1), discover nearby verified providers, preview advisory Model 4 prices, create/cancel C2P bookings, submit post-completion reviews, post `customer_to_helper` requirements and select/accept helpers with Model 3 evaluation. |
| `provider` | Yes (starts `pending` verification) | Manage service categories/skills & availability, accept/reject/start/complete C2P bookings (unlocking street address on accept), view workload capacity, post `provider_to_helper` requirements and evaluate/hire helpers with Model 3. |
| `helper` | Yes (starts `pending` verification) | Browse nearby open C2H/P2H jobs (`city`/`locality` only until assigned), apply or accept requester invitations, track active/completed assignments, start/complete work, toggle availability. |
| `admin` | Provisioned only (public registration disallowed) | View live MongoDB Atlas platform overview counts, approve/reject provider and helper verifications, activate or suspend non-admin user accounts, inspect active service categories. |

---

## 4. Workflows & Machine Learning Integration

### Workflow 1: Customer -> Service Provider (`customer_to_provider`)
1. Customer describes the issue in natural language via `/services` or Customer Dashboard (`POST /api/v1/service-requests`).
2. Main backend calls **ML Model 1** (`/api/v1/ml/classification/predict`) to predict category and workflow eligibility (`Electrician`, `Plumber`, `Carpenter`, `Painter`, `AC Technician`, `Cleaning`). Out-of-scope or ambiguous requests are returned safely without creating unmatchable open requests.
3. Customer optionally previews a **Model 4** advisory INR estimate (`POST /api/v1/price-estimate`).
4. Backend runs deterministic geospatial `$geoNear`, verification (`verified`), availability (`is_available: true`), and capacity (`current_workload < max_active_workload`) filtering (`GET /api/v1/service-requests/{id}/providers`).
5. Customer selects a provider (`POST /api/v1/bookings`, idempotent), provider accepts -> unlocks street address -> starts -> completes -> customer submits verified review (`POST /api/v1/reviews`).

### Workflows 2 & 3: Customer -> Helper (`customer_to_helper`) & Provider -> Helper (`provider_to_helper`)
1. Customer (C2H) or Service Provider (P2H) publishes a structured helper requirement (`POST /api/v1/helper-requirements`) and can evaluate nearby verified helpers with **ML Model 3** (`POST /api/v1/helper-requirements/{id}/evaluate-helpers`).
2. Verified Helpers browse nearby open postings (`GET /api/v1/helper-requirements/nearby`) and submit applications (`POST /api/v1/helper-requirements/{id}/apply`) capturing Model 3 suitability snapshots, or respond to direct requester invitations (`POST /api/v1/helper-requirements/{id}/invite`).
3. Accepting an application/invitation atomically increments `filled_workers_count`, increments helper workload, and creates an `accepted` Booking (`POST /api/v1/bookings/{id}/start`, `/complete`).

### Machine Learning Models & Honest Limitations

| Model | Purpose | Integration Status | Caveats & Transparency |
| :--- | :--- | :--- | :--- |
| **Model 1** | DistilBERT service request classification | **Live HTTP Integrated** (`POST /api/v1/service-requests`) | Classifies natural language customer requests into approved canonical C2P categories, `Helper`, or `Out-of-Scope`. |
| **Model 3** | Random Forest helper suitability & explanations | **Live HTTP Integrated** (`evaluate-helpers` & `apply`) | Trained on synthetic training data (`data_provenance: synthetic_training_data`); surfaced purely as decision support with human-controlled hiring. |
| **Model 4** | XGBoost INR service price estimation | **Live HTTP Integrated** (`POST /api/v1/price-estimate`) | Strictly **advisory**; trained on controlled synthetic pricing rules (`research_note` disclaimer displayed prominently; does not bind or auto-charge payments). |
| **Model 2** | Learned worker ranking / recommendation engine | **Pending / Future Scope** | Provider discovery currently uses transparent deterministic geo distance (`2dsphere`), verification, availability, and remaining capacity filtering (`ranking_mode: deterministic_distance_verified_workload`). |

---

## 5. MongoDB Atlas Collections (`hyperlocal_workforce`)

Schema contracts and indexes in `backend/app/db/indexes.py` cover **12 collections**:
- Active runtime collections: `users`, `service_provider_profiles`, `helper_profiles`, `service_categories`, `service_requests`, `bookings`, `helper_requirements`, `helper_applications`, `reviews`, `notifications`
- Schema & index defined for future real-time chat milestone: `conversations`, `messages` (currently dashboards show persisted MongoDB `notifications` without claiming WebSocket/live chat delivery)

---

## 6. Implemented Backend API Endpoints (`/api/v1` + System)

- **System**: `GET /`, `GET /health`
- **Catalog**: `GET /api/v1/service-categories`
- **Authentication**: `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me`
- **Customer Intake & Profile**: `GET /api/v1/customers/me/summary`, `GET /api/v1/customers/me/requests`, `PATCH /api/v1/customers/me/profile`, `POST /api/v1/service-requests`, `GET /api/v1/service-requests/{id}/providers`
- **Provider Profile & Availability**: `GET /api/v1/providers/me/summary`, `GET /api/v1/providers/me/profile`, `PATCH /api/v1/providers/me/profile`, `PATCH /api/v1/providers/me/availability`
- **Helper Profiles, Requirements & Model 3**: `GET /api/v1/helpers/me/summary`, `GET /api/v1/helpers/me/profile`, `PATCH /api/v1/helpers/me/profile`, `PATCH /api/v1/helpers/me/availability`, `POST /api/v1/helper-requirements`, `GET /api/v1/helper-requirements/mine`, `GET /api/v1/helper-requirements/nearby`, `POST /api/v1/helper-requirements/{id}/evaluate-helpers`, `POST /api/v1/helper-requirements/{id}/apply`, `POST /api/v1/helper-requirements/{id}/invite`, `GET /api/v1/helper-requirements/{id}/applications`, `GET /api/v1/helper-applications/mine`, `PATCH /api/v1/helper-applications/{id}`
- **Bookings Lifecycle**: `POST /api/v1/bookings`, `GET /api/v1/bookings`, `POST /api/v1/bookings/{id}/accept`, `POST /api/v1/bookings/{id}/reject`, `POST /api/v1/bookings/{id}/start`, `POST /api/v1/bookings/{id}/complete`, `POST /api/v1/bookings/{id}/cancel`
- **Reviews & Notifications**: `POST /api/v1/reviews`, `GET /api/v1/reviews/me`, `GET /api/v1/notifications`, `PATCH /api/v1/notifications/{id}/read`
- **ML Advisory Price Prediction**: `POST /api/v1/price-estimate`
- **Admin Console**: `GET /api/v1/admin/overview`, `GET /api/v1/admin/workers`, `PATCH /api/v1/admin/providers/{id}/verify`, `PATCH /api/v1/admin/helpers/{id}/verify`, `GET /api/v1/admin/users`, `PATCH /api/v1/admin/users/{id}/status`

---

## 7. Local Environment & Setup

### Prerequisites
- Python 3.13+ virtual environment at `.venv/`
- Node.js 18+ & npm (`frontend/`)
- MongoDB Atlas URI configured in `backend/.env` (never commit `.env`)

### Backend Configuration (`backend/.env` from `backend/.env.example`)
Required settings in `backend/.env`:
- `MONGODB_URI` (MongoDB Atlas connection string)
- `MONGODB_DATABASE` (`hyperlocal_workforce`)
- `ML_SERVICE_BASE_URL` (`http://127.0.0.1:8000`)
- `JWT_SECRET_KEY` (random 32+ byte secret)
- `JWT_ALGORITHM` (`HS256`)
- `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` (`60`)

Frontend API URL (`frontend/.env` optional): `VITE_API_BASE_URL` defaults to `http://127.0.0.1:8001`.

### Running Locally (3 Terminals)

1. **Start ML Service (`:8000`)**:
   ```powershell
   cd ml-service
   ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
2. **Start Main Backend (`:8001`)**:
   ```powershell
   .\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001
   ```
3. **Start React Frontend (`:5173`)**:
   ```powershell
   cd frontend
   npm run dev
   ```

Open `http://127.0.0.1:5173` in your browser.

---

## 8. Verification & Test Suite Status

Automated tests and production builds run against isolated test harnesses (and separate live-service verification against MongoDB Atlas):

- **Backend API & Domain Suite**: `.\.venv\Scripts\python.exe -m pytest backend/tests -q`
- **ML Regression Suite**: `.\.venv\Scripts\python.exe -m pytest ml-service/tests tests/ml -q`
- **Frontend Unit & Component Suite**: `cd frontend ; npm test` (`vitest run`)
- **Frontend Production Build**: `cd frontend ; npm run build` (`vite build`)
- **Manual Browser Demo Walkthrough**:
  1. Register a Customer account (or use an existing seeded demo customer account with its local secret) and sign in at `/login`.
  2. Navigate to `/services` or Customer Dashboard **Find Services**, submit an electrical/plumbing request, inspect Model 1 classification + Model 4 advisory INR estimate, and select an eligible provider.
  3. Sign in as the assigned Provider -> accept the booking (unlocking exact customer street address) -> start -> complete -> sign back in as Customer -> leave a verified review.
  4. Post a Helper requirement under Customer **Book Helpers**, run **Evaluate Nearby Helpers (Model 3)**, apply as a verified Helper, accept & complete the assignment.

---

## 9. Remaining Future Enhancements

1. **Real-Time Socket.IO Chat & Push Delivery**: `conversations` and `messages` collections/schemas are prepared in `backend/app/schemas/` and `backend/app/db/indexes.py`; live WebSocket/REST messaging endpoints remain planned.
2. **Model 2 Workforce Recommendation Ranking**: Replace deterministic geo/workload sorting with trained collaborative/context ranking once verified marketplace interaction logs accumulate.
3. **Payment Gateway & Escrow Billing**: Monetary checkout and settlement are intentionally out of scope; Model 4 remains advisory-only.
