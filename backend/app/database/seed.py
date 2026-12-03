"""Standalone seed script creating 20 synthetic patients, multi-provider documents,
traceable clinical records, planted conflicts, and ground_truth.json.

Usage:
    python -m app.database.seed
    python -m app.database.seed --force
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date, datetime, timezone
import json
from pathlib import Path
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.database.connection import SessionLocal, create_tables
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
    ProcessingStatus,
)

DEFAULT_GROUND_TRUTH_PATH = Path(__file__).resolve().parents[2] / "ground_truth.json"


@dataclass(frozen=True)
class _SyntheticProfile:
    patient_id: str
    full_name: str
    dob: date
    gender: str


_SYNTHETIC_PROFILES: tuple[_SyntheticProfile, ...] = (
    _SyntheticProfile("PAT-SYNTH-001", "Alex Mercer", date(1985, 4, 12), "Male"),
    _SyntheticProfile("PAT-SYNTH-002", "Maya Lin", date(1972, 11, 3), "Female"),
    _SyntheticProfile("PAT-SYNTH-003", "Samuel Ortiz", date(1968, 7, 19), "Male"),
    _SyntheticProfile("PAT-SYNTH-004", "Clara Bennett", date(1979, 2, 28), "Female"),
    _SyntheticProfile("PAT-SYNTH-005", "Daniel Okafor", date(1963, 9, 8), "Male"),
    _SyntheticProfile("PAT-SYNTH-006", "Elena Rostova", date(1958, 12, 15), "Female"),
    _SyntheticProfile("PAT-SYNTH-007", "Tariq Al-Mansoor", date(1981, 6, 23), "Male"),
    _SyntheticProfile("PAT-SYNTH-008", "Hannah Brooks", date(1992, 1, 30), "Female"),
    _SyntheticProfile("PAT-SYNTH-009", "Noah Takahashi", date(1975, 5, 14), "Male"),
    _SyntheticProfile("PAT-SYNTH-010", "Priya Deshmukh", date(1988, 8, 9), "Female"),
    _SyntheticProfile("PAT-SYNTH-011", "Lucas Moreau", date(1960, 3, 21), "Male"),
    _SyntheticProfile("PAT-SYNTH-012", "Sofia Alvarez", date(1995, 10, 4), "Female"),
    _SyntheticProfile("PAT-SYNTH-013", "Ethan Gallagher", date(1970, 4, 27), "Male"),
    _SyntheticProfile("PAT-SYNTH-014", "Nadia Kowalski", date(1983, 7, 11), "Female"),
    _SyntheticProfile("PAT-SYNTH-015", "Owen Mensah", date(1966, 11, 18), "Male"),
    _SyntheticProfile("PAT-SYNTH-016", "Grace Lindqvist", date(1990, 9, 2), "Female"),
    _SyntheticProfile("PAT-SYNTH-017", "Victor Petrov", date(1955, 6, 6), "Male"),
    _SyntheticProfile("PAT-SYNTH-018", "Amara Nwosu", date(1987, 12, 24), "Female"),
    _SyntheticProfile("PAT-SYNTH-019", "Benjamin Cho", date(1977, 1, 16), "Male"),
    _SyntheticProfile("PAT-SYNTH-020", "Isabella Rossi", date(1993, 5, 29), "Female"),
)

_PROVIDERS: tuple[str, ...] = (
    "northbridge_family_clinic",
    "harborview_medical_center",
    "oakwood_diagnostics_lab",
    "cedar_valley_pharmacy",
    "summit_internal_medicine",
    "riverside_imaging_associates",
    "metro_urgent_care",
)

_PRESCRIBERS: tuple[str, ...] = (
    "Dr. Evelyn Reed",
    "Dr. Marcus Chen",
    "Dr. Priya Nair",
    "Dr. Julian Hayes",
    "Dr. Tessa Morales",
)


def _utc_dt(d: date, hour: int = 9) -> datetime:
    return datetime(d.year, d.month, d.day, hour, 0, 0, tzinfo=timezone.utc)


def _doc_filename(doc_date: date, provider: str, doc_type: DocumentType) -> str:
    return f"{doc_date.isoformat()}_{provider}_{doc_type.value}.pdf"


def _add_doc(
    db: Session,
    doc_counter: list[int],
    patient_id: str,
    doc_type: DocumentType,
    doc_date: date,
    provider: str,
    status: ProcessingStatus = ProcessingStatus.COMPLETED,
) -> MedicalDocument:
    doc_counter[0] += 1
    doc = MedicalDocument(
        document_id=f"DOC-SYNTH-{doc_counter[0]:03d}",
        patient_id=patient_id,
        document_type=doc_type,
        original_filename=_doc_filename(doc_date, provider, doc_type),
        upload_date=_utc_dt(doc_date),
        processing_status=status,
    )
    db.add(doc)
    db.flush()
    return doc


def _record_finding(
    db: Session,
    patient_id: str,
    finding_type: FindingType,
    severity: str,
    confidence: float,
    explanation: str,
    evidence_specs: list[tuple[str, str, int, str]],
    reference_source: str = "internal table",
) -> Finding:
    full_explanation = (
        explanation
        if f"[Source: {reference_source}]" in explanation
        else f"{explanation} [Source: {reference_source}]"
    )
    finding = Finding(
        patient_id=patient_id,
        finding_type=finding_type,
        severity=severity,
        confidence=confidence,
        explanation=full_explanation,
        reference_source=reference_source,
        status="needs_clinician_review",
        created_at=datetime.now(timezone.utc),
    )
    db.add(finding)
    db.flush()

    for document_id, record_type, record_id, excerpt in evidence_specs:
        db.add(
            FindingEvidence(
                finding_id=finding.id,
                document_id=document_id,
                record_type=record_type,
                record_id=record_id,
                excerpt=excerpt,
            )
        )
    db.flush()
    return finding


def _seed_conflict_patients(
    db: Session,
    doc_counter: list[int],
) -> list[dict[str, Any]]:
    """Seed PAT-SYNTH-001 through PAT-SYNTH-007 with the 7 planted conflicts."""
    planted_cases: list[dict[str, Any]] = []

    # 1. Allergy in an old document + later conflicting prescription (PAT-SYNTH-001)
    p1 = "PAT-SYNTH-001"
    d1_old = _add_doc(
        db, doc_counter, p1, DocumentType.CLINICAL_RECORD, date(2024, 3, 14), "northbridge_family_clinic"
    )
    d1_lab = _add_doc(
        db, doc_counter, p1, DocumentType.LAB_REPORT, date(2025, 6, 2), "oakwood_diagnostics_lab"
    )
    d1_rx = _add_doc(
        db, doc_counter, p1, DocumentType.PRESCRIPTION, date(2026, 1, 18), "harborview_medical_center"
    )

    allergy_p1 = Allergy(
        patient_id=p1,
        document_id=d1_old.document_id,
        substance="Penicillin",
        reaction="Anaphylaxis and generalized urticaria",
        severity="severe",
        recorded_date=date(2024, 3, 14),
    )
    lab_p1 = LabResult(
        patient_id=p1,
        document_id=d1_lab.document_id,
        test_name="Hemoglobin",
        value=14.6,
        unit="g/dL",
        normalized_value=14.6,
        normalized_unit="g/dL",
        reference_low=13.5,
        reference_high=17.5,
        result_date=date(2025, 6, 2),
    )
    diag_p1 = Diagnosis(
        patient_id=p1,
        document_id=d1_old.document_id,
        name="Acute Bacterial Sinusitis",
        status=DiagnosisStatus.RESOLVED,
        recorded_date=date(2024, 3, 14),
    )
    med_p1 = Medication(
        patient_id=p1,
        document_id=d1_rx.document_id,
        drug_name="Amoxicillin",
        normalized_name="amoxicillin",
        dose_value=500.0,
        dose_unit="mg",
        frequency="three times daily",
        start_date=date(2026, 1, 18),
        prescriber="Dr. Evelyn Reed",
    )
    db.add_all([allergy_p1, lab_p1, diag_p1, med_p1])
    db.flush()

    f1 = _record_finding(
        db,
        patient_id=p1,
        finding_type=FindingType.ALLERGY_CONFLICT,
        severity="critical",
        confidence=0.96,
        explanation=(
            "Prescribed Amoxicillin (beta-lactam antibiotic) conflicts with a documented "
            "severe Penicillin allergy recorded on 2024-03-14. Flagged for clinician review."
        ),
        evidence_specs=[
            (
                d1_old.document_id,
                "allergy",
                allergy_p1.id,
                "Allergy: Penicillin — Reaction: Anaphylaxis and generalized urticaria (severe, 2024-03-14).",
            ),
            (
                d1_rx.document_id,
                "medication",
                med_p1.id,
                "Rx: Amoxicillin 500 mg three times daily starting 2026-01-18 by Dr. Evelyn Reed.",
            ),
        ],
    )
    planted_cases.append(
        {
            "conflict_category": "allergy_in_old_doc_with_later_conflicting_prescription",
            "finding_type": FindingType.ALLERGY_CONFLICT.value,
            "patient_id": p1,
            "finding_id": f1.id,
            "document_ids": [d1_old.document_id, d1_rx.document_id],
            "records": [
                {"record_type": "allergy", "record_id": allergy_p1.id, "document_id": d1_old.document_id},
                {"record_type": "medication", "record_id": med_p1.id, "document_id": d1_rx.document_id},
            ],
            "description": "Severe Penicillin allergy in 2024 clinical record conflicts with 2026 Amoxicillin prescription.",
        }
    )

    # 2. Known drug-drug interaction pair (PAT-SYNTH-002)
    p2 = "PAT-SYNTH-002"
    d2_rx = _add_doc(
        db, doc_counter, p2, DocumentType.PRESCRIPTION, date(2025, 10, 5), "summit_internal_medicine"
    )
    d2_disch = _add_doc(
        db, doc_counter, p2, DocumentType.DISCHARGE_SUMMARY, date(2026, 2, 2), "harborview_medical_center"
    )
    d2_img = _add_doc(
        db, doc_counter, p2, DocumentType.IMAGING_REPORT, date(2026, 2, 1), "riverside_imaging_associates"
    )

    med_p2_warfarin = Medication(
        patient_id=p2,
        document_id=d2_rx.document_id,
        drug_name="Warfarin",
        normalized_name="warfarin",
        dose_value=5.0,
        dose_unit="mg",
        frequency="once daily",
        start_date=date(2025, 10, 5),
        prescriber="Dr. Marcus Chen",
    )
    med_p2_ibuprofen = Medication(
        patient_id=p2,
        document_id=d2_disch.document_id,
        drug_name="Ibuprofen",
        normalized_name="ibuprofen",
        dose_value=400.0,
        dose_unit="mg",
        frequency="every 8 hours as needed",
        start_date=date(2026, 2, 2),
        prescriber="Dr. Priya Nair",
    )
    diag_p2 = Diagnosis(
        patient_id=p2,
        document_id=d2_rx.document_id,
        name="Atrial Fibrillation",
        status=DiagnosisStatus.ACTIVE,
        recorded_date=date(2025, 10, 5),
    )
    db.add_all([med_p2_warfarin, med_p2_ibuprofen, diag_p2])
    db.flush()

    f2 = _record_finding(
        db,
        patient_id=p2,
        finding_type=FindingType.DRUG_INTERACTION,
        severity="high",
        confidence=0.94,
        explanation=(
            "Concurrent Warfarin and Ibuprofen therapy across separate provider records "
            "carries a known anticoagulant-NSAID bleeding interaction risk."
        ),
        evidence_specs=[
            (
                d2_rx.document_id,
                "medication",
                med_p2_warfarin.id,
                "Active Rx: Warfarin 5 mg once daily started 2025-10-05 (Dr. Marcus Chen).",
            ),
            (
                d2_disch.document_id,
                "medication",
                med_p2_ibuprofen.id,
                "Discharge Rx: Ibuprofen 400 mg every 8 hours PRN started 2026-02-02 (Dr. Priya Nair).",
            ),
        ],
    )
    planted_cases.append(
        {
            "conflict_category": "known_drug_drug_interaction_pair",
            "finding_type": FindingType.DRUG_INTERACTION.value,
            "patient_id": p2,
            "finding_id": f2.id,
            "document_ids": [d2_rx.document_id, d2_disch.document_id],
            "records": [
                {"record_type": "medication", "record_id": med_p2_warfarin.id, "document_id": d2_rx.document_id},
                {"record_type": "medication", "record_id": med_p2_ibuprofen.id, "document_id": d2_disch.document_id},
            ],
            "description": "Warfarin + Ibuprofen interaction across outpatient prescription and discharge summary.",
        }
    )
    _ = d2_img  # traced via document table

    # 3. Same drug as both brand and generic name (PAT-SYNTH-003)
    p3 = "PAT-SYNTH-003"
    d3_rx = _add_doc(
        db, doc_counter, p3, DocumentType.PRESCRIPTION, date(2025, 8, 12), "northbridge_family_clinic"
    )
    d3_clin = _add_doc(
        db, doc_counter, p3, DocumentType.CLINICAL_RECORD, date(2026, 1, 25), "cedar_valley_pharmacy"
    )
    d3_lab = _add_doc(
        db, doc_counter, p3, DocumentType.LAB_REPORT, date(2026, 1, 20), "oakwood_diagnostics_lab"
    )

    med_p3_brand = Medication(
        patient_id=p3,
        document_id=d3_rx.document_id,
        drug_name="Lipitor",
        normalized_name="atorvastatin",
        dose_value=20.0,
        dose_unit="mg",
        frequency="once daily at bedtime",
        start_date=date(2025, 8, 12),
        prescriber="Dr. Evelyn Reed",
    )
    med_p3_generic = Medication(
        patient_id=p3,
        document_id=d3_clin.document_id,
        drug_name="Atorvastatin",
        normalized_name="atorvastatin",
        dose_value=20.0,
        dose_unit="mg",
        frequency="once daily",
        start_date=date(2026, 1, 25),
        prescriber="Dr. Marcus Chen",
    )
    diag_p3 = Diagnosis(
        patient_id=p3,
        document_id=d3_rx.document_id,
        name="Hyperlipidemia",
        status=DiagnosisStatus.ACTIVE,
        recorded_date=date(2025, 8, 12),
    )
    lab_p3 = LabResult(
        patient_id=p3,
        document_id=d3_lab.document_id,
        test_name="LDL Cholesterol",
        value=92.0,
        unit="mg/dL",
        normalized_value=2.38,
        normalized_unit="mmol/L",
        reference_low=0.0,
        reference_high=100.0,
        result_date=date(2026, 1, 20),
    )
    db.add_all([med_p3_brand, med_p3_generic, diag_p3, lab_p3])
    db.flush()

    f3 = _record_finding(
        db,
        patient_id=p3,
        finding_type=FindingType.DUPLICATE,
        severity="high",
        confidence=0.97,
        explanation=(
            "Potential duplicate statin therapy: brand-name Lipitor and generic Atorvastatin "
            "(normalized: atorvastatin) appear across separate active records."
        ),
        evidence_specs=[
            (
                d3_rx.document_id,
                "medication",
                med_p3_brand.id,
                "Medication: Lipitor 20 mg once daily at bedtime (start 2025-08-12).",
            ),
            (
                d3_clin.document_id,
                "medication",
                med_p3_generic.id,
                "Medication: Atorvastatin 20 mg once daily (start 2026-01-25).",
            ),
        ],
    )
    planted_cases.append(
        {
            "conflict_category": "same_drug_brand_and_generic",
            "finding_type": FindingType.DUPLICATE.value,
            "patient_id": p3,
            "finding_id": f3.id,
            "document_ids": [d3_rx.document_id, d3_clin.document_id],
            "records": [
                {"record_type": "medication", "record_id": med_p3_brand.id, "document_id": d3_rx.document_id},
                {"record_type": "medication", "record_id": med_p3_generic.id, "document_id": d3_clin.document_id},
            ],
            "description": "Brand Lipitor and generic Atorvastatin both listed as active medications.",
        }
    )

    # 4. Lab values in mixed units (mg/dL vs mmol/L) (PAT-SYNTH-004)
    p4 = "PAT-SYNTH-004"
    d4_lab1 = _add_doc(
        db, doc_counter, p4, DocumentType.LAB_REPORT, date(2025, 6, 15), "oakwood_diagnostics_lab"
    )
    d4_lab2 = _add_doc(
        db, doc_counter, p4, DocumentType.LAB_REPORT, date(2026, 2, 10), "harborview_medical_center"
    )
    d4_clin = _add_doc(
        db, doc_counter, p4, DocumentType.CLINICAL_RECORD, date(2026, 2, 12), "summit_internal_medicine"
    )

    lab_p4_mg = LabResult(
        patient_id=p4,
        document_id=d4_lab1.document_id,
        test_name="Fasting Glucose",
        value=108.0,
        unit="mg/dL",
        normalized_value=5.99,
        normalized_unit="mmol/L",
        reference_low=70.0,
        reference_high=99.0,
        result_date=date(2025, 6, 15),
    )
    lab_p4_mmol = LabResult(
        patient_id=p4,
        document_id=d4_lab2.document_id,
        test_name="Fasting Glucose",
        value=6.2,
        unit="mmol/L",
        normalized_value=6.2,
        normalized_unit="mmol/L",
        reference_low=3.9,
        reference_high=5.5,
        result_date=date(2026, 2, 10),
    )
    diag_p4 = Diagnosis(
        patient_id=p4,
        document_id=d4_clin.document_id,
        name="Impaired Fasting Glucose",
        status=DiagnosisStatus.ACTIVE,
        recorded_date=date(2026, 2, 12),
    )
    db.add_all([lab_p4_mg, lab_p4_mmol, diag_p4])
    db.flush()

    f4 = _record_finding(
        db,
        patient_id=p4,
        finding_type=FindingType.ABNORMAL_LAB,
        severity="medium",
        confidence=0.92,
        explanation=(
            "Fasting Glucose results appear in mixed units (108.0 mg/dL vs 6.2 mmol/L; "
            "normalized 5.99 vs 6.2 mmol/L), both exceeding standard reference upper bounds."
        ),
        evidence_specs=[
            (
                d4_lab1.document_id,
                "lab_result",
                lab_p4_mg.id,
                "Fasting Glucose: 108.0 mg/dL (ref 70.0-99.0 mg/dL) on 2025-06-15.",
            ),
            (
                d4_lab2.document_id,
                "lab_result",
                lab_p4_mmol.id,
                "Fasting Glucose: 6.2 mmol/L (ref 3.9-5.5 mmol/L) on 2026-02-10.",
            ),
        ],
    )
    planted_cases.append(
        {
            "conflict_category": "lab_values_in_mixed_units_mg_dl_vs_mmol_l",
            "finding_type": FindingType.ABNORMAL_LAB.value,
            "patient_id": p4,
            "finding_id": f4.id,
            "document_ids": [d4_lab1.document_id, d4_lab2.document_id],
            "records": [
                {"record_type": "lab_result", "record_id": lab_p4_mg.id, "document_id": d4_lab1.document_id, "unit": "mg/dL"},
                {"record_type": "lab_result", "record_id": lab_p4_mmol.id, "document_id": d4_lab2.document_id, "unit": "mmol/L"},
            ],
            "description": "Fasting Glucose reported in mg/dL (108.0) in 2025 and mmol/L (6.2) in 2026.",
        }
    )

    # 5. Diagnosis revised later but still active in an older record (PAT-SYNTH-005)
    p5 = "PAT-SYNTH-005"
    d5_old = _add_doc(
        db, doc_counter, p5, DocumentType.CLINICAL_RECORD, date(2024, 9, 10), "northbridge_family_clinic"
    )
    d5_disch = _add_doc(
        db, doc_counter, p5, DocumentType.DISCHARGE_SUMMARY, date(2026, 1, 29), "summit_internal_medicine"
    )
    d5_lab = _add_doc(
        db, doc_counter, p5, DocumentType.LAB_REPORT, date(2026, 1, 28), "oakwood_diagnostics_lab"
    )

    diag_p5_active = Diagnosis(
        patient_id=p5,
        document_id=d5_old.document_id,
        name="Type 2 Diabetes Mellitus",
        status=DiagnosisStatus.ACTIVE,
        recorded_date=date(2024, 9, 10),
    )
    diag_p5_revised = Diagnosis(
        patient_id=p5,
        document_id=d5_disch.document_id,
        name="Type 2 Diabetes Mellitus",
        status=DiagnosisStatus.REVISED,
        recorded_date=date(2026, 1, 29),
    )
    lab_p5 = LabResult(
        patient_id=p5,
        document_id=d5_lab.document_id,
        test_name="HbA1c",
        value=5.9,
        unit="%",
        normalized_value=5.9,
        normalized_unit="%",
        reference_low=4.0,
        reference_high=5.6,
        result_date=date(2026, 1, 28),
    )
    db.add_all([diag_p5_active, diag_p5_revised, lab_p5])
    db.flush()

    f5 = _record_finding(
        db,
        patient_id=p5,
        finding_type=FindingType.CONTRADICTORY_DIAGNOSIS,
        severity="medium",
        confidence=0.91,
        explanation=(
            "Type 2 Diabetes Mellitus was marked 'revised' in a 2026-01-29 discharge summary "
            "but remains listed as 'active' in the 2024-09-10 primary care record."
        ),
        evidence_specs=[
            (
                d5_old.document_id,
                "diagnosis",
                diag_p5_active.id,
                "Diagnosis: Type 2 Diabetes Mellitus — Status: active (2024-09-10).",
            ),
            (
                d5_disch.document_id,
                "diagnosis",
                diag_p5_revised.id,
                "Diagnosis: Type 2 Diabetes Mellitus — Status: revised (2026-01-29).",
            ),
        ],
    )
    planted_cases.append(
        {
            "conflict_category": "diagnosis_revised_later_still_active_in_older_record",
            "finding_type": FindingType.CONTRADICTORY_DIAGNOSIS.value,
            "patient_id": p5,
            "finding_id": f5.id,
            "document_ids": [d5_old.document_id, d5_disch.document_id],
            "records": [
                {"record_type": "diagnosis", "record_id": diag_p5_active.id, "document_id": d5_old.document_id, "status": "active"},
                {"record_type": "diagnosis", "record_id": diag_p5_revised.id, "document_id": d5_disch.document_id, "status": "revised"},
            ],
            "description": "Type 2 Diabetes Mellitus is active in 2024 record and revised in 2026 discharge summary.",
        }
    )

    # 6. Recent abnormal lab among older normal ones (PAT-SYNTH-006)
    p6 = "PAT-SYNTH-006"
    d6_lab1 = _add_doc(
        db, doc_counter, p6, DocumentType.LAB_REPORT, date(2024, 5, 11), "oakwood_diagnostics_lab"
    )
    d6_lab2 = _add_doc(
        db, doc_counter, p6, DocumentType.LAB_REPORT, date(2025, 4, 22), "oakwood_diagnostics_lab"
    )
    d6_lab3 = _add_doc(
        db, doc_counter, p6, DocumentType.LAB_REPORT, date(2026, 2, 18), "harborview_medical_center"
    )

    lab_p6_n1 = LabResult(
        patient_id=p6,
        document_id=d6_lab1.document_id,
        test_name="Serum Creatinine",
        value=0.9,
        unit="mg/dL",
        normalized_value=0.9,
        normalized_unit="mg/dL",
        reference_low=0.6,
        reference_high=1.2,
        result_date=date(2024, 5, 11),
    )
    lab_p6_n2 = LabResult(
        patient_id=p6,
        document_id=d6_lab2.document_id,
        test_name="Serum Creatinine",
        value=1.0,
        unit="mg/dL",
        normalized_value=1.0,
        normalized_unit="mg/dL",
        reference_low=0.6,
        reference_high=1.2,
        result_date=date(2025, 4, 22),
    )
    lab_p6_abn = LabResult(
        patient_id=p6,
        document_id=d6_lab3.document_id,
        test_name="Serum Creatinine",
        value=2.4,
        unit="mg/dL",
        normalized_value=2.4,
        normalized_unit="mg/dL",
        reference_low=0.6,
        reference_high=1.2,
        result_date=date(2026, 2, 18),
    )
    db.add_all([lab_p6_n1, lab_p6_n2, lab_p6_abn])
    db.flush()

    f6 = _record_finding(
        db,
        patient_id=p6,
        finding_type=FindingType.ABNORMAL_LAB,
        severity="high",
        confidence=0.95,
        explanation=(
            "Recent Serum Creatinine of 2.4 mg/dL (2026-02-18) exceeds the reference upper limit "
            "(1.2 mg/dL) and shows a sharp rise from prior normal values (0.9 and 1.0 mg/dL)."
        ),
        evidence_specs=[
            (
                d6_lab1.document_id,
                "lab_result",
                lab_p6_n1.id,
                "Baseline Serum Creatinine: 0.9 mg/dL (ref 0.6-1.2) on 2024-05-11.",
            ),
            (
                d6_lab2.document_id,
                "lab_result",
                lab_p6_n2.id,
                "Prior Serum Creatinine: 1.0 mg/dL (ref 0.6-1.2) on 2025-04-22.",
            ),
            (
                d6_lab3.document_id,
                "lab_result",
                lab_p6_abn.id,
                "Recent Serum Creatinine: 2.4 mg/dL (HIGH; ref 0.6-1.2) on 2026-02-18.",
            ),
        ],
    )
    planted_cases.append(
        {
            "conflict_category": "recent_abnormal_lab_among_older_normal_ones",
            "finding_type": FindingType.ABNORMAL_LAB.value,
            "patient_id": p6,
            "finding_id": f6.id,
            "document_ids": [d6_lab1.document_id, d6_lab2.document_id, d6_lab3.document_id],
            "records": [
                {"record_type": "lab_result", "record_id": lab_p6_n1.id, "document_id": d6_lab1.document_id, "value": 0.9},
                {"record_type": "lab_result", "record_id": lab_p6_n2.id, "document_id": d6_lab2.document_id, "value": 1.0},
                {"record_type": "lab_result", "record_id": lab_p6_abn.id, "document_id": d6_lab3.document_id, "value": 2.4},
            ],
            "description": "Serum Creatinine jumped to 2.4 mg/dL in 2026 after normal 2024 (0.9) and 2025 (1.0) values.",
        }
    )

    # 7. Missing required info for a medication (PAT-SYNTH-007)
    p7 = "PAT-SYNTH-007"
    d7_clin = _add_doc(
        db, doc_counter, p7, DocumentType.CLINICAL_RECORD, date(2025, 3, 19), "northbridge_family_clinic"
    )
    d7_lab = _add_doc(
        db, doc_counter, p7, DocumentType.LAB_REPORT, date(2026, 2, 1), "oakwood_diagnostics_lab"
    )
    d7_rx = _add_doc(
        db, doc_counter, p7, DocumentType.PRESCRIPTION, date(2026, 2, 14), "cedar_valley_pharmacy"
    )

    diag_p7 = Diagnosis(
        patient_id=p7,
        document_id=d7_clin.document_id,
        name="Prediabetes",
        status=DiagnosisStatus.ACTIVE,
        recorded_date=date(2025, 3, 19),
    )
    lab_p7 = LabResult(
        patient_id=p7,
        document_id=d7_lab.document_id,
        test_name="HbA1c",
        value=6.1,
        unit="%",
        normalized_value=6.1,
        normalized_unit="%",
        reference_low=4.0,
        reference_high=5.6,
        result_date=date(2026, 2, 1),
    )
    med_p7_incomplete = Medication(
        patient_id=p7,
        document_id=d7_rx.document_id,
        drug_name="Metformin",
        normalized_name="metformin",
        dose_value=None,
        dose_unit=None,
        frequency=None,
        start_date=date(2026, 2, 14),
        prescriber=None,
    )
    db.add_all([diag_p7, lab_p7, med_p7_incomplete])
    db.flush()

    f7 = _record_finding(
        db,
        patient_id=p7,
        finding_type=FindingType.MISSING_INFO,
        severity="medium",
        confidence=0.98,
        explanation=(
            "Medication record for Metformin is missing required prescription fields: "
            "dose_value, dose_unit, frequency, and prescriber."
        ),
        evidence_specs=[
            (
                d7_rx.document_id,
                "medication",
                med_p7_incomplete.id,
                "Incomplete Rx entry: Metformin (dose=NULL, unit=NULL, frequency=NULL, prescriber=NULL).",
            ),
        ],
    )
    planted_cases.append(
        {
            "conflict_category": "missing_required_info_for_medication",
            "finding_type": FindingType.MISSING_INFO.value,
            "patient_id": p7,
            "finding_id": f7.id,
            "document_ids": [d7_rx.document_id],
            "records": [
                {
                    "record_type": "medication",
                    "record_id": med_p7_incomplete.id,
                    "document_id": d7_rx.document_id,
                    "missing_fields": ["dose_value", "dose_unit", "frequency", "prescriber"],
                },
            ],
            "description": "Metformin prescription lacks dose_value, dose_unit, frequency, and prescriber.",
        }
    )

    return planted_cases


def _seed_baseline_patients(db: Session, doc_counter: list[int]) -> None:
    """Seed PAT-SYNTH-008 through PAT-SYNTH-017 with clean multi-provider records."""
    baseline_meds = (
        ("Lisinopril", "lisinopril", 10.0, "mg", "once daily"),
        ("Levothyroxine", "levothyroxine", 50.0, "mcg", "once daily before breakfast"),
        ("Omeprazole", "omeprazole", 20.0, "mg", "once daily"),
        ("Amlodipine", "amlodipine", 5.0, "mg", "once daily"),
        ("Metoprolol", "metoprolol", 25.0, "mg", "twice daily"),
    )
    baseline_diagnoses = (
        "Essential Hypertension",
        "Primary Hypothyroidism",
        "Gastroesophageal Reflux Disease",
        "Seasonal Allergic Rhinitis",
        "Mild Persistent Asthma",
    )
    baseline_allergies = (
        ("Latex", "Contact dermatitis", "mild"),
        ("Peanuts", "Oral pruritus", "moderate"),
        ("Dust Mites", "Allergic rhinitis", "mild"),
    )

    for idx, profile in enumerate(_SYNTHETIC_PROFILES[7:17], start=8):
        p_id = profile.patient_id
        provider_a = _PROVIDERS[idx % len(_PROVIDERS)]
        provider_b = _PROVIDERS[(idx + 2) % len(_PROVIDERS)]
        provider_c = _PROVIDERS[(idx + 4) % len(_PROVIDERS)]
        prescriber = _PRESCRIBERS[idx % len(_PRESCRIBERS)]

        date_old = date(2024, (idx % 12) + 1, 10)
        date_mid = date(2025, ((idx + 3) % 12) + 1, 15)
        date_new = date(2026, ((idx + 5) % 2) + 1, 18)

        d_clin = _add_doc(db, doc_counter, p_id, DocumentType.CLINICAL_RECORD, date_old, provider_a)
        d_lab = _add_doc(db, doc_counter, p_id, DocumentType.LAB_REPORT, date_mid, provider_b)
        d_rx = _add_doc(db, doc_counter, p_id, DocumentType.PRESCRIPTION, date_new, provider_c)

        med_name, norm_name, dose_val, dose_unit, freq = baseline_meds[idx % len(baseline_meds)]
        db.add(
            Medication(
                patient_id=p_id,
                document_id=d_rx.document_id,
                drug_name=med_name,
                normalized_name=norm_name,
                dose_value=dose_val,
                dose_unit=dose_unit,
                frequency=freq,
                start_date=date_new,
                prescriber=prescriber,
            )
        )
        db.add(
            LabResult(
                patient_id=p_id,
                document_id=d_lab.document_id,
                test_name="Potassium",
                value=4.1 + ((idx % 4) * 0.1),
                unit="mmol/L",
                normalized_value=4.1 + ((idx % 4) * 0.1),
                normalized_unit="mmol/L",
                reference_low=3.5,
                reference_high=5.1,
                result_date=date_mid,
            )
        )
        db.add(
            Diagnosis(
                patient_id=p_id,
                document_id=d_clin.document_id,
                name=baseline_diagnoses[idx % len(baseline_diagnoses)],
                status=DiagnosisStatus.ACTIVE,
                recorded_date=date_old,
            )
        )
        if idx % 2 == 0:
            substance, reaction, severity = baseline_allergies[idx % len(baseline_allergies)]
            db.add(
                Allergy(
                    patient_id=p_id,
                    document_id=d_clin.document_id,
                    substance=substance,
                    reaction=reaction,
                    severity=severity,
                    recorded_date=date_old,
                )
            )
        else:
            db.add(
                Allergy(
                    patient_id=p_id,
                    document_id=d_clin.document_id,
                    substance="No Known Drug Allergies (NKDA)",
                    reaction="None",
                    severity="none",
                    recorded_date=date_old,
                )
            )
    db.flush()


def _seed_normal_variation_patients(
    db: Session,
    doc_counter: list[int],
) -> list[dict[str, Any]]:
    """Seed PAT-SYNTH-018..020 with benign normal-variation cases (expected 0 conflicts)."""
    cases: list[dict[str, Any]] = []

    # 18. Slightly high but clinically explained lab (HbA1c 6.0% in well-controlled T2DM)
    p18 = "PAT-SYNTH-018"
    d18_clin = _add_doc(
        db, doc_counter, p18, DocumentType.CLINICAL_RECORD, date(2024, 7, 10), "northbridge_family_clinic"
    )
    d18_lab = _add_doc(
        db, doc_counter, p18, DocumentType.LAB_REPORT, date(2026, 1, 14), "oakwood_diagnostics_lab"
    )
    d18_rx = _add_doc(
        db, doc_counter, p18, DocumentType.PRESCRIPTION, date(2026, 1, 15), "cedar_valley_pharmacy"
    )
    db.add_all(
        [
            Diagnosis(
                patient_id=p18,
                document_id=d18_clin.document_id,
                name="Type 2 Diabetes Mellitus",
                status=DiagnosisStatus.ACTIVE,
                recorded_date=date(2024, 7, 10),
            ),
            Allergy(
                patient_id=p18,
                document_id=d18_clin.document_id,
                substance="No Known Drug Allergies (NKDA)",
                reaction="None",
                severity="none",
                recorded_date=date(2024, 7, 10),
            ),
            LabResult(
                patient_id=p18,
                document_id=d18_lab.document_id,
                test_name="Serum Creatinine",
                value=0.9,
                unit="mg/dL",
                normalized_value=0.9,
                normalized_unit="mg/dL",
                reference_low=0.6,
                reference_high=1.2,
                result_date=date(2026, 1, 14),
            ),
            LabResult(
                patient_id=p18,
                document_id=d18_lab.document_id,
                test_name="HbA1c",
                value=6.0,
                unit="%",
                normalized_value=6.0,
                normalized_unit="%",
                reference_low=4.0,
                reference_high=5.6,
                result_date=date(2026, 1, 14),
            ),
            Medication(
                patient_id=p18,
                document_id=d18_rx.document_id,
                drug_name="Metformin",
                normalized_name="metformin",
                dose_value=500.0,
                dose_unit="mg",
                frequency="twice daily",
                start_date=date(2026, 1, 15),
                prescriber="Dr. Evelyn Reed",
            ),
        ]
    )
    cases.append(
        {
            "case_category": "slightly_high_clinically_explained_lab",
            "patient_id": p18,
            "expected_findings": 0,
            "description": "HbA1c 6.0% (mildly above 5.6% ref) clinically explained by active T2DM with normal renal function.",
        }
    )

    # 19. Same drug under two names with no conflict (sequential dose titration Synthroid 50 -> Levothyroxine 75 mcg)
    p19 = "PAT-SYNTH-019"
    d19_old_rx = _add_doc(
        db, doc_counter, p19, DocumentType.PRESCRIPTION, date(2024, 8, 15), "northbridge_family_clinic"
    )
    d19_lab = _add_doc(
        db, doc_counter, p19, DocumentType.LAB_REPORT, date(2025, 11, 10), "oakwood_diagnostics_lab"
    )
    d19_new_rx = _add_doc(
        db, doc_counter, p19, DocumentType.PRESCRIPTION, date(2025, 11, 20), "summit_internal_medicine"
    )
    db.add_all(
        [
            Diagnosis(
                patient_id=p19,
                document_id=d19_old_rx.document_id,
                name="Primary Hypothyroidism",
                status=DiagnosisStatus.ACTIVE,
                recorded_date=date(2024, 8, 15),
            ),
            Allergy(
                patient_id=p19,
                document_id=d19_old_rx.document_id,
                substance="No Known Drug Allergies (NKDA)",
                reaction="None",
                severity="none",
                recorded_date=date(2024, 8, 15),
            ),
            LabResult(
                patient_id=p19,
                document_id=d19_lab.document_id,
                test_name="Potassium",
                value=4.2,
                unit="mmol/L",
                normalized_value=4.2,
                normalized_unit="mmol/L",
                reference_low=3.5,
                reference_high=5.1,
                result_date=date(2025, 11, 10),
            ),
            Medication(
                patient_id=p19,
                document_id=d19_old_rx.document_id,
                drug_name="Synthroid",
                normalized_name="levothyroxine",
                dose_value=50.0,
                dose_unit="mcg",
                frequency="once daily before breakfast",
                start_date=date(2024, 8, 15),
                prescriber="Dr. Julian Hayes",
            ),
            Medication(
                patient_id=p19,
                document_id=d19_new_rx.document_id,
                drug_name="Levothyroxine",
                normalized_name="levothyroxine",
                dose_value=75.0,
                dose_unit="mcg",
                frequency="once daily before breakfast",
                start_date=date(2025, 11, 20),
                prescriber="Dr. Julian Hayes",
            ),
        ]
    )
    cases.append(
        {
            "case_category": "same_drug_two_names_dose_titration_no_conflict",
            "patient_id": p19,
            "expected_findings": 0,
            "description": "Brand Synthroid 50 mcg in 2024 titrated to generic Levothyroxine 75 mcg in 2025.",
        }
    )

    # 20. Safe multi-drug regimen + resolved older unrelated diagnosis (no contradiction or interaction)
    p20 = "PAT-SYNTH-020"
    d20_old = _add_doc(
        db, doc_counter, p20, DocumentType.CLINICAL_RECORD, date(2024, 6, 1), "metro_urgent_care"
    )
    d20_lab = _add_doc(
        db, doc_counter, p20, DocumentType.LAB_REPORT, date(2025, 10, 5), "oakwood_diagnostics_lab"
    )
    d20_rx = _add_doc(
        db, doc_counter, p20, DocumentType.PRESCRIPTION, date(2025, 10, 12), "harborview_medical_center"
    )
    db.add_all(
        [
            Diagnosis(
                patient_id=p20,
                document_id=d20_old.document_id,
                name="Acute Bronchitis",
                status=DiagnosisStatus.RESOLVED,
                recorded_date=date(2024, 6, 1),
            ),
            Diagnosis(
                patient_id=p20,
                document_id=d20_rx.document_id,
                name="Essential Hypertension",
                status=DiagnosisStatus.ACTIVE,
                recorded_date=date(2025, 10, 12),
            ),
            Allergy(
                patient_id=p20,
                document_id=d20_old.document_id,
                substance="Latex",
                reaction="Contact dermatitis",
                severity="mild",
                recorded_date=date(2024, 6, 1),
            ),
            LabResult(
                patient_id=p20,
                document_id=d20_lab.document_id,
                test_name="Potassium",
                value=4.3,
                unit="mmol/L",
                normalized_value=4.3,
                normalized_unit="mmol/L",
                reference_low=3.5,
                reference_high=5.1,
                result_date=date(2025, 10, 5),
            ),
            Medication(
                patient_id=p20,
                document_id=d20_rx.document_id,
                drug_name="Lisinopril",
                normalized_name="lisinopril",
                dose_value=10.0,
                dose_unit="mg",
                frequency="once daily",
                start_date=date(2025, 10, 12),
                prescriber="Dr. Tessa Morales",
            ),
            Medication(
                patient_id=p20,
                document_id=d20_rx.document_id,
                drug_name="Amlodipine",
                normalized_name="amlodipine",
                dose_value=5.0,
                dose_unit="mg",
                frequency="once daily",
                start_date=date(2025, 10, 12),
                prescriber="Dr. Tessa Morales",
            ),
        ]
    )
    cases.append(
        {
            "case_category": "resolved_unrelated_diagnosis_and_safe_combination_therapy",
            "patient_id": p20,
            "expected_findings": 0,
            "description": "Resolved 2024 Acute Bronchitis alongside active Hypertension on safe Lisinopril + Amlodipine.",
        }
    )

    db.flush()
    return cases


def seed_database(
    db: Session,
    *,
    force: bool = False,
    ground_truth_path: Path | None = DEFAULT_GROUND_TRUTH_PATH,
) -> dict[str, Any]:
    """Populate 20 synthetic patients, documents, clinical records, and planted conflicts.

    Returns a summary dictionary. When `ground_truth_path` is provided and seeding
    runs, writes the planted conflict manifest to JSON.
    """
    existing_count = db.scalar(select(func.count()).select_from(Patient)) or 0
    if existing_count > 0 and not force:
        return {"seeded": False, "patients_created": 0, "planted_conflicts": 0}

    if force and existing_count > 0:
        # Delete in dependency-safe order (cascades handle children, explicit for clarity).
        db.execute(delete(FindingEvidence))
        db.execute(delete(Finding))
        db.execute(delete(Allergy))
        db.execute(delete(Diagnosis))
        db.execute(delete(LabResult))
        db.execute(delete(Medication))
        db.execute(delete(MedicalDocument))
        db.execute(delete(Patient))
        db.flush()

    now = datetime.now(timezone.utc)
    patients = [
        Patient(
            patient_id=profile.patient_id,
            full_name=profile.full_name,
            date_of_birth=profile.dob,
            gender=profile.gender,
            created_at=now,
        )
        for profile in _SYNTHETIC_PROFILES
    ]
    db.add_all(patients)
    db.flush()

    doc_counter = [0]
    planted_cases = _seed_conflict_patients(db, doc_counter)
    _seed_baseline_patients(db, doc_counter)
    normal_variation_cases = _seed_normal_variation_patients(db, doc_counter)

    db.commit()

    ground_truth_payload = {
        "schema_version": "1.0",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "synthetic_only": True,
        "total_patients": len(patients),
        "total_documents": doc_counter[0],
        "planted_conflicts": planted_cases,
        "normal_variation_cases": normal_variation_cases,
    }

    if ground_truth_path is not None:
        ground_truth_path.parent.mkdir(parents=True, exist_ok=True)
        ground_truth_path.write_text(
            json.dumps(ground_truth_payload, indent=2) + "\n",
            encoding="utf-8",
        )

    return {
        "seeded": True,
        "patients_created": len(patients),
        "documents_created": doc_counter[0],
        "planted_conflicts": len(planted_cases),
        "normal_variation_cases": len(normal_variation_cases),
        "ground_truth_path": str(ground_truth_path) if ground_truth_path else None,
    }


def main() -> None:
    """CLI entry point for seeding the development SQLite database."""
    parser = argparse.ArgumentParser(
        description="Seed synthetic patients, documents, clinical records, and ground_truth.json."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Clear existing patient data and re-seed from scratch.",
    )
    parser.add_argument(
        "--ground-truth-path",
        type=Path,
        default=DEFAULT_GROUND_TRUTH_PATH,
        help="Destination path for ground_truth.json.",
    )
    args = parser.parse_args()

    create_tables()
    db = SessionLocal()
    try:
        summary = seed_database(
            db,
            force=args.force,
            ground_truth_path=args.ground_truth_path,
        )
        print(json.dumps(summary, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
