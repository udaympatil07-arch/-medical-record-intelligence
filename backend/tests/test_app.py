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
            empty_list = startup_client.get("/api/v1/patients")
            assert empty_list.status_code == 200
            assert empty_list.json()["total"] == 0
    finally:
        get_settings.cache_clear()


def test_default_settings_disable_demo_seeding_and_reset() -> None:
    """Default application settings start clean without demo seeding or unsafe reset enabled."""
    from app.core.config import Settings

    defaults = Settings(_env_file=None)
    assert defaults.seed_synthetic_data is False
    assert defaults.allow_reset is False


def test_vercel_env_uses_writable_tmp_sqlite_and_imports_entrypoint(
    monkeypatch: MonkeyPatch,
) -> None:
    """When running on Vercel without external DATABASE_URL, default SQLite moves to /tmp and api/index.py loads."""
    import importlib.util
    from app.core.config import Settings
    import main as backend_entrypoint

    assert backend_entrypoint.app is not None
    root_api_index = Path(__file__).resolve().parents[2] / "api" / "index.py"
    spec = importlib.util.spec_from_file_location("vercel_api_index", root_api_index)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.app is not None

    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.setenv("VERCEL_URL", "meditrace-demo.vercel.app")
    vercel_settings = Settings(_env_file=None)
    assert vercel_settings.database_url == "sqlite:////tmp/medical_records.db"
    assert "https://meditrace-demo.vercel.app" in vercel_settings.cors_origins
