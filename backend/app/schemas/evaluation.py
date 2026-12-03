"""Pydantic schemas for ground-truth evaluation reports."""

from datetime import datetime

from pydantic import BaseModel


class DetectedConflictResponse(BaseModel):
    """A planted conflict successfully detected by the conflict engine."""

    patient_id: str
    finding_type: str
    conflict_category: str
    description: str
    matched_finding_id: int
    matched_document_ids: list[str]


class MissedConflictResponse(BaseModel):
    """A planted conflict missed by the conflict engine."""

    patient_id: str
    finding_type: str
    conflict_category: str
    description: str
    expected_document_ids: list[str]


class FalseAlarmResponse(BaseModel):
    """An engine finding not matching a planted ground-truth conflict."""

    finding_id: int
    patient_id: str
    finding_type: str
    severity: str
    explanation: str
    reference_source: str = "internal table"
    document_ids: list[str]


class NormalVariationResponse(BaseModel):
    """Result for a benign normal-variation control case."""

    patient_id: str
    case_category: str
    expected_findings: int
    actual_findings: int
    passed: bool
    description: str


class TypeMetricsResponse(BaseModel):
    """Precision, recall, and F1 metrics for one finding type."""

    finding_type: str
    true_positives: int
    false_positives: int
    false_negatives: int
    precision: float
    recall: float
    f1_score: float


class EvaluationReportResponse(BaseModel):
    """Complete evaluation report comparing engine findings to ground_truth.json."""

    evaluated_at: datetime
    ground_truth_path: str
    patients_evaluated: int
    total_planted: int
    total_detected: int
    total_missed: int
    total_false_alarms: int
    overall_precision: float
    overall_recall: float
    overall_f1_score: float
    detected: list[DetectedConflictResponse]
    missed: list[MissedConflictResponse]
    false_alarms: list[FalseAlarmResponse]
    normal_variation_results: list[NormalVariationResponse]
    per_type: list[TypeMetricsResponse]
    reference_sources: dict[str, list[str]] = {}
