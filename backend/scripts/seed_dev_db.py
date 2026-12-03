"""Idempotent development-only seed script for the Customer -> Service Provider demo.

Usage (from repository root):
    .\\.venv\\Scripts\\python.exe -m backend.scripts.seed_dev_db

Required environment variables (via OS env or backend/.env; never hardcoded):
    - DEMO_CUSTOMER_PASSWORD
    - DEMO_PROVIDER1_PASSWORD
    - DEMO_PROVIDER2_PASSWORD
    - DEMO_PROVIDER3_PASSWORD

Safety guarantees:
    - Refuses any environment other than ``app_env == "development"``.
    - Refuses any MongoDB database name other than ``hyperlocal_workforce``.
    - Uses ``$setOnInsert`` upserts with deterministic identifiers; never deletes or
      overwrites existing records, never alters indexes, and never prints secrets.
"""

from __future__ import annotations

import asyncio
import logging
import os
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from bson import ObjectId
from pymongo import AsyncMongoClient
from pymongo.errors import DuplicateKeyError, PyMongoError

# Allow direct execution (python backend/scripts/seed_dev_db.py) in addition to -m
REPO_ROOT = Path(__file__).resolve().parents[2]
if __package__ in {None, ""} and str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import (
    DEFAULT_ENV_FILE,
    Settings,
    load_settings,
    parse_env_file,
)
from backend.app.core.security import hash_password, verify_password
from backend.app.db.connection import MongoDatabaseManager, redact_mongodb_uri
from backend.app.repositories.base import utc_now
from backend.app.repositories.user_repository import UserCreateRecord
from backend.app.schemas.service_category import (
    ServiceCategoryCreateRequest,
    ServiceCategoryResponse,
)
from backend.app.schemas.service_provider_profile import (
    ServiceProviderProfileCreateRequest,
    ServiceProviderProfileResponse,
)
from backend.app.schemas.service_request import (
    ServiceRequestCreateRequest,
    ServiceRequestResponse,
)
from backend.app.schemas.user import UserResponse

logger = logging.getLogger(__name__)

ALLOWED_DEV_APP_ENV = "development"
ALLOWED_DEV_DATABASE_NAME = "hyperlocal_workforce"

REQUIRED_PASSWORD_ENV_VARS: tuple[str, str, str, str] = (
    "DEMO_CUSTOMER_PASSWORD",
    "DEMO_PROVIDER1_PASSWORD",
    "DEMO_PROVIDER2_PASSWORD",
    "DEMO_PROVIDER3_PASSWORD",
)

# Stable deterministic ObjectIds for Customer -> Service Provider demo records
DEMO_CUSTOMER_USER_ID = ObjectId("67502a000000000000000101")
DEMO_PROVIDER1_USER_ID = ObjectId("67502a000000000000000102")
DEMO_PROVIDER2_USER_ID = ObjectId("67502a000000000000000103")
DEMO_PROVIDER3_USER_ID = ObjectId("67502a000000000000000104")

DEMO_PROVIDER1_PROFILE_ID = ObjectId("67502b000000000000000201")
DEMO_PROVIDER2_PROFILE_ID = ObjectId("67502b000000000000000202")
DEMO_PROVIDER3_PROFILE_ID = ObjectId("67502b000000000000000203")

DEMO_CATEGORY_IDS: dict[str, ObjectId] = {
    "electrician": ObjectId("67502d000000000000000401"),
    "plumber": ObjectId("67502d000000000000000402"),
    "carpenter": ObjectId("67502d000000000000000403"),
    "painter": ObjectId("67502d000000000000000404"),
    "ac_technician": ObjectId("67502d000000000000000405"),
    "cleaning_service": ObjectId("67502d000000000000000406"),
}

DEMO_REQUEST_1_ID = ObjectId("67502e000000000000000501")
DEMO_REQUEST_2_ID = ObjectId("67502e000000000000000502")
DEMO_REQUEST_3_ID = ObjectId("67502e000000000000000503")

DEMO_CUSTOMER_EMAIL = "ananya.customer@demo.hyperlocal.invalid"
DEMO_PROVIDER1_EMAIL = "karthik.provider@demo.hyperlocal.invalid"
DEMO_PROVIDER2_EMAIL = "meenakshi.provider@demo.hyperlocal.invalid"
DEMO_PROVIDER3_EMAIL = "arun.provider@demo.hyperlocal.invalid"


class SeedError(RuntimeError):
    """Base error raised for development seed guard, configuration, or validation failures."""


class SeedEnvironmentError(SeedError):
    """Raised when environment or target database guards forbid seeding."""


class SeedConfigurationError(SeedError):
    """Raised when required demo password environment variables are missing or blank."""


class SeedDuplicateKeyError(SeedError):
    """Raised when a MongoDB unique constraint conflicts during seeding."""

    def __init__(
        self,
        message: str,
        *,
        collection_name: str,
        duplicate_fields: tuple[str, ...] = (),
    ) -> None:
        super().__init__(message)
        self.collection_name = collection_name
        self.duplicate_fields = duplicate_fields


class SeedDatabaseError(SeedError):
    """Raised when database connectivity or PyMongo operations fail unexpectedly."""


class SeedValidationError(SeedError):
    """Raised when persisted records fail Pydantic, referential, or password validation."""


@dataclass(frozen=True)
class DemoSeedPasswords:
    """In-memory holder for demo account plaintext passwords (never serialized or logged)."""

    customer_password: str
    provider1_password: str
    provider2_password: str
    provider3_password: str

    def __repr__(self) -> str:
        return "DemoSeedPasswords(customer=***, provider1=***, provider2=***, provider3=***)"


@dataclass(frozen=True)
class CollectionSeedCounts:
    """Per-collection counts recorded during a seed run."""

    inserted: int
    existing: int
    total_documents: int


@dataclass(frozen=True)
class DevSeedResult:
    """Complete summary returned after development database seeding and validation."""

    database_name: str
    counts_by_collection: dict[str, CollectionSeedCounts]
    total_inserted: int
    total_existing: int
    validated_categories: int
    validated_users: int
    validated_provider_profiles: int
    validated_service_requests: int


_PROVIDER_CATEGORY_DEFINITIONS: tuple[dict[str, Any], ...] = (
    {
        "canonical_key": "electrician",
        "display_name": "Electrician",
        "worker_type": "service_provider",
        "description": (
            "Residential and commercial electrical wiring, lighting, switches, sockets, "
            "fans, power backup/inverter circuits, circuit breakers, and non-HVAC household "
            "electrical fixture repairs or installations."
        ),
        "supported_workflows": ["customer_to_provider"],
        "model1_label": "Electrician",
        "model3_task_skill": None,
        "model4_category": "Electrician",
        "model4_supported_workflows": ["customer_to_provider"],
        "esco_reference": {
            "occupations": [
                "electrician",
                "building electrician",
                "domestic electrician",
                "event electrician",
                "household appliances repair technician",
                "cable jointer",
            ],
            "skill_groups": ["S8.8", "S8.8.1", "S8.8.2", "S6.5.3", "S2.8.1"],
        },
        "is_active": True,
    },
    {
        "canonical_key": "plumber",
        "display_name": "Plumber",
        "worker_type": "service_provider",
        "description": (
            "Water supply pipelines, bathroom and kitchen taps, sinks, toilets, flush tanks, "
            "drainage and sewer lines, water pumps/pipes, overhead tanks, and "
            "seepage/leakage repair."
        ),
        "supported_workflows": ["customer_to_provider"],
        "model1_label": "Plumber",
        "model3_task_skill": None,
        "model4_category": "Plumber",
        "model4_supported_workflows": ["customer_to_provider"],
        "esco_reference": {
            "occupations": [
                "plumber",
                "bathroom fitter",
                "drain technician",
                "pipeline maintenance worker",
                "septic tank servicer",
                "water network operative",
            ],
            "skill_groups": ["S7.2.2"],
        },
        "is_active": True,
    },
    {
        "canonical_key": "carpenter",
        "display_name": "Carpenter",
        "worker_type": "service_provider",
        "description": (
            "Woodwork, structural furniture repair, door and window fitting/locks/hinges, "
            "modular cupboard/cabinet installation, and flat-pack or custom furniture assembly."
        ),
        "supported_workflows": ["customer_to_provider"],
        "model1_label": "Carpenter",
        "model3_task_skill": None,
        "model4_category": "Carpenter",
        "model4_supported_workflows": ["customer_to_provider"],
        "esco_reference": {
            "occupations": [
                "carpenter",
                "door installer",
                "kitchen unit installer",
                "staircase installer",
                "window installer",
                "cabinet maker",
                "furniture finisher",
                "furniture restorer",
            ],
            "skill_groups": ["S7.1.2", "S7.1.7", "S6.7.0", "S6.7.4"],
        },
        "is_active": True,
    },
    {
        "canonical_key": "painter",
        "display_name": "Painter",
        "worker_type": "service_provider",
        "description": (
            "Interior and exterior wall/ceiling painting, repainting, primer and wall putty "
            "application, waterproofing paint coats, textured finishes, and protective "
            "wood/metal surface painting."
        ),
        "supported_workflows": ["customer_to_provider"],
        "model1_label": "Painter",
        "model3_task_skill": None,
        "model4_category": "Painter",
        "model4_supported_workflows": ["customer_to_provider"],
        "esco_reference": {
            "occupations": [
                "construction painter",
                "paperhanger",
                "lacquer spray gun operator",
                "surface treatment operator",
            ],
            "skill_groups": ["S7.3", "S7.3.0", "S7.3.1", "S7.3.2", "S7.3.3", "S7.3.4"],
        },
        "is_active": True,
    },
    {
        "canonical_key": "ac_technician",
        "display_name": "AC Technician",
        "worker_type": "service_provider",
        "description": (
            "Installation, uninstallation, servicing, cooling diagnostics, refrigerant gas "
            "refilling, leak repair, and mechanical/electrical unit repair for split, window, "
            "and commercial AC systems."
        ),
        "supported_workflows": ["customer_to_provider"],
        "model1_label": "AC Technician",
        "model3_task_skill": None,
        "model4_category": "AC Technician",
        "model4_supported_workflows": ["customer_to_provider"],
        "esco_reference": {
            "occupations": [
                "heating and ventilation service installer",
                "refrigeration air condition and heat pump technician",
                "heating, ventilation, air conditioning and refrigeration engineering technician",
                "heating, ventilation, air conditioning engineer",
            ],
            "skill_groups": ["S7.2.1", "S7.2.3"],
        },
        "is_active": True,
    },
    {
        "canonical_key": "cleaning_service",
        "display_name": "Cleaning Service",
        "worker_type": "service_provider",
        "description": (
            "Residential and commercial cleaning, deep cleaning, sanitization, "
            "stain/grease removal, and surface washing for rooms, kitchens, bathrooms, "
            "sofas, carpets, and windows."
        ),
        "supported_workflows": ["customer_to_provider"],
        "model1_label": "Cleaning",
        "model3_task_skill": None,
        "model4_category": "Cleaning Service",
        "model4_supported_workflows": ["customer_to_provider"],
        "esco_reference": {
            "occupations": [
                "domestic cleaner",
                "building cleaner",
                "furniture cleaner",
                "room attendant",
                "toilet attendant",
                "housekeeping supervisor",
            ],
            "skill_groups": ["S6.11", "S6.11.0", "S6.11.1", "S6.11.2", "S6.11.3"],
        },
        "is_active": True,
    },
)


def _standard_weekly_schedule() -> list[dict[str, Any]]:
    slots: list[dict[str, Any]] = [
        {"day_of_week": day, "start_time": "08:00", "end_time": "20:00", "is_off": False}
        for day in range(1, 6)
    ]
    slots.append({"day_of_week": 6, "start_time": "09:00", "end_time": "17:00", "is_off": False})
    slots.append({"day_of_week": 0, "start_time": "09:00", "end_time": "17:00", "is_off": True})
    return slots


def validate_seed_environment(settings: Settings) -> None:
    """Enforce development-only seeding guard on APP_ENV and MONGODB_DATABASE."""
    if settings.app_env != ALLOWED_DEV_APP_ENV:
        raise SeedEnvironmentError(
            f"Refusing to run development database seed when app_env='{settings.app_env}'. "
            f"Only app_env='{ALLOWED_DEV_APP_ENV}' is allowed."
        )
    if settings.mongodb_database != ALLOWED_DEV_DATABASE_NAME:
        raise SeedEnvironmentError(
            f"Refusing to seed database '{settings.mongodb_database}'. "
            f"Development seeding only targets '{ALLOWED_DEV_DATABASE_NAME}'."
        )


def load_demo_passwords_from_env(
    *,
    env_file: Path | None = DEFAULT_ENV_FILE,
    environ: Mapping[str, str] | None = None,
) -> DemoSeedPasswords:
    """Read required demo passwords from environment variables or optional .env file."""
    file_values = parse_env_file(env_file) if env_file is not None else {}
    env_source = os.environ if environ is None else environ
    merged: dict[str, str] = {**file_values, **dict(env_source)}

    missing: list[str] = []
    resolved: dict[str, str] = {}
    for var_name in REQUIRED_PASSWORD_ENV_VARS:
        raw_value = merged.get(var_name)
        if raw_value is None or not raw_value.strip():
            missing.append(var_name)
        else:
            resolved[var_name] = raw_value

    if missing:
        raise SeedConfigurationError(
            "Missing or empty required demo password environment variable(s): "
            f"{', '.join(missing)}. Set non-empty values before seeding."
        )

    return DemoSeedPasswords(
        customer_password=resolved["DEMO_CUSTOMER_PASSWORD"],
        provider1_password=resolved["DEMO_PROVIDER1_PASSWORD"],
        provider2_password=resolved["DEMO_PROVIDER2_PASSWORD"],
        provider3_password=resolved["DEMO_PROVIDER3_PASSWORD"],
    )


def _extract_duplicate_fields(exc: DuplicateKeyError) -> tuple[str, ...]:
    details = getattr(exc, "details", None)
    if isinstance(details, Mapping):
        key_pattern = details.get("keyPattern")
        if isinstance(key_pattern, Mapping):
            return tuple(str(field) for field in key_pattern)
    return ()


async def _upsert_set_on_insert(
    collection: Any,
    *,
    collection_name: str,
    filter_query: Mapping[str, Any],
    document: Mapping[str, Any],
    stable_label: str,
) -> bool:
    """Insert a document only if absent using ``$setOnInsert``, returning True if inserted."""
    try:
        result = await collection.update_one(
            dict(filter_query),
            {"$setOnInsert": dict(document)},
            upsert=True,
        )
    except DuplicateKeyError as exc:
        dup_fields = _extract_duplicate_fields(exc)
        fields_desc = f" ({', '.join(dup_fields)})" if dup_fields else ""
        logger.error(
            "Duplicate key conflict while seeding '%s' for %s%s.",
            collection_name,
            stable_label,
            fields_desc,
        )
        raise SeedDuplicateKeyError(
            f"Duplicate key conflict while seeding '{collection_name}' for '{stable_label}'{fields_desc}.",
            collection_name=collection_name,
            duplicate_fields=dup_fields,
        ) from exc
    except PyMongoError as exc:
        logger.error(
            "MongoDB error while seeding '%s' for %s (%s).",
            collection_name,
            stable_label,
            type(exc).__name__,
        )
        raise SeedDatabaseError(
            f"Failed to seed '{collection_name}' for '{stable_label}' ({type(exc).__name__})."
        ) from exc

    return getattr(result, "upserted_id", None) is not None


def _build_category_documents(seed_time: datetime) -> list[dict[str, Any]]:
    docs: list[dict[str, Any]] = []
    for raw in _PROVIDER_CATEGORY_DEFINITIONS:
        validated = ServiceCategoryCreateRequest(**raw)
        doc: dict[str, Any] = {
            "_id": DEMO_CATEGORY_IDS[validated.canonical_key],
            **validated.model_dump(),
            "created_at": seed_time,
            "updated_at": seed_time,
        }
        ServiceCategoryResponse.model_validate(doc)
        docs.append(doc)
    return docs


def _build_user_documents(
    passwords: DemoSeedPasswords,
    seed_time: datetime,
) -> list[tuple[dict[str, Any], str]]:
    user_specs: tuple[tuple[ObjectId, dict[str, Any], str], ...] = (
        (
            DEMO_CUSTOMER_USER_ID,
            {
                "role": "customer",
                "full_name": "Ananya Krishnan",
                "email": DEMO_CUSTOMER_EMAIL,
                "phone": "+919800001001",
                "default_location": {
                    "type": "Point",
                    "coordinates": (80.2496, 13.0102),
                    "city": "Chennai",
                    "locality": "Guindy",
                    "postal_code": "600032",
                },
                "email_verified": True,
                "phone_verified": True,
                "profile_completed": True,
            },
            passwords.customer_password,
        ),
        (
            DEMO_PROVIDER1_USER_ID,
            {
                "role": "provider",
                "full_name": "Karthik Subramanian",
                "email": DEMO_PROVIDER1_EMAIL,
                "phone": "+919800001002",
                "default_location": {
                    "type": "Point",
                    "coordinates": (80.2565, 13.0067),
                    "city": "Chennai",
                    "locality": "Adyar",
                    "postal_code": "600020",
                },
                "email_verified": True,
                "phone_verified": True,
                "profile_completed": True,
            },
            passwords.provider1_password,
        ),
        (
            DEMO_PROVIDER2_USER_ID,
            {
                "role": "provider",
                "full_name": "Meenakshi Sundaram",
                "email": DEMO_PROVIDER2_EMAIL,
                "phone": "+919800001003",
                "default_location": {
                    "type": "Point",
                    "coordinates": (80.2206, 13.0358),
                    "city": "Chennai",
                    "locality": "T. Nagar",
                    "postal_code": "600017",
                },
                "email_verified": True,
                "phone_verified": True,
                "profile_completed": True,
            },
            passwords.provider2_password,
        ),
        (
            DEMO_PROVIDER3_USER_ID,
            {
                "role": "provider",
                "full_name": "Arun Kumar",
                "email": DEMO_PROVIDER3_EMAIL,
                "phone": "+919800001004",
                "default_location": {
                    "type": "Point",
                    "coordinates": (80.2209, 12.9784),
                    "city": "Chennai",
                    "locality": "Velachery",
                    "postal_code": "600042",
                },
                "email_verified": True,
                "phone_verified": True,
                "profile_completed": True,
            },
            passwords.provider3_password,
        ),
    )

    built: list[tuple[dict[str, Any], str]] = []
    for user_id, base_fields, plain_password in user_specs:
        hashed = hash_password(plain_password)
        record = UserCreateRecord(**base_fields, password_hash=hashed)
        default_location_doc: dict[str, Any] | None = None
        if record.default_location is not None:
            dumped_loc = record.default_location.model_dump()
            dumped_loc["coordinates"] = list(dumped_loc["coordinates"])
            default_location_doc = dumped_loc

        doc: dict[str, Any] = {
            "_id": user_id,
            "role": record.role,
            "full_name": record.full_name,
            "email": record.email,
            "phone": record.phone,
            "password_hash": record.password_hash,
            "email_verified": record.email_verified,
            "phone_verified": record.phone_verified,
            "account_status": "active",
            "default_location": default_location_doc,
            "profile_completed": bool(record.profile_completed),
            "last_login_at": None,
            "deleted_at": None,
            "created_at": seed_time,
            "updated_at": seed_time,
        }
        UserResponse.model_validate({k: v for k, v in doc.items() if k != "password_hash"})
        built.append((doc, plain_password))
    return built


def _build_provider_profile_documents(
    *,
    provider1_user_id: ObjectId,
    provider2_user_id: ObjectId,
    provider3_user_id: ObjectId,
    seed_time: datetime,
) -> list[dict[str, Any]]:
    schedule = _standard_weekly_schedule()
    profile_specs: tuple[tuple[ObjectId, ObjectId, dict[str, Any], dict[str, Any]], ...] = (
        (
            DEMO_PROVIDER1_PROFILE_ID,
            provider1_user_id,
            {
                "primary_category_key": "electrician",
                "category_keys": ["electrician", "ac_technician"],
                "skills": [
                    "MCB fault diagnostics",
                    "Ceiling fan installation",
                    "Internal house wiring",
                    "Split AC electrical check",
                ],
                "bio": (
                    "Fictional demo residential electrician and AC electrical specialist "
                    "serving South Chennai neighborhoods."
                ),
                "experience_years": 6.5,
                "location": {"type": "Point", "coordinates": (80.2565, 13.0067)},
                "city": "Chennai",
                "locality": "Adyar",
                "location_zone": "Urban",
                "service_radius_km": 15.0,
                "is_available": True,
                "weekly_schedule": schedule,
                "max_active_workload": 3,
            },
            {},
        ),
        (
            DEMO_PROVIDER2_PROFILE_ID,
            provider2_user_id,
            {
                "primary_category_key": "plumber",
                "category_keys": ["plumber", "cleaning_service"],
                "skills": [
                    "Pipe leak repair",
                    "Blocked drain clearing",
                    "Bathroom fitting installation",
                    "Deep kitchen cleaning",
                ],
                "bio": (
                    "Fictional demo plumbing and residential deep cleaning specialist "
                    "serving Central and South Chennai."
                ),
                "experience_years": 4.0,
                "location": {"type": "Point", "coordinates": (80.2206, 13.0358)},
                "city": "Chennai",
                "locality": "T. Nagar",
                "location_zone": "Urban",
                "service_radius_km": 18.0,
                "is_available": True,
                "weekly_schedule": schedule,
                "max_active_workload": 3,
            },
            {},
        ),
        (
            DEMO_PROVIDER3_PROFILE_ID,
            provider3_user_id,
            {
                "primary_category_key": "electrician",
                "category_keys": ["electrician"],
                "skills": [
                    "Electrician",
                    "MCB & breaker panel repair",
                    "Residential house wiring",
                    "Inverter & UPS setup",
                ],
                "bio": (
                    "Fictional demo residential electrician serving South Chennai "
                    "(synthetic demo rating metric only; not backed by customer reviews)."
                ),
                "experience_years": 8.0,
                "location": {"type": "Point", "coordinates": (80.2209, 12.9784)},
                "city": "Chennai",
                "locality": "Velachery",
                "location_zone": "Urban",
                "service_radius_km": 15.0,
                "is_available": True,
                "weekly_schedule": schedule,
                "max_active_workload": 4,
            },
            {
                # Sample demo metrics supported by WorkerProfileResponseBase (no reviews docs created)
                "completed_jobs_count": 12,
                "rating_average": 4.6,
                "rating_count": 8,
                "completion_rate": 1.0,
                "avg_response_time_minutes": 9.5,
                "reliability_score": 0.94,
            },
        ),
    )

    docs: list[dict[str, Any]] = []
    for profile_id, user_oid, payload_data, demo_metrics in profile_specs:
        create_req = ServiceProviderProfileCreateRequest(**payload_data)
        dumped = create_req.model_dump()
        dumped["location"]["coordinates"] = list(dumped["location"]["coordinates"])
        doc: dict[str, Any] = {
            "_id": profile_id,
            "user_id": user_oid,
            **dumped,
            "verification_status": "verified",
            "current_workload": 0,
            "completed_jobs_count": demo_metrics.get("completed_jobs_count", 0),
            "cancelled_jobs_count": 0,
            "rating_average": demo_metrics.get("rating_average"),
            "rating_count": demo_metrics.get("rating_count", 0),
            "completion_rate": demo_metrics.get("completion_rate"),
            "cancellation_rate": 0.0,
            "avg_response_time_minutes": demo_metrics.get("avg_response_time_minutes"),
            "reliability_score": demo_metrics.get("reliability_score"),
            "is_deleted": False,
            "created_at": seed_time,
            "updated_at": seed_time,
        }
        ServiceProviderProfileResponse.model_validate(doc)
        docs.append(doc)
    return docs


def _build_service_request_documents(
    *,
    customer_user_id: ObjectId,
    seed_time: datetime,
) -> list[dict[str, Any]]:
    request_specs: tuple[tuple[ObjectId, dict[str, Any]], ...] = (
        (
            DEMO_REQUEST_1_ID,
            {
                "workflow_type": "customer_to_provider",
                "request_text": (
                    "Main MCB keeps tripping whenever the kitchen switchboard is turned on."
                ),
                "canonical_category_key": "electrician",
                "selected_service_category": "Electrician",
                "task_complexity": "Medium",
                "expected_duration_hours": 2.0,
                "number_of_workers": 1,
                "urgency": "Urgent",
                "material_required": True,
                "location": {"type": "Point", "coordinates": (80.2496, 13.0102)},
                "address": {
                    "city": "Chennai",
                    "locality": "Guindy",
                    "postal_code": "600032",
                    "street_line": "14 Demo Cross Street",
                    "location_zone": "Urban",
                },
                "scheduled_start": seed_time + timedelta(days=1, hours=2),
                "scheduled_end": seed_time + timedelta(days=1, hours=4),
            },
        ),
        (
            DEMO_REQUEST_2_ID,
            {
                "workflow_type": "customer_to_provider",
                "request_text": (
                    "Water is dripping continuously under the kitchen sink trap and the shutoff "
                    "valve needs replacement."
                ),
                "canonical_category_key": "plumber",
                "selected_service_category": "Plumber",
                "task_complexity": "Low",
                "expected_duration_hours": 1.5,
                "number_of_workers": 1,
                "urgency": "Normal",
                "material_required": True,
                "location": {"type": "Point", "coordinates": (80.2496, 13.0102)},
                "address": {
                    "city": "Chennai",
                    "locality": "Guindy",
                    "postal_code": "600032",
                    "street_line": "14 Demo Cross Street",
                    "location_zone": "Urban",
                },
                "scheduled_start": seed_time + timedelta(days=2, hours=1),
                "scheduled_end": seed_time + timedelta(days=2, hours=2, minutes=30),
            },
        ),
        (
            DEMO_REQUEST_3_ID,
            {
                "workflow_type": "customer_to_provider",
                "request_text": (
                    "Need residential deep cleaning for two bathrooms and kitchen cooking "
                    "grease removal before weekend guests arrive."
                ),
                "canonical_category_key": "cleaning_service",
                "selected_service_category": "Cleaning Service",
                "task_complexity": "High",
                "expected_duration_hours": 3.5,
                "number_of_workers": 1,
                "urgency": "Normal",
                "material_required": False,
                "location": {"type": "Point", "coordinates": (80.2337, 13.0418)},
                "address": {
                    "city": "Chennai",
                    "locality": "T. Nagar",
                    "postal_code": "600017",
                    "street_line": "28 Sample Avenue",
                    "location_zone": "Urban",
                },
                "scheduled_start": seed_time + timedelta(days=3, hours=3),
                "scheduled_end": seed_time + timedelta(days=3, hours=6, minutes=30),
            },
        ),
    )

    docs: list[dict[str, Any]] = []
    for request_id, payload_data in request_specs:
        create_req = ServiceRequestCreateRequest(**payload_data)
        dumped = create_req.model_dump()
        dumped["location"]["coordinates"] = list(dumped["location"]["coordinates"])
        doc: dict[str, Any] = {
            "_id": request_id,
            "requester_id": customer_user_id,
            **dumped,
            "ml_classification": None,
            "status": "open",
            "price_range_estimate": None,
            "selected_booking_id": None,
            "linked_helper_requirement_id": None,
            "is_deleted": False,
            "created_at": seed_time,
            "updated_at": seed_time,
        }
        ServiceRequestResponse.model_validate(doc)
        docs.append(doc)
    return docs


def _validate_persisted_user(
    user_doc: dict[str, Any] | None,
    *,
    expected_email: str,
    plain_password: str,
) -> UserResponse:
    if user_doc is None:
        raise SeedValidationError(f"Seeded user '{expected_email}' missing after upsert.")

    stored_hash = user_doc.get("password_hash")
    if not isinstance(stored_hash, str) or not stored_hash.startswith("$argon2id$"):
        raise SeedValidationError(
            f"User '{expected_email}' does not hold a valid Argon2id password hash."
        )
    if stored_hash == plain_password or "password" in user_doc:
        raise SeedValidationError(
            f"User '{expected_email}' contains disallowed plaintext password fields."
        )
    if not verify_password(plain_password, stored_hash):
        raise SeedValidationError(
            f"Argon2id password verification failed for seeded user '{expected_email}'."
        )

    sanitized = {k: v for k, v in user_doc.items() if k not in {"password_hash", "password"}}
    validated = UserResponse.model_validate(sanitized)
    if validated.email != expected_email:
        raise SeedValidationError(
            f"User email mismatch: expected '{expected_email}', got '{validated.email}'."
        )
    return validated


async def _validate_seeded_records(
    database: Any,
    *,
    expected_category_keys: list[str],
    expected_users: list[tuple[str, str]],
    expected_provider_user_ids: list[ObjectId],
    expected_customer_user_id: ObjectId,
    expected_request_ids: list[ObjectId],
) -> tuple[int, int, int, int]:
    """Validate all persisted demo documents against Pydantic schemas, refs, and passwords."""
    categories_col = database["service_categories"]
    users_col = database["users"]
    profiles_col = database["service_provider_profiles"]
    requests_col = database["service_requests"]

    # 1. Categories
    category_map: dict[str, ServiceCategoryResponse] = {}
    for key in expected_category_keys:
        cat_doc = await categories_col.find_one({"canonical_key": key})
        if cat_doc is None:
            raise SeedValidationError(f"Seeded category '{key}' missing after upsert.")
        validated_cat = ServiceCategoryResponse.model_validate(cat_doc)
        if not validated_cat.is_active:
            raise SeedValidationError(f"Seeded category '{key}' is not active.")
        category_map[key] = validated_cat

    # 2. Users + Argon2id password verification
    users_by_id: dict[str, UserResponse] = {}
    for email, plain_password in expected_users:
        user_doc = await users_col.find_one({"email": email})
        validated_user = _validate_persisted_user(
            user_doc,
            expected_email=email,
            plain_password=plain_password,
        )
        users_by_id[validated_user.id] = validated_user

    # 3. Service provider profiles
    validated_profiles = 0
    for provider_uid in expected_provider_user_ids:
        profile_doc = await profiles_col.find_one({"user_id": provider_uid})
        if profile_doc is None:
            raise SeedValidationError(
                f"Seeded service provider profile for user_id '{provider_uid}' missing after upsert."
            )
        profile = ServiceProviderProfileResponse.model_validate(profile_doc)
        linked_user = users_by_id.get(profile.user_id)
        if linked_user is None or linked_user.role != "provider":
            raise SeedValidationError(
                f"Provider profile '{profile.id}' references missing or non-provider user '{profile.user_id}'."
            )
        for cat_key in profile.category_keys:
            cat = category_map.get(cat_key)
            if cat is None or cat.worker_type != "service_provider":
                raise SeedValidationError(
                    f"Provider profile '{profile.id}' references invalid trade category '{cat_key}'."
                )
        validated_profiles += 1

    # 4. Customer -> Provider service requests
    validated_requests = 0
    customer_str = str(expected_customer_user_id)
    customer_user = users_by_id.get(customer_str)
    if customer_user is None or customer_user.role != "customer":
        raise SeedValidationError("Seeded customer account missing or has unexpected role.")

    for req_oid in expected_request_ids:
        req_doc = await requests_col.find_one({"_id": req_oid})
        if req_doc is None:
            raise SeedValidationError(
                f"Seeded service request '{req_oid}' missing after upsert."
            )
        req = ServiceRequestResponse.model_validate(req_doc)
        if req.workflow_type != "customer_to_provider":
            raise SeedValidationError(
                f"Seeded service request '{req.id}' has unexpected workflow_type '{req.workflow_type}'."
            )
        if req.requester_id != customer_str:
            raise SeedValidationError(
                f"Seeded service request '{req.id}' references unexpected requester '{req.requester_id}'."
            )
        req_cat = category_map.get(req.canonical_category_key or "")
        if req_cat is None or "customer_to_provider" not in req_cat.supported_workflows:
            raise SeedValidationError(
                f"Seeded service request '{req.id}' references unsupported category '{req.canonical_category_key}'."
            )
        validated_requests += 1

    return len(category_map), len(users_by_id), validated_profiles, validated_requests


async def seed_dev_database(
    database: Any,
    passwords: DemoSeedPasswords,
    *,
    seed_time: datetime | None = None,
) -> DevSeedResult:
    """Idempotently seed demo records into the ``hyperlocal_workforce`` dev database."""
    if database is None:
        raise SeedDatabaseError("MongoDB database handle cannot be None.")

    db_name = getattr(database, "name", None)
    if db_name != ALLOWED_DEV_DATABASE_NAME:
        raise SeedEnvironmentError(
            f"Refusing to seed database '{db_name}'. "
            f"Development seeding only targets '{ALLOWED_DEV_DATABASE_NAME}'."
        )

    effective_time = seed_time or utc_now()

    # 1. Service categories (customer_to_provider catalog)
    category_docs = _build_category_documents(effective_time)
    categories_col = database["service_categories"]
    cat_inserted = 0
    cat_existing = 0
    for cat_doc in category_docs:
        inserted = await _upsert_set_on_insert(
            categories_col,
            collection_name="service_categories",
            filter_query={"canonical_key": cat_doc["canonical_key"]},
            document=cat_doc,
            stable_label=str(cat_doc["canonical_key"]),
        )
        if inserted:
            cat_inserted += 1
        else:
            cat_existing += 1

    # 2. Users (1 customer + 3 service providers)
    user_entries = _build_user_documents(passwords, effective_time)
    users_col = database["users"]
    user_inserted = 0
    user_existing = 0
    persisted_user_ids_by_email: dict[str, ObjectId] = {}
    for user_doc, _ in user_entries:
        email = str(user_doc["email"])
        inserted = await _upsert_set_on_insert(
            users_col,
            collection_name="users",
            filter_query={"email": email},
            document=user_doc,
            stable_label=email,
        )
        if inserted:
            user_inserted += 1
        else:
            user_existing += 1

        persisted = await users_col.find_one({"email": email}, projection={"_id": 1})
        if persisted is None or "_id" not in persisted:
            raise SeedValidationError(
                f"Failed to retrieve persisted user identifier for '{email}'."
            )
        persisted_user_ids_by_email[email] = persisted["_id"]

    customer_oid = persisted_user_ids_by_email[DEMO_CUSTOMER_EMAIL]
    provider1_oid = persisted_user_ids_by_email[DEMO_PROVIDER1_EMAIL]
    provider2_oid = persisted_user_ids_by_email[DEMO_PROVIDER2_EMAIL]
    provider3_oid = persisted_user_ids_by_email[DEMO_PROVIDER3_EMAIL]

    # 3. Service provider profiles (1:1 linked to persisted provider users)
    profile_docs = _build_provider_profile_documents(
        provider1_user_id=provider1_oid,
        provider2_user_id=provider2_oid,
        provider3_user_id=provider3_oid,
        seed_time=effective_time,
    )
    profiles_col = database["service_provider_profiles"]
    profile_inserted = 0
    profile_existing = 0
    for profile_doc in profile_docs:
        inserted = await _upsert_set_on_insert(
            profiles_col,
            collection_name="service_provider_profiles",
            filter_query={"user_id": profile_doc["user_id"]},
            document=profile_doc,
            stable_label=f"user_id={profile_doc['user_id']}",
        )
        if inserted:
            profile_inserted += 1
        else:
            profile_existing += 1

    # 4. Customer -> Provider service requests
    request_docs = _build_service_request_documents(
        customer_user_id=customer_oid,
        seed_time=effective_time,
    )
    requests_col = database["service_requests"]
    req_inserted = 0
    req_existing = 0
    for req_doc in request_docs:
        inserted = await _upsert_set_on_insert(
            requests_col,
            collection_name="service_requests",
            filter_query={"_id": req_doc["_id"]},
            document=req_doc,
            stable_label=str(req_doc["_id"]),
        )
        if inserted:
            req_inserted += 1
        else:
            req_existing += 1

    # 5. Post-seed validation across schemas, references, passwords, and counts
    val_cats, val_users, val_profiles, val_requests = await _validate_seeded_records(
        database,
        expected_category_keys=[str(d["canonical_key"]) for d in category_docs],
        expected_users=[(str(d["email"]), pw) for d, pw in user_entries],
        expected_provider_user_ids=[provider1_oid, provider2_oid, provider3_oid],
        expected_customer_user_id=customer_oid,
        expected_request_ids=[d["_id"] for d in request_docs],
    )

    counts_by_collection = {
        "service_categories": CollectionSeedCounts(
            inserted=cat_inserted,
            existing=cat_existing,
            total_documents=int(await categories_col.count_documents({})),
        ),
        "users": CollectionSeedCounts(
            inserted=user_inserted,
            existing=user_existing,
            total_documents=int(await users_col.count_documents({})),
        ),
        "service_provider_profiles": CollectionSeedCounts(
            inserted=profile_inserted,
            existing=profile_existing,
            total_documents=int(await profiles_col.count_documents({})),
        ),
        "service_requests": CollectionSeedCounts(
            inserted=req_inserted,
            existing=req_existing,
            total_documents=int(await requests_col.count_documents({})),
        ),
    }
    total_inserted = sum(c.inserted for c in counts_by_collection.values())
    total_existing = sum(c.existing for c in counts_by_collection.values())

    return DevSeedResult(
        database_name=ALLOWED_DEV_DATABASE_NAME,
        counts_by_collection=counts_by_collection,
        total_inserted=total_inserted,
        total_existing=total_existing,
        validated_categories=val_cats,
        validated_users=val_users,
        validated_provider_profiles=val_profiles,
        validated_service_requests=val_requests,
    )


async def seed_configured_dev_database(
    settings: Settings | None = None,
    *,
    env_file: Path | None = DEFAULT_ENV_FILE,
    environ: Mapping[str, str] | None = None,
    client_factory: Callable[..., Any] = AsyncMongoClient,
) -> DevSeedResult:
    """Validate safety guards and password env vars, connect, and seed dev MongoDB."""
    resolved_settings = settings or load_settings(env_file=env_file, environ=environ)
    validate_seed_environment(resolved_settings)
    passwords = load_demo_passwords_from_env(env_file=env_file, environ=environ)

    manager = MongoDatabaseManager(
        uri=resolved_settings.mongodb_uri,
        database_name=resolved_settings.mongodb_database,
        server_selection_timeout_ms=resolved_settings.mongodb_server_selection_timeout_ms,
        client_factory=client_factory,
    )
    safe_uri = redact_mongodb_uri(resolved_settings.mongodb_uri)
    try:
        connected = await manager.connect()
        if not connected:
            raise SeedDatabaseError(
                f"Unable to connect to MongoDB database '{resolved_settings.mongodb_database}' ({safe_uri})."
            )
        return await seed_dev_database(manager.database, passwords)
    finally:
        await manager.close()


def _format_summary(result: DevSeedResult) -> str:
    header = (
        f"Development seed completed on database '{result.database_name}' "
        f"(inserted={result.total_inserted}, existing={result.total_existing})."
    )
    lines = [header]
    for collection_name, counts in result.counts_by_collection.items():
        lines.append(
            f"  - {collection_name}: inserted={counts.inserted}, "
            f"existing={counts.existing}, total_documents={counts.total_documents}"
        )
    lines.append(
        "Validated records: "
        f"categories={result.validated_categories}, "
        f"users={result.validated_users}, "
        f"service_provider_profiles={result.validated_provider_profiles}, "
        f"service_requests={result.validated_service_requests}"
    )
    return "\n".join(lines)


def main() -> int:
    """CLI entrypoint for development database seeding."""
    try:
        result = asyncio.run(seed_configured_dev_database())
    except SeedError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(_format_summary(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
