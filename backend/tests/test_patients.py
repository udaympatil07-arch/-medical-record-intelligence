"""Tests for patient retrieval endpoints and error handling."""

from fastapi.testclient import TestClient


def test_list_patients_returns_synthetic_records(client: TestClient) -> None:
    """GET /api/v1/patients returns paginated synthetic patients."""
    response = client.get("/api/v1/patients")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 20
    assert len(payload["patients"]) == 20
    assert payload["patients"][0]["patient_id"] == "PAT-SYNTH-001"
    assert payload["patients"][0]["document_count"] == 3


def test_get_patient_by_id_returns_details_and_documents(client: TestClient) -> None:
    """GET /api/v1/patients/{patient_id} returns patient profile and linked documents."""
    response = client.get("/api/v1/patients/PAT-SYNTH-001")

    assert response.status_code == 200
    payload = response.json()
    assert payload["patient_id"] == "PAT-SYNTH-001"
    assert payload["full_name"] == "Alex Mercer"
    assert len(payload["documents"]) == 3
    doc_ids = {doc["document_id"] for doc in payload["documents"]}
    assert doc_ids == {"DOC-SYNTH-001", "DOC-SYNTH-002", "DOC-SYNTH-003"}


def test_get_missing_patient_returns_structured_404(client: TestClient) -> None:
    """GET /api/v1/patients/{patient_id} returns structured 404 for unknown ID."""
    response = client.get("/api/v1/patients/PAT-UNKNOWN-999")

    assert response.status_code == 404
    payload = response.json()
    assert payload["error_code"] == "HTTP_404"
    assert "PAT-UNKNOWN-999" in payload["message"]


def test_invalid_pagination_returns_structured_422(client: TestClient) -> None:
    """Invalid query parameters return a structured 422 validation error."""
    response = client.get("/api/v1/patients?limit=0")

    assert response.status_code == 422
    payload = response.json()
    assert payload["error_code"] == "VALIDATION_ERROR"
    assert len(payload["details"]) >= 1
