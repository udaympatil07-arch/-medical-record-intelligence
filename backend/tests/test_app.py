"""Tests for FastAPI startup, CORS headers, and Swagger/OpenAPI documentation."""

from pathlib import Path

from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from app.core.config import get_settings
from app.main import create_app


def test_swagger_and_openapi_docs_enabled(client: TestClient) -> None:
    """Swagger UI, ReDoc, and OpenAPI JSON are accessible and expose v1 routes."""
    docs_response = client.get("/docs")
    assert docs_response.status_code == 200
    assert "SwaggerUIBundle" in docs_response.text

    redoc_response = client.get("/redoc")
    assert redoc_response.status_code == 200

    openapi_response = client.get("/openapi.json")
    assert openapi_response.status_code == 200
    schema = openapi_response.json()
    paths = schema.get("paths", {})
    assert "/api/v1/health" in paths
    assert "/api/v1/patients" in paths
    assert "/api/v1/patients/{patient_id}" in paths
    assert "/api/v1/patients/{patient_id}/medications" in paths
    assert "/api/v1/patients/{patient_id}/labs" in paths
    assert "/api/v1/patients/{patient_id}/diagnoses" in paths
    assert "/api/v1/patients/{patient_id}/allergies" in paths
    assert "/api/v1/patients/{patient_id}/findings" in paths


def test_cors_headers_configured(client: TestClient) -> None:
    """Configured CORS origin receives Access-Control-Allow-Origin header."""
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:3000"


def test_application_starts_and_reads_database_url_from_env(
    tmp_path: Path,
    monkeypatch: MonkeyPatch,
) -> None:
    """App reads DATABASE_URL from env and starts cleanly through lifespan."""
    env_db = tmp_path / "startup_test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{env_db.as_posix()}")
    monkeypatch.setenv("SEED_SYNTHETIC_DATA", "false")
    get_settings.cache_clear()

    try:
        settings = get_settings()
        assert settings.database_url == f"sqlite:///{env_db.as_posix()}"

        startup_app = create_app(custom_settings=settings)
        with TestClient(startup_app) as startup_client:
            resp = startup_client.get("/api/v1/health")
            assert resp.status_code == 200
            assert resp.json()["status"] == "healthy"
            assert env_db.exists()
    finally:
        get_settings.cache_clear()
