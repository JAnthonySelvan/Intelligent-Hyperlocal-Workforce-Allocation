"""Asynchronous repository for ``helper_applications`` persistence and transitions."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from bson import ObjectId
from pymongo import DESCENDING

from ..schemas.helper_application import (
    HelperApplicationInitiatorType,
    HelperApplicationMatchSnapshot,
    HelperApplicationResponse,
    HelperApplicationStatus,
)
from .base import BaseRepository, to_object_id, utc_now


class HelperApplicationRepository(BaseRepository):
    """Async data access repository for the ``helper_applications`` collection."""

    def __init__(self, database: Any) -> None:
        super().__init__(database, "helper_applications")

    async def create_application(
        self,
        *,
        requirement_id: str | ObjectId,
        requester_id: str | ObjectId,
        helper_id: str | ObjectId,
        helper_profile_id: str | ObjectId,
        initiator_type: HelperApplicationInitiatorType,
        status: HelperApplicationStatus = "pending",
        cover_note: str | None = None,
        match_snapshot: HelperApplicationMatchSnapshot | None = None,
        session: Any | None = None,
    ) -> HelperApplicationResponse:
        """Create a helper application or requester invitation document."""
        req_oid = to_object_id(requirement_id, field_name="requirement_id")
        requester_oid = to_object_id(requester_id, field_name="requester_id")
        helper_oid = to_object_id(helper_id, field_name="helper_id")
        helper_profile_oid = to_object_id(helper_profile_id, field_name="helper_profile_id")
        now = utc_now()
        doc: dict[str, Any] = {
            "requirement_id": req_oid,
            "requester_id": requester_oid,
            "helper_id": helper_oid,
            "helper_profile_id": helper_profile_oid,
            "initiator_type": initiator_type,
            "cover_note": cover_note,
            "status": status,
            "match_snapshot": match_snapshot.model_dump() if match_snapshot is not None else None,
            "responded_at": None,
            "booking_id": None,
            "created_at": now,
            "updated_at": now,
        }
        HelperApplicationResponse.model_validate({**doc, "_id": ObjectId()})
        inserted_id = await self._insert_one(doc, session=session)
        doc["_id"] = inserted_id
        return HelperApplicationResponse.model_validate(doc)

    async def find_by_id(
        self,
        application_id: str | ObjectId,
        *,
        session: Any | None = None,
    ) -> HelperApplicationResponse | None:
        """Fetch an application document by ``_id``."""
        oid = to_object_id(application_id, field_name="application_id")
        doc = await self._find_one({"_id": oid}, session=session)
        return HelperApplicationResponse.model_validate(doc) if doc is not None else None

    async def find_by_requirement_and_helper(
        self,
        requirement_id: str | ObjectId,
        helper_id: str | ObjectId,
        *,
        session: Any | None = None,
    ) -> HelperApplicationResponse | None:
        """Fetch an application matching ``(requirement_id, helper_id)``."""
        doc = await self._find_one(
            {
                "requirement_id": to_object_id(requirement_id, field_name="requirement_id"),
                "helper_id": to_object_id(helper_id, field_name="helper_id"),
            },
            session=session,
        )
        return HelperApplicationResponse.model_validate(doc) if doc is not None else None

    async def list_by_requirement(
        self,
        requirement_id: str | ObjectId,
        *,
        limit: int = 50,
        session: Any | None = None,
    ) -> list[HelperApplicationResponse]:
        """List all applications/invitations for one helper requirement."""
        docs = await self._find_many(
            {"requirement_id": to_object_id(requirement_id, field_name="requirement_id")},
            sort=[("created_at", DESCENDING)],
            limit=limit,
            session=session,
        )
        return [HelperApplicationResponse.model_validate(doc) for doc in docs]

    async def list_by_helper(
        self,
        helper_id: str | ObjectId,
        *,
        status: HelperApplicationStatus | None = None,
        limit: int = 50,
        session: Any | None = None,
    ) -> list[HelperApplicationResponse]:
        """List applications submitted by or invitations sent to a helper."""
        query: dict[str, Any] = {"helper_id": to_object_id(helper_id, field_name="helper_id")}
        if status is not None:
            query["status"] = status
        docs = await self._find_many(
            query,
            sort=[("created_at", DESCENDING)],
            limit=limit,
            session=session,
        )
        return [HelperApplicationResponse.model_validate(doc) for doc in docs]

    async def update_status_conditionally(
        self,
        application_id: str | ObjectId,
        *,
        expected_statuses: Sequence[HelperApplicationStatus],
        new_status: HelperApplicationStatus,
        booking_id: str | ObjectId | None = None,
        session: Any | None = None,
    ) -> HelperApplicationResponse | None:
        """Atomically transition an application status when it is still in ``expected_statuses``."""
        if not expected_statuses:
            raise ValueError("expected_statuses cannot be empty.")
        oid = to_object_id(application_id, field_name="application_id")
        now = utc_now()
        set_fields: dict[str, Any] = {
            "status": new_status,
            "responded_at": now,
            "updated_at": now,
        }
        if booking_id is not None:
            set_fields["booking_id"] = to_object_id(booking_id, field_name="booking_id")
        doc = await self._find_one_and_update(
            {"_id": oid, "status": {"$in": list(expected_statuses)}},
            {"$set": set_fields},
            session=session,
        )
        return HelperApplicationResponse.model_validate(doc) if doc is not None else None

    async def count_matching(
        self,
        *,
        status: HelperApplicationStatus | None = None,
        session: Any | None = None,
    ) -> int:
        """Count helper applications filtered optionally by status."""
        query: dict[str, Any] = {}
        if status is not None:
            query["status"] = status
        return await self._count_documents(query, session=session)
