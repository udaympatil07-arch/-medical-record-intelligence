"""SQLAlchemy 2.0 ORM models for patients and medical documents."""

import json

from datetime import date, datetime, timezone
from enum import Enum

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Enum as SAEnum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.connection import Base


def _utc_now() -> datetime:
    """Return the current UTC timestamp."""
    return datetime.now(timezone.utc)


class DocumentType(str, Enum):
    """Supported medical document classifications."""

    PRESCRIPTION = "prescription"
    LAB_REPORT = "lab_report"
    DISCHARGE_SUMMARY = "discharge_summary"
    CLINICAL_RECORD = "clinical_record"
    IMAGING_REPORT = "imaging_report"


class ProcessingStatus(str, Enum):
    """Lifecycle status of an uploaded medical document."""

    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    COMPLETED_NO_REPORT = "completed_no_report"
    OCR_UNAVAILABLE = "ocr_unavailable"
    FAILED = "failed"


class DiagnosisStatus(str, Enum):
    """Lifecycle status of a recorded clinical diagnosis."""

    ACTIVE = "active"
    REVISED = "revised"
    RESOLVED = "resolved"


class FindingType(str, Enum):
    """Categories of potential diagnostic conflicts or record anomalies."""

    ALLERGY_CONFLICT = "allergy_conflict"
    DRUG_INTERACTION = "drug_interaction"
    CONTRADICTORY_DIAGNOSIS = "contradictory_diagnosis"
    ABNORMAL_LAB = "abnormal_lab"
    MISSING_INFO = "missing_info"
    DUPLICATE = "duplicate"


class Patient(Base):
    """Represents a synthetic or registered patient record."""

    __tablename__ = "patients"
    __table_args__ = (
        CheckConstraint("length(trim(patient_id)) > 0", name="ck_patients_patient_id_nonempty"),
        CheckConstraint("length(trim(full_name)) > 0", name="ck_patients_full_name_nonempty"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    date_of_birth: Mapped[date] = mapped_column(Date, nullable=False)
    gender: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        nullable=False,
    )

    documents: Mapped[list["MedicalDocument"]] = relationship(
        back_populates="patient",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="MedicalDocument.upload_date.desc()",
    )
    medications: Mapped[list["Medication"]] = relationship(
        back_populates="patient",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    lab_results: Mapped[list["LabResult"]] = relationship(
        back_populates="patient",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    diagnoses: Mapped[list["Diagnosis"]] = relationship(
        back_populates="patient",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    allergies: Mapped[list["Allergy"]] = relationship(
        back_populates="patient",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    findings: Mapped[list["Finding"]] = relationship(
        back_populates="patient",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return f"<Patient(id={self.id}, patient_id={self.patient_id!r}, full_name={self.full_name!r})>"


class MedicalDocument(Base):
    """Metadata record for an uploaded patient medical document."""

    __tablename__ = "medical_documents"
    __table_args__ = (
        CheckConstraint(
            "length(trim(document_id)) > 0",
            name="ck_medical_documents_document_id_nonempty",
        ),
        CheckConstraint(
            "length(trim(original_filename)) > 0",
            name="ck_medical_documents_filename_nonempty",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    document_id: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    patient_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("patients.patient_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_type: Mapped[DocumentType] = mapped_column(
        SAEnum(
            DocumentType,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
            length=50,
        ),
        nullable=False,
    )
    original_filename: Mapped[str] = mapped_column(String(512), nullable=False)
    upload_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        nullable=False,
    )
    processing_status: Mapped[ProcessingStatus] = mapped_column(
        SAEnum(
            ProcessingStatus,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
            length=32,
        ),
        default=ProcessingStatus.PENDING,
        nullable=False,
    )
    raw_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    text_quality: Mapped[float | None] = mapped_column(Float, nullable=True)
    extractor_used: Mapped[str | None] = mapped_column(String(64), nullable=True)
    extraction_notes_json: Mapped[str | None] = mapped_column("extraction_notes", Text, nullable=True)
    failure_reason: Mapped[str | None] = mapped_column(Text, nullable=True)

    @property
    def extraction_notes(self) -> list[str]:
        """Return extraction notes decoded from JSON storage."""
        if not self.extraction_notes_json:
            return []
        try:
            parsed = json.loads(self.extraction_notes_json)
            if isinstance(parsed, list):
                return [str(item) for item in parsed]
        except (TypeError, ValueError):
            pass
        return [self.extraction_notes_json]

    @extraction_notes.setter
    def extraction_notes(self, notes: list[str] | tuple[str, ...] | None) -> None:
        self.extraction_notes_json = json.dumps(list(notes)) if notes else None

    patient: Mapped["Patient"] = relationship(back_populates="documents")
    medications: Mapped[list["Medication"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    lab_results: Mapped[list["LabResult"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    diagnoses: Mapped[list["Diagnosis"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    allergies: Mapped[list["Allergy"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    evidence_items: Mapped[list["FindingEvidence"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    provenance_items: Mapped[list["RecordProvenance"]] = relationship(
        back_populates="document",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return (
            f"<MedicalDocument(id={self.id}, document_id={self.document_id!r}, "
            f"patient_id={self.patient_id!r}, document_type={self.document_type.value!r})>"
        )


class Medication(Base):
    """Extracted medication record linked to a patient and source document."""

    __tablename__ = "medications"
    __table_args__ = (
        CheckConstraint("length(trim(drug_name)) > 0", name="ck_medications_drug_name_nonempty"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("patients.patient_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("medical_documents.document_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    drug_name: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    dose_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    dose_unit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    frequency: Mapped[str | None] = mapped_column(String(128), nullable=True)
    start_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    prescriber: Mapped[str | None] = mapped_column(String(255), nullable=True)

    patient: Mapped["Patient"] = relationship(back_populates="medications")
    document: Mapped["MedicalDocument"] = relationship(back_populates="medications")

    def __repr__(self) -> str:
        return (
            f"<Medication(id={self.id}, patient_id={self.patient_id!r}, "
            f"document_id={self.document_id!r}, drug_name={self.drug_name!r})>"
        )


class LabResult(Base):
    """Extracted laboratory result linked to a patient and source document."""

    __tablename__ = "lab_results"
    __table_args__ = (
        CheckConstraint("length(trim(test_name)) > 0", name="ck_lab_results_test_name_nonempty"),
        CheckConstraint("length(trim(unit)) > 0", name="ck_lab_results_unit_nonempty"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("patients.patient_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("medical_documents.document_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    test_name: Mapped[str] = mapped_column(String(255), nullable=False)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(64), nullable=False)
    normalized_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    normalized_unit: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reference_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    reference_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    result_date: Mapped[date] = mapped_column(Date, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="lab_results")
    document: Mapped["MedicalDocument"] = relationship(back_populates="lab_results")

    def __repr__(self) -> str:
        return (
            f"<LabResult(id={self.id}, patient_id={self.patient_id!r}, "
            f"test_name={self.test_name!r}, value={self.value}, unit={self.unit!r})>"
        )


class Diagnosis(Base):
    """Extracted diagnosis record linked to a patient and source document."""

    __tablename__ = "diagnoses"
    __table_args__ = (
        CheckConstraint("length(trim(name)) > 0", name="ck_diagnoses_name_nonempty"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("patients.patient_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("medical_documents.document_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[DiagnosisStatus] = mapped_column(
        SAEnum(
            DiagnosisStatus,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
            length=32,
        ),
        nullable=False,
    )
    recorded_date: Mapped[date] = mapped_column(Date, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="diagnoses")
    document: Mapped["MedicalDocument"] = relationship(back_populates="diagnoses")

    def __repr__(self) -> str:
        return (
            f"<Diagnosis(id={self.id}, patient_id={self.patient_id!r}, "
            f"name={self.name!r}, status={self.status.value!r})>"
        )


class Allergy(Base):
    """Extracted allergy record linked to a patient and source document."""

    __tablename__ = "allergies"
    __table_args__ = (
        CheckConstraint("length(trim(substance)) > 0", name="ck_allergies_substance_nonempty"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("patients.patient_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("medical_documents.document_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    substance: Mapped[str] = mapped_column(String(255), nullable=False)
    reaction: Mapped[str | None] = mapped_column(String(255), nullable=True)
    severity: Mapped[str] = mapped_column(String(64), nullable=False)
    recorded_date: Mapped[date] = mapped_column(Date, nullable=False)

    patient: Mapped["Patient"] = relationship(back_populates="allergies")
    document: Mapped["MedicalDocument"] = relationship(back_populates="allergies")

    def __repr__(self) -> str:
        return (
            f"<Allergy(id={self.id}, patient_id={self.patient_id!r}, "
            f"substance={self.substance!r}, severity={self.severity!r})>"
        )


class Finding(Base):
    """Flagged clinical conflict or record discrepancy requiring clinician review."""

    __tablename__ = "findings"
    __table_args__ = (
        CheckConstraint(
            "confidence >= 0.0 AND confidence <= 1.0",
            name="ck_findings_confidence_range",
        ),
        CheckConstraint("length(trim(explanation)) > 0", name="ck_findings_explanation_nonempty"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("patients.patient_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    finding_type: Mapped[FindingType] = mapped_column(
        SAEnum(
            FindingType,
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
            native_enum=False,
            length=64,
        ),
        nullable=False,
    )
    severity: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(
        String(64),
        default="needs_clinician_review",
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=_utc_now,
        nullable=False,
    )

    patient: Mapped["Patient"] = relationship(back_populates="findings")
    evidence: Mapped[list["FindingEvidence"]] = relationship(
        back_populates="finding",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )

    def __repr__(self) -> str:
        return (
            f"<Finding(id={self.id}, patient_id={self.patient_id!r}, "
            f"finding_type={self.finding_type.value!r}, status={self.status!r})>"
        )


class FindingEvidence(Base):
    """Traceable source-document evidence supporting a flagged finding."""

    __tablename__ = "finding_evidence"
    __table_args__ = (
        CheckConstraint(
            "length(trim(record_type)) > 0",
            name="ck_finding_evidence_record_type_nonempty",
        ),
        CheckConstraint(
            "length(trim(excerpt)) > 0",
            name="ck_finding_evidence_excerpt_nonempty",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    finding_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("findings.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    document_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("medical_documents.document_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    record_type: Mapped[str] = mapped_column(String(64), nullable=False)
    record_id: Mapped[int] = mapped_column(Integer, nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)

    finding: Mapped["Finding"] = relationship(back_populates="evidence")
    document: Mapped["MedicalDocument"] = relationship(back_populates="evidence_items")

    def __repr__(self) -> str:
        return (
            f"<FindingEvidence(id={self.id}, finding_id={self.finding_id}, "
            f"document_id={self.document_id!r}, record_type={self.record_type!r})>"
        )


class RecordProvenance(Base):
    """Stores verbatim source excerpts and extraction confidence for extracted records."""

    __tablename__ = "record_provenance"
    __table_args__ = (
        CheckConstraint(
            "extraction_confidence >= 0.0 AND extraction_confidence <= 1.0",
            name="ck_record_provenance_confidence_range",
        ),
        CheckConstraint(
            "length(trim(record_type)) > 0",
            name="ck_record_provenance_record_type_nonempty",
        ),
        CheckConstraint(
            "length(trim(source_excerpt)) > 0",
            name="ck_record_provenance_excerpt_nonempty",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    document_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("medical_documents.document_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    record_type: Mapped[str] = mapped_column(String(64), nullable=False)
    record_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    source_excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    extraction_confidence: Mapped[float] = mapped_column(Float, nullable=False)

    document: Mapped["MedicalDocument"] = relationship(back_populates="provenance_items")

    def __repr__(self) -> str:
        return (
            f"<RecordProvenance(id={self.id}, document_id={self.document_id!r}, "
            f"record_type={self.record_type!r}, record_id={self.record_id})>"
        )
