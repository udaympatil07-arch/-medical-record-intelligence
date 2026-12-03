"""Pydantic schemas for patient and medical document endpoints."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.database.models import DocumentType, ProcessingStatus


class MedicalDocumentResponse(BaseModel):
    """Serialized medical document metadata."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: str
    patient_id: str
    document_type: DocumentType
    original_filename: str
    upload_date: datetime
    processing_status: ProcessingStatus


class PatientSummaryResponse(BaseModel):
    """Summary representation of a patient record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: str
    full_name: str
    date_of_birth: date
    gender: str
    created_at: datetime
    document_count: int = 0


class PatientDetailResponse(BaseModel):
    """Detailed patient representation including linked medical documents."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: str
    full_name: str
    date_of_birth: date
    gender: str
    created_at: datetime
    documents: list[MedicalDocumentResponse]


class PatientListResponse(BaseModel):
    """Paginated response wrapper for listing patients."""

    total: int
    skip: int
    limit: int
    patients: list[PatientSummaryResponse]
