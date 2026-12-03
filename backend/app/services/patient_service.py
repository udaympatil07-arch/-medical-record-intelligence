"""Service layer for querying patients and their traceable clinical records."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any, TypeVar
from uuid import uuid4

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.database.models import (
    Allergy,
    Diagnosis,
    DiagnosisStatus,
    Finding,
    FindingType,
    LabResult,
    Medication,
    Patient,
)

ModelT = TypeVar("ModelT", Medication, LabResult, Diagnosis, Allergy)


def list_patients(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    search: str | None = None,
) -> tuple[list[Patient], int]:
    """Return a paginated, optionally filtered list of patients and total matching count."""
    conditions: list[Any] = []
    if search and search.strip():
        pattern = f"%{search.strip()}%"
        conditions.append(
            or_(
                Patient.patient_id.ilike(pattern),
                Patient.full_name.ilike(pattern),
            )
        )

    total_stmt = select(func.count()).select_from(Patient).where(*conditions)
    total = db.scalar(total_stmt) or 0

    stmt = (
        select(Patient)
        .options(selectinload(Patient.documents))
        .where(*conditions)
        .order_by(Patient.id.asc())
        .offset(skip)
        .limit(limit)
    )
    patients = list(db.scalars(stmt).all())
    return patients, total


def get_patient_by_id(db: Session, patient_id: str) -> Patient | None:
    """Fetch a single patient and their medical documents by external patient_id."""
    stmt = (
        select(Patient)
        .options(selectinload(Patient.documents))
        .where(Patient.patient_id == patient_id)
    )
    return db.scalar(stmt)


def patient_exists(db: Session, patient_id: str) -> bool:
    """Return True if a patient with the given patient_id exists."""
    stmt = select(Patient.id).where(Patient.patient_id == patient_id)
    return db.scalar(stmt) is not None


def _list_paginated_records(
    db: Session,
    model: type[ModelT],
    conditions: list[Any],
    order_column: Any,
    skip: int,
    limit: int,
) -> tuple[list[ModelT], int]:
    """Fetch paginated clinical records matching conditions and total matching count."""
    total_stmt = select(func.count()).select_from(model).where(*conditions)
    total = db.scalar(total_stmt) or 0

    stmt = (
        select(model)
        .where(*conditions)
        .order_by(order_column, model.id.asc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(stmt).all()), total


def list_patient_medications(
    db: Session,
    patient_id: str,
    *,
    skip: int = 0,
    limit: int = 50,
    drug_name: str | None = None,
    normalized_name: str | None = None,
) -> tuple[list[Medication], int]:
    """Return paginated medication records linked to the given patient."""
    conditions: list[Any] = [Medication.patient_id == patient_id]
    if drug_name and drug_name.strip():
        conditions.append(Medication.drug_name.ilike(f"%{drug_name.strip()}%"))
    if normalized_name and normalized_name.strip():
        conditions.append(Medication.normalized_name == normalized_name.strip().lower())
    return _list_paginated_records(
        db, Medication, conditions, Medication.start_date.desc(), skip, limit
    )


def list_patient_labs(
    db: Session,
    patient_id: str,
    *,
    skip: int = 0,
    limit: int = 50,
    test_name: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> tuple[list[LabResult], int]:
    """Return paginated laboratory results linked to the given patient."""
    conditions: list[Any] = [LabResult.patient_id == patient_id]
    if test_name and test_name.strip():
        conditions.append(LabResult.test_name.ilike(f"%{test_name.strip()}%"))
    if date_from is not None:
        conditions.append(LabResult.result_date >= date_from)
    if date_to is not None:
        conditions.append(LabResult.result_date <= date_to)
    return _list_paginated_records(
        db, LabResult, conditions, LabResult.result_date.desc(), skip, limit
    )


def list_patient_diagnoses(
    db: Session,
    patient_id: str,
    *,
    skip: int = 0,
    limit: int = 50,
    status: DiagnosisStatus | None = None,
    name: str | None = None,
) -> tuple[list[Diagnosis], int]:
    """Return paginated diagnoses linked to the given patient."""
    conditions: list[Any] = [Diagnosis.patient_id == patient_id]
    if status is not None:
        conditions.append(Diagnosis.status == status)
    if name and name.strip():
        conditions.append(Diagnosis.name.ilike(f"%{name.strip()}%"))
    return _list_paginated_records(
        db, Diagnosis, conditions, Diagnosis.recorded_date.desc(), skip, limit
    )


def list_patient_allergies(
    db: Session,
    patient_id: str,
    *,
    skip: int = 0,
    limit: int = 50,
    severity: str | None = None,
    substance: str | None = None,
) -> tuple[list[Allergy], int]:
    """Return paginated allergies linked to the given patient."""
    conditions: list[Any] = [Allergy.patient_id == patient_id]
    if severity and severity.strip():
        conditions.append(Allergy.severity.ilike(severity.strip()))
    if substance and substance.strip():
        conditions.append(Allergy.substance.ilike(f"%{substance.strip()}%"))
    return _list_paginated_records(
        db, Allergy, conditions, Allergy.recorded_date.desc(), skip, limit
    )


def list_patient_findings(
    db: Session,
    patient_id: str,
    *,
    skip: int = 0,
    limit: int = 50,
    severity: str | None = None,
    finding_type: FindingType | None = None,
    finding_status: str | None = None,
) -> tuple[list[Finding], int]:
    """Return paginated flagged findings with supporting evidence for the given patient."""
    conditions: list[Any] = [Finding.patient_id == patient_id]
    if severity and severity.strip():
        conditions.append(Finding.severity.ilike(severity.strip()))
    if finding_type is not None:
        conditions.append(Finding.finding_type == finding_type)
    if finding_status and finding_status.strip():
        conditions.append(Finding.status == finding_status.strip())

    total_stmt = select(func.count()).select_from(Finding).where(*conditions)
    total = db.scalar(total_stmt) or 0

    stmt = (
        select(Finding)
        .options(selectinload(Finding.evidence))
        .where(*conditions)
        .order_by(Finding.created_at.desc(), Finding.id.asc())
        .offset(skip)
        .limit(limit)
    )
    return list(db.scalars(stmt).all()), total


class DuplicatePatientError(Exception):
    """Raised when attempting to create a patient with an existing patient_id."""


def create_patient(
    db: Session,
    *,
    patient_id: str | None,
    full_name: str,
    date_of_birth: date,
    gender: str,
) -> Patient:
    """Create and persist a new patient record."""
    resolved_id = (patient_id or "").strip() or f"PAT-{uuid4().hex[:8].upper()}"
    if patient_exists(db, patient_id=resolved_id):
        raise DuplicatePatientError(f"Patient '{resolved_id}' already exists.")

    patient = Patient(
        patient_id=resolved_id,
        full_name=full_name.strip(),
        date_of_birth=date_of_birth,
        gender=gender.strip(),
        created_at=datetime.now(timezone.utc),
    )
    db.add(patient)
    db.commit()
    db.refresh(patient)
    return patient
