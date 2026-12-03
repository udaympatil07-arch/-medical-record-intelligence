"""Pydantic schema for the health check endpoint."""

from datetime import datetime

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Response payload for GET /api/v1/health."""

    status: str
    app_name: str
    version: str
    environment: str
    database: str
    timestamp: datetime
