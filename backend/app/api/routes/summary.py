"""Patient unified summary timeline and grounded AI explanation endpoint."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.connection import get_db
from app.schemas.clinical import FindingEvidenceResponse
from app.schemas.examples import SUMMARY_RESPONSES
from app.schemas.patient import PatientSummaryResponse
from app.schemas.summary import (
    PatientUnifiedSummaryResponse,
    PlainLanguageExplanationResponse,
    SummaryCountsResponse,
    SummaryFindingResponse,
    TimelineRecordResponse,
)
from app.services.summary_service import (
    CLINICAL_SAFETY_NOTICE,
    FindingExplainer,
    FindingExplanationError,
    SummaryFindingItem,
    build_patient_summary,
    get_finding_explainer,
)

router = APIRouter()


def get_explainer_dependency(
    settings: Settings = Depends(get_settings),
) -> FindingExplainer:
    """FastAPI dependency providing the configured FindingExplainer."""
    return get_finding_explainer(settings)


def _serialize_summary_finding(item: SummaryFindingItem) -> SummaryFindingResponse:
    finding = item.finding
    plain = item.plain_explanation
    return SummaryFindingResponse(
        id=finding.id,
        patient_id=finding.patient_id,
        finding_type=finding.finding_type,
        severity=finding.severity,
        confidence=finding.confidence,
        explanation=finding.explanation,
        reference_source=finding.reference_source,
        status=finding.status,
        created_at=finding.created_at,
        evidence=[FindingEvidenceResponse.model_validate(ev) for ev in finding.evidence],
        plain_language_explanation=(
            PlainLanguageExplanationResponse(
                text=plain.text,
                label=plain.label,
                ai_generated=plain.ai_generated,
                is_diagnosis=plain.is_diagnosis,
                provider=plain.provider,
                grounded_evidence_ids=list(plain.grounded_evidence_ids),
            )
            if plain is not None
            else None
        ),
    )


@router.get(
    "/patients/{patient_id}/summary",
    response_model=PatientUnifiedSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get unified date-sorted patient timeline with findings and optional AI explanations",
    responses=SUMMARY_RESPONSES,
)
def get_patient_summary(
    patient_id: str,
    sort_order: Literal["asc", "desc"] = Query(
        default="asc",
        description="Chronological order for timeline events ('asc' oldest-first or 'desc' newest-first).",
    ),
    include_explanations: bool = Query(
        default=False,
        description=(
            "Attach optional plain-language explanations grounded solely in each finding's "
            "evidence and explicitly labelled as AI-generated decision support, not a diagnosis."
        ),
    ),
    db: Session = Depends(get_db),
    explainer: FindingExplainer = Depends(get_explainer_dependency),
) -> PatientUnifiedSummaryResponse:
    """Return a unified timeline of all patient records sorted by date with findings attached."""
    try:
        bundle = build_patient_summary(
            db,
            patient_id=patient_id,
            sort_order=sort_order,
            include_explanations=include_explanations,
            explainer=explainer if include_explanations else None,
        )
    except FindingExplanationError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc

    if bundle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient '{patient_id}' was not found.",
        )

    patient = bundle.patient
    patient_summary = PatientSummaryResponse(
        id=patient.id,
        patient_id=patient.patient_id,
        full_name=patient.full_name,
        date_of_birth=patient.date_of_birth,
        gender=patient.gender,
        created_at=patient.created_at,
        document_count=bundle.document_count,
    )

    return PatientUnifiedSummaryResponse(
        patient=patient_summary,
        sort_order=sort_order,
        explanations_included=include_explanations,
        clinical_safety_notice=CLINICAL_SAFETY_NOTICE,
        counts=SummaryCountsResponse(
            documents=bundle.document_count,
            medications=bundle.medications_count,
            labs=bundle.labs_count,
            diagnoses=bundle.diagnoses_count,
            allergies=bundle.allergies_count,
            findings=len(bundle.findings),
            timeline_items=len(bundle.timeline),
        ),
        findings=[_serialize_summary_finding(item) for item in bundle.findings],
        timeline=[
            TimelineRecordResponse(
                event_id=entry.event_id,
                event_date=entry.event_date,
                record_type=entry.record_type,
                record_id=entry.record_id,
                document_id=entry.document_id,
                document_type=entry.document_type,
                title=entry.title,
                summary=entry.summary,
                details=entry.details,
                findings=[_serialize_summary_finding(f) for f in entry.findings],
            )
            for entry in bundle.timeline
        ],
    )
