"""Pytest coverage for system endpoints (GET /, GET /health) and settings."""

from __future__ import annotations

import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi.testclient import TestClient
from pymongo.errors import ConnectionFailure
from pydantic import ValidationError

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app.core.config import Settings, get_cached_settings, load_settings
from backend.app.db.connection import MongoDatabaseManager
from backend.app.main import create_app


def _make_mock_client(ping_ok: bool = True, ping_error: Exception | None = None) -> MagicMock:
    client = MagicMock()
    admin_db = MagicMock()
    if ping_error is not None:
        admin_db.command = AsyncMock(side_effect=ping_error)
    else:
        admin_db.command = AsyncMock(return_value={"ok": 1.0 if ping_ok else 0.0})
    client.admin = admin_db
    client.__getitem__ = MagicMock(return_value=MagicMock(name="target_database"))
    client.close = AsyncMock(return_value=None)
    return client


def test_root_welcome_endpoint_works_even_when_db_unavailable() -> None:
    mock_client = _make_mock_client(ping_error=ConnectionFailure("DB down"))
    manager = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="test_db",
        client_factory=lambda *args, **kwargs: mock_client,
    )
    app = create_app(settings=Settings(), db_manager=manager)

    with TestClient(app) as client:
        response = client.get("/")

    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["service"] == "Intelligent Hyperlocal Workforce Allocation API"
    assert data["version"] == "0.1.0"
    assert data["environment"] == "development"
    assert data["health_endpoint"] == "/health"
    assert isinstance(data["message"], str) and len(data["message"]) > 0


def test_health_endpoint_when_database_connected() -> None:
    mock_client = _make_mock_client(ping_ok=True)
    manager = MongoDatabaseManager(
        uri="mongodb://user:secret@localhost:27017",
        database_name="test_db",
        client_factory=lambda *args, **kwargs: mock_client,
    )
    app = create_app(settings=Settings(), db_manager=manager)

    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data == {
            "status": "ok",
            "application": {
                "status": "ok",
                "service": "Intelligent Hyperlocal Workforce Allocation API",
                "version": "0.1.0",
                "environment": "development",
            },
            "database": {
                "status": "connected",
                "connected": True,
            },
            "ml_integration_enabled": False,
        }
        assert "secret" not in response.text
        assert "mongodb://" not in response.text

    mock_client.close.assert_awaited_once()


def test_health_endpoint_when_database_unavailable() -> None:
    mock_client = _make_mock_client(ping_error=ConnectionFailure("Auth failure for secret"))
    manager = MongoDatabaseManager(
        uri="mongodb://user:secret@localhost:27017",
        database_name="test_db",
        client_factory=lambda *args, **kwargs: mock_client,
    )
    app = create_app(settings=Settings(), db_manager=manager)

    with TestClient(app) as client:
        response = client.get("/health")
        assert response.status_code == 503
        data = response.json()
        assert data == {
            "status": "degraded",
            "application": {
                "status": "ok",
                "service": "Intelligent Hyperlocal Workforce Allocation API",
                "version": "0.1.0",
                "environment": "development",
            },
            "database": {
                "status": "unavailable",
                "connected": False,
            },
            "ml_integration_enabled": False,
        }
        assert "secret" not in response.text
        assert "Auth failure" not in response.text

    mock_client.close.assert_awaited_once()


def test_settings_env_file_and_precedence(tmp_path: Path) -> None:
    env_file = tmp_path / ".env"
    env_file.write_text(
        "\n".join(
            [
                "# Comment line",
                "APP_NAME=Custom Backend Name",
                "APP_ENV=staging",
                "DEBUG=true",
                "API_PREFIX=api/v2/",
                "PORT=8085",
                "MONGODB_URI=mongodb+srv://cluster.example.mongodb.net",
                "MONGODB_DATABASE=workforce_staging",
                "MONGODB_SERVER_SELECTION_TIMEOUT_MS=5000",
            ]
        ),
        encoding="utf-8",
    )

    from_file = load_settings(env_file=env_file, environ={})
    assert from_file.app_name == "Custom Backend Name"
    assert from_file.app_env == "staging"
    assert from_file.debug is True
    assert from_file.api_prefix == "/api/v2"
    assert from_file.port == 8085
    assert from_file.mongodb_uri == "mongodb+srv://cluster.example.mongodb.net"
    assert from_file.mongodb_database == "workforce_staging"
    assert from_file.mongodb_server_selection_timeout_ms == 5000

    with_env_override = load_settings(
        env_file=env_file,
        environ={"APP_ENV": "test", "PORT": "9000", "MONGODB_DATABASE": "override_db"},
    )
    assert with_env_override.app_env == "test"
    assert with_env_override.port == 9000
    assert with_env_override.mongodb_database == "override_db"
    assert with_env_override.app_name == "Custom Backend Name"


def test_settings_validation_rejects_invalid_port_and_uri() -> None:
    assert Settings().mongodb_database == "hyperlocal_workforce"
    assert (
        Settings(mongodb_uri='"mongodb+srv://cluster.example.mongodb.net/"').mongodb_uri
        == "mongodb+srv://cluster.example.mongodb.net/"
    )

    with pytest.raises(ValidationError):
        Settings(port=70000)

    with pytest.raises(ValidationError):
        Settings(mongodb_uri="http://localhost:27017")

    with pytest.raises(ValidationError):
        Settings(mongodb_uri="MONGODB_URI=mongodb+srv://cluster.example.mongodb.net/")


def test_env_parser_handles_bom_quotes_inline_comments_and_rejects_duplicated_key(tmp_path: Path) -> None:
    quoted_env = tmp_path / ".quoted.env"
    quoted_env.write_bytes(
        (
            "\ufeff"
            'export MONGODB_URI="mongodb+srv://user:pass#1@cluster.example.mongodb.net/" # Atlas\n'
            "MONGODB_DATABASE=hyperlocal_workforce\n"
        ).encode("utf-8")
    )
    loaded = load_settings(env_file=quoted_env, environ={})
    assert loaded.mongodb_uri == "mongodb+srv://user:pass#1@cluster.example.mongodb.net/"
    assert loaded.mongodb_database == "hyperlocal_workforce"

    duplicated_key_env = tmp_path / ".duplicated.env"
    duplicated_key_env.write_text(
        "MONGODB_URI=MONGODB_URI=mongodb+srv://user:pass@cluster.example.mongodb.net/\n"
        "MONGODB_DATABASE=hyperlocal_workforce\n",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError):
        load_settings(env_file=duplicated_key_env, environ={})


def test_dependency_override_and_unknown_route() -> None:
    mock_client = _make_mock_client(ping_ok=True)
    manager = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="test_db",
        client_factory=lambda *args, **kwargs: mock_client,
    )
    app = create_app(settings=Settings(), db_manager=manager)
    custom = Settings(app_name="Test Override API", app_env="test", app_version="9.9.9")
    app.dependency_overrides[get_cached_settings] = lambda: custom

    try:
        with TestClient(app) as client:
            health_res = client.get("/health")
            assert health_res.status_code == 200
            assert health_res.json()["application"]["service"] == "Test Override API"
            assert health_res.json()["application"]["environment"] == "test"
            assert health_res.json()["application"]["version"] == "9.9.9"

            missing_res = client.get("/does-not-exist")
            assert missing_res.status_code == 404
    finally:
        app.dependency_overrides.clear()


def test_development_cors_allows_vite_origins_rejects_unknown_and_blocks_production() -> None:
    mock_client = _make_mock_client(ping_ok=True)
    dev_manager = MongoDatabaseManager(
        uri="mongodb://localhost:27017",
        database_name="hyperlocal_workforce",
        client_factory=lambda *args, **kwargs: mock_client,
    )
    dev_app = create_app(settings=Settings(app_env="development"), db_manager=dev_manager)
    with TestClient(dev_app) as client:
        for allowed_origin in ("http://127.0.0.1:5173", "http://localhost:5173"):
            preflight = client.options(
                "/api/v1/service-requests",
                headers={
                    "Origin": allowed_origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "Content-Type",
                },
            )
            assert preflight.status_code == 200
            assert preflight.headers.get("access-control-allow-origin") == allowed_origin
            assert preflight.headers.get("access-control-allow-origin") != "*"
            assert preflight.headers.get("access-control-allow-credentials") != "true"

            actual = client.get("/health", headers={"Origin": allowed_origin})
            assert actual.status_code == 200
            assert actual.headers.get("access-control-allow-origin") == allowed_origin

        rejected_preflight = client.options(
            "/api/v1/service-requests",
            headers={
                "Origin": "https://unauthorized.example.com",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "Content-Type",
            },
        )
        assert rejected_preflight.status_code == 400
        assert "access-control-allow-origin" not in rejected_preflight.headers

        rejected_actual = client.get(
            "/health", headers={"Origin": "https://unauthorized.example.com"}
        )
        assert rejected_actual.status_code == 200
        assert "access-control-allow-origin" not in rejected_actual.headers

    prod_app = create_app(settings=Settings(app_env="production"), db_manager=dev_manager)
    with TestClient(prod_app) as prod_client:
        prod_preflight = prod_client.options(
            "/api/v1/service-requests",
            headers={
                "Origin": "http://127.0.0.1:5173",
                "Access-Control-Request-Method": "POST",
            },
        )
        assert "access-control-allow-origin" not in prod_preflight.headers


def test_cors_allowed_origins_loaded_from_env() -> None:
    loaded = load_settings(
        env_file=None,
        environ={"CORS_ALLOWED_ORIGINS": "http://127.0.0.1:5173/, http://localhost:5173/"},
    )
    assert loaded.cors_allowed_origins == (
        "http://127.0.0.1:5173",
        "http://localhost:5173",
    )
