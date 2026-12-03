"""Pytest configuration and isolated test database fixtures."""

from collections.abc import Generator
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.database.connection import Base, build_engine, create_tables, get_db
from app.database.seed import seed_database
from app.main import create_app


@pytest.fixture()
def test_db_url(tmp_path: Path) -> str:
    """Provide an isolated SQLite database URL for each test."""
    db_file = tmp_path / "test_medical_records.db"
    return f"sqlite:///{db_file.as_posix()}"


@pytest.fixture()
def db_engine(test_db_url: str) -> Generator[Engine, None, None]:
    """Create a fresh SQLAlchemy 2.0 engine and schema per test."""
    engine = build_engine(test_db_url)
    create_tables(engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def db_session(db_engine: Engine) -> Generator[Session, None, None]:
    """Provide a SQLAlchemy session bound to the isolated test engine."""
    testing_session_local = sessionmaker(
        bind=db_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )
    session = testing_session_local()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_engine: Engine, test_db_url: str) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to an isolated seeded test database."""
    testing_session_local = sessionmaker(
        bind=db_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )

    seed_session = testing_session_local()
    try:
        seed_database(seed_session, ground_truth_path=None)
    finally:
        seed_session.close()

    test_settings = Settings(
        database_url=test_db_url,
        environment="test",
        seed_synthetic_data=False,
        llm_provider="mock",
        llm_api_key=None,
    )
    test_app = create_app(custom_settings=test_settings)

    def override_get_db() -> Generator[Session, None, None]:
        session = testing_session_local()
        try:
            yield session
        finally:
            session.close()

    test_app.dependency_overrides[get_db] = override_get_db

    with TestClient(test_app) as test_client:
        yield test_client

    test_app.dependency_overrides.clear()


@pytest.fixture()
def empty_client(db_engine: Engine, test_db_url: str) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to a completely empty isolated test database."""
    testing_session_local = sessionmaker(
        bind=db_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )

    test_settings = Settings(
        database_url=test_db_url,
        environment="test",
        seed_synthetic_data=False,
        allow_reset=False,
        llm_provider="mock",
        llm_api_key=None,
    )
    test_app = create_app(custom_settings=test_settings)

    def override_get_db() -> Generator[Session, None, None]:
        session = testing_session_local()
        try:
            yield session
        finally:
            session.close()

    test_app.dependency_overrides[get_db] = override_get_db

    with TestClient(test_app) as test_client:
        yield test_client

    test_app.dependency_overrides.clear()
