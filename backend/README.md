# Main Backend — FastAPI Foundation & Async MongoDB Connection

Core backend API for **Intelligent Hyperlocal Workforce Allocation and Service Recommendation System Using Machine Learning**.

> **Current Scope:** Foundation endpoints (`GET /`, `GET /health`), validated environment settings, asynchronous `pymongo.AsyncMongoClient` lifecycle management, and mocked pytest unit/integration coverage. Document schemas, CRUD, authentication, and ML orchestration will be added in subsequent steps.

---

## Architecture Layout

```text
backend/
├── app/
│   ├── api/routes/       # HTTP routers (delegates to services)
│   ├── schemas/          # Pydantic request/response contracts
│   ├── services/         # Application business logic
│   ├── repositories/     # Reserved for MongoDB repository modules
│   ├── db/
│   │   └── connection.py # AsyncMongoClient lifecycle manager & FastAPI dependencies
│   ├── core/
│   │   └── config.py     # Configuration & environment settings
│   └── main.py           # FastAPI app factory & lifespan management
├── tests/                # Backend pytest suite (mocked MongoDB coverage)
├── .env.example          # Placeholder environment configuration
└── requirements.txt      # Backend dependencies (including pymongo>=4.10.0)
```

---

## Installation

Using the existing repository `.venv` (Python `3.13+`):

```powershell
# From repository root
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
```

Optional environment file:

```powershell
Copy-Item backend\.env.example backend\.env
```

---

## MongoDB Configuration

Set these environment variables in `backend/.env` or your shell (never commit `.env` or real credentials):

- **Local MongoDB**:
  ```dotenv
  MONGODB_URI=mongodb://localhost:27017
  MONGODB_DATABASE=hyperlocal_workforce
  ```
- **MongoDB Atlas (`mongodb+srv://`)**:
  ```dotenv
  MONGODB_URI=mongodb+srv://<db_username>:<new_password>@<cluster-host>/?retryWrites=true&w=majority
  MONGODB_DATABASE=hyperlocal_workforce
  ```

---

## Run the FastAPI Backend

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8001 --reload
```

Endpoints available:
- `GET /` — API welcome metadata (`200 OK`)
- `GET /health` — Application and MongoDB ping health (`200 OK` when connected, `503 Service Unavailable` when unavailable)
- `GET /docs` — Interactive OpenAPI documentation

---

## Run Tests

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests -v
```
