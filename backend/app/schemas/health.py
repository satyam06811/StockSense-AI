"""Schemas for health check and Phase 1 system status endpoints."""

from datetime import datetime
from typing import List

from pydantic import BaseModel


class DatabaseStatus(BaseModel):
    """Represents current MySQL database connectivity state."""

    status: str
    dialect: str
    database: str
    host: str
    detail: str


class HealthResponse(BaseModel):
    """Standard API health payload."""

    status: str
    app_name: str
    version: str
    environment: str
    timestamp: datetime
    database: DatabaseStatus


class ModuleStatus(BaseModel):
    """Phase 1 placeholder status for platform modules."""

    id: str
    name: str
    phase_status: str
    description: str


class SystemModulesResponse(BaseModel):
    """List of StockSense AI platform modules and their readiness."""

    phase: str
    modules: List[ModuleStatus]
