"""Evaluation endpoints for measuring engine recall and precision."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.evaluation.evaluate import evaluate_against_ground_truth, evaluate_in_isolated_db
from app.schemas.evaluation import (
    DetectedConflictResponse,
    EvaluationReportResponse,
    FalseAlarmResponse,
    MissedConflictResponse,
    NormalVariationResponse,
    TypeMetricsResponse,
)
from app.schemas.examples import EVALUATION_RESPONSES

router = APIRouter()


@router.get(
    "/evaluation/report",
    response_model=EvaluationReportResponse,
    status_code=status.HTTP_200_OK,
    summary="Run ground-truth evaluation and return precision/recall report",
    responses=EVALUATION_RESPONSES,
)
def get_evaluation_report(
    run_analysis: bool = Query(
        default=True,
        description="Whether to run conflict analysis across evaluation patients before scoring.",
    ),
    isolated: bool = Query(
        default=True,
        description="Evaluate in a dedicated isolated in-memory database so the main application database is never modified.",
    ),
    db: Session = Depends(get_db),
) -> EvaluationReportResponse:
    """Evaluate conflict engine findings against ground_truth.json."""
    try:
        if isolated:
            report = evaluate_in_isolated_db(run_analysis=run_analysis)
        else:
            report = evaluate_against_ground_truth(db, run_analysis=run_analysis)
    except FileNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc

    return EvaluationReportResponse(
        evaluated_at=report.evaluated_at,
        ground_truth_path=report.ground_truth_path,
        patients_evaluated=report.patients_evaluated,
        total_planted=report.total_planted,
        total_detected=report.total_detected,
        total_missed=report.total_missed,
        total_false_alarms=report.total_false_alarms,
        overall_precision=report.overall_precision,
        overall_recall=report.overall_recall,
        overall_f1_score=report.overall_f1_score,
        detected=[
            DetectedConflictResponse(
                patient_id=item.patient_id,
                finding_type=item.finding_type,
                conflict_category=item.conflict_category,
                description=item.description,
                matched_finding_id=item.matched_finding_id,
                matched_document_ids=list(item.matched_document_ids),
            )
            for item in report.detected
        ],
        missed=[
            MissedConflictResponse(
                patient_id=item.patient_id,
                finding_type=item.finding_type,
                conflict_category=item.conflict_category,
                description=item.description,
                expected_document_ids=list(item.expected_document_ids),
            )
            for item in report.missed
        ],
        false_alarms=[
            FalseAlarmResponse(
                finding_id=item.finding_id,
                patient_id=item.patient_id,
                finding_type=item.finding_type,
                severity=item.severity,
                explanation=item.explanation,
                document_ids=list(item.document_ids),
            )
            for item in report.false_alarms
        ],
        normal_variation_results=[
            NormalVariationResponse(
                patient_id=item.patient_id,
                case_category=item.case_category,
                expected_findings=item.expected_findings,
                actual_findings=item.actual_findings,
                passed=item.passed,
                description=item.description,
            )
            for item in report.normal_variation_results
        ],
        per_type=[
            TypeMetricsResponse(
                finding_type=item.finding_type,
                true_positives=item.true_positives,
                false_positives=item.false_positives,
                false_negatives=item.false_negatives,
                precision=item.precision,
                recall=item.recall,
                f1_score=item.f1_score,
            )
            for item in report.per_type
        ],
    )
