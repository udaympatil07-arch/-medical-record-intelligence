"""Pydantic schemas for traceable clinical records and diagnostic conflict findings."""

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.database.models import DiagnosisStatus, FindingType


class MedicationResponse(BaseModel):
    """Serialized medication record linked to a source document."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: str
    document_id: str
    drug_name: str
    normalized_name: str | None = None
    dose_value: float | None = None
    dose_unit: str | None = None
    frequency: str | None = None
    start_date: date | None = None
    prescriber: str | None = None


class PatientMedicationsResponse(BaseModel):
    """Paginated collection of medications for a single patient."""

    patient_id: str
    total: int
    skip: int = 0
    limit: int = 50
    medications: list[MedicationResponse]


class LabResultResponse(BaseModel):
    """Serialized laboratory result linked to a source document."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: str
    document_id: str
    test_name: str
    value: float
    unit: str
    normalized_value: float | None = None
    normalized_unit: str | None = None
    reference_low: float | None = None
    reference_high: float | None = None
    result_date: date


class PatientLabsResponse(BaseModel):
    """Paginated collection of lab results for a single patient."""

    patient_id: str
    total: int
    skip: int = 0
    limit: int = 50
    labs: list[LabResultResponse]


class DiagnosisResponse(BaseModel):
    """Serialized diagnosis record linked to a source document."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: str
    document_id: str
    name: str
    status: DiagnosisStatus
    recorded_date: date


class PatientDiagnosesResponse(BaseModel):
    """Paginated collection of diagnoses for a single patient."""

    patient_id: str
    total: int
    skip: int = 0
    limit: int = 50
    diagnoses: list[DiagnosisResponse]


class AllergyResponse(BaseModel):
    """Serialized allergy record linked to a source document."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: str
    document_id: str
    substance: str
    reaction: str | None = None
    severity: str
    recorded_date: date


class PatientAllergiesResponse(BaseModel):
    """Paginated collection of allergies for a single patient."""

    patient_id: str
    total: int
    skip: int = 0
    limit: int = 50
    allergies: list[AllergyResponse]


class FindingEvidenceResponse(BaseModel):
    """Serialized source-document evidence supporting a finding."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    finding_id: int
    document_id: str
    record_type: str
    record_id: int
    excerpt: str


class FindingResponse(BaseModel):
    """Serialized finding requiring clinician review, with supporting evidence."""

    model_config = ConfigDict(from_attributes=True)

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


class PatientFindingsResponse(BaseModel):
    """Paginated collection of flagged findings for a single patient."""

    patient_id: str
    total: int
    skip: int = 0
    limit: int = 50
    findings: list[FindingResponse]


class NormalizationSummaryResponse(BaseModel):
    """Counts of clinical records processed during normalization."""

    medications_processed: int
    medications_matched: int
    medications_unknown: int
    medications_updated: int
    labs_processed: int
    labs_matched: int
    labs_unknown: int
    labs_updated: int


class PatientAnalysisResponse(BaseModel):
    """Response payload returned after running conflict analysis on a patient."""

    patient_id: str
    findings_count: int
    findings_created: int
    findings_removed: int
    normalization: NormalizationSummaryResponse
    findings: list[FindingResponse]


class PatientAnalysisSummaryItem(BaseModel):
    """Per-patient summary entry within a batch analysis response."""

    patient_id: str
    findings_count: int
    findings_created: int
    findings_removed: int


class AnalyzeAllResponse(BaseModel):
    """Response payload returned after running conflict analysis across all patients."""

    patients_analyzed: int
    total_findings: int
    total_created: int
    total_removed: int
    results: list[PatientAnalysisSummaryItem]
