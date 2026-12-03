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


def test_empty_database_endpoints_and_isolated_evaluation(empty_client: TestClient) -> None:
    """Every core endpoint returns clean empty results on a fresh DB, and evaluation never mutates it."""
    p_resp = empty_client.get("/api/v1/patients")
    assert p_resp.status_code == 200
    assert p_resp.json() == {"total": 0, "skip": 0, "limit": 50, "patients": []}

    analyze_resp = empty_client.post("/api/v1/analyze-all")
    assert analyze_resp.status_code == 200
    assert analyze_resp.json()["patients_analyzed"] == 0
    assert analyze_resp.json()["total_findings"] == 0

    eval_empty = empty_client.get("/api/v1/evaluation/report?isolated=false&run_analysis=false")
    assert eval_empty.status_code == 200
    assert eval_empty.json()["patients_evaluated"] == 0
    assert eval_empty.json()["total_planted"] == 0

    # Isolated evaluation still works without modifying the empty main DB
    eval_isolated = empty_client.get("/api/v1/evaluation/report?isolated=true")
    assert eval_isolated.status_code == 200
    assert eval_isolated.json()["patients_evaluated"] == 20
    assert eval_isolated.json()["overall_recall"] == 1.0

    # Confirm main DB is still completely empty
    assert empty_client.get("/api/v1/patients").json()["total"] == 0


def test_create_patient_from_scratch_upload_and_guarded_reset(empty_client: TestClient) -> None:
    """Users can create patients from scratch, ingest documents, and reset when allowed."""
    from fastapi import FastAPI
    from app.core.config import Settings, get_settings

    # Validation errors on bad payload
    bad_resp = empty_client.post(
        "/api/v1/patients",
        json={"full_name": "   ", "date_of_birth": "2099-01-01", "gender": "Female"},
    )
    assert bad_resp.status_code == 422

    # Create valid patient cleanly
    create_resp = empty_client.post(
        "/api/v1/patients",
        json={
            "patient_id": "PAT-CUSTOM-001",
            "full_name": "Jordan Patel",
            "date_of_birth": "1982-06-15",
            "gender": "Female",
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    assert created["patient_id"] == "PAT-CUSTOM-001"
    assert "synthetic or de-identified" in created["synthetic_only_notice"].lower()

    # Duplicate patient_id rejected with 409
    dup_resp = empty_client.post(
        "/api/v1/patients",
        json={
            "patient_id": "PAT-CUSTOM-001",
            "full_name": "Jordan Patel",
            "date_of_birth": "1982-06-15",
            "gender": "Female",
        },
    )
    assert dup_resp.status_code == 409

    # Upload document & trigger conflict detection on created patient
    ingest_resp = empty_client.post(
        "/api/v1/patients/PAT-CUSTOM-001/documents",
        json={
            "document_type": "clinical_record",
            "document_text": (
                "Allergy: Penicillin - severe hives\n"
                "Rx: Amoxicillin 500 mg three times daily by Dr. Lee\n"
            ),
            "original_filename": "intake.txt",
        },
    )
    assert ingest_resp.status_code == 201
    assert ingest_resp.json()["findings_count"] >= 1

    # Reset is blocked by default (ALLOW_RESET=false -> 403)
    blocked = empty_client.post("/api/v1/reset")
    assert blocked.status_code == 403

    # Reset wipes DB cleanly when ALLOW_RESET=true
    app = empty_client.app
    assert isinstance(app, FastAPI)
    app.dependency_overrides[get_settings] = lambda: Settings(
        environment="test",
        allow_reset=True,
        seed_synthetic_data=False,
        llm_provider="mock",
    )
    try:
        reset_ok = empty_client.post("/api/v1/reset")
        assert reset_ok.status_code == 200
        assert reset_ok.json()["status"] == "reset"
        assert reset_ok.json()["deleted"]["patients"] == 1
        assert empty_client.get("/api/v1/patients").json()["total"] == 0
    finally:
        app.dependency_overrides.pop(get_settings, None)
