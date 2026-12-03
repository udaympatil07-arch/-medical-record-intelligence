"""Tests for Phase 5 unified patient timeline summary and grounded AI explanations."""

from fastapi.testclient import TestClient
import httpx
import pytest

from app.core.config import Settings
from app.database.models import Finding, FindingEvidence, FindingType
from app.services.summary_service import (
    AI_DECISION_SUPPORT_LABEL,
    FindingExplanationError,
    LLMFindingExplainer,
    MockFindingExplainer,
    get_finding_explainer,
)


def test_patient_summary_timeline_sorted_with_attached_findings(client: TestClient) -> None:
    """GET /api/v1/patients/{id}/summary returns date-sorted records with findings attached."""
    resp_asc = client.get("/api/v1/patients/PAT-SYNTH-001/summary")
    assert resp_asc.status_code == 200
    payload = resp_asc.json()

    assert payload["patient"]["patient_id"] == "PAT-SYNTH-001"
    assert payload["sort_order"] == "asc"
    assert payload["explanations_included"] is False
    assert "not establish a medical diagnosis" in payload["clinical_safety_notice"].lower()
    assert payload["counts"] == {
        "documents": 3,
        "medications": 1,
        "labs": 1,
        "diagnoses": 1,
        "allergies": 1,
        "findings": 1,
        "timeline_items": 7,
    }

    dates_asc = [item["event_date"] for item in payload["timeline"]]
    assert dates_asc == sorted(dates_asc)

    # Top-level findings omit plain_language_explanation when include_explanations=false
    assert payload["findings"][0]["plain_language_explanation"] is None

    # Conflicting records (Penicillin allergy & Amoxicillin Rx) each have the finding attached
    allergy_item = next(item for item in payload["timeline"] if item["record_type"] == "allergy")
    med_item = next(item for item in payload["timeline"] if item["record_type"] == "medication")
    lab_item = next(item for item in payload["timeline"] if item["record_type"] == "lab_result")

    assert len(allergy_item["findings"]) == 1
    assert allergy_item["findings"][0]["finding_type"] == "allergy_conflict"
    assert len(med_item["findings"]) == 1
    assert med_item["findings"][0]["finding_type"] == "allergy_conflict"
    assert lab_item["findings"] == []

    # Descending sort order reverses chronological sequence
    resp_desc = client.get("/api/v1/patients/PAT-SYNTH-001/summary?sort_order=desc")
    assert resp_desc.status_code == 200
    dates_desc = [item["event_date"] for item in resp_desc.json()["timeline"]]
    assert dates_desc == sorted(dates_desc, reverse=True)


def test_patient_summary_with_mock_explanations_grounded_and_labelled(client: TestClient) -> None:
    """include_explanations=true attaches grounded AI-generated non-diagnosis explanations."""
    resp = client.get("/api/v1/patients/PAT-SYNTH-002/summary?include_explanations=true")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["explanations_included"] is True
    assert len(payload["findings"]) >= 1

    finding = payload["findings"][0]
    plain = finding["plain_language_explanation"]
    assert plain is not None
    assert plain["ai_generated"] is True
    assert plain["is_diagnosis"] is False
    assert plain["provider"] == "mock"
    assert plain["label"] == AI_DECISION_SUPPORT_LABEL
    assert "not a diagnosis" in plain["label"].lower()
    assert plain["grounded_evidence_ids"] == [ev["id"] for ev in finding["evidence"]]
    # Grounded strictly in evidence excerpts / document IDs
    for ev in finding["evidence"]:
        assert ev["document_id"] in plain["text"]


def test_llm_explainer_interface_and_grounding(monkeypatch: pytest.MonkeyPatch) -> None:
    """LLMFindingExplainer passes only evidence excerpts and labels output as decision support."""
    assert isinstance(get_finding_explainer(Settings(llm_provider="mock")), MockFindingExplainer)
    with pytest.raises(FindingExplanationError):
        LLMFindingExplainer(provider="openai", api_key="", model="gpt-4o-mini")

    captured_payloads: list[dict] = []

    class _FakeResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {
                "choices": [
                    {
                        "message": {
                            "content": (
                                "Records show a Penicillin allergy alongside an Amoxicillin "
                                "prescription across two documents; clinician verification is advised."
                            )
                        }
                    }
                ]
            }

    class _FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def post(self, url, json, headers):
            captured_payloads.append(json)
            return _FakeResponse()

    monkeypatch.setattr(httpx, "Client", _FakeClient)
    explainer = get_finding_explainer(
        Settings(llm_provider="openai", llm_api_key="test-key", llm_model="gpt-4o-mini")
    )
    assert isinstance(explainer, LLMFindingExplainer)

    finding = Finding(
        id=10,
        patient_id="PAT-SYNTH-001",
        finding_type=FindingType.ALLERGY_CONFLICT,
        severity="critical",
        confidence=0.96,
        explanation="Possible allergy conflict requiring review.",
        status="needs_clinician_review",
    )
    finding.evidence = [
        FindingEvidence(
            id=101,
            finding_id=10,
            document_id="DOC-SYNTH-001",
            record_type="allergy",
            record_id=1,
            excerpt="Allergy: Penicillin (severe, 2024-03-14).",
        ),
        FindingEvidence(
            id=102,
            finding_id=10,
            document_id="DOC-SYNTH-003",
            record_type="medication",
            record_id=1,
            excerpt="Rx: Amoxicillin 500 mg TID (2026-01-18).",
        ),
    ]

    result = explainer.explain(finding)
    assert result.ai_generated is True
    assert result.is_diagnosis is False
    assert result.label == AI_DECISION_SUPPORT_LABEL
    assert result.grounded_evidence_ids == (101, 102)
    assert "DOC-SYNTH-001" in captured_payloads[0]["messages"][1]["content"]
    assert "Amoxicillin 500 mg TID" in captured_payloads[0]["messages"][1]["content"]


def test_patient_summary_error_responses(client: TestClient) -> None:
    """Summary endpoint returns 404 for unknown patient and 422 for invalid sort_order."""
    missing = client.get("/api/v1/patients/PAT-UNKNOWN-999/summary")
    assert missing.status_code == 404
    assert missing.json()["error_code"] == "HTTP_404"

    bad_sort = client.get("/api/v1/patients/PAT-SYNTH-001/summary?sort_order=random")
    assert bad_sort.status_code == 422
    assert bad_sort.json()["error_code"] == "VALIDATION_ERROR"


def test_patient_summary_falls_back_when_llm_unavailable(
    client: TestClient,
) -> None:
    """When the external LLM fails (e.g. 503), summary endpoint still returns 200 with mock fallback."""
    from fastapi import FastAPI
    from app.api.routes.summary import get_explainer_dependency

    class _FailingExplainer:
        def explain(self, finding: Finding):
            raise FindingExplanationError("Simulated 503 Service Unavailable")

    app = client.app
    assert isinstance(app, FastAPI)
    app.dependency_overrides[get_explainer_dependency] = lambda: _FailingExplainer()
    try:
        resp = client.get("/api/v1/patients/PAT-SYNTH-002/summary?include_explanations=true")
        assert resp.status_code == 200
        payload = resp.json()
        assert payload["explanations_included"] is True
        assert len(payload["findings"]) >= 1
        assert payload["findings"][0]["plain_language_explanation"]["provider"] == "mock"
    finally:
        app.dependency_overrides.pop(get_explainer_dependency, None)
