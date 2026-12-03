"""Isolated unit tests for the Task 9 development database seeding script.

All tests execute against an isolated in-memory async MongoDB simulator without
modifying production databases, live Atlas data, or `.env` files.
"""

from __future__ import annotations

import asyncio
import copy
import logging
import math
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from bson import ObjectId
from pymongo.errors import DuplicateKeyError
from pymongo.results import UpdateResult

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import Settings
from backend.app.core.security import verify_password
from backend.app.repositories.service_category_repository import (
    ServiceCategoryRepository,
)
from backend.app.repositories.service_provider_profile_repository import (
    ServiceProviderProfileRepository,
)
from backend.app.repositories.service_request_repository import ServiceRequestRepository
from backend.app.repositories.user_repository import UserRepository
from backend.app.schemas.service_category import ServiceCategoryResponse
from backend.app.schemas.service_provider_profile import ServiceProviderProfileResponse
from backend.app.schemas.service_request import ServiceRequestResponse
from backend.app.schemas.user import UserResponse
from backend.app.services.provider_discovery_service import ProviderDiscoveryService
from backend.scripts import seed_dev_db


def _haversine_meters(lon1: float, lat1: float, lon2: float, lat2: float) -> float:
    earth_radius_m = 6_371_000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * earth_radius_m * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


class _InMemoryAggregateCursor:
    def __init__(self, docs: list[dict[str, Any]]) -> None:
        self._docs = docs

    async def to_list(self, length: int | None = None) -> list[dict[str, Any]]:
        if length is None:
            return copy.deepcopy(self._docs)
        return copy.deepcopy(self._docs[:length])


class _FakeAdminDB:
    async def command(self, name: str) -> dict[str, int]:
        assert name == "ping"
        return {"ok": 1}


class _InMemorySeedCollection:
    """In-memory async MongoDB collection enforcing unique constraints and $setOnInsert."""

    def __init__(self, name: str) -> None:
        self.name = name
        self.docs: list[dict[str, Any]] = []

    def _check_unique_constraints(self, candidate: dict[str, Any]) -> None:
        for existing in self.docs:
            if existing["_id"] == candidate["_id"]:
                raise DuplicateKeyError(
                    "E11000 duplicate key error",
                    details={"keyPattern": {"_id": 1}},
                )
            if self.name == "service_categories":
                if existing.get("canonical_key") == candidate.get("canonical_key"):
                    raise DuplicateKeyError(
                        "E11000 duplicate key error",
                        details={"keyPattern": {"canonical_key": 1}},
                    )
            elif self.name == "users":
                if existing.get("email") == candidate.get("email"):
                    raise DuplicateKeyError(
                        "E11000 duplicate key error",
                        details={"keyPattern": {"email": 1}},
                    )
                cand_phone = candidate.get("phone")
                if isinstance(cand_phone, str) and existing.get("phone") == cand_phone:
                    raise DuplicateKeyError(
                        "E11000 duplicate key error",
                        details={"keyPattern": {"phone": 1}},
                    )
            elif (
                self.name == "service_provider_profiles"
                and existing.get("user_id") == candidate.get("user_id")
            ):
                raise DuplicateKeyError(
                    "E11000 duplicate key error",
                    details={"keyPattern": {"user_id": 1}},
                )

    @staticmethod
    def _matches(doc: dict[str, Any], filter_query: dict[str, Any]) -> bool:
        for key, val in filter_query.items():
            actual = doc.get(key)
            if isinstance(val, dict):
                if "$ne" in val and actual == val["$ne"]:
                    return False
            elif isinstance(actual, list):
                if val not in actual:
                    return False
            elif actual != val:
                return False
        return True

    async def aggregate(self, pipeline: list[dict[str, Any]]) -> _InMemoryAggregateCursor:
        docs = copy.deepcopy(self.docs)
        for stage in pipeline:
            if "$geoNear" in stage:
                spec = stage["$geoNear"]
                near_lon, near_lat = spec["near"]["coordinates"]
                max_m = float(spec["maxDistance"])
                geo_query = dict(spec.get("query", {}))
                filtered: list[dict[str, Any]] = []
                for doc in docs:
                    if not self._matches(doc, geo_query):
                        continue
                    lon, lat = doc["location"]["coordinates"]
                    dist_m = _haversine_meters(near_lon, near_lat, lon, lat)
                    if dist_m <= max_m:
                        doc[spec["distanceField"]] = dist_m
                        filtered.append(doc)
                filtered.sort(key=lambda item: float(item[spec["distanceField"]]))
                docs = filtered
            elif "$addFields" in stage:
                for doc in docs:
                    doc["distance_km"] = doc["distance_meters"] / 1000.0
            elif "$match" in stage:
                docs = [
                    doc
                    for doc in docs
                    if doc["current_workload"] < doc["max_active_workload"]
                    and doc["distance_km"] <= doc["service_radius_km"]
                ]
            elif "$project" in stage:
                excluded = {k for k, v in stage["$project"].items() if v == 0}
                docs = [{k: v for k, v in doc.items() if k not in excluded} for doc in docs]
            elif "$limit" in stage:
                docs = docs[: int(stage["$limit"])]
        return _InMemoryAggregateCursor(docs)

    async def update_one(
        self,
        filter_query: dict[str, Any],
        update_spec: dict[str, Any],
        *,
        upsert: bool = False,
    ) -> UpdateResult:
        if set(update_spec.keys()) != {"$setOnInsert"}:
            raise AssertionError(f"Only $setOnInsert is permitted during seeding, got {update_spec.keys()}.")

        for existing in self.docs:
            if self._matches(existing, filter_query):
                return UpdateResult(
                    {"n": 1, "nModified": 0, "ok": 1.0},
                    acknowledged=True,
                )

        if not upsert:
            return UpdateResult({"n": 0, "nModified": 0, "ok": 1.0}, acknowledged=True)

        inserted_doc = copy.deepcopy(update_spec["$setOnInsert"])
        inserted_doc.setdefault("_id", ObjectId())
        self._check_unique_constraints(inserted_doc)
        self.docs.append(inserted_doc)
        return UpdateResult(
            {"n": 1, "nModified": 0, "upserted": inserted_doc["_id"], "ok": 1.0},
            acknowledged=True,
        )

    async def find_one(
        self,
        filter_query: dict[str, Any],
        *,
        projection: dict[str, int] | None = None,
    ) -> dict[str, Any] | None:
        for existing in self.docs:
            if self._matches(existing, filter_query):
                copied = copy.deepcopy(existing)
                if projection and any(v == 1 for v in projection.values()):
                    result: dict[str, Any] = {}
                    if projection.get("_id", 1) != 0:
                        result["_id"] = copied["_id"]
                    for field, flag in projection.items():
                        if flag == 1 and field in copied:
                            result[field] = copied[field]
                    return result
                return copied
        return None

    async def count_documents(self, filter_query: dict[str, Any]) -> int:
        if not filter_query:
            return len(self.docs)
        return sum(1 for doc in self.docs if self._matches(doc, filter_query))

    async def delete_many(self, *_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("Destructive delete_many is forbidden in seed script.")

    async def drop(self, *_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("Destructive drop is forbidden in seed script.")


class _InMemorySeedDatabase:
    """In-memory async MongoDB database handle exposing collections by name."""

    def __init__(self, name: str = "hyperlocal_workforce") -> None:
        self.name = name
        self._collections: dict[str, _InMemorySeedCollection] = {}

    def __getitem__(self, name: str) -> _InMemorySeedCollection:
        if name not in self._collections:
            self._collections[name] = _InMemorySeedCollection(name)
        return self._collections[name]

    async def drop_collection(self, *_args: Any, **_kwargs: Any) -> None:
        raise AssertionError("Dropping collections is forbidden in seed script.")


class _InMemorySeedClient:
    """AsyncMongoClient stand-in returning a pre-created in-memory database."""

    def __init__(self, db: _InMemorySeedDatabase) -> None:
        self._db = db
        self.admin = _FakeAdminDB()
        self.closed = False

    def __getitem__(self, name: str) -> _InMemorySeedDatabase:
        assert name == self._db.name
        return self._db

    async def close(self) -> None:
        self.closed = True


def _demo_env() -> dict[str, str]:
    return {
        "APP_ENV": "development",
        "MONGODB_DATABASE": "hyperlocal_workforce",
        "DEMO_CUSTOMER_PASSWORD": "CustomerDemo!Pass#2026",
        "DEMO_PROVIDER1_PASSWORD": "ProviderOne!Pass#2026",
        "DEMO_PROVIDER2_PASSWORD": "ProviderTwo!Pass#2026",
        "DEMO_PROVIDER3_PASSWORD": "ProviderThree!Pass#2026",
    }


def _dev_settings(
    *,
    app_env: str = "development",
    mongodb_database: str = "hyperlocal_workforce",
) -> Settings:
    return Settings(
        app_env=app_env,  # type: ignore[arg-type]
        mongodb_uri="mongodb://user:secret-password@localhost:27017",
        mongodb_database=mongodb_database,
    )


@pytest.mark.parametrize("forbidden_env", ["production", "staging", "test"])
def test_non_development_environment_refusal(forbidden_env: str) -> None:
    client_factory = MagicMock(side_effect=AssertionError("DB client must not be constructed"))

    with pytest.raises(seed_dev_db.SeedEnvironmentError) as exc_info:
        asyncio.run(
            seed_dev_db.seed_configured_dev_database(
                settings=_dev_settings(app_env=forbidden_env),
                env_file=None,
                environ=_demo_env(),
                client_factory=client_factory,
            )
        )

    assert forbidden_env in str(exc_info.value)
    client_factory.assert_not_called()


def test_wrong_database_name_refusal_at_settings_and_database_guard() -> None:
    client_factory = MagicMock(side_effect=AssertionError("DB client must not be constructed"))

    with pytest.raises(seed_dev_db.SeedEnvironmentError) as exc_info:
        asyncio.run(
            seed_dev_db.seed_configured_dev_database(
                settings=_dev_settings(mongodb_database="hyperlocal_workforce_prod"),
                env_file=None,
                environ=_demo_env(),
                client_factory=client_factory,
            )
        )
    assert "hyperlocal_workforce_prod" in str(exc_info.value)
    client_factory.assert_not_called()

    wrong_db = _InMemorySeedDatabase(name="another_db")
    passwords = seed_dev_db.DemoSeedPasswords(
        customer_password="CustomerDemo!Pass#2026",
        provider1_password="ProviderOne!Pass#2026",
        provider2_password="ProviderTwo!Pass#2026",
        provider3_password="ProviderThree!Pass#2026",
    )
    with pytest.raises(seed_dev_db.SeedEnvironmentError) as db_exc:
        asyncio.run(seed_dev_db.seed_dev_database(wrong_db, passwords))
    assert "another_db" in str(db_exc.value)
    assert wrong_db["users"].docs == []


@pytest.mark.parametrize(
    "missing_vars",
    [
        [
            "DEMO_CUSTOMER_PASSWORD",
            "DEMO_PROVIDER1_PASSWORD",
            "DEMO_PROVIDER2_PASSWORD",
            "DEMO_PROVIDER3_PASSWORD",
        ],
        ["DEMO_CUSTOMER_PASSWORD"],
        ["DEMO_PROVIDER1_PASSWORD"],
        ["DEMO_PROVIDER2_PASSWORD"],
        ["DEMO_PROVIDER3_PASSWORD"],
    ],
)
def test_missing_or_blank_password_variables_refused_before_db_write(
    missing_vars: list[str],
) -> None:
    client_factory = MagicMock(side_effect=AssertionError("DB client must not be constructed"))

    # Case 1: completely omitted
    env_omitted = {k: v for k, v in _demo_env().items() if k not in missing_vars}
    with pytest.raises(seed_dev_db.SeedConfigurationError) as exc_info:
        asyncio.run(
            seed_dev_db.seed_configured_dev_database(
                settings=_dev_settings(),
                env_file=None,
                environ=env_omitted,
                client_factory=client_factory,
            )
        )
    for var_name in missing_vars:
        assert var_name in str(exc_info.value)
    client_factory.assert_not_called()

    # Case 2: whitespace only
    env_blank = {**_demo_env(), **{var_name: "   \t " for var_name in missing_vars}}
    with pytest.raises(seed_dev_db.SeedConfigurationError) as blank_exc:
        asyncio.run(
            seed_dev_db.seed_configured_dev_database(
                settings=_dev_settings(),
                env_file=None,
                environ=env_blank,
                client_factory=client_factory,
            )
        )
    for var_name in missing_vars:
        assert var_name in str(blank_exc.value)
    client_factory.assert_not_called()


def test_idempotent_seeding_twice_and_preserves_unrelated_records() -> None:
    db = _InMemorySeedDatabase(name="hyperlocal_workforce")
    unrelated_user = {
        "_id": ObjectId(),
        "role": "customer",
        "full_name": "Existing Unrelated Customer",
        "email": "existing.unrelated@example.invalid",
        "phone": "+919900009999",
        "password_hash": "$argon2id$v=19$m=65536,t=3,p=4$c29tZXNhbHQ$dummyhash",
        "email_verified": True,
        "phone_verified": False,
        "account_status": "active",
        "default_location": None,
        "profile_completed": True,
        "last_login_at": None,
        "deleted_at": None,
        "created_at": datetime(2026, 11, 1, 10, 0, tzinfo=UTC),
        "updated_at": datetime(2026, 11, 1, 10, 0, tzinfo=UTC),
    }
    db["users"].docs.append(copy.deepcopy(unrelated_user))

    env = _demo_env()
    first_result = asyncio.run(
        seed_dev_db.seed_configured_dev_database(
            settings=_dev_settings(),
            env_file=None,
            environ=env,
            client_factory=lambda *args, **kwargs: _InMemorySeedClient(db),
        )
    )

    assert first_result.database_name == "hyperlocal_workforce"
    assert first_result.total_inserted == 16
    assert first_result.total_existing == 0
    assert first_result.counts_by_collection["service_categories"].inserted == 6
    assert first_result.counts_by_collection["service_categories"].total_documents == 6
    assert first_result.counts_by_collection["users"].inserted == 4
    assert first_result.counts_by_collection["users"].total_documents == 5  # 1 existing + 4 seeded
    assert first_result.counts_by_collection["service_provider_profiles"].inserted == 3
    assert first_result.counts_by_collection["service_provider_profiles"].total_documents == 3
    assert first_result.counts_by_collection["service_requests"].inserted == 3
    assert first_result.counts_by_collection["service_requests"].total_documents == 3

    snapshot_after_first = {
        col_name: copy.deepcopy(col.docs) for col_name, col in db._collections.items()
    }

    # Re-run seed script a second time
    second_result = asyncio.run(
        seed_dev_db.seed_configured_dev_database(
            settings=_dev_settings(),
            env_file=None,
            environ=env,
            client_factory=lambda *args, **kwargs: _InMemorySeedClient(db),
        )
    )

    assert second_result.database_name == "hyperlocal_workforce"
    assert second_result.total_inserted == 0
    assert second_result.total_existing == 16
    for col_name, counts in second_result.counts_by_collection.items():
        assert counts.inserted == 0
        assert counts.total_documents == first_result.counts_by_collection[col_name].total_documents

    # Verify zero mutations across all persisted documents, including unrelated user
    assert db["users"].docs[0] == unrelated_user
    for col_name, snapshot_docs in snapshot_after_first.items():
        assert db[col_name].docs == snapshot_docs


def test_incremental_seed_adds_provider3_without_modifying_existing_records() -> None:
    db = _InMemorySeedDatabase(name="hyperlocal_workforce")
    seed_time = datetime(2026, 12, 3, 10, 0, tzinfo=UTC)
    passwords = seed_dev_db.DemoSeedPasswords(
        customer_password="CustomerDemo!Pass#2026",
        provider1_password="ProviderOne!Pass#2026",
        provider2_password="ProviderTwo!Pass#2026",
        provider3_password="ProviderThree!Pass#2026",
    )

    # Pre-populate Task 9 records (categories + first 3 users + first 2 profiles + 3 requests)
    for cat_doc in seed_dev_db._build_category_documents(seed_time):
        db["service_categories"].docs.append(cat_doc)
    for user_doc, _ in seed_dev_db._build_user_documents(passwords, seed_time):
        if user_doc["email"] != seed_dev_db.DEMO_PROVIDER3_EMAIL:
            db["users"].docs.append(user_doc)
    for prof_doc in seed_dev_db._build_provider_profile_documents(
        provider1_user_id=seed_dev_db.DEMO_PROVIDER1_USER_ID,
        provider2_user_id=seed_dev_db.DEMO_PROVIDER2_USER_ID,
        provider3_user_id=seed_dev_db.DEMO_PROVIDER3_USER_ID,
        seed_time=seed_time,
    ):
        if prof_doc["user_id"] != seed_dev_db.DEMO_PROVIDER3_USER_ID:
            db["service_provider_profiles"].docs.append(prof_doc)
    for req_doc in seed_dev_db._build_service_request_documents(
        customer_user_id=seed_dev_db.DEMO_CUSTOMER_USER_ID,
        seed_time=seed_time,
    ):
        db["service_requests"].docs.append(req_doc)

    prior_existing_users = copy.deepcopy(db["users"].docs)
    prior_existing_profiles = copy.deepcopy(db["service_provider_profiles"].docs)

    incremental = asyncio.run(
        seed_dev_db.seed_configured_dev_database(
            settings=_dev_settings(),
            env_file=None,
            environ=_demo_env(),
            client_factory=lambda *args, **kwargs: _InMemorySeedClient(db),
        )
    )
    assert incremental.total_inserted == 2
    assert incremental.total_existing == 14
    assert incremental.counts_by_collection["users"].inserted == 1
    assert incremental.counts_by_collection["service_provider_profiles"].inserted == 1
    assert db["users"].docs[:3] == prior_existing_users
    assert db["service_provider_profiles"].docs[:2] == prior_existing_profiles

    rerun = asyncio.run(
        seed_dev_db.seed_configured_dev_database(
            settings=_dev_settings(),
            env_file=None,
            environ=_demo_env(),
            client_factory=lambda *args, **kwargs: _InMemorySeedClient(db),
        )
    )
    assert rerun.total_inserted == 0
    assert rerun.total_existing == 16


def test_seeded_passwords_are_argon2id_hashes_and_valid_refs_and_schemas(
    caplog: pytest.LogCaptureFixture,
) -> None:
    db = _InMemorySeedDatabase(name="hyperlocal_workforce")
    env = {
        "APP_ENV": "development",
        "MONGODB_DATABASE": "hyperlocal_workforce",
        # Deliberately reuse same password across two accounts to verify unique Argon2id salts
        "DEMO_CUSTOMER_PASSWORD": "SharedDemo!Password#1",
        "DEMO_PROVIDER1_PASSWORD": "SharedDemo!Password#1",
        "DEMO_PROVIDER2_PASSWORD": "UniqueProviderTwo!#99",
        "DEMO_PROVIDER3_PASSWORD": "UniqueProviderThree!#77",
    }

    with caplog.at_level(logging.DEBUG):
        result = asyncio.run(
            seed_dev_db.seed_configured_dev_database(
                settings=_dev_settings(),
                env_file=None,
                environ=env,
                client_factory=lambda *args, **kwargs: _InMemorySeedClient(db),
            )
        )

    assert result.validated_categories == 6
    assert result.validated_users == 4
    assert result.validated_provider_profiles == 3
    assert result.validated_service_requests == 3

    # Check raw MongoDB documents for Argon2id hashes and no plaintext secrets
    users_by_email = {doc["email"]: doc for doc in db["users"].docs}
    expected_pw_by_email = {
        seed_dev_db.DEMO_CUSTOMER_EMAIL: env["DEMO_CUSTOMER_PASSWORD"],
        seed_dev_db.DEMO_PROVIDER1_EMAIL: env["DEMO_PROVIDER1_PASSWORD"],
        seed_dev_db.DEMO_PROVIDER2_EMAIL: env["DEMO_PROVIDER2_PASSWORD"],
        seed_dev_db.DEMO_PROVIDER3_EMAIL: env["DEMO_PROVIDER3_PASSWORD"],
    }
    hashes_seen: list[str] = []
    for email, plain_pw in expected_pw_by_email.items():
        raw_user = users_by_email[email]
        assert "password" not in raw_user
        stored_hash = raw_user["password_hash"]
        assert isinstance(stored_hash, str)
        assert stored_hash != plain_pw
        assert stored_hash.startswith("$argon2id$")
        assert verify_password(plain_pw, stored_hash) is True
        assert verify_password("WrongPassword!123", stored_hash) is False
        hashes_seen.append(stored_hash)
        UserResponse.model_validate({k: v for k, v in raw_user.items() if k != "password_hash"})

    assert len(set(hashes_seen)) == 4  # unique random salts even on identical plaintexts

    # Validate categories
    cat_docs = db["service_categories"].docs
    assert len(cat_docs) == 6
    cat_keys = {doc["canonical_key"] for doc in cat_docs}
    for cat_doc in cat_docs:
        cat_resp = ServiceCategoryResponse.model_validate(cat_doc)
        assert cat_resp.worker_type == "service_provider"
        assert cat_resp.is_active is True
        assert "customer_to_provider" in cat_resp.supported_workflows

    # Validate provider profiles reference provider users & canonical categories
    provider_user_ids = {
        str(users_by_email[seed_dev_db.DEMO_PROVIDER1_EMAIL]["_id"]),
        str(users_by_email[seed_dev_db.DEMO_PROVIDER2_EMAIL]["_id"]),
        str(users_by_email[seed_dev_db.DEMO_PROVIDER3_EMAIL]["_id"]),
    }
    profile_docs = db["service_provider_profiles"].docs
    assert len(profile_docs) == 3
    for prof_doc in profile_docs:
        prof = ServiceProviderProfileResponse.model_validate(prof_doc)
        assert prof.user_id in provider_user_ids
        assert prof.verification_status == "verified"
        assert set(prof.category_keys).issubset(cat_keys)
        lon, lat = prof.location.coordinates
        assert -180.0 <= lon <= 180.0
        assert -90.0 <= lat <= 90.0

    # Zero fake reviews added
    assert db["reviews"].docs == []

    # Validate service requests reference customer user & c2p canonical categories
    customer_id_str = str(users_by_email[seed_dev_db.DEMO_CUSTOMER_EMAIL]["_id"])
    req_docs = db["service_requests"].docs
    assert len(req_docs) == 3
    for req_doc in req_docs:
        req = ServiceRequestResponse.model_validate(req_doc)
        assert req.workflow_type == "customer_to_provider"
        assert req.requester_id == customer_id_str
        assert req.canonical_category_key in cat_keys
        assert req.status == "open"
        lon, lat = req.location.coordinates
        assert -180.0 <= lon <= 180.0
        assert -90.0 <= lat <= 90.0

    # Verify neither secrets nor hashes nor MongoDB credentials were logged
    combined_logs = "\n".join(rec.getMessage() for rec in caplog.records)
    for forbidden_secret in (
        env["DEMO_CUSTOMER_PASSWORD"],
        env["DEMO_PROVIDER2_PASSWORD"],
        env["DEMO_PROVIDER3_PASSWORD"],
        *hashes_seen,
        "secret-password",
    ):
        assert forbidden_secret not in combined_logs


def test_seeded_provider3_discovery_matches_electrician_and_excludes_unrelated_categories() -> None:
    db = _InMemorySeedDatabase(name="hyperlocal_workforce")
    asyncio.run(
        seed_dev_db.seed_configured_dev_database(
            settings=_dev_settings(),
            env_file=None,
            environ=_demo_env(),
            client_factory=lambda *args, **kwargs: _InMemorySeedClient(db),
        )
    )

    discovery = ProviderDiscoveryService(
        user_repository=UserRepository(db),
        service_category_repository=ServiceCategoryRepository(db),
        service_request_repository=ServiceRequestRepository(db),
        service_provider_profile_repository=ServiceProviderProfileRepository(db),
    )

    # 1. Electrician request discovers at least two verified matching electricians
    elec_res = asyncio.run(
        discovery.discover_providers_for_request(
            request_id=seed_dev_db.DEMO_REQUEST_1_ID,
            customer_id=seed_dev_db.DEMO_CUSTOMER_USER_ID,
        )
    )
    assert elec_res.canonical_category_key == "electrician"
    assert elec_res.matching_provider_count == 2
    discovered_ids = {item.provider_id for item in elec_res.providers}
    assert discovered_ids == {
        str(seed_dev_db.DEMO_PROVIDER1_USER_ID),
        str(seed_dev_db.DEMO_PROVIDER3_USER_ID),
    }

    arun_item = next(
        item
        for item in elec_res.providers
        if item.provider_id == str(seed_dev_db.DEMO_PROVIDER3_USER_ID)
    )
    assert arun_item.display_name == "Arun Kumar"
    assert arun_item.primary_category_key == "electrician"
    assert "Electrician" in arun_item.relevant_skills
    assert arun_item.rating_average == 4.6
    assert arun_item.rating_count == 8
    assert arun_item.distance_km > 0.0

    # 2. Plumber and cleaning requests do NOT return the electrician-only provider 3
    for unrelated_req_id in (seed_dev_db.DEMO_REQUEST_2_ID, seed_dev_db.DEMO_REQUEST_3_ID):
        unrelated_res = asyncio.run(
            discovery.discover_providers_for_request(
                request_id=unrelated_req_id,
                customer_id=seed_dev_db.DEMO_CUSTOMER_USER_ID,
            )
        )
        assert unrelated_res.matching_provider_count == 1
        assert all(
            item.provider_id != str(seed_dev_db.DEMO_PROVIDER3_USER_ID)
            for item in unrelated_res.providers
        )


def test_duplicate_key_error_raises_clear_seed_error() -> None:
    db = _InMemorySeedDatabase(name="hyperlocal_workforce")
    # Insert another user with the same phone number as DEMO_CUSTOMER_USER (+919800001001)
    db["users"].docs.append(
        {
            "_id": ObjectId(),
            "role": "customer",
            "full_name": "Phone Conflict Account",
            "email": "conflict.other@example.invalid",
            "phone": "+919800001001",
            "password_hash": "$argon2id$v=19$m=65536,t=3,p=4$c29tZXNhbHQ$dummyhash",
            "account_status": "active",
            "profile_completed": True,
            "created_at": datetime(2026, 12, 1, 9, 0, tzinfo=UTC),
            "updated_at": datetime(2026, 12, 1, 9, 0, tzinfo=UTC),
        }
    )

    with pytest.raises(seed_dev_db.SeedDuplicateKeyError) as exc_info:
        asyncio.run(
            seed_dev_db.seed_configured_dev_database(
                settings=_dev_settings(),
                env_file=None,
                environ=_demo_env(),
                client_factory=lambda *args, **kwargs: _InMemorySeedClient(db),
            )
        )

    assert exc_info.value.collection_name == "users"
    assert exc_info.value.duplicate_fields == ("phone",)
    assert "phone" in str(exc_info.value)


def test_cli_main_success_and_missing_env_failure_without_secret_output(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    db = _InMemorySeedDatabase(name="hyperlocal_workforce")
    env = _demo_env()
    for var_name in seed_dev_db.REQUIRED_PASSWORD_ENV_VARS:
        monkeypatch.delenv(var_name, raising=False)

    # Failure exit code 1 when passwords missing (exercises real guard without touching .env)
    monkeypatch.setattr(seed_dev_db, "parse_env_file", lambda _path: {})
    monkeypatch.setattr(
        seed_dev_db,
        "load_settings",
        lambda **_kwargs: _dev_settings(),
    )
    fail_code = seed_dev_db.main()
    fail_captured = capsys.readouterr()
    assert fail_code == 1
    assert "ERROR:" in fail_captured.err
    for var_name in seed_dev_db.REQUIRED_PASSWORD_ENV_VARS:
        assert var_name in fail_captured.err

    # Success exit code 0 with clean summary and zero leaked secrets/hashes
    async def _fake_seeded_run() -> seed_dev_db.DevSeedResult:
        passwords = seed_dev_db.DemoSeedPasswords(
            customer_password=env["DEMO_CUSTOMER_PASSWORD"],
            provider1_password=env["DEMO_PROVIDER1_PASSWORD"],
            provider2_password=env["DEMO_PROVIDER2_PASSWORD"],
            provider3_password=env["DEMO_PROVIDER3_PASSWORD"],
        )
        return await seed_dev_db.seed_dev_database(db, passwords)

    monkeypatch.setattr(seed_dev_db, "seed_configured_dev_database", _fake_seeded_run)
    ok_code = seed_dev_db.main()
    ok_captured = capsys.readouterr()
    assert ok_code == 0
    assert "hyperlocal_workforce" in ok_captured.out
    assert "inserted=16" in ok_captured.out
    for secret in env.values():
        if "Pass#" in secret:
            assert secret not in ok_captured.out
            assert secret not in ok_captured.err
    assert "$argon2id$" not in ok_captured.out
    assert "$argon2id$" not in ok_captured.err
