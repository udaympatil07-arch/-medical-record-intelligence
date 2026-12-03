"""Tests for Phase 6 integration readiness: OpenAPI examples, pagination/filters, CORS, and errors."""

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


EXPECTED_ENDPOINTS: set[tuple[str, str]] = {
    ("/api/v1/health", "get"),
    ("/api/v1/reset", "post"),
    ("/api/v1/patients", "get"),
    ("/api/v1/patients", "post"),
    ("/api/v1/patients/{patient_id}", "get"),
    ("/api/v1/patients/{patient_id}/medications", "get"),
    ("/api/v1/patients/{patient_id}/labs", "get"),
    ("/api/v1/patients/{patient_id}/diagnoses", "get"),
    ("/api/v1/patients/{patient_id}/allergies", "get"),
    ("/api/v1/patients/{patient_id}/findings", "get"),
    ("/api/v1/patients/{patient_id}/documents", "post"),
    ("/api/v1/patients/{patient_id}/analyze", "post"),
    ("/api/v1/analyze-all", "post"),
    ("/api/v1/patients/{patient_id}/summary", "get"),
    ("/api/v1/evaluation/report", "get"),
}


def test_exported_openapi_json_matches_app_and_has_examples_for_every_endpoint() -> None:
    """openapi.json at repo root matches live schema and defines example responses on all endpoints."""
    repo_root = Path(__file__).resolve().parents[1]
    openapi_path = repo_root / "openapi.json"
    assert openapi_path.exists()

    exported = json.loads(openapi_path.read_text(encoding="utf-8"))
    live = app.openapi()
    assert exported == live

    paths = exported.get("paths", {})
    found_endpoints: set[tuple[str, str]] = set()

    for path, methods in paths.items():
        for method, operation in methods.items():
            found_endpoints.add((path, method.lower()))
            responses = operation.get("responses", {})
            success_codes = [code for code in responses if str(code).startswith("2")]
            assert len(success_codes) >= 1, f"Missing 2xx response on {method.upper()} {path}"
            for code in success_codes:
                app_json = responses[code].get("content", {}).get("application/json", {})
                assert "example" in app_json or "examples" in app_json, (
                    f"Missing example response on {method.upper()} {path} [{code}]"
                )

    assert EXPECTED_ENDPOINTS.issubset(found_endpoints)


def test_cors_allows_frontend_dev_origins(client: TestClient) -> None:
    """CORS preflight allows both localhost:3000 and localhost:5173."""
    for origin in ("http://localhost:3000", "http://localhost:5173"):
        resp = client.options(
            "/api/v1/patients",
            headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
            },
        )
        assert resp.status_code == 200
        assert resp.headers.get("access-control-allow-origin") == origin


def test_list_endpoints_pagination_and_filters(client: TestClient) -> None:
    """List endpoints support consistent skip/limit pagination and query filters."""
    # Patients search & pagination
    p_resp = client.get("/api/v1/patients?search=Mercer&skip=0&limit=5")
    assert p_resp.status_code == 200
    p_data = p_resp.json()
    assert p_data["total"] == 1
    assert p_data["skip"] == 0
    assert p_data["limit"] == 5
    assert p_data["patients"][0]["patient_id"] == "PAT-SYNTH-001"

    # Medications filter + pagination (PAT-SYNTH-002 has Warfarin + Ibuprofen)
    m_all = client.get("/api/v1/patients/PAT-SYNTH-002/medications?skip=0&limit=1")
    assert m_all.status_code == 200
    assert m_all.json()["total"] == 2
    assert len(m_all.json()["medications"]) == 1
    assert m_all.json()["skip"] == 0
    assert m_all.json()["limit"] == 1

    m_filt = client.get("/api/v1/patients/PAT-SYNTH-002/medications?normalized_name=warfarin")
    assert m_filt.status_code == 200
    assert m_filt.json()["total"] == 1
    assert m_filt.json()["medications"][0]["drug_name"] == "Warfarin"

    # Labs filter by date_from & pagination (PAT-SYNTH-006 has 3 Creatinine labs: 2024, 2025, 2026)
    l_filt = client.get(
        "/api/v1/patients/PAT-SYNTH-006/labs?test_name=Creatinine&date_from=2025-01-01&skip=0&limit=1"
    )
    assert l_filt.status_code == 200
    l_data = l_filt.json()
    assert l_data["total"] == 2
    assert len(l_data["labs"]) == 1
    assert l_data["labs"][0]["result_date"] == "2026-02-18"

    # Diagnoses filter by status (PAT-SYNTH-005 has 1 active and 1 revised)
    d_filt = client.get("/api/v1/patients/PAT-SYNTH-005/diagnoses?status=revised")
    assert d_filt.status_code == 200
    assert d_filt.json()["total"] == 1
    assert d_filt.json()["diagnoses"][0]["status"] == "revised"

    # Allergies filter by severity
    a_filt = client.get("/api/v1/patients/PAT-SYNTH-001/allergies?severity=severe")
    assert a_filt.status_code == 200
    assert a_filt.json()["total"] == 1
    assert a_filt.json()["allergies"][0]["substance"] == "Penicillin"

    # Findings filter by finding_type and severity after running analysis on PAT-SYNTH-002
    client.post("/api/v1/patients/PAT-SYNTH-002/analyze")
    f_all = client.get("/api/v1/patients/PAT-SYNTH-002/findings?skip=0&limit=1")
    assert f_all.status_code == 200
    assert f_all.json()["total"] >= 1
    assert len(f_all.json()["findings"]) == 1

    f_filt = client.get(
        "/api/v1/patients/PAT-SYNTH-002/findings?finding_type=drug_interaction&severity=high&status=needs_clinician_review"
    )
    assert f_filt.status_code == 200
    assert f_filt.json()["total"] == 1
    assert f_filt.json()["findings"][0]["finding_type"] == "drug_interaction"
    assert f_filt.json()["findings"][0]["severity"] == "high"

    f_empty = client.get("/api/v1/patients/PAT-SYNTH-002/findings?severity=critical")
    assert f_empty.status_code == 200
    assert f_empty.json()["total"] == 0
    assert f_empty.json()["findings"] == []


def test_consistent_error_response_format(client: TestClient) -> None:
    """HTTP 404 and 422 errors return standardized ErrorResponse fields."""
    r404 = client.get("/api/v1/patients/PAT-NONEXISTENT/findings")
    assert r404.status_code == 404
    e404 = r404.json()
    assert set(e404.keys()) == {"error_code", "message", "details", "timestamp"}
    assert e404["error_code"] == "HTTP_404"

    r422 = client.get("/api/v1/patients/PAT-SYNTH-001/findings?finding_type=not_a_type")
    assert r422.status_code == 422
    e422 = r422.json()
    assert set(e422.keys()) == {"error_code", "message", "details", "timestamp"}
    assert e422["error_code"] == "VALIDATION_ERROR"
    assert len(e422["details"]) >= 1
