"""Pydantic schemas for patient and medical document endpoints."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.database.models import DocumentType, ProcessingStatus

SYNTHETIC_PATIENT_NOTICE = (
    "Demo & research system — enter synthetic or de-identified records only."
)


class PatientCreateRequest(BaseModel):
    """Payload to create a new synthetic/de-identified patient chart."""

    patient_id: str | None = Field(
        default=None,
        max_length=64,
        description="Optional external patient ID (auto-generated if omitted).",
    )
    full_name: str = Field(
        min_length=1,
        max_length=255,
        description="Patient display name (synthetic or de-identified only).",
    )
    date_of_birth: date = Field(description="Date of birth (YYYY-MM-DD, not in the future).")
    gender: str = Field(min_length=1, max_length=32, description="Patient gender label.")

    @field_validator("patient_id")
    @classmethod
    def normalize_patient_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @field_validator("full_name", "gender")
    @classmethod
    def require_non_blank_text(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field cannot be empty or whitespace only.")
        return stripped

    @field_validator("date_of_birth")
    @classmethod
    def validate_dob_not_future(cls, value: date) -> date:
        if value > date.today():
            raise ValueError("date_of_birth cannot be in the future.")
        return value


class PatientCreateResponse(BaseModel):
    """Response returned after creating a new patient."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: str
    full_name: str
    date_of_birth: date
    gender: str
    created_at: datetime
    document_count: int = 0
    synthetic_only_notice: str = SYNTHETIC_PATIENT_NOTICE


class MedicalDocumentResponse(BaseModel):
    """Serialized medical document metadata and extracted raw text provenance."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: str
    patient_id: str
    document_type: DocumentType
    original_filename: str
    upload_date: datetime
    processing_status: ProcessingStatus
    raw_text: str | None = None
    text_quality: float | None = None
    extractor_used: str | None = None
    extraction_notes: list[str] = Field(default_factory=list)
    failure_reason: str | None = None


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
