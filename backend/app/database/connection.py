"""SQLAlchemy 2.0 engine, session management, and SQLite connection setup."""

from collections.abc import Generator
from typing import Any

from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def _enable_sqlite_foreign_keys(dbapi_connection: Any, _connection_record: Any) -> None:
    """Ensure SQLite enforces foreign key constraints on every connection."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def build_engine(database_url: str) -> Engine:
    """Create a configured SQLAlchemy 2.0 Engine for the given database URL."""
    connect_args: dict[str, Any] = {}
    engine_kwargs: dict[str, Any] = {"pool_pre_ping": True}

    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        if database_url in {"sqlite://", "sqlite:///:memory:"}:
            engine_kwargs["poolclass"] = StaticPool

    db_engine = create_engine(
        database_url,
        connect_args=connect_args,
        **engine_kwargs,
    )

    if database_url.startswith("sqlite"):
        event.listen(db_engine, "connect", _enable_sqlite_foreign_keys)

    return db_engine


settings = get_settings()
engine = build_engine(settings.database_url)
SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
    class_=Session,
)


def get_db() -> Generator[Session, None, None]:
    """Provide a reusable transactional database session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def create_tables(target_engine: Engine | None = None) -> None:
    """Create all declared database tables if they do not exist and apply additive SQLite columns."""
    # Import models so metadata is populated before create_all runs.
    from app.database import models  # noqa: F401

    active_engine = target_engine or engine
    Base.metadata.create_all(bind=active_engine)

    if active_engine.dialect.name == "sqlite":
        _ensure_sqlite_document_columns(active_engine)


def _ensure_sqlite_document_columns(active_engine: Engine) -> None:
    """Safely add newly introduced metadata columns to existing SQLite medical_documents tables."""
    required_columns = {
        "raw_text": "TEXT",
        "text_quality": "FLOAT",
        "extractor_used": "VARCHAR(64)",
        "extraction_notes": "TEXT",
        "failure_reason": "TEXT",
    }
    with active_engine.begin() as conn:
        existing = {
            row[1]
            for row in conn.execute(text("PRAGMA table_info(medical_documents)")).fetchall()
        }
        for col_name, col_type in required_columns.items():
            if col_name not in existing:
                conn.execute(
                    text(f"ALTER TABLE medical_documents ADD COLUMN {col_name} {col_type}")
                )


def check_database_connection(db: Session) -> bool:
    """Verify the database connection is alive by running a lightweight query."""
    db.execute(text("SELECT 1"))
    return True
