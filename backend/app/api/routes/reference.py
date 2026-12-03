"""Reference-data coverage endpoint reporting loaded datasets and sources."""

from fastapi import APIRouter, Depends, status

from app.schemas.examples import REFERENCE_COVERAGE_RESPONSES
from app.schemas.reference import DatasetCoverageItemResponse, ReferenceCoverageResponse
from app.services.reference_data import DatasetCoverage, ReferenceDataRegistry, get_reference_data

router = APIRouter()


def get_reference_registry_dependency() -> ReferenceDataRegistry:
    """FastAPI dependency returning the active ReferenceDataRegistry."""
    return get_reference_data()


def _serialize_dataset(item: DatasetCoverage) -> DatasetCoverageItemResponse:
    return DatasetCoverageItemResponse(
        name=item.name,
        count=item.count,
        aliases_count=item.aliases_count,
        sources=list(item.sources),
        using_fallback=item.using_fallback,
        file_path=item.file_path,
        warning=item.warning,
    )


@router.get(
    "/reference/coverage",
    response_model=ReferenceCoverageResponse,
    status_code=status.HTTP_200_OK,
    summary="Report reference-data coverage and sources",
    responses=REFERENCE_COVERAGE_RESPONSES,
)
def get_reference_coverage(
    registry: ReferenceDataRegistry = Depends(get_reference_registry_dependency),
) -> ReferenceCoverageResponse:
    """Return how many drugs, interactions, allergy classes, and lab tests are loaded and from which sources."""
    cov = registry.get_coverage()
    return ReferenceCoverageResponse(
        drugs=_serialize_dataset(cov.drugs),
        interactions=_serialize_dataset(cov.interactions),
        allergy_cross_reactivity=_serialize_dataset(cov.allergy_cross_reactivity),
        labs=_serialize_dataset(cov.labs),
        all_sources=list(cov.all_sources),
        warnings=list(cov.warnings),
    )
