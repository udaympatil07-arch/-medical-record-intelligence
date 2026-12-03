"""API router assembly for versioned endpoints."""

from fastapi import APIRouter

from app.api.routes import analysis, documents, evaluation, health, patients, reference, summary

api_router = APIRouter()
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(patients.router, prefix="/patients", tags=["Patients"])
api_router.include_router(documents.router, tags=["Documents"])
api_router.include_router(analysis.router, tags=["Analysis"])
api_router.include_router(summary.router, tags=["Summary"])
api_router.include_router(evaluation.router, tags=["Evaluation"])
api_router.include_router(reference.router, tags=["Reference Data"])
