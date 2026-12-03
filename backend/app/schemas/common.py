"""Shared Pydantic schemas for structured error responses."""

from datetime import datetime, timezone

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """Represents a single validation or field-level error."""

    location: str | None = None
    message: str
    type: str | None = None


class ErrorResponse(BaseModel):
    """Standardized API error payload."""

    error_code: str
    message: str
    details: list[ErrorDetail] = Field(default_factory=list)
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
