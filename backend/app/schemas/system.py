"""Schemas for system welcome and health endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class RootResponse(BaseModel):
    success: bool = True
    service: str
    version: str
    environment: str
    message: str
    health_endpoint: str = "/health"


class ApplicationHealthStatus(BaseModel):
    status: Literal["ok"] = "ok"
    service: str
    version: str
    environment: str


class DatabaseHealthStatus(BaseModel):
    status: Literal["connected", "unavailable"]
    connected: bool


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    application: ApplicationHealthStatus
    database: DatabaseHealthStatus
    ml_integration_enabled: bool = False
