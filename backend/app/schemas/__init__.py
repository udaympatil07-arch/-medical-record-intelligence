"""Pydantic schemas for API request and response contracts."""

from app.schemas.clinical import (
    AllergyResponse,
    DiagnosisResponse,
    FindingEvidenceResponse,
    FindingResponse,
    LabResultResponse,
    MedicationResponse,
    PatientAllergiesResponse,
    PatientDiagnosesResponse,
    PatientFindingsResponse,
    PatientLabsResponse,
    PatientMedicationsResponse,
)
from app.schemas.common import ErrorDetail, ErrorResponse
from app.schemas.evaluation import (
    DetectedConflictResponse,
    EvaluationReportResponse,
    FalseAlarmResponse,
    MissedConflictResponse,
    NormalVariationResponse,
    TypeMetricsResponse,
)
from app.schemas.health import HealthResponse
from app.schemas.ingestion import (
    DocumentIngestRequest,
    DocumentIngestResponse,
    ExtractedAllergyItemResponse,
    ExtractedDiagnosisItemResponse,
    ExtractedLabItemResponse,
    ExtractedMedicationItemResponse,
    ExtractedRecordsResponse,
)
from app.schemas.patient import (
    MedicalDocumentResponse,
    PatientDetailResponse,
    PatientListResponse,
    PatientSummaryResponse,
)
from app.schemas.reference import (
    DatasetCoverageItemResponse,
    ReferenceCoverageResponse,
)
from app.schemas.summary import (
    PatientUnifiedSummaryResponse,
    PlainLanguageExplanationResponse,
    SummaryCountsResponse,
    SummaryFindingResponse,
    TimelineRecordResponse,
)

__all__ = [
    "AllergyResponse",
    "DatasetCoverageItemResponse",
    "DetectedConflictResponse",
    "DiagnosisResponse",
    "DocumentIngestRequest",
    "DocumentIngestResponse",
    "ErrorDetail",
    "ErrorResponse",
    "EvaluationReportResponse",
    "ExtractedAllergyItemResponse",
    "ExtractedDiagnosisItemResponse",
    "ExtractedLabItemResponse",
    "ExtractedMedicationItemResponse",
    "ExtractedRecordsResponse",
    "FalseAlarmResponse",
    "FindingEvidenceResponse",
    "FindingResponse",
    "HealthResponse",
    "LabResultResponse",
    "MedicalDocumentResponse",
    "MedicationResponse",
    "MissedConflictResponse",
    "NormalVariationResponse",
    "PatientAllergiesResponse",
    "PatientDetailResponse",
    "PatientDiagnosesResponse",
    "PatientFindingsResponse",
    "PatientLabsResponse",
    "PatientListResponse",
    "PatientMedicationsResponse",
    "PatientSummaryResponse",
    "PatientUnifiedSummaryResponse",
    "PlainLanguageExplanationResponse",
    "ReferenceCoverageResponse",
    "SummaryCountsResponse",
    "SummaryFindingResponse",
    "TimelineRecordResponse",
    "TypeMetricsResponse",
]
