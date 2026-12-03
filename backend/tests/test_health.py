"""Tests for the health check endpoint."""

from fastapi.testclient import TestClient


def test_health_endpoint_returns_healthy(client: TestClient) -> None:
    """GET /api/v1/health returns 200 with healthy service and database status."""
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert payload["database"] == "connected"
    assert payload["environment"] == "test"
    assert "timestamp" in payload
