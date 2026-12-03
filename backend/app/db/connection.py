"""Asynchronous MongoDB connection manager using official PyMongo AsyncMongoClient."""

from __future__ import annotations

import inspect
import logging
from typing import Any, Callable
from urllib.parse import urlsplit, urlunsplit

from fastapi import HTTPException, Request, status
from pymongo import AsyncMongoClient
from pymongo.errors import PyMongoError

logger = logging.getLogger(__name__)


def redact_mongodb_uri(uri: str) -> str:
    """Mask userinfo credentials in MongoDB URIs before logging."""
    try:
        parts = urlsplit(uri)
        if "@" not in parts.netloc:
            if "@" in uri:
                return "<redacted-mongodb-uri>"
            return uri
        _, host_part = parts.netloc.rsplit("@", 1)
        return urlunsplit((parts.scheme, f"***:***@{host_part}", parts.path, parts.query, parts.fragment))
    except Exception:
        return "<redacted-mongodb-uri>"


class MongoDatabaseManager:
    """Lifecycle-managed asynchronous MongoDB connection wrapper."""

    def __init__(
        self,
        uri: str,
        database_name: str,
        server_selection_timeout_ms: int = 3000,
        client_factory: Callable[..., Any] = AsyncMongoClient,
    ) -> None:
        self._uri = uri
        self._database_name = database_name
        self._timeout_ms = server_selection_timeout_ms
        self._client_factory = client_factory
        self._client: Any | None = None
        self._database: Any | None = None
        self._connected: bool = False

    @property
    def client(self) -> Any | None:
        return self._client

    @property
    def database(self) -> Any:
        if self._database is None:
            raise RuntimeError("MongoDB database is not initialized.")
        return self._database

    @property
    def is_connected(self) -> bool:
        return self._connected and self._client is not None and self._database is not None

    async def connect(self) -> bool:
        """Create a single AsyncMongoClient (if not yet created) and verify connectivity."""
        safe_uri = redact_mongodb_uri(self._uri)
        if self._client is None:
            try:
                client = self._client_factory(
                    self._uri,
                    serverSelectionTimeoutMS=self._timeout_ms,
                )
                database = client[self._database_name]
            except Exception as exc:
                self._client = None
                self._database = None
                self._connected = False
                logger.error(
                    "Failed to initialize MongoDB client for %s (%s): %s",
                    self._database_name,
                    safe_uri,
                    type(exc).__name__,
                )
                return False

            self._client = client
            self._database = database

        ok = await self.ping()
        if ok:
            logger.info(
                "Connected to MongoDB database '%s' (%s).",
                self._database_name,
                safe_uri,
            )
        return ok

    async def ping(self) -> bool:
        """Verify live MongoDB connectivity using a lightweight admin ping command."""
        if self._client is None or self._database is None:
            self._connected = False
            return False

        try:
            result = await self._client.admin.command("ping")
            if isinstance(result, dict) and float(result.get("ok", 1)) != 1.0:
                self._connected = False
                logger.warning("MongoDB ping returned unexpected response.")
                return False
            self._connected = True
            return True
        except (PyMongoError, OSError, TimeoutError, Exception) as exc:
            self._connected = False
            logger.warning("MongoDB ping failed (%s).", type(exc).__name__)
            return False

    async def close(self) -> None:
        """Close the managed MongoDB client cleanly during application shutdown."""
        client = self._client
        self._client = None
        self._database = None
        self._connected = False
        if client is None:
            return

        try:
            close_result = client.close()
            if inspect.isawaitable(close_result):
                await close_result
            logger.info("Closed MongoDB client for database '%s'.", self._database_name)
        except Exception as exc:
            logger.warning("Error while closing MongoDB client (%s).", type(exc).__name__)


def get_mongo_manager(request: Request) -> MongoDatabaseManager:
    """Retrieve the lifecycle-managed MongoDatabaseManager from FastAPI state."""
    manager = getattr(request.app.state, "mongo_manager", None)
    if manager is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is unavailable.",
        )
    return manager


def get_database(request: Request) -> Any:
    """FastAPI dependency returning the initialized MongoDB database handle."""
    manager = get_mongo_manager(request)
    if not manager.is_connected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database service is unavailable.",
        )
    return manager.database
