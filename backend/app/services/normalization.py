"""Deterministic drug name and laboratory unit normalization services."""

from __future__ import annotations

from dataclasses import dataclass
import math
import re

from rapidfuzz import fuzz, process
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import LabResult, Medication
from app.services.reference_data import (
    ReferenceDataRegistry,
    clean_reference_text,
    get_reference_data,
    normalize_unit_key,
)

DEFAULT_DRUG_FUZZY_THRESHOLD = 84.0
MIN_FUZZY_QUERY_LENGTH = 4


@dataclass(frozen=True)
class DrugNormalizationResult:
    """Outcome of normalizing a raw medication or substance name."""

    raw_name: str
    canonical_name: str | None
    confidence: float
    matched: bool
    match_method: str
    matched_alias: str | None = None
    drug_id: str | None = None
    source: str | None = None


@dataclass(frozen=True)
class LabNormalizationResult:
    """Outcome of normalizing a laboratory test name, value, and unit."""

    raw_test_name: str
    canonical_test_name: str | None
    raw_value: float
    raw_unit: str
    normalized_value: float | None
    normalized_unit: str | None
    confidence: float
    matched: bool
    reason: str | None = None
    source: str | None = None


@dataclass(frozen=True)
class BatchNormalizationSummary:
    """Summary counts from normalizing persisted Medication and LabResult rows."""

    medications_processed: int
    medications_matched: int
    medications_unknown: int
    medications_updated: int
    labs_processed: int
    labs_matched: int
    labs_unknown: int
    labs_updated: int


_SALT_OR_FORM_SUFFIXES_RE = re.compile(
    r"\b("
    r"\d+(?:\.\d+)?\s*(?:mg|mcg|ug|g|ml|l|iu|units?)|"
    r"tablets?|capsules?|oral|extended[\s-]release|er|xr|sr|"
    r"hcl|hydrochloride|sodium|potassium|calcium|besylate|"
    r"succinate|tartrate|maleate|sulfate|trihydrate|hyclate|bisulfate"
    r")\b",
    re.IGNORECASE,
)


def _strip_dosage_and_salts(cleaned: str) -> str:
    """Strip common dosage strengths, dosage forms, and salt descriptors."""
    stripped = _SALT_OR_FORM_SUFFIXES_RE.sub(" ", cleaned)
    stripped = re.sub(r"[\s,;/]+", " ", stripped).strip()
    return stripped


def get_supported_canonical_drugs(
    *,
    registry: ReferenceDataRegistry | None = None,
) -> tuple[str, ...]:
    """Return all canonical drug names loaded in the active reference registry."""
    active = registry or get_reference_data()
    return tuple(drug.canonical_name for drug in active.drugs)


def normalize_drug_name(
    raw_name: str,
    *,
    fuzzy_threshold: float = DEFAULT_DRUG_FUZZY_THRESHOLD,
    registry: ReferenceDataRegistry | None = None,
) -> DrugNormalizationResult:
    """Normalize a raw drug name (brand, generic, Indian brand, or typo) to a canonical name.

    Unknown or ambiguous inputs return ``canonical_name=None`` with a low confidence
    score rather than guessing.
    """
    if not isinstance(raw_name, str) or not raw_name.strip():
        return DrugNormalizationResult(
            raw_name=raw_name or "",
            canonical_name=None,
            confidence=0.0,
            matched=False,
            match_method="unknown",
        )

    active = registry or get_reference_data()
    cleaned = clean_reference_text(raw_name)
    stripped = _strip_dosage_and_salts(cleaned)

    for candidate in (cleaned, stripped):
        if candidate and candidate in active.drug_lookup:
            canonical, kind = active.drug_lookup[candidate]
            drug_rec = active.drugs_by_canonical.get(canonical)
            if kind == "canonical":
                confidence = 1.0 if candidate == cleaned else 0.96
            elif kind == "alias":
                confidence = 0.98 if candidate == cleaned else 0.94
            else:
                confidence = 0.95 if candidate == cleaned else 0.91
            return DrugNormalizationResult(
                raw_name=raw_name,
                canonical_name=canonical,
                confidence=confidence,
                matched=True,
                match_method=kind,
                matched_alias=candidate,
                drug_id=drug_rec.drug_id if drug_rec else None,
                source=drug_rec.source if drug_rec else None,
            )

    query = stripped or cleaned
    if len(query) < MIN_FUZZY_QUERY_LENGTH or not active.drug_search_corpus:
        return DrugNormalizationResult(
            raw_name=raw_name,
            canonical_name=None,
            confidence=0.1,
            matched=False,
            match_method="unknown",
        )

    match = process.extractOne(
        query,
        active.drug_search_corpus,
        scorer=fuzz.ratio,
    )
    if match is not None:
        matched_term, score, _ = match
        if score >= fuzzy_threshold:
            canonical, _ = active.drug_lookup[matched_term]
            drug_rec = active.drugs_by_canonical.get(canonical)
            confidence = round(min(0.92, max(0.70, (score / 100.0) * 0.95)), 4)
            return DrugNormalizationResult(
                raw_name=raw_name,
                canonical_name=canonical,
                confidence=confidence,
                matched=True,
                match_method="fuzzy",
                matched_alias=matched_term,
                drug_id=drug_rec.drug_id if drug_rec else None,
                source=drug_rec.source if drug_rec else None,
            )
        low_conf = round(min(0.35, (score / 100.0) * 0.4), 4)
    else:
        low_conf = 0.1

    return DrugNormalizationResult(
        raw_name=raw_name,
        canonical_name=None,
        confidence=low_conf,
        matched=False,
        match_method="unknown",
    )


def resolve_canonical_lab_test(
    test_name: str,
    *,
    registry: ReferenceDataRegistry | None = None,
) -> str | None:
    """Return canonical lab test key for a test name or alias, or None if unknown."""
    if not isinstance(test_name, str) or not test_name.strip():
        return None
    active = registry or get_reference_data()
    spec = active.lab_lookup.get(clean_reference_text(test_name))
    return spec.canonical_test_name if spec is not None else None


def convert_lab_value(
    test_name: str,
    value: float,
    from_unit: str,
    to_unit: str,
    *,
    registry: ReferenceDataRegistry | None = None,
) -> float | None:
    """Convert a lab value between two supported units for the given test."""
    if not isinstance(test_name, str) or not isinstance(from_unit, str) or not isinstance(to_unit, str):
        return None
    if not math.isfinite(value) or value < 0:
        return None

    active = registry or get_reference_data()
    spec = active.lab_lookup.get(clean_reference_text(test_name))
    if spec is None:
        return None

    from_key = normalize_unit_key(from_unit)
    to_key = normalize_unit_key(to_unit)
    from_conv = spec.conversions.get(from_key)
    to_conv = spec.conversions.get(to_key)
    if from_conv is None or to_conv is None:
        return None

    if from_key == to_key:
        return round(float(value), spec.decimals)

    standard_val = from_conv.to_standard(float(value))
    converted = to_conv.from_standard(standard_val)
    return round(converted, spec.decimals)


def normalize_lab_result(
    test_name: str,
    value: float,
    unit: str,
    *,
    registry: ReferenceDataRegistry | None = None,
) -> LabNormalizationResult:
    """Convert a lab result into the canonical standard unit for its test.

    Ambiguous or unrecognized test/unit pairs are not guessed and return
    ``normalized_value=None``, ``normalized_unit=None``, and low confidence.
    """
    if not isinstance(test_name, str) or not test_name.strip():
        return LabNormalizationResult(
            raw_test_name=test_name or "",
            canonical_test_name=None,
            raw_value=value,
            raw_unit=unit or "",
            normalized_value=None,
            normalized_unit=None,
            confidence=0.0,
            matched=False,
            reason="Empty test name.",
        )

    active = registry or get_reference_data()

    if not isinstance(unit, str) or not unit.strip():
        return LabNormalizationResult(
            raw_test_name=test_name,
            canonical_test_name=resolve_canonical_lab_test(test_name, registry=active),
            raw_value=value,
            raw_unit=unit or "",
            normalized_value=None,
            normalized_unit=None,
            confidence=0.1,
            matched=False,
            reason="Missing or empty lab unit.",
        )

    if not math.isfinite(value) or value < 0:
        return LabNormalizationResult(
            raw_test_name=test_name,
            canonical_test_name=resolve_canonical_lab_test(test_name, registry=active),
            raw_value=value,
            raw_unit=unit,
            normalized_value=None,
            normalized_unit=None,
            confidence=0.1,
            matched=False,
            reason="Lab value must be a finite non-negative number.",
        )

    spec = active.lab_lookup.get(clean_reference_text(test_name))
    if spec is None:
        return LabNormalizationResult(
            raw_test_name=test_name,
            canonical_test_name=None,
            raw_value=value,
            raw_unit=unit,
            normalized_value=None,
            normalized_unit=None,
            confidence=0.2,
            matched=False,
            reason=f"Unsupported or unknown lab test '{test_name}'.",
        )

    unit_key = normalize_unit_key(unit)
    unit_conv = spec.conversions.get(unit_key)
    if unit_conv is None:
        return LabNormalizationResult(
            raw_test_name=test_name,
            canonical_test_name=spec.canonical_test_name,
            raw_value=value,
            raw_unit=unit,
            normalized_value=None,
            normalized_unit=None,
            confidence=0.25,
            matched=False,
            reason=f"Ambiguous or unsupported unit '{unit}' for test '{spec.canonical_test_name}'.",
            source=spec.source,
        )

    converted = round(unit_conv.to_standard(float(value)), spec.decimals)
    return LabNormalizationResult(
        raw_test_name=test_name,
        canonical_test_name=spec.canonical_test_name,
        raw_value=value,
        raw_unit=unit,
        normalized_value=converted,
        normalized_unit=spec.standard_unit,
        confidence=1.0,
        matched=True,
        reason=None,
        source=spec.source,
    )


def normalize_medications(
    db: Session,
    *,
    patient_id: str | None = None,
    overwrite: bool = True,
    registry: ReferenceDataRegistry | None = None,
) -> tuple[int, int, int, int]:
    """Normalize existing Medication rows in the database."""
    stmt = select(Medication)
    if patient_id is not None:
        stmt = stmt.where(Medication.patient_id == patient_id)
    rows = list(db.scalars(stmt).all())

    active = registry or get_reference_data()
    processed = len(rows)
    matched = 0
    unknown = 0
    updated = 0

    for med in rows:
        result = normalize_drug_name(med.drug_name, registry=active)
        if result.matched:
            matched += 1
        else:
            unknown += 1

        if overwrite or med.normalized_name is None:
            if med.normalized_name != result.canonical_name:
                med.normalized_name = result.canonical_name
                updated += 1

    return processed, matched, unknown, updated


def normalize_lab_results(
    db: Session,
    *,
    patient_id: str | None = None,
    overwrite: bool = True,
    registry: ReferenceDataRegistry | None = None,
) -> tuple[int, int, int, int]:
    """Normalize existing LabResult rows in the database."""
    stmt = select(LabResult)
    if patient_id is not None:
        stmt = stmt.where(LabResult.patient_id == patient_id)
    rows = list(db.scalars(stmt).all())

    active = registry or get_reference_data()
    processed = len(rows)
    matched = 0
    unknown = 0
    updated = 0

    for lab in rows:
        result = normalize_lab_result(lab.test_name, lab.value, lab.unit, registry=active)
        if result.matched:
            matched += 1
        else:
            unknown += 1

        if overwrite or lab.normalized_value is None or lab.normalized_unit is None:
            changed = (
                lab.normalized_value != result.normalized_value
                or lab.normalized_unit != result.normalized_unit
            )
            if changed:
                lab.normalized_value = result.normalized_value
                lab.normalized_unit = result.normalized_unit
                updated += 1

    return processed, matched, unknown, updated


def normalize_all_records(
    db: Session,
    *,
    patient_id: str | None = None,
    overwrite: bool = True,
    commit: bool = True,
    registry: ReferenceDataRegistry | None = None,
) -> BatchNormalizationSummary:
    """Normalize all existing Medication and LabResult rows in the database."""
    active = registry or get_reference_data()
    med_proc, med_match, med_unk, med_upd = normalize_medications(
        db,
        patient_id=patient_id,
        overwrite=overwrite,
        registry=active,
    )
    lab_proc, lab_match, lab_unk, lab_upd = normalize_lab_results(
        db,
        patient_id=patient_id,
        overwrite=overwrite,
        registry=active,
    )
    if commit:
        db.commit()
    else:
        db.flush()

    return BatchNormalizationSummary(
        medications_processed=med_proc,
        medications_matched=med_match,
        medications_unknown=med_unk,
        medications_updated=med_upd,
        labs_processed=lab_proc,
        labs_matched=lab_match,
        labs_unknown=lab_unk,
        labs_updated=lab_upd,
    )
