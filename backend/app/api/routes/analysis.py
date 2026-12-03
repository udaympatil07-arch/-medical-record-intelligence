"""Analysis endpoints for triggering deterministic conflict detection."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.schemas.clinical import (
    AnalyzeAllResponse,
    FindingResponse,
    NormalizationSummaryResponse,
    PatientAnalysisResponse,
    PatientAnalysisSummaryItem,
)
from app.schemas.examples import ANALYZE_ALL_RESPONSES, ANALYZE_PATIENT_RESPONSES
from app.services.conflict_engine import analyze_all_patients, analyze_patient
from app.services.patient_service import patient_exists

router = APIRouter()


@router.post(
    "/patients/{patient_id}/analyze",
    response_model=PatientAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Analyze a patient's records for diagnostic conflicts",
    responses=ANALYZE_PATIENT_RESPONSES,
)
def run_patient_analysis(
    patient_id: str,
    db: Session = Depends(get_db),
) -> PatientAnalysisResponse:
    """Normalize clinical records and run deterministic conflict detection for a patient."""
    if not patient_exists(db, patient_id=patient_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient '{patient_id}' was not found.",
        )

    result = analyze_patient(db, patient_id=patient_id)
    return PatientAnalysisResponse(
        patient_id=result.patient_id,
        findings_count=result.findings_count,
        findings_created=result.findings_created,
        findings_removed=result.findings_removed,
        normalization=NormalizationSummaryResponse(
            medications_processed=result.normalization.medications_processed,
            medications_matched=result.normalization.medications_matched,
            medications_unknown=result.normalization.medications_unknown,
            medications_updated=result.normalization.medications_updated,
            labs_processed=result.normalization.labs_processed,
            labs_matched=result.normalization.labs_matched,
            labs_unknown=result.normalization.labs_unknown,
            labs_updated=result.normalization.labs_updated,
        ),
        findings=[FindingResponse.model_validate(item) for item in result.findings],
    )


@router.post(
    "/analyze-all",
    response_model=AnalyzeAllResponse,
    status_code=status.HTTP_200_OK,
    summary="Analyze all patients for diagnostic conflicts",
    responses=ANALYZE_ALL_RESPONSES,
)
def run_analyze_all(
    db: Session = Depends(get_db),
) -> AnalyzeAllResponse:
    """Run normalization and deterministic conflict detection across all patients."""
    summary = analyze_all_patients(db)
    return AnalyzeAllResponse(
        patients_analyzed=summary.patients_analyzed,
        total_findings=summary.total_findings,
        total_created=summary.total_created,
        total_removed=summary.total_removed,
        results=[
            PatientAnalysisSummaryItem(
                patient_id=item.patient_id,
                findings_count=item.findings_count,
                findings_created=item.findings_created,
                findings_removed=item.findings_removed,
            )
            for item in summary.patient_results
        ],
    )
