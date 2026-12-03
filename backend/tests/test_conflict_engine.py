"""Tests for Phase 2 deterministic conflict detection engine and analysis endpoints."""

from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import (
    Allergy,
    Diagnosis,
    DiagnosisStatus,
    DocumentType,
    Finding,
    FindingType,
    LabResult,
    MedicalDocument,
    Medication,
    Patient,
)
from app.services.conflict_engine import (
    analyze_patient,
    detect_abnormal_labs,
    detect_allergy_conflicts,
    detect_contradictory_diagnoses,
    detect_drug_interactions,
    detect_duplicates,
    detect_missing_info,
    load_drug_interactions,
    PatientClinicalData,
)


def _create_patient_with_docs(db: Session, patient_id: str, num_docs: int = 3) -> list[MedicalDocument]:
    patient = Patient(
        patient_id=patient_id,
        full_name="Synthetic Engine Test",
        date_of_birth=date(1980, 1, 1),
        gender="Female",
    )
    db.add(patient)
    db.flush()

    docs: list[MedicalDocument] = []
    for idx in range(1, num_docs + 1):
        doc = MedicalDocument(
            document_id=f"DOC-{patient_id}-{idx}",
            patient_id=patient_id,
            document_type=DocumentType.CLINICAL_RECORD,
            original_filename=f"doc_{idx}.pdf",
        )
        db.add(doc)
        docs.append(doc)
    db.flush()
    return docs


def test_interactions_table_loads_curated_pairs() -> None:
    """Curated interactions.json loads cleanly with warfarin+ibuprofen and safe wording."""
    table = load_drug_interactions()
    assert len(table) >= 15
    pair = table.get(("ibuprofen", "warfarin"))
    assert pair is not None
    assert pair.severity == "high"
    assert "clinician review" in pair.explanation.lower()


def test_allergy_cross_reactivity_rule(db_session: Session) -> None:
    """Penicillin allergy flags both Amoxicillin (same family) and Cephalexin (beta-lactam)."""
    docs = _create_patient_with_docs(db_session, "PAT-ENG-ALLERGY", num_docs=3)
    allergy = Allergy(
        patient_id="PAT-ENG-ALLERGY",
        document_id=docs[0].document_id,
        substance="Penicillin",
        reaction="Anaphylaxis",
        severity="severe",
        recorded_date=date(2024, 1, 10),
    )
    med_amox = Medication(
        patient_id="PAT-ENG-ALLERGY",
        document_id=docs[1].document_id,
        drug_name="Amoxil",
        normalized_name="amoxicillin",
        dose_value=500.0,
        dose_unit="mg",
        frequency="TID",
        start_date=date(2026, 1, 5),
        prescriber="Dr. A",
    )
    med_ceph = Medication(
        patient_id="PAT-ENG-ALLERGY",
        document_id=docs[2].document_id,
        drug_name="Keflex",
        normalized_name="cephalexin",
        dose_value=500.0,
        dose_unit="mg",
        frequency="QID",
        start_date=date(2026, 1, 6),
        prescriber="Dr. B",
    )
    db_session.add_all([allergy, med_amox, med_ceph])
    db_session.flush()

    data = PatientClinicalData(
        patient_id="PAT-ENG-ALLERGY",
        medications=(med_amox, med_ceph),
        lab_results=(),
        diagnoses=(),
        allergies=(allergy,),
    )
    findings = detect_allergy_conflicts(data)
    assert len(findings) == 2
    by_key = {f.rule_key: f for f in findings}
    amox_f = by_key[f"allergy:{allergy.id}:amoxicillin"]
    ceph_f = by_key[f"allergy:{allergy.id}:cephalexin"]
    assert amox_f.severity == "critical"
    assert ceph_f.severity == "high"
    assert ceph_f.confidence < amox_f.confidence
    assert all(len(f.evidence) == 2 for f in findings)


def test_drug_interaction_and_unknown_drug_safety(db_session: Session) -> None:
    """Curated drug interactions are flagged while unknown drugs are not guessed."""
    docs = _create_patient_with_docs(db_session, "PAT-ENG-DDI", num_docs=2)
    m1 = Medication(
        patient_id="PAT-ENG-DDI",
        document_id=docs[0].document_id,
        drug_name="Coumadin",
        normalized_name="warfarin",
        dose_value=5.0,
        dose_unit="mg",
        frequency="daily",
        start_date=date(2026, 1, 1),
        prescriber="Dr. A",
    )
    m2 = Medication(
        patient_id="PAT-ENG-DDI",
        document_id=docs[1].document_id,
        drug_name="Advil",
        normalized_name="ibuprofen",
        dose_value=400.0,
        dose_unit="mg",
        frequency="PRN",
        start_date=date(2026, 1, 10),
        prescriber="Dr. B",
    )
    m_unknown = Medication(
        patient_id="PAT-ENG-DDI",
        document_id=docs[1].document_id,
        drug_name="ExperimentalDrugX99",
        normalized_name=None,
        dose_value=10.0,
        dose_unit="mg",
        frequency="daily",
        start_date=date(2026, 1, 11),
        prescriber="Dr. B",
    )
    db_session.add_all([m1, m2, m_unknown])
    db_session.flush()

    findings = detect_drug_interactions(
        PatientClinicalData("PAT-ENG-DDI", (m1, m2, m_unknown), (), (), ())
    )
    assert len(findings) == 1
    assert findings[0].finding_type == FindingType.DRUG_INTERACTION
    assert findings[0].severity == "high"
    assert {ev.record_id for ev in findings[0].evidence} == {m1.id, m2.id}


def test_contradictory_diagnosis_rule(db_session: Session) -> None:
    """Older active diagnosis contradicted by newer revised/resolved diagnosis is flagged."""
    docs = _create_patient_with_docs(db_session, "PAT-ENG-DIAG", num_docs=2)
    d_old = Diagnosis(
        patient_id="PAT-ENG-DIAG",
        document_id=docs[0].document_id,
        name="Asthma",
        status=DiagnosisStatus.ACTIVE,
        recorded_date=date(2024, 5, 1),
    )
    d_new = Diagnosis(
        patient_id="PAT-ENG-DIAG",
        document_id=docs[1].document_id,
        name="Asthma",
        status=DiagnosisStatus.RESOLVED,
        recorded_date=date(2026, 1, 15),
    )
    db_session.add_all([d_old, d_new])
    db_session.flush()

    findings = detect_contradictory_diagnoses(
        PatientClinicalData("PAT-ENG-DIAG", (), (), (d_old, d_new), ())
    )
    assert len(findings) == 1
    assert findings[0].finding_type == FindingType.CONTRADICTORY_DIAGNOSIS
    assert {ev.record_id for ev in findings[0].evidence} == {d_old.id, d_new.id}


def test_abnormal_lab_rule_trend_and_mild_suppression(db_session: Session) -> None:
    """Significant abnormal lab jump is flagged; mild clinically explained lab is not over-flagged."""
    docs = _create_patient_with_docs(db_session, "PAT-ENG-LAB", num_docs=3)
    cr1 = LabResult(
        patient_id="PAT-ENG-LAB",
        document_id=docs[0].document_id,
        test_name="Serum Creatinine",
        value=80.0,
        unit="umol/L",
        normalized_value=0.9,
        normalized_unit="mg/dL",
        reference_low=53.0,
        reference_high=106.0,
        result_date=date(2025, 1, 1),
    )
    cr2 = LabResult(
        patient_id="PAT-ENG-LAB",
        document_id=docs[1].document_id,
        test_name="Serum Creatinine",
        value=2.4,
        unit="mg/dL",
        normalized_value=2.4,
        normalized_unit="mg/dL",
        reference_low=0.6,
        reference_high=1.2,
        result_date=date(2026, 2, 1),
    )
    # Mild HbA1c explained by Prediabetes
    a1c_mild = LabResult(
        patient_id="PAT-ENG-LAB",
        document_id=docs[2].document_id,
        test_name="HbA1c",
        value=5.9,
        unit="%",
        normalized_value=5.9,
        normalized_unit="%",
        reference_low=4.0,
        reference_high=5.6,
        result_date=date(2026, 2, 1),
    )
    diag = Diagnosis(
        patient_id="PAT-ENG-LAB",
        document_id=docs[0].document_id,
        name="Prediabetes",
        status=DiagnosisStatus.ACTIVE,
        recorded_date=date(2025, 1, 1),
    )
    db_session.add_all([cr1, cr2, a1c_mild, diag])
    db_session.flush()

    findings = detect_abnormal_labs(
        PatientClinicalData("PAT-ENG-LAB", (), (cr1, cr2, a1c_mild), (diag,), ())
    )
    assert len(findings) == 1
    assert findings[0].finding_type == FindingType.ABNORMAL_LAB
    assert findings[0].severity == "high"
    assert {ev.record_id for ev in findings[0].evidence} == {cr1.id, cr2.id}


def test_missing_info_rules(db_session: Session) -> None:
    """Missing prescription fields, missing renal function, and missing allergies are flagged."""
    docs = _create_patient_with_docs(db_session, "PAT-ENG-MISS", num_docs=1)
    med = Medication(
        patient_id="PAT-ENG-MISS",
        document_id=docs[0].document_id,
        drug_name="Metformin",
        normalized_name="metformin",
        dose_value=None,
        dose_unit=None,
        frequency=None,
        start_date=date(2026, 2, 1),
        prescriber=None,
    )
    db_session.add(med)
    db_session.flush()

    findings = detect_missing_info(
        PatientClinicalData("PAT-ENG-MISS", (med,), (), (), ())
    )
    rule_keys = {f.rule_key for f in findings}
    assert f"missing_med_fields:{med.id}" in rule_keys
    assert "missing_renal:metformin" in rule_keys
    assert "missing_allergy_record" in rule_keys


def test_duplicate_rule_merges_three_documents_into_one_finding(db_session: Session) -> None:
    """Same medication across 3 documents merges into a single duplicate finding with 3 evidence rows."""
    docs = _create_patient_with_docs(db_session, "PAT-ENG-DUP", num_docs=3)
    meds = [
        Medication(
            patient_id="PAT-ENG-DUP",
            document_id=docs[0].document_id,
            drug_name="Lipitor",
            normalized_name="atorvastatin",
            dose_value=20.0,
            dose_unit="mg",
            frequency="daily",
            start_date=date(2025, 1, 1),
            prescriber="Dr. A",
        ),
        Medication(
            patient_id="PAT-ENG-DUP",
            document_id=docs[1].document_id,
            drug_name="Atorvastatin",
            normalized_name="atorvastatin",
            dose_value=20.0,
            dose_unit="mg",
            frequency="daily",
            start_date=date(2025, 6, 1),
            prescriber="Dr. B",
        ),
        Medication(
            patient_id="PAT-ENG-DUP",
            document_id=docs[2].document_id,
            drug_name="atorvastin",
            normalized_name=None,  # verify on-the-fly normalization resolution too
            dose_value=20.0,
            dose_unit="mg",
            frequency="daily",
            start_date=date(2026, 1, 1),
            prescriber="Dr. C",
        ),
    ]
    db_session.add_all(meds)
    db_session.flush()

    findings = detect_duplicates(PatientClinicalData("PAT-ENG-DUP", tuple(meds), (), (), ()))
    assert len(findings) == 1
    assert findings[0].finding_type == FindingType.DUPLICATE
    assert len(findings[0].evidence) == 3


def test_analyze_patient_endpoint_planted_conflicts_and_idempotency(client: TestClient) -> None:
    """POST /api/v1/patients/{id}/analyze detects all 7 planted conflicts and is idempotent."""
    expected_planted = {
        "PAT-SYNTH-001": FindingType.ALLERGY_CONFLICT.value,
        "PAT-SYNTH-002": FindingType.DRUG_INTERACTION.value,
        "PAT-SYNTH-003": FindingType.DUPLICATE.value,
        "PAT-SYNTH-004": FindingType.ABNORMAL_LAB.value,
        "PAT-SYNTH-005": FindingType.CONTRADICTORY_DIAGNOSIS.value,
        "PAT-SYNTH-006": FindingType.ABNORMAL_LAB.value,
        "PAT-SYNTH-007": FindingType.MISSING_INFO.value,
    }

    for pid, expected_type in expected_planted.items():
        resp1 = client.post(f"/api/v1/patients/{pid}/analyze")
        assert resp1.status_code == 200
        payload1 = resp1.json()
        assert payload1["patient_id"] == pid
        assert payload1["findings_count"] >= 1
        found_types = {f["finding_type"] for f in payload1["findings"]}
        assert expected_type in found_types

        for finding in payload1["findings"]:
            assert finding["status"] == "needs_clinician_review"
            assert 0.0 <= finding["confidence"] <= 1.0
            assert "clinician review" in finding["explanation"].lower()
            assert len(finding["evidence"]) >= 1

        # Re-running must be strictly idempotent (no duplicate findings created)
        resp2 = client.post(f"/api/v1/patients/{pid}/analyze")
        assert resp2.status_code == 200
        payload2 = resp2.json()
        assert payload2["findings_created"] == 0
        assert payload2["findings_removed"] == 0
        assert payload2["findings_count"] == payload1["findings_count"]
        assert [f["id"] for f in payload2["findings"]] == [f["id"] for f in payload1["findings"]]


def test_analyze_patient_404_and_analyze_all_idempotency(client: TestClient) -> None:
    """Unknown patient returns 404; POST /api/v1/analyze-all runs cleanly and is idempotent."""
    missing = client.post("/api/v1/patients/PAT-MISSING-999/analyze")
    assert missing.status_code == 404
    assert missing.json()["error_code"] == "HTTP_404"

    first = client.post("/api/v1/analyze-all")
    assert first.status_code == 200
    p1 = first.json()
    assert p1["patients_analyzed"] == 20
    assert p1["total_findings"] >= 7

    second = client.post("/api/v1/analyze-all")
    assert second.status_code == 200
    p2 = second.json()
    assert p2["patients_analyzed"] == 20
    assert p2["total_findings"] == p1["total_findings"]
    assert p2["total_created"] == 0
    assert p2["total_removed"] == 0


def test_analyze_patient_normalizes_unnormalized_records_first(db_session: Session) -> None:
    """analyze_patient normalizes raw Medication and LabResult rows before running rules."""
    docs = _create_patient_with_docs(db_session, "PAT-ENG-NORM", num_docs=2)
    m1 = Medication(
        patient_id="PAT-ENG-NORM",
        document_id=docs[0].document_id,
        drug_name="Lipitor",
        normalized_name=None,
        dose_value=20.0,
        dose_unit="mg",
        frequency="daily",
        start_date=date(2026, 1, 1),
        prescriber="Dr. A",
    )
    m2 = Medication(
        patient_id="PAT-ENG-NORM",
        document_id=docs[1].document_id,
        drug_name="atorvastin",
        normalized_name=None,
        dose_value=20.0,
        dose_unit="mg",
        frequency="daily",
        start_date=date(2026, 1, 5),
        prescriber="Dr. B",
    )
    allergy = Allergy(
        patient_id="PAT-ENG-NORM",
        document_id=docs[0].document_id,
        substance="Latex",
        reaction="Rash",
        severity="mild",
        recorded_date=date(2025, 1, 1),
    )
    db_session.add_all([m1, m2, allergy])
    db_session.commit()

    result = analyze_patient(db_session, "PAT-ENG-NORM")
    assert result.normalization.medications_matched == 2
    assert any(f.finding_type == FindingType.DUPLICATE for f in result.findings)
    persisted = db_session.scalars(select(Finding).where(Finding.patient_id == "PAT-ENG-NORM")).all()
    assert len(persisted) == result.findings_count
