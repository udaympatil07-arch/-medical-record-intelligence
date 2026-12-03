"""Pydantic schemas for reference-data coverage and source reporting."""

from pydantic import BaseModel


class DatasetCoverageItemResponse(BaseModel):
    """Loading status, record count, and source provenance for one reference dataset."""

    name: str
    count: int
    aliases_count: int
    sources: list[str]
    using_fallback: bool
    file_path: str | None = None
    warning: str | None = None


class ReferenceCoverageResponse(BaseModel):
    """Honest summary of loaded reference datasets, record counts, sources, and warnings."""

    drugs: DatasetCoverageItemResponse
    interactions: DatasetCoverageItemResponse
    allergy_cross_reactivity: DatasetCoverageItemResponse
    labs: DatasetCoverageItemResponse
    all_sources: list[str]
    warnings: list[str]
