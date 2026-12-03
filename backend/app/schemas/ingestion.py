"""Pydantic schemas for document ingestion and structured extraction responses."""

from datetime import date

from pydantic import BaseModel, Field, field_validator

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
    """Request payload for ingesting raw medical document text."""

    document_type: DocumentType
    document_text: str = Field(
        min_length=1,
        description="Raw text content of the medical document.",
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

    @field_validator("document_text")
    @classmethod
    def _validate_non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("document_text must contain non-whitespace characters.")
        return value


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
