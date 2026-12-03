"""Curated OpenAPI response examples for all API endpoints."""

from typing import Any

from app.schemas.common import ErrorResponse

ERROR_404_EXAMPLE: dict[str, Any] = {
    "error_code": "HTTP_404",
    "message": "Patient 'PAT-SYNTH-999' was not found.",
    "details": [],
    "timestamp": "2026-12-03T12:00:00Z",
}

ERROR_422_EXAMPLE: dict[str, Any] = {
    "error_code": "VALIDATION_ERROR",
    "message": "Request validation failed.",
    "details": [
        {
            "location": "query.limit",
            "message": "Input should be greater than or equal to 1",
            "type": "greater_than_equal",
        }
    ],
    "timestamp": "2026-12-03T12:00:00Z",
}

ERROR_503_EXAMPLE: dict[str, Any] = {
    "error_code": "HTTP_503",
    "message": "Database connection check failed.",
    "details": [],
    "timestamp": "2026-12-03T12:00:00Z",
}


def json_response(status_code: int, description: str, example: dict[str, Any], model: type | None = None) -> dict[int, dict[str, Any]]:
    """Build a FastAPI responses dictionary entry with an explicit JSON example."""
    entry: dict[str, Any] = {
        "description": description,
        "content": {"application/json": {"example": example}},
    }
    if model is not None:
        entry["model"] = model
    return {status_code: entry}


COMMON_PATIENT_ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    404: {
        "model": ErrorResponse,
        "description": "Patient was not found.",
        "content": {"application/json": {"example": ERROR_404_EXAMPLE}},
    },
    422: {
        "model": ErrorResponse,
        "description": "Validation error in path or query parameters.",
        "content": {"application/json": {"example": ERROR_422_EXAMPLE}},
    },
}

HEALTH_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "API and database are healthy.",
        "content": {
            "application/json": {
                "example": {
                    "status": "healthy",
                    "app_name": "Intelligent Medical Record Analysis Platform",
                    "version": "0.1.0",
                    "environment": "development",
                    "database": "connected",
                    "timestamp": "2026-12-03T12:00:00Z",
                }
            }
        },
    },
    503: {
        "model": ErrorResponse,
        "description": "Database connectivity check failed.",
        "content": {"application/json": {"example": ERROR_503_EXAMPLE}},
    },
}

PATIENT_LIST_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Paginated patient list.",
        "content": {
            "application/json": {
                "example": {
                    "total": 20,
                    "skip": 0,
                    "limit": 50,
                    "patients": [
                        {
                            "id": 1,
                            "patient_id": "PAT-SYNTH-001",
                            "full_name": "Alex Mercer",
                            "date_of_birth": "1985-04-12",
                            "gender": "Male",
                            "created_at": "2026-12-03T05:11:32Z",
                            "document_count": 3,
                        }
                    ],
                }
            }
        },
    },
    422: COMMON_PATIENT_ERROR_RESPONSES[422],
}

PATIENT_DETAIL_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Detailed patient profile with document metadata.",
        "content": {
            "application/json": {
                "example": {
                    "id": 1,
                    "patient_id": "PAT-SYNTH-001",
                    "full_name": "Alex Mercer",
                    "date_of_birth": "1985-04-12",
                    "gender": "Male",
                    "created_at": "2026-12-03T05:11:32Z",
                    "documents": [
                        {
                            "id": 1,
                            "document_id": "DOC-SYNTH-001",
                            "patient_id": "PAT-SYNTH-001",
                            "document_type": "clinical_record",
                            "original_filename": "2024-03-14_northbridge_family_clinic_clinical_record.pdf",
                            "upload_date": "2024-03-14T09:00:00Z",
                            "processing_status": "completed",
                        }
                    ],
                }
            }
        },
    },
    **COMMON_PATIENT_ERROR_RESPONSES,
}

PATIENT_MEDICATIONS_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Paginated list of patient medications.",
        "content": {
            "application/json": {
                "example": {
                    "patient_id": "PAT-SYNTH-001",
                    "total": 1,
                    "skip": 0,
                    "limit": 50,
                    "medications": [
                        {
                            "id": 1,
                            "patient_id": "PAT-SYNTH-001",
                            "document_id": "DOC-SYNTH-003",
                            "drug_name": "Amoxicillin",
                            "normalized_name": "amoxicillin",
                            "dose_value": 500.0,
                            "dose_unit": "mg",
                            "frequency": "three times daily",
                            "start_date": "2026-01-18",
                            "prescriber": "Dr. Evelyn Reed",
                        }
                    ],
                }
            }
        },
    },
    **COMMON_PATIENT_ERROR_RESPONSES,
}

PATIENT_LABS_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Paginated list of patient laboratory results.",
        "content": {
            "application/json": {
                "example": {
                    "patient_id": "PAT-SYNTH-004",
                    "total": 2,
                    "skip": 0,
                    "limit": 50,
                    "labs": [
                        {
                            "id": 4,
                            "patient_id": "PAT-SYNTH-004",
                            "document_id": "DOC-SYNTH-011",
                            "test_name": "Fasting Glucose",
                            "value": 6.2,
                            "unit": "mmol/L",
                            "normalized_value": 6.2,
                            "normalized_unit": "mmol/L",
                            "reference_low": 3.9,
                            "reference_high": 5.5,
                            "result_date": "2026-02-10",
                        }
                    ],
                }
            }
        },
    },
    **COMMON_PATIENT_ERROR_RESPONSES,
}

PATIENT_DIAGNOSES_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Paginated list of patient diagnoses.",
        "content": {
            "application/json": {
                "example": {
                    "patient_id": "PAT-SYNTH-005",
                    "total": 2,
                    "skip": 0,
                    "limit": 50,
                    "diagnoses": [
                        {
                            "id": 6,
                            "patient_id": "PAT-SYNTH-005",
                            "document_id": "DOC-SYNTH-014",
                            "name": "Type 2 Diabetes Mellitus",
                            "status": "revised",
                            "recorded_date": "2026-01-29",
                        }
                    ],
                }
            }
        },
    },
    **COMMON_PATIENT_ERROR_RESPONSES,
}

PATIENT_ALLERGIES_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Paginated list of patient allergies.",
        "content": {
            "application/json": {
                "example": {
                    "patient_id": "PAT-SYNTH-001",
                    "total": 1,
                    "skip": 0,
                    "limit": 50,
                    "allergies": [
                        {
                            "id": 1,
                            "patient_id": "PAT-SYNTH-001",
                            "document_id": "DOC-SYNTH-001",
                            "substance": "Penicillin",
                            "reaction": "Anaphylaxis and generalized urticaria",
                            "severity": "severe",
                            "recorded_date": "2024-03-14",
                        }
                    ],
                }
            }
        },
    },
    **COMMON_PATIENT_ERROR_RESPONSES,
}

PATIENT_FINDINGS_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Paginated list of flagged findings with supporting evidence.",
        "content": {
            "application/json": {
                "example": {
                    "patient_id": "PAT-SYNTH-001",
                    "total": 1,
                    "skip": 0,
                    "limit": 50,
                    "findings": [
                        {
                            "id": 1,
                            "patient_id": "PAT-SYNTH-001",
                            "finding_type": "allergy_conflict",
                            "severity": "critical",
                            "confidence": 0.96,
                            "explanation": "Possible allergy conflict: prescribed Amoxicillin (normalized: amoxicillin) conflicts or cross-reacts with a documented severe 'Penicillin' allergy recorded on 2024-03-14. Needs clinician review.",
                            "status": "needs_clinician_review",
                            "created_at": "2026-12-03T05:11:32Z",
                            "evidence": [
                                {
                                    "id": 1,
                                    "finding_id": 1,
                                    "document_id": "DOC-SYNTH-001",
                                    "record_type": "allergy",
                                    "record_id": 1,
                                    "excerpt": "Allergy: Penicillin — Reaction: Anaphylaxis and generalized urticaria (severe, 2024-03-14).",
                                }
                            ],
                        }
                    ],
                }
            }
        },
    },
    **COMMON_PATIENT_ERROR_RESPONSES,
}

DOCUMENT_INGEST_RESPONSES: dict[int | str, dict[str, Any]] = {
    201: {
        "description": "Document ingested, structured records extracted, normalized, and analyzed.",
        "content": {
            "application/json": {
                "example": {
                    "document": {
                        "id": 61,
                        "document_id": "DOC-ING-A1B2C3D4E5",
                        "patient_id": "PAT-SYNTH-010",
                        "document_type": "clinical_record",
                        "original_filename": "2026-02-20_cardiology_consult.txt",
                        "upload_date": "2026-02-20T09:00:00Z",
                        "processing_status": "completed",
                    },
                    "processing_status": "completed",
                    "status_transitions": ["pending", "processing", "completed"],
                    "extracted": {
                        "medications": [],
                        "labs": [],
                        "diagnoses": [],
                        "allergies": [],
                        "extraction_notes": [
                            "Extracted offline via MockDocumentExtractor for document_type=clinical_record."
                        ],
                    },
                    "normalization": {
                        "medications_processed": 2,
                        "medications_matched": 2,
                        "medications_unknown": 0,
                        "medications_updated": 1,
                        "labs_processed": 2,
                        "labs_matched": 2,
                        "labs_unknown": 0,
                        "labs_updated": 1,
                    },
                    "findings_count": 1,
                    "findings": [],
                }
            }
        },
    },
    **COMMON_PATIENT_ERROR_RESPONSES,
}

ANALYZE_PATIENT_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Patient records normalized and conflict rules evaluated idempotently.",
        "content": {
            "application/json": {
                "example": {
                    "patient_id": "PAT-SYNTH-001",
                    "findings_count": 1,
                    "findings_created": 0,
                    "findings_removed": 0,
                    "normalization": {
                        "medications_processed": 1,
                        "medications_matched": 1,
                        "medications_unknown": 0,
                        "medications_updated": 0,
                        "labs_processed": 1,
                        "labs_matched": 1,
                        "labs_unknown": 0,
                        "labs_updated": 0,
                    },
                    "findings": PATIENT_FINDINGS_RESPONSES[200]["content"]["application/json"]["example"]["findings"],
                }
            }
        },
    },
    **COMMON_PATIENT_ERROR_RESPONSES,
}

ANALYZE_ALL_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "All patients normalized and analyzed idempotently.",
        "content": {
            "application/json": {
                "example": {
                    "patients_analyzed": 20,
                    "total_findings": 11,
                    "total_created": 0,
                    "total_removed": 0,
                    "results": [
                        {
                            "patient_id": "PAT-SYNTH-001",
                            "findings_count": 1,
                            "findings_created": 0,
                            "findings_removed": 0,
                        }
                    ],
                }
            }
        },
    }
}

SUMMARY_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Unified chronological patient timeline with attached findings and optional AI explanations.",
        "content": {
            "application/json": {
                "example": {
                    "patient": PATIENT_LIST_RESPONSES[200]["content"]["application/json"]["example"]["patients"][0],
                    "sort_order": "asc",
                    "explanations_included": True,
                    "clinical_safety_notice": "This summary surfaces record timelines and possible conflicts for clinician review. It does not establish a medical diagnosis or recommend treatment.",
                    "counts": {
                        "documents": 3,
                        "medications": 1,
                        "labs": 1,
                        "diagnoses": 1,
                        "allergies": 1,
                        "findings": 1,
                        "timeline_items": 7,
                    },
                    "findings": [
                        {
                            **PATIENT_FINDINGS_RESPONSES[200]["content"]["application/json"]["example"]["findings"][0],
                            "plain_language_explanation": {
                                "text": "Summary (allergy conflict, severity: critical, confidence: 96%): Possible allergy conflict requiring clinician review.",
                                "label": "AI-generated decision support — not a diagnosis. Needs clinician review.",
                                "ai_generated": True,
                                "is_diagnosis": False,
                                "provider": "mock",
                                "grounded_evidence_ids": [1],
                            },
                        }
                    ],
                    "timeline": [
                        {
                            "event_id": "allergy:1",
                            "event_date": "2024-03-14",
                            "record_type": "allergy",
                            "record_id": 1,
                            "document_id": "DOC-SYNTH-001",
                            "document_type": "clinical_record",
                            "title": "Allergy: Penicillin (severe)",
                            "summary": "Allergy: Penicillin — Anaphylaxis and generalized urticaria (severe).",
                            "details": {
                                "substance": "Penicillin",
                                "reaction": "Anaphylaxis and generalized urticaria",
                                "severity": "severe",
                            },
                            "findings": [],
                        }
                    ],
                }
            }
        },
    },
    502: {
        "model": ErrorResponse,
        "description": "External LLM explanation request failed.",
        "content": {
            "application/json": {
                "example": {
                    "error_code": "HTTP_502",
                    "message": "LLM explanation request failed.",
                    "details": [],
                    "timestamp": "2026-12-03T12:00:00Z",
                }
            }
        },
    },
    **COMMON_PATIENT_ERROR_RESPONSES,
}

EVALUATION_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Ground-truth precision/recall evaluation report.",
        "content": {
            "application/json": {
                "example": {
                    "evaluated_at": "2026-12-03T12:00:00Z",
                    "ground_truth_path": "ground_truth.json",
                    "patients_evaluated": 20,
                    "total_planted": 7,
                    "total_detected": 7,
                    "total_missed": 0,
                    "total_false_alarms": 4,
                    "overall_precision": 0.6364,
                    "overall_recall": 1.0,
                    "overall_f1_score": 0.7778,
                    "detected": [],
                    "missed": [],
                    "false_alarms": [],
                    "normal_variation_results": [],
                    "per_type": [],
                }
            }
        },
    },
    404: {
        "model": ErrorResponse,
        "description": "Ground truth manifest was not found.",
        "content": {
            "application/json": {
                "example": {
                    "error_code": "HTTP_404",
                    "message": "Ground truth manifest not found at 'ground_truth.json'.",
                    "details": [],
                    "timestamp": "2026-12-03T12:00:00Z",
                }
            }
        },
    },
}

PATIENT_CREATE_RESPONSES: dict[int | str, dict[str, Any]] = {
    201: {
        "description": "Patient chart created cleanly.",
        "content": {
            "application/json": {
                "example": {
                    "id": 1,
                    "patient_id": "PAT-1A2B3C4D",
                    "full_name": "Jordan Patel",
                    "date_of_birth": "1982-06-15",
                    "gender": "Female",
                    "created_at": "2026-12-03T12:00:00Z",
                    "document_count": 0,
                    "synthetic_only_notice": "Demo & research system — enter synthetic or de-identified records only.",
                }
            }
        },
    },
    409: {
        "model": ErrorResponse,
        "description": "Duplicate patient_id.",
        "content": {
            "application/json": {
                "example": {
                    "error_code": "HTTP_409",
                    "message": "Patient 'PAT-1A2B3C4D' already exists.",
                    "details": [],
                    "timestamp": "2026-12-03T12:00:00Z",
                }
            }
        },
    },
    422: COMMON_PATIENT_ERROR_RESPONSES[422],
}

RESET_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Database wiped cleanly when ALLOW_RESET=true.",
        "content": {
            "application/json": {
                "example": {
                    "status": "reset",
                    "deleted": {
                        "finding_evidence": 0,
                        "findings": 0,
                        "record_provenance": 0,
                        "allergies": 0,
                        "diagnoses": 0,
                        "lab_results": 0,
                        "medications": 0,
                        "medical_documents": 0,
                        "patients": 0,
                    },
                    "timestamp": "2026-12-03T12:00:00Z",
                }
            }
        },
    },
    403: {
        "model": ErrorResponse,
        "description": "Reset endpoint is disabled (ALLOW_RESET=false).",
        "content": {
            "application/json": {
                "example": {
                    "error_code": "HTTP_403",
                    "message": "Database reset is disabled. Set ALLOW_RESET=true to enable.",
                    "details": [],
                    "timestamp": "2026-12-03T12:00:00Z",
                }
            }
        },
    },
}

DOCUMENT_DETAIL_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {
        "description": "Detailed report view for one uploaded patient document.",
        "content": {
            "application/json": {
                "example": {
                    "document": {
                        "id": 1,
                        "document_id": "DOC-ING-1A2B3C4D5E",
                        "patient_id": "PAT-1A2B3C4D",
                        "document_type": "lab_report",
                        "original_filename": "lab_report_scan.png",
                        "upload_date": "2026-12-03T12:00:00Z",
                        "processing_status": "completed",
                        "raw_text": "Hemoglobin: 10.8 g/dL\nHbA1c: 8.4 %",
                        "text_quality": 0.94,
                        "extractor_used": "windows_ocr",
                        "extraction_notes": ["Extracted 2 lab results from uploaded report."],
                        "failure_reason": None,
                    },
                    "extracted": {
                        "medications": [],
                        "labs": [],
                        "diagnoses": [],
                        "allergies": [],
                        "extraction_notes": [],
                    },
                    "findings_count": 1,
                    "findings": [],
                }
            }
        },
    },
    **COMMON_PATIENT_ERROR_RESPONSES,
}
