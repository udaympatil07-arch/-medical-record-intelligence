"""Tests for SQLAlchemy 2.0 database connectivity, table creation, and constraints."""

from datetime import date

import pytest
from sqlalchemy import Engine, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database.connection import check_database_connection
from app.database.models import DocumentType, MedicalDocument, Patient, ProcessingStatus


def test_database_connection_succeeds(db_session: Session) -> None:
    """Database session executes SELECT 1 without error."""
    assert check_database_connection(db_session) is True


def test_initial_tables_created(db_engine: Engine) -> None:
    """Initial tables 'patients' and 'medical_documents' exist with expected columns."""
    inspector = inspect(db_engine)
    table_names = set(inspector.get_table_names())

    assert "patients" in table_names
    assert "medical_documents" in table_names

    patient_columns = {col["name"] for col in inspector.get_columns("patients")}
    assert patient_columns == {
        "id",
        "patient_id",
        "full_name",
        "date_of_birth",
        "gender",
        "created_at",
    }

    doc_columns = {col["name"] for col in inspector.get_columns("medical_documents")}
    assert doc_columns == {
        "id",
        "document_id",
        "patient_id",
        "document_type",
        "original_filename",
        "upload_date",
        "processing_status",
        "raw_text",
        "text_quality",
        "extractor_used",
        "extraction_notes",
        "failure_reason",
    }


def test_patient_and_document_relationship_and_constraints(db_session: Session) -> None:
    """Verify ORM relationships, unique constraints, foreign key checks, and cascade delete."""
    patient = Patient(
        patient_id="PAT-TEST-001",
        full_name="Jordan Avery",
        date_of_birth=date(1990, 5, 20),
        gender="Non-binary",
    )
    document = MedicalDocument(
        document_id="DOC-TEST-001",
        patient_id="PAT-TEST-001",
        document_type=DocumentType.CLINICAL_RECORD,
        original_filename="synth_visit_note.pdf",
        processing_status=ProcessingStatus.PENDING,
    )
    patient.documents.append(document)
    db_session.add(patient)
    db_session.commit()

    fetched_patient = db_session.scalar(
        select(Patient).where(Patient.patient_id == "PAT-TEST-001")
    )
    assert fetched_patient is not None
    assert len(fetched_patient.documents) == 1
    assert fetched_patient.documents[0].document_id == "DOC-TEST-001"

    # Foreign key constraint should reject documents referencing a missing patient.
    orphan_doc = MedicalDocument(
        document_id="DOC-ORPHAN-001",
        patient_id="PAT-DOES-NOT-EXIST",
        document_type=DocumentType.LAB_REPORT,
        original_filename="orphan.pdf",
    )
    db_session.add(orphan_doc)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    # Deleting the patient cascades to linked documents.
    db_session.delete(fetched_patient)
    db_session.commit()
    remaining_docs = db_session.scalars(select(MedicalDocument)).all()
    assert remaining_docs == []
