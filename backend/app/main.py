"""FastAPI application entry point, middleware, lifespan, and exception handlers."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api import api_router
from app.core.config import Settings, get_settings
from app.database.connection import SessionLocal, build_engine, create_tables, engine, get_db
from app.database.seed import seed_database
from app.schemas.common import ErrorDetail, ErrorResponse

logger = logging.getLogger(__name__)


def _error_response(
    status_code: int,
    error_code: str,
    message: str,
    details: list[ErrorDetail] | None = None,
) -> JSONResponse:
    """Build a consistent JSON error response."""
    payload = ErrorResponse(
        error_code=error_code,
        message=message,
        details=details or [],
    )
    return JSONResponse(status_code=status_code, content=payload.model_dump(mode="json"))


def register_exception_handlers(application: FastAPI) -> None:
    """Attach centralized error handlers to the FastAPI application."""

    @application.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        _request: Request,
        exc: StarletteHTTPException,
    ) -> JSONResponse:
        return _error_response(
            status_code=exc.status_code,
            error_code=f"HTTP_{exc.status_code}",
            message=str(exc.detail),
        )

    @application.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        _request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        details = [
            ErrorDetail(
                location=".".join(str(part) for part in err.get("loc", ())),
                message=str(err.get("msg", "Invalid input")),
                type=err.get("type"),
            )
            for err in exc.errors()
        ]
        return _error_response(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            error_code="VALIDATION_ERROR",
            message="Request validation failed.",
            details=details,
        )

    @application.exception_handler(SQLAlchemyError)
    async def sqlalchemy_exception_handler(
        _request: Request,
        exc: SQLAlchemyError,
    ) -> JSONResponse:
        logger.exception("Database operation failed: %s", exc)
        return _error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="DATABASE_ERROR",
            message="A database error occurred while processing the request.",
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(
        _request: Request,
        exc: Exception,
    ) -> JSONResponse:
        logger.exception("Unhandled server exception: %s", exc)
        return _error_response(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="INTERNAL_SERVER_ERROR",
            message="An unexpected internal server error occurred.",
        )


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    """Initialize database tables and optional synthetic seed data on startup."""
    settings: Settings = getattr(application.state, "settings", None) or get_settings()
    target_engine = getattr(application.state, "engine", None) or engine
    target_session_factory = getattr(application.state, "session_local", None) or SessionLocal

    create_tables(target_engine)
    if settings.seed_synthetic_data:
        db = target_session_factory()
        try:
            seed_database(db, ground_truth_path=None)
        finally:
            db.close()
    yield
    if getattr(application.state, "owns_engine", False):
        target_engine.dispose()


def create_app(custom_settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    settings = custom_settings or get_settings()

    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Backend foundation for Intelligent Medical Record Analysis and Diagnostic "
            "Conflict Detection. Designed to support evidence-backed medical record "
            "review without making independent diagnoses or treatment decisions."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    application.state.settings = settings
    if custom_settings is not None:
        application.dependency_overrides[get_settings] = lambda: settings
        if custom_settings.database_url != str(engine.url):
            custom_engine = build_engine(custom_settings.database_url)
            custom_session_local = sessionmaker(
                bind=custom_engine,
                autoflush=False,
                autocommit=False,
                expire_on_commit=False,
                class_=Session,
            )
            application.state.engine = custom_engine
            application.state.session_local = custom_session_local
            application.state.owns_engine = True

            def _override_custom_db():
                db = custom_session_local()
                try:
                    yield db
                finally:
                    db.close()

            application.dependency_overrides[get_db] = _override_custom_db

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(application)
    application.include_router(api_router, prefix=settings.api_v1_prefix)

    return application


app = create_app()
