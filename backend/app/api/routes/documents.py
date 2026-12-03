"""Document ingestion endpoint extracting structured clinical data and running analysis."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.database.connection import get_db
from app.database.models import (
    Allergy,
    Diagnosis,
    Finding,
    FindingEvidence,
    LabResult,
    MedicalDocument,
    Medication,
    RecordProvenance,
)
from app.schemas.clinical import (
    AllergyResponse,
    DiagnosisResponse,
    FindingResponse,
    LabResultResponse,
    MedicationResponse,
    NormalizationSummaryResponse,
)
from app.schemas.examples import DOCUMENT_DETAIL_RESPONSES, DOCUMENT_INGEST_RESPONSES
from app.schemas.ingestion import (
    DocumentDetailResponse,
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


@router.get(
    "/patients/{patient_id}/documents/{document_id}",
    response_model=DocumentDetailResponse,
    summary="Fetch full extraction status, raw text, extracted items, and findings for one document",
    responses=DOCUMENT_DETAIL_RESPONSES,
)
def get_patient_document_detail(
    patient_id: str,
    document_id: str,
    db: Session = Depends(get_db),
) -> DocumentDetailResponse:
    """Return full provenance and extraction report details for a single uploaded document."""
    doc = db.scalar(
        select(MedicalDocument).where(
            MedicalDocument.patient_id == patient_id,
            MedicalDocument.document_id == document_id,
        )
    )
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Document '{document_id}' for patient '{patient_id}' was not found.",
        )

    prov_rows = list(
        db.scalars(
            select(RecordProvenance).where(RecordProvenance.document_id == doc.document_id)
        ).all()
    )
    prov_map = {(row.record_type, row.record_id): row for row in prov_rows}

    meds = list(
        db.scalars(
            select(Medication)
            .where(Medication.document_id == doc.document_id)
            .order_by(Medication.id.asc())
        ).all()
    )
    labs = list(
        db.scalars(
            select(LabResult)
            .where(LabResult.document_id == doc.document_id)
            .order_by(LabResult.id.asc())
        ).all()
    )
    diags = list(
        db.scalars(
            select(Diagnosis)
            .where(Diagnosis.document_id == doc.document_id)
            .order_by(Diagnosis.id.asc())
        ).all()
    )
    allergies = list(
        db.scalars(
            select(Allergy)
            .where(Allergy.document_id == doc.document_id)
            .order_by(Allergy.id.asc())
        ).all()
    )
    findings = list(
        db.scalars(
            select(Finding)
            .options(selectinload(Finding.evidence))
            .join(FindingEvidence, Finding.id == FindingEvidence.finding_id)
            .where(
                Finding.patient_id == patient_id,
                FindingEvidence.document_id == doc.document_id,
            )
            .distinct()
            .order_by(Finding.id.asc())
        ).all()
    )

    return DocumentDetailResponse(
        document=MedicalDocumentResponse.model_validate(doc),
        extracted=ExtractedRecordsResponse(
            medications=[
                ExtractedMedicationItemResponse(
                    record_id=m.id,
                    source_excerpt=prov_map[("medication", m.id)].source_excerpt
                    if ("medication", m.id) in prov_map
                    else m.drug_name,
                    confidence=prov_map[("medication", m.id)].extraction_confidence
                    if ("medication", m.id) in prov_map
                    else 0.9,
                    medication=MedicationResponse.model_validate(m),
                )
                for m in meds
            ],
            labs=[
                ExtractedLabItemResponse(
                    record_id=l.id,
                    source_excerpt=prov_map[("lab_result", l.id)].source_excerpt
                    if ("lab_result", l.id) in prov_map
                    else f"{l.test_name} {l.value} {l.unit}",
                    confidence=prov_map[("lab_result", l.id)].extraction_confidence
                    if ("lab_result", l.id) in prov_map
                    else 0.9,
                    lab=LabResultResponse.model_validate(l),
                )
                for l in labs
            ],
            diagnoses=[
                ExtractedDiagnosisItemResponse(
                    record_id=d.id,
                    source_excerpt=prov_map[("diagnosis", d.id)].source_excerpt
                    if ("diagnosis", d.id) in prov_map
                    else d.name,
                    confidence=prov_map[("diagnosis", d.id)].extraction_confidence
                    if ("diagnosis", d.id) in prov_map
                    else 0.9,
                    diagnosis=DiagnosisResponse.model_validate(d),
                )
                for d in diags
            ],
            allergies=[
                ExtractedAllergyItemResponse(
                    record_id=a.id,
                    source_excerpt=prov_map[("allergy", a.id)].source_excerpt
                    if ("allergy", a.id) in prov_map
                    else a.substance,
                    confidence=prov_map[("allergy", a.id)].extraction_confidence
                    if ("allergy", a.id) in prov_map
                    else 0.9,
                    allergy=AllergyResponse.model_validate(a),
                )
                for a in allergies
            ],
            extraction_notes=doc.extraction_notes,
        ),
        findings_count=len(findings),
        findings=[FindingResponse.model_validate(f) for f in findings],
    )
