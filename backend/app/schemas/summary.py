"""Pydantic schemas for unified patient summary timelines and grounded finding explanations."""

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel

from app.database.models import DocumentType, FindingType
from app.schemas.clinical import FindingEvidenceResponse
from app.schemas.patient import PatientSummaryResponse


class PlainLanguageExplanationResponse(BaseModel):
    """Optional AI-generated plain-language explanation grounded solely in finding evidence."""

    text: str
    label: str
    ai_generated: bool = True
    is_diagnosis: bool = False
    provider: str
    grounded_evidence_ids: list[int]


class SummaryFindingResponse(BaseModel):
    """Finding item included in a patient summary with optional grounded explanation."""

    id: int
    patient_id: str
    finding_type: FindingType
    severity: str
    confidence: float
    explanation: str
    reference_source: str = "internal table"
    status: str
    created_at: datetime
    evidence: list[FindingEvidenceResponse]
    plain_language_explanation: PlainLanguageExplanationResponse | None = None


class TimelineRecordResponse(BaseModel):
    """A single chronological record entry on a patient's unified summary timeline."""

    event_id: str
    event_date: date
    record_type: Literal["document", "medication", "lab_result", "diagnosis", "allergy"]
    record_id: int
    document_id: str
    document_type: DocumentType | None = None
    title: str
    summary: str
    details: dict[str, Any]
    findings: list[SummaryFindingResponse]


class SummaryCountsResponse(BaseModel):
    """Record and finding counts included in the patient summary."""

    documents: int
    medications: int
    labs: int
    diagnoses: int
    allergies: int
    findings: int
    timeline_items: int


class PatientUnifiedSummaryResponse(BaseModel):
    """Unified chronological patient timeline with attached conflict findings."""

    patient: PatientSummaryResponse
    sort_order: Literal["asc", "desc"]
    explanations_included: bool
    clinical_safety_notice: str
    counts: SummaryCountsResponse
    findings: list[SummaryFindingResponse]
    timeline: list[TimelineRecordResponse]
