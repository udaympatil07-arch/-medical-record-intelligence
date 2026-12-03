"""Deterministic, evidence-backed diagnostic conflict detection engine."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.database.models import (
    Allergy,
    Diagnosis,
    DiagnosisStatus,
    Finding,
    FindingEvidence,
    FindingType,
    LabResult,
    MedicalDocument,
    Medication,
    Patient,
    RecordProvenance,
)
from app.services.normalization import (
    BatchNormalizationSummary,
    normalize_all_records,
    normalize_drug_name,
    normalize_lab_result,
    resolve_canonical_lab_test,
)
from app.services.reference_data import (
    DEFAULT_DATA_DIR,
    ReferenceDataRegistry,
    build_reference_data_registry,
    clean_reference_text,
    get_reference_data,
)

DEFAULT_INTERACTIONS_PATH = DEFAULT_DATA_DIR / "interactions.json"

_NKDA_PHRASES: frozenset[str] = frozenset(
    {
        "nkda",
        "nka",
        "none",
        "no known allergies",
        "no known drug allergies",
        "no known drug allergies (nkda)",
    }
)


@dataclass(frozen=True)
class EvidenceSpec:
    """In-memory specification of a FindingEvidence row."""

    document_id: str
    record_type: str
    record_id: int
    excerpt: str


@dataclass(frozen=True)
class CandidateFinding:
    """In-memory conflict finding produced by a deterministic rule."""

    finding_type: FindingType
    severity: str
    confidence: float
    explanation: str
    evidence: tuple[EvidenceSpec, ...]
    rule_key: str
    reference_source: str = "internal table"


@dataclass(frozen=True)
class DrugInteractionRule:
    """Curated drug-drug interaction entry loaded from reference data."""

    drug_a: str
    drug_b: str
    severity: str
    confidence: float
    explanation: str
    source: str = "internal table"


@dataclass(frozen=True)
class PatientClinicalData:
    """All clinical records loaded for a single patient."""

    patient_id: str
    medications: tuple[Medication, ...]
    lab_results: tuple[LabResult, ...]
    diagnoses: tuple[Diagnosis, ...]
    allergies: tuple[Allergy, ...]


@dataclass(frozen=True)
class PatientAnalysisResult:
    """Result summary for analyzing a single patient."""

    patient_id: str
    findings_count: int
    findings_created: int
    findings_removed: int
    normalization: BatchNormalizationSummary
    findings: tuple[Finding, ...]


@dataclass(frozen=True)
class AnalyzeAllResult:
    """Aggregate result summary for analyzing all patients in the database."""

    patients_analyzed: int
    total_findings: int
    total_created: int
    total_removed: int
    patient_results: tuple[PatientAnalysisResult, ...]


def load_drug_interactions(
    path: Path = DEFAULT_INTERACTIONS_PATH,
    *,
    registry: ReferenceDataRegistry | None = None,
) -> dict[tuple[str, str], DrugInteractionRule]:
    """Load and index drug-drug interaction pairs from the active reference registry."""
    active = registry or (
        get_reference_data()
        if path == DEFAULT_INTERACTIONS_PATH
        else build_reference_data_registry(path.parent)
    )
    return {
        pair: DrugInteractionRule(
            drug_a=rec.drug_a,
            drug_b=rec.drug_b,
            severity=rec.severity,
            confidence=rec.confidence,
            explanation=rec.description,
            source=rec.source,
        )
        for pair, rec in active.interactions_by_name_pair.items()
    }


def _clean(text: str) -> str:
    return clean_reference_text(text)


def _with_source(explanation: str, source: str) -> str:
    tag = f"[Source: {source}]"
    if tag in explanation:
        return explanation
    return f"{explanation.rstrip()} {tag}"


def _resolve_med_canonical(
    med: Medication,
    registry: ReferenceDataRegistry,
) -> tuple[str | None, float]:
    """Return canonical drug name and confidence for a Medication row."""
    if med.normalized_name and med.normalized_name.strip():
        cleaned = med.normalized_name.strip().lower()
        if cleaned in registry.drugs_by_canonical:
            return cleaned, 1.0
    norm = normalize_drug_name(med.drug_name, registry=registry)
    return norm.canonical_name, norm.confidence


def _med_excerpt(med: Medication) -> str:
    parts = [f"Medication: {med.drug_name}"]
    if med.dose_value is not None and med.dose_unit:
        parts.append(f"{med.dose_value:g} {med.dose_unit}")
    if med.frequency:
        parts.append(med.frequency)
    if med.start_date:
        parts.append(f"start {med.start_date.isoformat()}")
    if med.prescriber:
        parts.append(f"by {med.prescriber}")
    return " ".join(parts) + "."


def _allergy_excerpt(allergy: Allergy) -> str:
    reaction = f" — Reaction: {allergy.reaction}" if allergy.reaction else ""
    return (
        f"Allergy: {allergy.substance}{reaction} "
        f"({allergy.severity}, {allergy.recorded_date.isoformat()})."
    )


def _lab_excerpt(lab: LabResult) -> str:
    norm_part = ""
    if lab.normalized_value is not None and lab.normalized_unit:
        norm_part = f" (normalized: {lab.normalized_value:g} {lab.normalized_unit})"
    ref_part = ""
    if lab.reference_low is not None and lab.reference_high is not None:
        ref_part = f" [ref {lab.reference_low:g}-{lab.reference_high:g}]"
    return (
        f"Lab: {lab.test_name} = {lab.value:g} {lab.unit}"
        f"{norm_part}{ref_part} on {lab.result_date.isoformat()}."
    )


def _diag_excerpt(diag: Diagnosis) -> str:
    return (
        f"Diagnosis: {diag.name} — Status: {diag.status.value} "
        f"({diag.recorded_date.isoformat()})."
    )


def _allergy_classes_for_substance(
    substance: str,
    registry: ReferenceDataRegistry,
) -> tuple[str | None, frozenset[str]]:
    cleaned = _clean(substance)
    norm = normalize_drug_name(substance, registry=registry)
    canonical = norm.canonical_name
    classes: set[str] = set()

    if canonical and canonical in registry.drug_to_allergy_classes:
        classes.update(registry.drug_to_allergy_classes[canonical])
    for keyword, kw_classes in registry.keyword_to_allergy_classes.items():
        if keyword in cleaned:
            classes.update(kw_classes)
    return canonical or cleaned, frozenset(classes)


def _map_allergy_severity(allergy: Allergy, *, cross_class: bool = False) -> str:
    sev = _clean(allergy.severity)
    reaction = _clean(allergy.reaction or "")
    if sev == "severe" or "anaphylaxis" in reaction:
        return "high" if cross_class else "critical"
    if sev == "moderate":
        return "medium" if cross_class else "high"
    return "medium"


def _resolve_allergy_source(
    matched_classes: set[str],
    registry: ReferenceDataRegistry,
) -> str:
    sources = {
        registry.allergy_classes_by_id[cid].source
        for cid in matched_classes
        if cid in registry.allergy_classes_by_id
    }
    if sources:
        return ", ".join(sorted(sources))
    return ", ".join(registry.allergies_coverage.sources) or "internal table"


def detect_allergy_conflicts(
    data: PatientClinicalData,
    *,
    registry: ReferenceDataRegistry | None = None,
) -> list[CandidateFinding]:
    """Rule 1: Flag medications that match or cross-react with a documented allergy."""
    if not data.allergies or not data.medications:
        return []

    active = registry or get_reference_data()
    findings: list[CandidateFinding] = []

    for allergy in data.allergies:
        if _clean(allergy.substance) in _NKDA_PHRASES:
            continue
        allergy_key, allergy_classes = _allergy_classes_for_substance(allergy.substance, active)
        meds_by_drug: dict[str, list[tuple[Medication, str, bool, float, str]]] = {}

        for med in data.medications:
            med_canonical, med_conf = _resolve_med_canonical(med, active)
            med_key = med_canonical or _clean(med.drug_name)
            med_classes = frozenset(active.drug_to_allergy_classes.get(med_key, set()))

            same_class = allergy_classes & med_classes
            direct_or_same_family = (
                (allergy_key is not None and med_key == allergy_key)
                or bool(same_class)
            )

            cross_class = False
            cross_conf = 0.84
            cross_classes_used: set[str] = set(same_class)
            if not direct_or_same_family and allergy_classes and med_classes:
                for cls_id in allergy_classes:
                    ac = active.allergy_classes_by_id.get(cls_id)
                    if ac is None:
                        continue
                    for target in ac.cross_reactive_classes:
                        if target.target_class in med_classes:
                            cross_class = True
                            cross_conf = max(cross_conf, target.confidence)
                            cross_classes_used.add(cls_id)
                            cross_classes_used.add(target.target_class)

            if direct_or_same_family or cross_class:
                ref_source = _resolve_allergy_source(cross_classes_used, active)
                meds_by_drug.setdefault(med_key, []).append(
                    (med, med_key, cross_class, med_conf, ref_source)
                )

        for med_key, matched_entries in sorted(meds_by_drug.items()):
            any_cross = all(entry[2] for entry in matched_entries)
            min_med_conf = min(entry[3] for entry in matched_entries)
            base_conf = 0.84 if any_cross else 0.96
            confidence = round(min(base_conf, max(0.5, min_med_conf * base_conf)), 4)
            severity = _map_allergy_severity(allergy, cross_class=any_cross)
            ref_source = ", ".join(sorted({entry[4] for entry in matched_entries}))

            evidence = [
                EvidenceSpec(
                    document_id=allergy.document_id,
                    record_type="allergy",
                    record_id=allergy.id,
                    excerpt=_allergy_excerpt(allergy),
                )
            ]
            for med, _, _, _, _ in matched_entries:
                evidence.append(
                    EvidenceSpec(
                        document_id=med.document_id,
                        record_type="medication",
                        record_id=med.id,
                        excerpt=_med_excerpt(med),
                    )
                )

            med_names = ", ".join(sorted({entry[0].drug_name for entry in matched_entries}))
            relation = "may cross-react with" if any_cross else "conflicts or cross-reacts with"
            explanation = _with_source(
                f"Possible allergy conflict: prescribed {med_names} (normalized: {med_key}) "
                f"{relation} a documented {allergy.severity} '{allergy.substance}' allergy "
                f"recorded on {allergy.recorded_date.isoformat()}. Needs clinician review.",
                ref_source,
            )
            findings.append(
                CandidateFinding(
                    finding_type=FindingType.ALLERGY_CONFLICT,
                    severity=severity,
                    confidence=confidence,
                    explanation=explanation,
                    evidence=tuple(evidence),
                    rule_key=f"allergy:{allergy.id}:{med_key}",
                    reference_source=ref_source,
                )
            )

    return findings


def detect_drug_interactions(
    data: PatientClinicalData,
    interactions: dict[tuple[str, str], DrugInteractionRule] | None = None,
    *,
    registry: ReferenceDataRegistry | None = None,
) -> list[CandidateFinding]:
    """Rule 2: Flag curated drug-drug interaction pairs across patient medications."""
    if len(data.medications) < 2:
        return []

    active = registry or get_reference_data()
    meds_by_canonical: dict[str, list[Medication]] = {}
    for med in data.medications:
        canonical, _ = _resolve_med_canonical(med, active)
        if canonical is None:
            continue
        meds_by_canonical.setdefault(canonical, []).append(med)

    canonical_names = sorted(meds_by_canonical.keys())
    findings: list[CandidateFinding] = []
    for idx, drug_a in enumerate(canonical_names):
        for drug_b in canonical_names[idx + 1:]:
            if interactions is not None:
                rule = interactions.get((drug_a, drug_b))
                if rule is None:
                    continue
                severity = rule.severity
                confidence = rule.confidence
                desc = rule.explanation
                source = rule.source
            else:
                inter = active.find_interaction(drug_a, drug_b)
                if inter is None:
                    continue
                severity = inter.severity
                confidence = inter.confidence
                desc = inter.description
                source = inter.source

            evidence: list[EvidenceSpec] = []
            for med in meds_by_canonical[drug_a] + meds_by_canonical[drug_b]:
                evidence.append(
                    EvidenceSpec(
                        document_id=med.document_id,
                        record_type="medication",
                        record_id=med.id,
                        excerpt=_med_excerpt(med),
                    )
                )

            findings.append(
                CandidateFinding(
                    finding_type=FindingType.DRUG_INTERACTION,
                    severity=severity,
                    confidence=confidence,
                    explanation=_with_source(desc, source),
                    evidence=tuple(evidence),
                    rule_key=f"interaction:{drug_a}:{drug_b}",
                    reference_source=source,
                )
            )

    return findings


def detect_contradictory_diagnoses(data: PatientClinicalData) -> list[CandidateFinding]:
    """Rule 3: Flag diagnoses marked active in older records but revised/resolved later."""
    if len(data.diagnoses) < 2:
        return []

    grouped: dict[str, list[Diagnosis]] = {}
    for diag in data.diagnoses:
        grouped.setdefault(_clean(diag.name), []).append(diag)

    findings: list[CandidateFinding] = []
    for diag_key, records in sorted(grouped.items()):
        ordered = sorted(records, key=lambda d: (d.recorded_date, d.id))
        active_records = [d for d in ordered if d.status == DiagnosisStatus.ACTIVE]
        updated_records = [
            d for d in ordered if d.status in {DiagnosisStatus.REVISED, DiagnosisStatus.RESOLVED}
        ]
        if not active_records or not updated_records:
            continue

        contradictions: list[tuple[Diagnosis, Diagnosis]] = []
        for old_active in active_records:
            for newer in updated_records:
                if newer.recorded_date > old_active.recorded_date or (
                    newer.recorded_date == old_active.recorded_date
                    and newer.document_id != old_active.document_id
                    and newer.id > old_active.id
                ):
                    contradictions.append((old_active, newer))

        if not contradictions:
            continue

        involved: dict[int, Diagnosis] = {}
        for old_d, new_d in contradictions:
            involved[old_d.id] = old_d
            involved[new_d.id] = new_d

        ordered_involved = sorted(involved.values(), key=lambda d: (d.recorded_date, d.id))
        earliest_active = min(
            (old_d for old_d, _ in contradictions),
            key=lambda d: (d.recorded_date, d.id),
        )
        latest_update = max(
            (new_d for _, new_d in contradictions),
            key=lambda d: (d.recorded_date, d.id),
        )

        ref_source = "internal table"
        findings.append(
            CandidateFinding(
                finding_type=FindingType.CONTRADICTORY_DIAGNOSIS,
                severity="medium",
                confidence=0.91,
                explanation=_with_source(
                    f"Possible contradictory diagnosis: '{latest_update.name}' is marked "
                    f"'{latest_update.status.value}' on {latest_update.recorded_date.isoformat()} "
                    f"but remains listed as 'active' in an earlier record "
                    f"({earliest_active.recorded_date.isoformat()}). Needs clinician review.",
                    ref_source,
                ),
                evidence=tuple(
                    EvidenceSpec(
                        document_id=d.document_id,
                        record_type="diagnosis",
                        record_id=d.id,
                        excerpt=_diag_excerpt(d),
                    )
                    for d in ordered_involved
                ),
                rule_key=f"contradictory_diag:{diag_key}",
                reference_source=ref_source,
            )
        )

    return findings


def _get_comparable_lab_value(
    lab: LabResult,
    registry: ReferenceDataRegistry,
) -> tuple[float, str]:
    """Return normalized value+unit if available, otherwise compute or fall back to raw."""
    if lab.normalized_value is not None and lab.normalized_unit:
        return float(lab.normalized_value), lab.normalized_unit
    norm = normalize_lab_result(lab.test_name, lab.value, lab.unit, registry=registry)
    if norm.matched and norm.normalized_value is not None and norm.normalized_unit:
        return float(norm.normalized_value), norm.normalized_unit
    return float(lab.value), lab.unit


def _lab_out_of_range_deviation(
    lab: LabResult,
    canonical_test: str | None,
    comp_val: float,
    comp_unit: str,
    registry: ReferenceDataRegistry,
) -> tuple[bool, float, str | None, str]:
    """Evaluate if a lab is out of range and return (is_abnormal, rel_dev, direction, source)."""
    low = lab.reference_low
    high = lab.reference_high
    val = float(lab.value)
    lab_spec = registry.labs_by_canonical.get(canonical_test) if canonical_test else None
    source = lab_spec.source if lab_spec is not None else "internal table"

    if low is None and high is None and lab_spec is not None:
        if lab_spec.normal_low is not None or lab_spec.normal_high is not None:
            if comp_unit == lab_spec.standard_unit:
                low, high, val = lab_spec.normal_low, lab_spec.normal_high, comp_val

    if high is not None and val > high:
        rel = (val - high) / high if high > 0 else 1.0
        return True, rel, "high", source
    if low is not None and val < low:
        rel = (low - val) / low if low > 0 else 1.0
        return True, rel, "low", source
    return False, 0.0, None, source


def _is_mild_clinically_explained_lab(
    canonical_test: str | None,
    rel_deviation: float,
    has_significant_jump: bool,
    diagnoses: tuple[Diagnosis, ...],
) -> bool:
    """Suppress noisy flags for mild, stable, diagnosis-consistent elevations."""
    if has_significant_jump or rel_deviation > 0.12:
        return False

    diag_names = [_clean(d.name) for d in diagnoses]
    if canonical_test == "hba1c":
        return any("diabetes" in name or "prediabetes" in name for name in diag_names)
    if canonical_test == "glucose":
        return any("diabetes" in name for name in diag_names)
    if canonical_test in {"ldl_cholesterol", "total_cholesterol", "triglycerides"}:
        return any("hyperlipidemia" in name or "dyslipidemia" in name for name in diag_names)
    return False


def detect_abnormal_labs(
    data: PatientClinicalData,
    *,
    registry: ReferenceDataRegistry | None = None,
) -> list[CandidateFinding]:
    """Rule 4: Flag clinically significant abnormal recent labs and sharp changes vs baseline."""
    if not data.lab_results:
        return []

    active = registry or get_reference_data()
    grouped: dict[str, list[LabResult]] = {}
    for lab in data.lab_results:
        canonical_test = resolve_canonical_lab_test(lab.test_name, registry=active)
        key = canonical_test or _clean(lab.test_name)
        grouped.setdefault(key, []).append(lab)

    findings: list[CandidateFinding] = []
    for test_key, labs in sorted(grouped.items()):
        ordered = sorted(labs, key=lambda l: (l.result_date, l.id))
        canonical_test = resolve_canonical_lab_test(ordered[0].test_name, registry=active)

        evaluated: list[tuple[LabResult, float, str, bool, float, str | None, str]] = []
        for lab in ordered:
            comp_val, comp_unit = _get_comparable_lab_value(lab, active)
            is_abn, rel_dev, direction, src = _lab_out_of_range_deviation(
                lab, canonical_test, comp_val, comp_unit, active
            )
            evaluated.append((lab, comp_val, comp_unit, is_abn, rel_dev, direction, src))

        latest_lab, latest_comp, latest_unit, latest_abn, latest_dev, direction, ref_source = evaluated[-1]
        if not latest_abn:
            continue

        prior = evaluated[:-1]
        max_pct_change = 0.0
        crossed_from_normal = False
        for _, prior_comp, prior_unit, prior_abn, _, _, _ in prior:
            if prior_unit == latest_unit and prior_comp > 0:
                pct_change = abs(latest_comp - prior_comp) / prior_comp
                max_pct_change = max(max_pct_change, pct_change)
            if not prior_abn:
                crossed_from_normal = True

        has_significant_jump = max_pct_change >= 0.20
        if _is_mild_clinically_explained_lab(
            canonical_test,
            latest_dev,
            has_significant_jump,
            data.diagnoses,
        ):
            continue

        if latest_dev <= 0.10 and not has_significant_jump and not (crossed_from_normal and max_pct_change >= 0.10):
            continue

        units_seen = {lab.unit.strip() for lab in ordered}
        mixed_units_note = (
            f" across mixed units ({', '.join(sorted(units_seen))})"
            if len(units_seen) > 1
            else ""
        )

        if latest_dev >= 0.50 or max_pct_change >= 0.50:
            severity = "high"
            confidence = 0.95
        else:
            severity = "medium"
            confidence = 0.92

        trend_note = ""
        if prior and has_significant_jump:
            prior_summary = ", ".join(
                f"{p_val:g} {p_unit}" for _, p_val, p_unit, _, _, _, _ in prior
            )
            trend_note = f" and shows a significant change from prior value(s) ({prior_summary})"

        findings.append(
            CandidateFinding(
                finding_type=FindingType.ABNORMAL_LAB,
                severity=severity,
                confidence=confidence,
                explanation=_with_source(
                    f"Possible abnormal lab result: most recent {latest_lab.test_name} of "
                    f"{latest_lab.value:g} {latest_lab.unit} (normalized: {latest_comp:g} {latest_unit}) "
                    f"on {latest_lab.result_date.isoformat()} is {direction} relative to reference bounds"
                    f"{mixed_units_note}{trend_note}. Needs clinician review.",
                    ref_source,
                ),
                evidence=tuple(
                    EvidenceSpec(
                        document_id=lab.document_id,
                        record_type="lab_result",
                        record_id=lab.id,
                        excerpt=_lab_excerpt(lab),
                    )
                    for lab in ordered
                ),
                rule_key=f"abnormal_lab:{test_key}",
                reference_source=ref_source,
            )
        )

    return findings


def detect_missing_info(
    data: PatientClinicalData,
    *,
    registry: ReferenceDataRegistry | None = None,
) -> list[CandidateFinding]:
    """Rule 5: Flag absent required prescription fields or clinical safety context."""
    active = registry or get_reference_data()
    findings: list[CandidateFinding] = []

    # 5a. Incomplete medication order fields
    for med in sorted(data.medications, key=lambda m: m.id):
        missing_fields: list[str] = []
        if med.dose_value is None:
            missing_fields.append("dose_value")
        if not med.dose_unit:
            missing_fields.append("dose_unit")
        if not med.frequency:
            missing_fields.append("frequency")
        if not med.prescriber:
            missing_fields.append("prescriber")

        if missing_fields:
            ref_source = "internal table"
            findings.append(
                CandidateFinding(
                    finding_type=FindingType.MISSING_INFO,
                    severity="medium",
                    confidence=0.98,
                    explanation=_with_source(
                        f"Possible missing information: medication '{med.drug_name}' is missing "
                        f"required prescription fields ({', '.join(missing_fields)}). "
                        f"Needs clinician review.",
                        ref_source,
                    ),
                    evidence=(
                        EvidenceSpec(
                            document_id=med.document_id,
                            record_type="medication",
                            record_id=med.id,
                            excerpt=_med_excerpt(med),
                        ),
                    ),
                    rule_key=f"missing_med_fields:{med.id}",
                    reference_source=ref_source,
                )
            )

    # 5b. Missing renal function (creatinine / eGFR) prior to a renally cleared drug
    renal_labs = [
        lab
        for lab in data.lab_results
        if resolve_canonical_lab_test(lab.test_name, registry=active) in {"creatinine", "egfr"}
    ]
    renal_meds_missing_labs: dict[str, list[Medication]] = {}
    for med in data.medications:
        canonical, _ = _resolve_med_canonical(med, active)
        if canonical not in active.renally_cleared_drugs:
            continue
        has_prior_renal = any(
            med.start_date is None or lab.result_date <= med.start_date
            for lab in renal_labs
        )
        if not has_prior_renal:
            renal_meds_missing_labs.setdefault(canonical, []).append(med)

    for canonical, meds in sorted(renal_meds_missing_labs.items()):
        ordered_meds = sorted(meds, key=lambda m: m.id)
        drug_rec = active.drugs_by_canonical.get(canonical)
        ref_source = drug_rec.source if drug_rec is not None else "internal table"
        findings.append(
            CandidateFinding(
                finding_type=FindingType.MISSING_INFO,
                severity="medium",
                confidence=0.90,
                explanation=_with_source(
                    f"Possible missing information: '{canonical}' is renally cleared or requires "
                    f"renal assessment, but no baseline creatinine or eGFR lab was found prior to "
                    f"prescribing. Needs clinician review.",
                    ref_source,
                ),
                evidence=tuple(
                    EvidenceSpec(
                        document_id=m.document_id,
                        record_type="medication",
                        record_id=m.id,
                        excerpt=_med_excerpt(m),
                    )
                    for m in ordered_meds
                ),
                rule_key=f"missing_renal:{canonical}",
                reference_source=ref_source,
            )
        )

    # 5c. No allergy record documented at all when patient has prescribed medications
    if data.medications and not data.allergies:
        ordered_meds = sorted(data.medications, key=lambda m: m.id)
        ref_source = "internal table"
        findings.append(
            CandidateFinding(
                finding_type=FindingType.MISSING_INFO,
                severity="low",
                confidence=0.88,
                explanation=_with_source(
                    "Possible missing information: patient has active medication records but no "
                    "documented allergy history (or NKDA status) across available documents. "
                    "Needs clinician review.",
                    ref_source,
                ),
                evidence=tuple(
                    EvidenceSpec(
                        document_id=m.document_id,
                        record_type="medication",
                        record_id=m.id,
                        excerpt=_med_excerpt(m),
                    )
                    for m in ordered_meds
                ),
                rule_key="missing_allergy_record",
                reference_source=ref_source,
            )
        )

    return findings


def _is_sequential_dose_titration(meds: list[Medication]) -> bool:
    """Return True when multiple records of one drug represent a dose titration over time."""
    if len(meds) < 2:
        return False
    if any(m.dose_value is None or m.start_date is None for m in meds):
        return False
    ordered = sorted(meds, key=lambda m: (m.start_date, m.id))  # type: ignore[arg-type]
    distinct_doses = {
        (round(float(m.dose_value), 4), _clean(m.dose_unit or ""))  # type: ignore[arg-type]
        for m in ordered
    }
    if len(distinct_doses) != len(ordered):
        return False
    min_gap_days = min(
        (ordered[i + 1].start_date - ordered[i].start_date).days  # type: ignore[operator]
        for i in range(len(ordered) - 1)
    )
    return min_gap_days > 30


def detect_duplicates(
    data: PatientClinicalData,
    *,
    registry: ReferenceDataRegistry | None = None,
) -> list[CandidateFinding]:
    """Rule 6: Merge repeated clinical records across multiple documents into single findings."""
    active = registry or get_reference_data()
    findings: list[CandidateFinding] = []

    # Medication duplicates across distinct documents (e.g. brand vs generic)
    med_groups: dict[str, list[Medication]] = {}
    for med in data.medications:
        canonical, _ = _resolve_med_canonical(med, active)
        key = canonical or _clean(med.drug_name)
        med_groups.setdefault(key, []).append(med)

    for drug_key, meds in sorted(med_groups.items()):
        distinct_docs = {m.document_id for m in meds}
        if len(distinct_docs) < 2 or _is_sequential_dose_titration(meds):
            continue
        ordered = sorted(meds, key=lambda m: (m.start_date or date.min, m.id))
        raw_names = sorted({m.drug_name for m in ordered})
        drug_rec = active.drugs_by_canonical.get(drug_key)
        ref_source = drug_rec.source if drug_rec is not None else "internal table"
        findings.append(
            CandidateFinding(
                finding_type=FindingType.DUPLICATE,
                severity="high",
                confidence=0.96,
                explanation=_with_source(
                    f"Possible duplicate medication across {len(distinct_docs)} documents: "
                    f"{', '.join(raw_names)} (normalized: {drug_key}). Merged {len(ordered)} "
                    f"occurrences for clinician review.",
                    ref_source,
                ),
                evidence=tuple(
                    EvidenceSpec(
                        document_id=m.document_id,
                        record_type="medication",
                        record_id=m.id,
                        excerpt=_med_excerpt(m),
                    )
                    for m in ordered
                ),
                rule_key=f"dup_med:{drug_key}",
                reference_source=ref_source,
            )
        )

    # Identical lab result repeated across distinct documents
    lab_groups: dict[tuple[str, str, float], list[LabResult]] = {}
    for lab in data.lab_results:
        canonical_test = resolve_canonical_lab_test(lab.test_name, registry=active) or _clean(lab.test_name)
        comp_val, _ = _get_comparable_lab_value(lab, active)
        lab_groups.setdefault((canonical_test, lab.result_date.isoformat(), round(comp_val, 2)), []).append(lab)

    for (test_key, date_str, val_rounded), labs in sorted(lab_groups.items()):
        distinct_docs = {l.document_id for l in labs}
        if len(distinct_docs) < 2:
            continue
        ordered = sorted(labs, key=lambda l: l.id)
        lab_rec = active.labs_by_canonical.get(test_key)
        ref_source = lab_rec.source if lab_rec is not None else "internal table"
        findings.append(
            CandidateFinding(
                finding_type=FindingType.DUPLICATE,
                severity="low",
                confidence=0.94,
                explanation=_with_source(
                    f"Possible duplicate lab entry across {len(distinct_docs)} documents: "
                    f"{ordered[0].test_name} ({val_rounded:g}) on {date_str}. "
                    f"Merged {len(ordered)} occurrences for clinician review.",
                    ref_source,
                ),
                evidence=tuple(
                    EvidenceSpec(
                        document_id=l.document_id,
                        record_type="lab_result",
                        record_id=l.id,
                        excerpt=_lab_excerpt(l),
                    )
                    for l in ordered
                ),
                rule_key=f"dup_lab:{test_key}:{date_str}:{val_rounded}",
                reference_source=ref_source,
            )
        )

    # Identical diagnosis (same name, status, date) repeated across distinct documents
    diag_groups: dict[tuple[str, str, str], list[Diagnosis]] = {}
    for diag in data.diagnoses:
        diag_groups.setdefault(
            (_clean(diag.name), diag.status.value, diag.recorded_date.isoformat()),
            [],
        ).append(diag)

    for (diag_key, status_val, date_str), diags in sorted(diag_groups.items()):
        distinct_docs = {d.document_id for d in diags}
        if len(distinct_docs) < 2:
            continue
        ordered = sorted(diags, key=lambda d: d.id)
        ref_source = "internal table"
        findings.append(
            CandidateFinding(
                finding_type=FindingType.DUPLICATE,
                severity="low",
                confidence=0.94,
                explanation=_with_source(
                    f"Possible duplicate diagnosis across {len(distinct_docs)} documents: "
                    f"'{ordered[0].name}' ({status_val}, {date_str}). "
                    f"Merged {len(ordered)} occurrences for clinician review.",
                    ref_source,
                ),
                evidence=tuple(
                    EvidenceSpec(
                        document_id=d.document_id,
                        record_type="diagnosis",
                        record_id=d.id,
                        excerpt=_diag_excerpt(d),
                    )
                    for d in ordered
                ),
                rule_key=f"dup_diag:{diag_key}:{status_val}:{date_str}",
                reference_source=ref_source,
            )
        )

    # Identical allergy substance repeated across distinct documents
    allergy_groups: dict[str, list[Allergy]] = {}
    for allergy in data.allergies:
        substance_key, _ = _allergy_classes_for_substance(allergy.substance, active)
        allergy_groups.setdefault(substance_key or _clean(allergy.substance), []).append(allergy)

    for substance_key, allergies in sorted(allergy_groups.items()):
        distinct_docs = {a.document_id for a in allergies}
        if len(distinct_docs) < 2:
            continue
        ordered = sorted(allergies, key=lambda a: a.id)
        ref_source = ", ".join(active.allergies_coverage.sources) or "internal table"
        findings.append(
            CandidateFinding(
                finding_type=FindingType.DUPLICATE,
                severity="low",
                confidence=0.94,
                explanation=_with_source(
                    f"Possible duplicate allergy entry across {len(distinct_docs)} documents: "
                    f"'{ordered[0].substance}'. Merged {len(ordered)} occurrences for clinician review.",
                    ref_source,
                ),
                evidence=tuple(
                    EvidenceSpec(
                        document_id=a.document_id,
                        record_type="allergy",
                        record_id=a.id,
                        excerpt=_allergy_excerpt(a),
                    )
                    for a in ordered
                ),
                rule_key=f"dup_allergy:{substance_key}",
                reference_source=ref_source,
            )
        )

    return findings


def detect_unrecognised_items(
    data: PatientClinicalData,
    *,
    registry: ReferenceDataRegistry | None = None,
) -> list[CandidateFinding]:
    """Rule 7: Flag drugs or lab tests/units absent from reference data instead of ignoring them."""
    active = registry or get_reference_data()
    findings: list[CandidateFinding] = []

    drug_ref_source = ", ".join(active.drugs_coverage.sources) or "internal table"
    for med in sorted(data.medications, key=lambda m: m.id):
        norm = normalize_drug_name(med.drug_name, registry=active)
        if not norm.matched:
            confidence = round(min(0.35, max(0.10, norm.confidence)), 4)
            findings.append(
                CandidateFinding(
                    finding_type=FindingType.UNRECOGNISED_ITEM,
                    severity="low",
                    confidence=confidence,
                    explanation=_with_source(
                        f"Drug '{med.drug_name}' is not recognised - manual review needed "
                        f"(not found in reference drug data). Needs clinician review.",
                        drug_ref_source,
                    ),
                    evidence=(
                        EvidenceSpec(
                            document_id=med.document_id,
                            record_type="medication",
                            record_id=med.id,
                            excerpt=_med_excerpt(med),
                        ),
                    ),
                    rule_key=f"unrecognised_drug:{med.id}",
                    reference_source=drug_ref_source,
                )
            )

    lab_ref_source = ", ".join(active.labs_coverage.sources) or "internal table"
    for lab in sorted(data.lab_results, key=lambda l: l.id):
        norm = normalize_lab_result(lab.test_name, lab.value, lab.unit, registry=active)
        if not norm.matched:
            confidence = round(min(0.35, max(0.10, norm.confidence)), 4)
            reason = norm.reason or "not found in reference lab data"
            src = norm.source or lab_ref_source
            findings.append(
                CandidateFinding(
                    finding_type=FindingType.UNRECOGNISED_ITEM,
                    severity="low",
                    confidence=confidence,
                    explanation=_with_source(
                        f"Lab test '{lab.test_name}' ({lab.value:g} {lab.unit}) is not recognised - "
                        f"manual review needed ({reason}). Needs clinician review.",
                        src,
                    ),
                    evidence=(
                        EvidenceSpec(
                            document_id=lab.document_id,
                            record_type="lab_result",
                            record_id=lab.id,
                            excerpt=_lab_excerpt(lab),
                        ),
                    ),
                    rule_key=f"unrecognised_lab:{lab.id}",
                    reference_source=src,
                )
            )

    return findings


def _load_patient_clinical_data(db: Session, patient_id: str) -> PatientClinicalData:
    meds = tuple(
        db.scalars(
            select(Medication).where(Medication.patient_id == patient_id).order_by(Medication.id.asc())
        ).all()
    )
    labs = tuple(
        db.scalars(
            select(LabResult).where(LabResult.patient_id == patient_id).order_by(LabResult.id.asc())
        ).all()
    )
    diags = tuple(
        db.scalars(
            select(Diagnosis).where(Diagnosis.patient_id == patient_id).order_by(Diagnosis.id.asc())
        ).all()
    )
    allergies = tuple(
        db.scalars(
            select(Allergy).where(Allergy.patient_id == patient_id).order_by(Allergy.id.asc())
        ).all()
    )
    return PatientClinicalData(
        patient_id=patient_id,
        medications=meds,
        lab_results=labs,
        diagnoses=diags,
        allergies=allergies,
    )


def evaluate_patient_rules(
    data: PatientClinicalData,
    *,
    registry: ReferenceDataRegistry | None = None,
) -> list[CandidateFinding]:
    """Run all deterministic conflict-detection rules on a patient's clinical data."""
    active = registry or get_reference_data()
    candidates: list[CandidateFinding] = []
    candidates.extend(detect_allergy_conflicts(data, registry=active))
    candidates.extend(detect_drug_interactions(data, registry=active))
    candidates.extend(detect_contradictory_diagnoses(data))
    candidates.extend(detect_abnormal_labs(data, registry=active))
    candidates.extend(detect_missing_info(data, registry=active))
    candidates.extend(detect_duplicates(data, registry=active))
    candidates.extend(detect_unrecognised_items(data, registry=active))

    deduped: dict[str, CandidateFinding] = {}
    for cand in candidates:
        deduped.setdefault(cand.rule_key, cand)
    return list(deduped.values())


def _finding_fingerprint(
    finding_type: FindingType,
    severity: str,
    confidence: float,
    explanation: str,
    reference_source: str,
    evidence: list[tuple[str, str, int, str]],
) -> tuple[Any, ...]:
    return (
        finding_type.value,
        severity,
        round(float(confidence), 4),
        explanation,
        reference_source,
        tuple(sorted(evidence)),
    )


def _apply_provenance_excerpts(
    db: Session,
    patient_id: str,
    candidates: list[CandidateFinding],
) -> list[CandidateFinding]:
    """Substitute persisted verbatim source_excerpts into CandidateFinding evidence when present."""
    rows = list(
        db.scalars(
            select(RecordProvenance)
            .join(MedicalDocument, RecordProvenance.document_id == MedicalDocument.document_id)
            .where(MedicalDocument.patient_id == patient_id)
        ).all()
    )
    if not rows:
        return candidates

    excerpt_map: dict[tuple[str, int], str] = {
        (row.record_type, row.record_id): row.source_excerpt
        for row in rows
        if row.source_excerpt.strip()
    }
    enriched: list[CandidateFinding] = []
    for cand in candidates:
        new_evidence = tuple(
            EvidenceSpec(
                document_id=ev.document_id,
                record_type=ev.record_type,
                record_id=ev.record_id,
                excerpt=excerpt_map.get((ev.record_type, ev.record_id), ev.excerpt),
            )
            for ev in cand.evidence
        )
        enriched.append(
            CandidateFinding(
                finding_type=cand.finding_type,
                severity=cand.severity,
                confidence=cand.confidence,
                explanation=cand.explanation,
                evidence=new_evidence,
                rule_key=cand.rule_key,
                reference_source=cand.reference_source,
            )
        )
    return enriched


def analyze_patient(
    db: Session,
    patient_id: str,
    *,
    commit: bool = True,
    registry: ReferenceDataRegistry | None = None,
) -> PatientAnalysisResult:
    """Normalize clinical records and run conflict detection idempotently for one patient."""
    active = registry or get_reference_data()
    norm_summary = normalize_all_records(
        db,
        patient_id=patient_id,
        overwrite=True,
        commit=False,
        registry=active,
    )
    data = _load_patient_clinical_data(db, patient_id)
    candidates = _apply_provenance_excerpts(
        db,
        patient_id,
        evaluate_patient_rules(data, registry=active),
    )

    existing_findings = list(
        db.scalars(
            select(Finding)
            .options(selectinload(Finding.evidence))
            .where(Finding.patient_id == patient_id)
            .order_by(Finding.id.asc())
        ).all()
    )

    existing_fps = [
        _finding_fingerprint(
            f.finding_type,
            f.severity,
            f.confidence,
            f.explanation,
            f.reference_source,
            [(ev.document_id, ev.record_type, ev.record_id, ev.excerpt) for ev in f.evidence],
        )
        for f in existing_findings
    ]
    candidate_fps = [
        _finding_fingerprint(
            c.finding_type,
            c.severity,
            c.confidence,
            c.explanation,
            c.reference_source,
            [(ev.document_id, ev.record_type, ev.record_id, ev.excerpt) for ev in c.evidence],
        )
        for c in candidates
    ]

    if existing_fps == candidate_fps:
        if commit:
            db.commit()
        else:
            db.flush()
        return PatientAnalysisResult(
            patient_id=patient_id,
            findings_count=len(existing_findings),
            findings_created=0,
            findings_removed=0,
            normalization=norm_summary,
            findings=tuple(existing_findings),
        )

    removed_count = len(existing_findings)
    if existing_findings:
        db.execute(delete(Finding).where(Finding.patient_id == patient_id))
        db.flush()

    for cand in candidates:
        finding = Finding(
            patient_id=patient_id,
            finding_type=cand.finding_type,
            severity=cand.severity,
            confidence=cand.confidence,
            explanation=cand.explanation,
            reference_source=cand.reference_source,
            status="needs_clinician_review",
        )
        db.add(finding)
        db.flush()
        for ev in cand.evidence:
            db.add(
                FindingEvidence(
                    finding_id=finding.id,
                    document_id=ev.document_id,
                    record_type=ev.record_type,
                    record_id=ev.record_id,
                    excerpt=ev.excerpt,
                )
            )

    db.flush()
    if commit:
        db.commit()

    persisted = list(
        db.scalars(
            select(Finding)
            .options(selectinload(Finding.evidence))
            .where(Finding.patient_id == patient_id)
            .order_by(Finding.id.asc())
        ).all()
    )
    return PatientAnalysisResult(
        patient_id=patient_id,
        findings_count=len(persisted),
        findings_created=len(persisted),
        findings_removed=removed_count,
        normalization=norm_summary,
        findings=tuple(persisted),
    )


def analyze_all_patients(
    db: Session,
    *,
    commit: bool = True,
    registry: ReferenceDataRegistry | None = None,
) -> AnalyzeAllResult:
    """Run normalization and conflict detection idempotently across all patients."""
    active = registry or get_reference_data()
    patient_ids = list(db.scalars(select(Patient.patient_id).order_by(Patient.id.asc())).all())
    results: list[PatientAnalysisResult] = []
    for pid in patient_ids:
        results.append(analyze_patient(db, pid, commit=False, registry=active))

    if commit:
        db.commit()
    else:
        db.flush()

    return AnalyzeAllResult(
        patients_analyzed=len(results),
        total_findings=sum(r.findings_count for r in results),
        total_created=sum(r.findings_created for r in results),
        total_removed=sum(r.findings_removed for r in results),
        patient_results=tuple(results),
    )
