"""Unit tests for MongoDatabaseManager async connection lifecycle."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pymongo.errors import ConnectionFailure, ConfigurationError

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.db.connection import (
    MongoDatabaseManager,
    get_database,
    redact_mongodb_uri,
)


def _mock_client(ping_result: object = None, ping_exc: Exception | None = None) -> MagicMock:
    client = MagicMock()
    admin = MagicMock()
    if ping_exc is not None:
        admin.command = AsyncMock(side_effect=ping_exc)
    else:
        admin.command = AsyncMock(return_value=ping_result if ping_result is not None else {"ok": 1.0})
    client.admin = admin
    target_db = MagicMock(name="mongo_db")
    client.__getitem__ = MagicMock(return_value=target_db)
    client.close = AsyncMock(return_value=None)
    return client


def test_successful_mongodb_connection_single_client_and_shutdown() -> None:
    created_clients: list[MagicMock] = []
    captured_args: list[tuple[str, dict[str, object]]] = []

    def factory(uri: str, **kwargs):
        captured_args.append((uri, kwargs))
        c = _mock_client()
        created_clients.append(c)
        return c

    manager = MongoDatabaseManager(
        uri="mongodb+srv://demo_user:demo_secret@cluster0.example.mongodb.net/",
        database_name="hyperlocal_workforce",
        server_selection_timeout_ms=2500,
        client_factory=factory,
    )

    async def scenario() -> None:
        assert await manager.connect() is True
        assert manager.is_connected is True
        assert manager.client is created_clients[0]
        assert manager.database is created_clients[0]["hyperlocal_workforce"]
        assert captured_args == [
            (
                "mongodb+srv://demo_user:demo_secret@cluster0.example.mongodb.net/",
                {"serverSelectionTimeoutMS": 2500},
            )
        ]

        # Calling connect again reuses the existing client rather than creating another
        assert await manager.connect() is True
        assert len(created_clients) == 1

        await manager.close()
        created_clients[0].close.assert_awaited_once()
        assert manager.client is None
        assert manager.is_connected is False

    asyncio.run(scenario())


def test_failed_mongodb_client_initialization() -> None:
    def failing_factory(uri: str, **kwargs):
        raise ConfigurationError("Invalid host configuration")

    manager = MongoDatabaseManager(
        uri="mongodb://invalid-host:27017",
        database_name="hyperlocal_workforce_dev",
        client_factory=failing_factory,
    )

    async def scenario() -> None:
        assert await manager.connect() is False
        assert manager.client is None
        assert manager.is_connected is False
        with pytest.raises(RuntimeError):
            _ = manager.database
        # Close must remain a safe no-op
        await manager.close()

    asyncio.run(scenario())


def test_mongodb_ping_failure() -> None:
    client = _mock_client(ping_exc=ConnectionFailure("Timed out reaching server"))
    manager = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="hyperlocal_workforce_dev",
        client_factory=lambda uri, **kwargs: client,
    )

    async def scenario() -> None:
        assert await manager.connect() is False
        assert manager.is_connected is False
        assert await manager.ping() is False

        # Verify unexpected non-ok ping payload also counts as failure
        client.admin.command = AsyncMock(return_value={"ok": 0.0})
        assert await manager.ping() is False
        assert manager.is_connected is False

        await manager.close()
        client.close.assert_awaited_once()

    asyncio.run(scenario())


def test_get_database_dependency_connected_vs_unavailable() -> None:
    app = FastAPI()

    @app.get("/db-check")
    def db_check():
        return {"ok": True}

    @app.get("/db-dep")
    def db_dep(request_db=pytest.importorskip("fastapi").Depends(get_database)):
        return {"has_db": request_db is not None}

    client = _mock_client()
    manager = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="hyperlocal_workforce_dev",
        client_factory=lambda uri, **kwargs: client,
    )

    asyncio.run(manager.connect())
    app.state.mongo_manager = manager
    with TestClient(app) as tc:
        assert tc.get("/db-dep").status_code == 200

    # Mark unavailable after ping failure -> dependency must return 503
    client.admin.command = AsyncMock(side_effect=ConnectionFailure("lost"))
    asyncio.run(manager.ping())
    with TestClient(app) as tc:
        res = tc.get("/db-dep")
        assert res.status_code == 503


def test_redact_mongodb_uri_masks_credentials(caplog: pytest.LogCaptureFixture) -> None:
    redacted = redact_mongodb_uri("mongodb+srv://alice:s3cr3t@cluster0.mongodb.net/mydb?retryWrites=true")
    assert "alice" not in redacted
    assert "s3cr3t" not in redacted
    assert "cluster0.mongodb.net" in redacted
    assert redact_mongodb_uri("mongodb://localhost:27017") == "mongodb://localhost:27017"
    assert redact_mongodb_uri("mongodb+srv://alice:bad#pass@cluster0.mongodb.net/") == "<redacted-mongodb-uri>"

    client = _mock_client(ping_exc=ConnectionFailure("Auth error for s3cr3t"))
    manager = MongoDatabaseManager(
        uri="mongodb+srv://alice:s3cr3t@cluster0.mongodb.net/",
        database_name="hyperlocal_workforce",
        client_factory=lambda uri, **kwargs: client,
    )
    with caplog.at_level("INFO"):
        asyncio.run(manager.connect())
    assert "alice" not in caplog.text
    assert "s3cr3t" not in caplog.text
    assert "mongodb+srv://alice:s3cr3t" not in caplog.text
