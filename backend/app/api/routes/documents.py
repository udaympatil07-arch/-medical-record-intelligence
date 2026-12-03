"""Document ingestion endpoint extracting structured clinical data and running analysis."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.connection import get_db
from app.schemas.clinical import (
    AllergyResponse,
    DiagnosisResponse,
    FindingResponse,
    LabResultResponse,
    MedicationResponse,
    NormalizationSummaryResponse,
)
from app.schemas.examples import DOCUMENT_INGEST_RESPONSES
from app.schemas.ingestion import (
    DocumentIngestRequest,
    DocumentIngestResponse,
    ExtractedAllergyItemResponse,
    ExtractedDiagnosisItemResponse,
    ExtractedLabItemResponse,
    ExtractedMedicationItemResponse,
    ExtractedRecordsResponse,
)
from app.schemas.patient import MedicalDocumentResponse
from app.services.extraction import (
    DocumentExtractionError,
    DocumentExtractor,
    get_document_extractor,
    ingest_document,
)
from app.services.patient_service import patient_exists

router = APIRouter()


def get_extractor_dependency(
    settings: Settings = Depends(get_settings),
) -> DocumentExtractor:
    """FastAPI dependency providing the configured DocumentExtractor."""
    return get_document_extractor(settings)


@router.post(
    "/patients/{patient_id}/documents",
    response_model=DocumentIngestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest a patient medical document, extract records, normalize, and analyze conflicts",
    responses=DOCUMENT_INGEST_RESPONSES,
)
def upload_patient_document(
    patient_id: str,
    payload: DocumentIngestRequest,
    db: Session = Depends(get_db),
    extractor: DocumentExtractor = Depends(get_extractor_dependency),
) -> DocumentIngestResponse:
    """Ingest document text, extract clinical entities with provenance, and update findings."""
    if not patient_exists(db, patient_id=patient_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient '{patient_id}' was not found.",
        )

    try:
        result = ingest_document(
            db,
            patient_id=patient_id,
            document_type=payload.document_type,
            document_text=payload.document_text,
            original_filename=payload.original_filename,
            document_date=payload.document_date,
            file_base64=payload.file_base64,
            mime_type=payload.mime_type,
            extractor=extractor,
        )
    except DocumentExtractionError as exc:
        raise HTTPException(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            detail=str(exc),
        ) from exc

    return DocumentIngestResponse(
        document=MedicalDocumentResponse.model_validate(result.document),
        processing_status=result.document.processing_status,
        status_transitions=list(result.status_transitions),
        extracted=ExtractedRecordsResponse(
            medications=[
                ExtractedMedicationItemResponse(
                    record_id=item.record_id,
                    source_excerpt=item.source_excerpt,
                    confidence=item.confidence,
                    medication=MedicationResponse.model_validate(item.record),
                )
                for item in result.medications
            ],
            labs=[
                ExtractedLabItemResponse(
                    record_id=item.record_id,
                    source_excerpt=item.source_excerpt,
                    confidence=item.confidence,
                    lab=LabResultResponse.model_validate(item.record),
                )
                for item in result.labs
            ],
            diagnoses=[
                ExtractedDiagnosisItemResponse(
                    record_id=item.record_id,
                    source_excerpt=item.source_excerpt,
                    confidence=item.confidence,
                    diagnosis=DiagnosisResponse.model_validate(item.record),
                )
                for item in result.diagnoses
            ],
            allergies=[
                ExtractedAllergyItemResponse(
                    record_id=item.record_id,
                    source_excerpt=item.source_excerpt,
                    confidence=item.confidence,
                    allergy=AllergyResponse.model_validate(item.record),
                )
                for item in result.allergies
            ],
            extraction_notes=list(result.extraction_notes),
        ),
        normalization=NormalizationSummaryResponse(
            medications_processed=result.analysis.normalization.medications_processed,
            medications_matched=result.analysis.normalization.medications_matched,
            medications_unknown=result.analysis.normalization.medications_unknown,
            medications_updated=result.analysis.normalization.medications_updated,
            labs_processed=result.analysis.normalization.labs_processed,
            labs_matched=result.analysis.normalization.labs_matched,
            labs_unknown=result.analysis.normalization.labs_unknown,
            labs_updated=result.analysis.normalization.labs_updated,
        ),
        findings_count=result.analysis.findings_count,
        findings=[FindingResponse.model_validate(f) for f in result.analysis.findings],
    )
