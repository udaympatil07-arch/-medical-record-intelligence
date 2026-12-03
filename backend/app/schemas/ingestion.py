"""Pydantic schemas for document ingestion and structured extraction responses."""

from datetime import date

from pydantic import BaseModel, Field, model_validator

from app.database.models import DocumentType, ProcessingStatus
from app.schemas.clinical import (
    AllergyResponse,
    DiagnosisResponse,
    FindingResponse,
    LabResultResponse,
    MedicationResponse,
    NormalizationSummaryResponse,
)
from app.schemas.patient import MedicalDocumentResponse


class DocumentIngestRequest(BaseModel):
    """Request payload for ingesting raw medical document text or base64 image/PDF."""

    document_type: DocumentType
    document_text: str = Field(
        default="",
        description="Raw text content of the medical document (optional when file_base64 is provided).",
    )
    original_filename: str | None = Field(
        default=None,
        max_length=512,
        description="Optional original filename for provenance tracking.",
    )
    document_date: date | None = Field(
        default=None,
        description="Optional document date (YYYY-MM-DD) used as fallback for extracted entries.",
    )
    file_base64: str | None = Field(
        default=None,
        description="Optional base64-encoded binary file content (.png, .jpg, .pdf).",
    )
    mime_type: str | None = Field(
        default=None,
        max_length=128,
        description="MIME type corresponding to file_base64 (e.g., image/png, image/jpeg, application/pdf).",
    )

    @model_validator(mode="after")
    def _validate_content_present(self) -> "DocumentIngestRequest":
        has_text = bool(self.document_text and self.document_text.strip())
        has_file = bool(self.file_base64 and self.file_base64.strip())
        if not has_text and not has_file:
            raise ValueError("document_text or file_base64 must contain non-whitespace content.")
        return self


class ExtractedMedicationItemResponse(BaseModel):
    """Persisted extracted medication with source excerpt and extraction confidence."""

    record_id: int
    source_excerpt: str
    confidence: float
    medication: MedicationResponse


class ExtractedLabItemResponse(BaseModel):
    """Persisted extracted lab result with source excerpt and extraction confidence."""

    record_id: int
    source_excerpt: str
    confidence: float
    lab: LabResultResponse


class ExtractedDiagnosisItemResponse(BaseModel):
    """Persisted extracted diagnosis with source excerpt and extraction confidence."""

    record_id: int
    source_excerpt: str
    confidence: float
    diagnosis: DiagnosisResponse


class ExtractedAllergyItemResponse(BaseModel):
    """Persisted extracted allergy with source excerpt and extraction confidence."""

    record_id: int
    source_excerpt: str
    confidence: float
    allergy: AllergyResponse


class ExtractedRecordsResponse(BaseModel):
    """Structured records extracted from a single ingested document."""

    medications: list[ExtractedMedicationItemResponse]
    labs: list[ExtractedLabItemResponse]
    diagnoses: list[ExtractedDiagnosisItemResponse]
    allergies: list[ExtractedAllergyItemResponse]
    extraction_notes: list[str]


class DocumentIngestResponse(BaseModel):
    """Response returned after document extraction, normalization, and conflict analysis."""

    document: MedicalDocumentResponse
    processing_status: ProcessingStatus
    status_transitions: list[ProcessingStatus]
    extracted: ExtractedRecordsResponse
    normalization: NormalizationSummaryResponse
    findings_count: int
    findings: list[FindingResponse]


class DocumentDetailResponse(BaseModel):
    """Full report view for a single uploaded document: status, raw text, extracted items, and findings."""

    document: MedicalDocumentResponse
    extracted: ExtractedRecordsResponse
    findings_count: int
    findings: list[FindingResponse]
