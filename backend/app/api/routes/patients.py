"""Patient endpoints for listing patients, details, clinical records, and findings."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.database.models import DiagnosisStatus, FindingType
from app.schemas.clinical import (
    AllergyResponse,
    DiagnosisResponse,
    FindingResponse,
    LabResultResponse,
    MedicationResponse,
    PatientAllergiesResponse,
    PatientDiagnosesResponse,
    PatientFindingsResponse,
    PatientLabsResponse,
    PatientMedicationsResponse,
)
from app.schemas.examples import (
    PATIENT_ALLERGIES_RESPONSES,
    PATIENT_CREATE_RESPONSES,
    PATIENT_DETAIL_RESPONSES,
    PATIENT_DIAGNOSES_RESPONSES,
    PATIENT_FINDINGS_RESPONSES,
    PATIENT_LABS_RESPONSES,
    PATIENT_LIST_RESPONSES,
    PATIENT_MEDICATIONS_RESPONSES,
)
from app.schemas.patient import (
    SYNTHETIC_PATIENT_NOTICE,
    PatientCreateRequest,
    PatientCreateResponse,
    PatientDetailResponse,
    PatientListResponse,
    PatientSummaryResponse,
)
from app.services.patient_service import (
    DuplicatePatientError,
    create_patient,
    get_patient_by_id,
    list_patient_allergies,
    list_patient_diagnoses,
    list_patient_findings,
    list_patient_labs,
    list_patient_medications,
    list_patients,
    patient_exists,
)

router = APIRouter()


def _require_patient_exists(db: Session, patient_id: str) -> None:
    """Raise 404 when the requested patient_id does not exist."""
    if not patient_exists(db, patient_id=patient_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient '{patient_id}' was not found.",
        )


@router.post(
    "",
    response_model=PatientCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new patient chart (synthetic/de-identified data only)",
    responses=PATIENT_CREATE_RESPONSES,
)
def create_patient_endpoint(
    payload: PatientCreateRequest,
    db: Session = Depends(get_db),
) -> PatientCreateResponse:
    """Create a new patient record from scratch with strict validation."""
    try:
        patient = create_patient(
            db,
            patient_id=payload.patient_id,
            full_name=payload.full_name,
            date_of_birth=payload.date_of_birth,
            gender=payload.gender,
        )
    except DuplicatePatientError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc

    return PatientCreateResponse(
        id=patient.id,
        patient_id=patient.patient_id,
        full_name=patient.full_name,
        date_of_birth=patient.date_of_birth,
        gender=patient.gender,
        created_at=patient.created_at,
        document_count=0,
        synthetic_only_notice=SYNTHETIC_PATIENT_NOTICE,
    )


@router.get(
    "",
    response_model=PatientListResponse,
    status_code=status.HTTP_200_OK,
    summary="List patients",
    responses=PATIENT_LIST_RESPONSES,
)
def get_patients(
    skip: int = Query(default=0, ge=0, description="Number of records to skip."),
    limit: int = Query(default=50, ge=1, le=100, description="Maximum records to return."),
    search: str | None = Query(
        default=None,
        description="Optional case-insensitive substring filter on patient_id or full_name.",
    ),
    db: Session = Depends(get_db),
) -> PatientListResponse:
    """Retrieve a paginated, optionally filtered list of patient records."""
    patients, total = list_patients(db, skip=skip, limit=limit, search=search)
    summaries = [
        PatientSummaryResponse(
            id=patient.id,
            patient_id=patient.patient_id,
            full_name=patient.full_name,
            date_of_birth=patient.date_of_birth,
            gender=patient.gender,
            created_at=patient.created_at,
            document_count=len(patient.documents),
        )
        for patient in patients
    ]
    return PatientListResponse(
        total=total,
        skip=skip,
        limit=limit,
        patients=summaries,
    )


@router.get(
    "/{patient_id}",
    response_model=PatientDetailResponse,
    status_code=status.HTTP_200_OK,
    summary="Get patient by ID",
    responses=PATIENT_DETAIL_RESPONSES,
)
def get_patient(
    patient_id: str,
    db: Session = Depends(get_db),
) -> PatientDetailResponse:
    """Retrieve a single patient and their associated medical document metadata."""
    patient = get_patient_by_id(db, patient_id=patient_id)
    if patient is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient '{patient_id}' was not found.",
        )
    return PatientDetailResponse.model_validate(patient)


@router.get(
    "/{patient_id}/medications",
    response_model=PatientMedicationsResponse,
    status_code=status.HTTP_200_OK,
    summary="List patient medications",
    responses=PATIENT_MEDICATIONS_RESPONSES,
)
def get_patient_medications(
    patient_id: str,
    skip: int = Query(default=0, ge=0, description="Number of records to skip."),
    limit: int = Query(default=50, ge=1, le=100, description="Maximum records to return."),
    drug_name: str | None = Query(
        default=None,
        description="Optional case-insensitive substring filter on raw drug_name.",
    ),
    normalized_name: str | None = Query(
        default=None,
        description="Optional exact filter on normalized canonical drug name.",
    ),
    db: Session = Depends(get_db),
) -> PatientMedicationsResponse:
    """Retrieve paginated, optionally filtered medication records for a patient."""
    _require_patient_exists(db, patient_id)
    records, total = list_patient_medications(
        db,
        patient_id=patient_id,
        skip=skip,
        limit=limit,
        drug_name=drug_name,
        normalized_name=normalized_name,
    )
    return PatientMedicationsResponse(
        patient_id=patient_id,
        total=total,
        skip=skip,
        limit=limit,
        medications=[MedicationResponse.model_validate(item) for item in records],
    )


@router.get(
    "/{patient_id}/labs",
    response_model=PatientLabsResponse,
    status_code=status.HTTP_200_OK,
    summary="List patient lab results",
    responses=PATIENT_LABS_RESPONSES,
)
def get_patient_labs(
    patient_id: str,
    skip: int = Query(default=0, ge=0, description="Number of records to skip."),
    limit: int = Query(default=50, ge=1, le=100, description="Maximum records to return."),
    test_name: str | None = Query(
        default=None,
        description="Optional case-insensitive substring filter on test_name.",
    ),
    date_from: date | None = Query(
        default=None,
        description="Optional inclusive lower bound on result_date (YYYY-MM-DD).",
    ),
    date_to: date | None = Query(
        default=None,
        description="Optional inclusive upper bound on result_date (YYYY-MM-DD).",
    ),
    db: Session = Depends(get_db),
) -> PatientLabsResponse:
    """Retrieve paginated, optionally filtered laboratory results for a patient."""
    _require_patient_exists(db, patient_id)
    records, total = list_patient_labs(
        db,
        patient_id=patient_id,
        skip=skip,
        limit=limit,
        test_name=test_name,
        date_from=date_from,
        date_to=date_to,
    )
    return PatientLabsResponse(
        patient_id=patient_id,
        total=total,
        skip=skip,
        limit=limit,
        labs=[LabResultResponse.model_validate(item) for item in records],
    )


@router.get(
    "/{patient_id}/diagnoses",
    response_model=PatientDiagnosesResponse,
    status_code=status.HTTP_200_OK,
    summary="List patient diagnoses",
    responses=PATIENT_DIAGNOSES_RESPONSES,
)
def get_patient_diagnoses(
    patient_id: str,
    skip: int = Query(default=0, ge=0, description="Number of records to skip."),
    limit: int = Query(default=50, ge=1, le=100, description="Maximum records to return."),
    diagnosis_status: DiagnosisStatus | None = Query(
        default=None,
        alias="status",
        description="Optional filter by diagnosis lifecycle status (active, revised, resolved).",
    ),
    name: str | None = Query(
        default=None,
        description="Optional case-insensitive substring filter on diagnosis name.",
    ),
    db: Session = Depends(get_db),
) -> PatientDiagnosesResponse:
    """Retrieve paginated, optionally filtered diagnoses for a patient."""
    _require_patient_exists(db, patient_id)
    records, total = list_patient_diagnoses(
        db,
        patient_id=patient_id,
        skip=skip,
        limit=limit,
        status=diagnosis_status,
        name=name,
    )
    return PatientDiagnosesResponse(
        patient_id=patient_id,
        total=total,
        skip=skip,
        limit=limit,
        diagnoses=[DiagnosisResponse.model_validate(item) for item in records],
    )


@router.get(
    "/{patient_id}/allergies",
    response_model=PatientAllergiesResponse,
    status_code=status.HTTP_200_OK,
    summary="List patient allergies",
    responses=PATIENT_ALLERGIES_RESPONSES,
)
def get_patient_allergies(
    patient_id: str,
    skip: int = Query(default=0, ge=0, description="Number of records to skip."),
    limit: int = Query(default=50, ge=1, le=100, description="Maximum records to return."),
    severity: str | None = Query(
        default=None,
        description="Optional case-insensitive severity filter (e.g. severe, moderate, mild, none).",
    ),
    substance: str | None = Query(
        default=None,
        description="Optional case-insensitive substring filter on allergy substance.",
    ),
    db: Session = Depends(get_db),
) -> PatientAllergiesResponse:
    """Retrieve paginated, optionally filtered allergies for a patient."""
    _require_patient_exists(db, patient_id)
    records, total = list_patient_allergies(
        db,
        patient_id=patient_id,
        skip=skip,
        limit=limit,
        severity=severity,
        substance=substance,
    )
    return PatientAllergiesResponse(
        patient_id=patient_id,
        total=total,
        skip=skip,
        limit=limit,
        allergies=[AllergyResponse.model_validate(item) for item in records],
    )


@router.get(
    "/{patient_id}/findings",
    response_model=PatientFindingsResponse,
    status_code=status.HTTP_200_OK,
    summary="List patient findings",
    responses=PATIENT_FINDINGS_RESPONSES,
)
def get_patient_findings(
    patient_id: str,
    skip: int = Query(default=0, ge=0, description="Number of records to skip."),
    limit: int = Query(default=50, ge=1, le=100, description="Maximum records to return."),
    severity: str | None = Query(
        default=None,
        description="Optional case-insensitive severity filter (critical, high, medium, low).",
    ),
    finding_type: FindingType | None = Query(
        default=None,
        description="Optional filter by FindingType category.",
    ),
    finding_status: str | None = Query(
        default=None,
        alias="status",
        description="Optional filter by finding status (e.g. needs_clinician_review).",
    ),
    db: Session = Depends(get_db),
) -> PatientFindingsResponse:
    """Retrieve paginated, optionally filtered findings and supporting document evidence."""
    _require_patient_exists(db, patient_id)
    records, total = list_patient_findings(
        db,
        patient_id=patient_id,
        skip=skip,
        limit=limit,
        severity=severity,
        finding_type=finding_type,
        finding_status=finding_status,
    )
    return PatientFindingsResponse(
        patient_id=patient_id,
        total=total,
        skip=skip,
        limit=limit,
        findings=[FindingResponse.model_validate(item) for item in records],
    )
