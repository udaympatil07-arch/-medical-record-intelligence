"""Tests for clinical tables, 20-patient seed script, ground_truth.json, and clinical endpoints."""

from datetime import date
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import Engine, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.models import (
    Allergy,
    Diagnosis,
    DiagnosisStatus,
    DocumentType,
    Finding,
    FindingEvidence,
    FindingType,
    LabResult,
    MedicalDocument,
    Medication,
    Patient,
)
from app.database.seed import seed_database


def test_clinical_and_finding_tables_created(db_engine: Engine) -> None:
    """Verify all new clinical and finding tables exist with expected columns."""
    inspector = inspect(db_engine)
    table_names = set(inspector.get_table_names())
    expected_tables = {
        "patients",
        "medical_documents",
        "medications",
        "lab_results",
        "diagnoses",
        "allergies",
        "findings",
        "finding_evidence",
    }
    assert expected_tables.issubset(table_names)

    expected_columns = {
        "medications": {
            "id",
            "patient_id",
            "document_id",
            "drug_name",
            "normalized_name",
            "dose_value",
            "dose_unit",
            "frequency",
            "start_date",
            "prescriber",
        },
        "lab_results": {
            "id",
            "patient_id",
            "document_id",
            "test_name",
            "value",
            "unit",
            "normalized_value",
            "normalized_unit",
            "reference_low",
            "reference_high",
            "result_date",
        },
        "diagnoses": {
            "id",
            "patient_id",
            "document_id",
            "name",
            "status",
            "recorded_date",
        },
        "allergies": {
            "id",
            "patient_id",
            "document_id",
            "substance",
            "reaction",
            "severity",
            "recorded_date",
        },
        "findings": {
            "id",
            "patient_id",
            "finding_type",
            "severity",
            "confidence",
            "explanation",
            "reference_source",
            "status",
            "created_at",
        },
        "finding_evidence": {
            "id",
            "finding_id",
            "document_id",
            "record_type",
            "record_id",
            "excerpt",
        },
    }

    for table, cols in expected_columns.items():
        actual_cols = {col["name"] for col in inspector.get_columns(table)}
        assert actual_cols == cols


def test_clinical_records_require_valid_patient_and_document(db_session: Session) -> None:
    """Clinical records enforce foreign keys to both Patient and MedicalDocument."""
    patient = Patient(
        patient_id="PAT-TRACE-001",
        full_name="Test Traceability",
        date_of_birth=date(1980, 1, 1),
        gender="Female",
    )
    doc = MedicalDocument(
        document_id="DOC-TRACE-001",
        patient_id="PAT-TRACE-001",
        document_type=DocumentType.PRESCRIPTION,
        original_filename="trace_rx.pdf",
    )
    db_session.add_all([patient, doc])
    db_session.flush()

    med = Medication(
        patient_id="PAT-TRACE-001",
        document_id="DOC-TRACE-001",
        drug_name="Aspirin",
        normalized_name="aspirin",
        dose_value=81.0,
        dose_unit="mg",
        frequency="once daily",
        start_date=date(2026, 1, 1),
        prescriber="Dr. Test",
    )
    finding = Finding(
        patient_id="PAT-TRACE-001",
        finding_type=FindingType.MISSING_INFO,
        severity="low",
        confidence=0.85,
        explanation="Sample finding for FK traceability check.",
    )
    db_session.add_all([med, finding])
    db_session.flush()

    evidence = FindingEvidence(
        finding_id=finding.id,
        document_id="DOC-TRACE-001",
        record_type="medication",
        record_id=med.id,
        excerpt="Aspirin 81 mg daily",
    )
    db_session.add(evidence)
    db_session.commit()

    # Invalid document_id should fail FK constraint.
    bad_lab = LabResult(
        patient_id="PAT-TRACE-001",
        document_id="DOC-MISSING-999",
        test_name="Glucose",
        value=95.0,
        unit="mg/dL",
        result_date=date(2026, 1, 2),
    )
    db_session.add(bad_lab)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Invalid diagnosis status or confidence out of range should fail constraints.
    bad_finding = Finding(
        patient_id="PAT-TRACE-001",
        finding_type=FindingType.ABNORMAL_LAB,
        severity="high",
        confidence=1.5,
        explanation="Out-of-range confidence.",
    )
    db_session.add(bad_finding)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Cascade delete removes linked findings and evidence when patient is deleted.
    db_session.delete(patient)
    db_session.commit()
    assert db_session.scalars(select(Medication)).all() == []
    assert db_session.scalars(select(Finding)).all() == []
    assert db_session.scalars(select(FindingEvidence)).all() == []


def test_seed_script_creates_20_patients_and_ground_truth(
    db_session: Session,
    tmp_path: Path,
) -> None:
    """Seed script generates 20 patients, multi-provider docs, and all 7 planted conflicts."""
    gt_path = tmp_path / "ground_truth.json"
    summary = seed_database(db_session, ground_truth_path=gt_path)

    assert summary["seeded"] is True
    assert summary["patients_created"] == 20
    assert summary["planted_conflicts"] == 7
    assert gt_path.exists()

    gt_data = json.loads(gt_path.read_text(encoding="utf-8"))
    assert gt_data["synthetic_only"] is True
    assert gt_data["total_patients"] == 20
    assert gt_data["total_documents"] >= 60

    categories = {item["conflict_category"] for item in gt_data["planted_conflicts"]}
    assert categories == {
        "allergy_in_old_doc_with_later_conflicting_prescription",
        "known_drug_drug_interaction_pair",
        "same_drug_brand_and_generic",
        "lab_values_in_mixed_units_mg_dl_vs_mmol_l",
        "diagnosis_revised_later_still_active_in_older_record",
        "recent_abnormal_lab_among_older_normal_ones",
        "missing_required_info_for_medication",
    }

    # Verify idempotency when called again without force=True.
    second_run = seed_database(db_session, ground_truth_path=gt_path)
    assert second_run["seeded"] is False


def test_clinical_endpoints_return_traceable_planted_conflicts(client: TestClient) -> None:
    """Verify /medications, /labs, /diagnoses, /allergies, and /findings endpoints."""
    # 1. Allergy conflict (PAT-SYNTH-001)
    allergies_resp = client.get("/api/v1/patients/PAT-SYNTH-001/allergies")
    assert allergies_resp.status_code == 200
    allergies_data = allergies_resp.json()
    assert allergies_data["total"] == 1
    assert allergies_data["allergies"][0]["substance"] == "Penicillin"
    assert allergies_data["allergies"][0]["document_id"] == "DOC-SYNTH-001"

    meds_resp = client.get("/api/v1/patients/PAT-SYNTH-001/medications")
    assert meds_resp.status_code == 200
    assert meds_resp.json()["medications"][0]["drug_name"] == "Amoxicillin"
    assert meds_resp.json()["medications"][0]["document_id"] == "DOC-SYNTH-003"

    findings_resp = client.get("/api/v1/patients/PAT-SYNTH-001/findings")
    assert findings_resp.status_code == 200
    findings_data = findings_resp.json()
    assert findings_data["total"] == 1
    finding = findings_data["findings"][0]
    assert finding["finding_type"] == "allergy_conflict"
    assert finding["status"] == "needs_clinician_review"
    assert len(finding["evidence"]) == 2

    # 2. Drug interaction pair (PAT-SYNTH-002)
    p2_meds = client.get("/api/v1/patients/PAT-SYNTH-002/medications").json()
    assert {m["normalized_name"] for m in p2_meds["medications"]} == {"warfarin", "ibuprofen"}
    p2_findings = client.get("/api/v1/patients/PAT-SYNTH-002/findings").json()
    assert p2_findings["findings"][0]["finding_type"] == "drug_interaction"

    # 3. Brand vs generic duplicate (PAT-SYNTH-003)
    p3_meds = client.get("/api/v1/patients/PAT-SYNTH-003/medications").json()
    assert {m["drug_name"] for m in p3_meds["medications"]} == {"Lipitor", "Atorvastatin"}
    assert {m["normalized_name"] for m in p3_meds["medications"]} == {"atorvastatin"}

    # 4. Mixed units mg/dL vs mmol/L (PAT-SYNTH-004)
    p4_labs = client.get("/api/v1/patients/PAT-SYNTH-004/labs").json()
    assert {lab["unit"] for lab in p4_labs["labs"]} == {"mg/dL", "mmol/L"}

    # 5. Revised vs active diagnosis (PAT-SYNTH-005)
    p5_diags = client.get("/api/v1/patients/PAT-SYNTH-005/diagnoses").json()
    assert {d["status"] for d in p5_diags["diagnoses"]} == {
        DiagnosisStatus.ACTIVE.value,
        DiagnosisStatus.REVISED.value,
    }

    # 6. Recent abnormal lab among older normal ones (PAT-SYNTH-006)
    p6_labs = client.get("/api/v1/patients/PAT-SYNTH-006/labs").json()
    assert p6_labs["total"] == 3
    assert p6_labs["labs"][0]["value"] == 2.4

    # 7. Missing medication info (PAT-SYNTH-007)
    p7_meds = client.get("/api/v1/patients/PAT-SYNTH-007/medications").json()
    assert p7_meds["medications"][0]["drug_name"] == "Metformin"
    assert p7_meds["medications"][0]["dose_value"] is None
    assert p7_meds["medications"][0]["prescriber"] is None


@pytest.mark.parametrize(
    "suffix",
    ["medications", "labs", "diagnoses", "allergies", "findings"],
)
def test_clinical_endpoints_return_404_for_unknown_patient(
    client: TestClient,
    suffix: str,
) -> None:
    """All clinical sub-endpoints return structured 404 when patient_id does not exist."""
    response = client.get(f"/api/v1/patients/PAT-DOES-NOT-EXIST/{suffix}")
    assert response.status_code == 404
    assert response.json()["error_code"] == "HTTP_404"
