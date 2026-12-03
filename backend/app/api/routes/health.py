"""Health check endpoint verifying service and database availability."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.connection import check_database_connection, get_db
from app.database.reset import reset_database
from app.schemas.examples import HEALTH_RESPONSES, RESET_RESPONSES
from app.schemas.health import HealthResponse

router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Service and database health check",
    responses=HEALTH_RESPONSES,
)
def health_check(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    """Verify the API service is running and the database connection responds."""
    try:
        check_database_connection(db)
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database connection check failed.",
        ) from exc

    return HealthResponse(
        status="healthy",
        app_name=settings.app_name,
        version=settings.app_version,
        environment=settings.environment,
        database="connected",
        timestamp=datetime.now(timezone.utc),
    )


@router.post(
    "/reset",
    status_code=status.HTTP_200_OK,
    summary="Wipe all patient and clinical data from the main database (guarded by ALLOW_RESET)",
    responses=RESET_RESPONSES,
)
def reset_main_database(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> dict[str, object]:
    """Clear all main database tables when ALLOW_RESET=true is explicitly enabled."""
    if not settings.allow_reset:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Database reset is disabled. Set ALLOW_RESET=true to enable.",
        )

    deleted = reset_database(db)
    return {
        "status": "reset",
        "deleted": deleted,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
