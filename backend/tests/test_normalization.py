"""Unit and database integration tests for Phase 1 normalization services."""

from datetime import date
import math

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import DocumentType, LabResult, MedicalDocument, Medication, Patient
from app.database.seed import seed_database
from app.services.normalization import (
    convert_lab_value,
    get_supported_canonical_drugs,
    normalize_all_records,
    normalize_drug_name,
    normalize_lab_result,
    resolve_canonical_lab_test,
)


def test_dictionary_has_at_least_40_drugs_and_all_seed_drugs() -> None:
    """Normalization dictionary covers >= 40 canonical drugs including all seed drugs."""
    canonical_drugs = set(get_supported_canonical_drugs())
    assert len(canonical_drugs) >= 40

    seed_drugs = {
        "amoxicillin",
        "warfarin",
        "ibuprofen",
        "atorvastatin",
        "metformin",
        "lisinopril",
        "levothyroxine",
        "omeprazole",
        "amlodipine",
        "metoprolol",
        "penicillin",
    }
    assert seed_drugs.issubset(canonical_drugs)


@pytest.mark.parametrize(
    ("raw_name", "expected_canonical", "min_confidence"),
    [
        ("Atorvastatin", "atorvastatin", 0.99),
        ("Lipitor", "atorvastatin", 0.95),
        ("lipitor 20 mg", "atorvastatin", 0.90),
        ("Coumadin", "warfarin", 0.95),
        ("Advil", "ibuprofen", 0.95),
        ("Motrin", "ibuprofen", 0.95),
        ("Glucophage", "metformin", 0.95),
        ("Metformin HCl", "metformin", 0.95),
        ("Synthroid", "levothyroxine", 0.95),
        ("Prilosec", "omeprazole", 0.95),
        ("Norvasc", "amlodipine", 0.95),
        ("Toprol XL", "metoprolol", 0.95),
        ("Prinivil", "lisinopril", 0.95),
        ("Amoxil", "amoxicillin", 0.95),
        ("Tylenol", "acetaminophen", 0.95),
        ("Paracetamol", "acetaminophen", 0.95),
        ("Lasix", "furosemide", 0.95),
        ("Eliquis", "apixaban", 0.95),
        ("Bactrim", "trimethoprim-sulfamethoxazole", 0.95),
    ],
)
def test_normalize_drug_name_exact_and_brand_aliases(
    raw_name: str,
    expected_canonical: str,
    min_confidence: float,
) -> None:
    """Exact generics, brand names, and salt/dose variants map deterministically."""
    result = normalize_drug_name(raw_name)
    assert result.matched is True
    assert result.canonical_name == expected_canonical
    assert result.confidence >= min_confidence


@pytest.mark.parametrize(
    ("raw_typo", "expected_canonical"),
    [
        # Dictionary misspelling entries
        ("amoxicilin", "amoxicillin"),
        ("atorvastin", "atorvastatin"),
        ("ibuprofin", "ibuprofen"),
        ("metfromin", "metformin"),
        ("warfrin", "warfarin"),
        # Unlisted typos handled via rapidfuzz fuzzy matching
        ("amoxcillin", "amoxicillin"),
        ("atorvastatn", "atorvastatin"),
        ("lisinpril", "lisinopril"),
        ("levothyroxne", "levothyroxine"),
        ("metoprolole", "metoprolol"),
        ("gabapentn", "gabapentin"),
    ],
)
def test_normalize_drug_name_misspellings_and_fuzzy_matching(
    raw_typo: str,
    expected_canonical: str,
) -> None:
    """Common misspellings resolve via curated aliases or rapidfuzz above threshold."""
    result = normalize_drug_name(raw_typo)
    assert result.matched is True
    assert result.canonical_name == expected_canonical
    assert 0.70 <= result.confidence <= 0.98


@pytest.mark.parametrize(
    "unknown_input",
    [
        "",
        "   ",
        "xy",
        "UnknownBiologic-999",
        "InvestigationalCompoundAlpha",
        "Placebo Capsule",
        "ZzzNotADrug",
    ],
)
def test_normalize_drug_name_unknown_returns_low_confidence_without_guessing(
    unknown_input: str,
) -> None:
    """Unknown or too-short drug names are never guessed and get low confidence."""
    result = normalize_drug_name(unknown_input)
    assert result.matched is False
    assert result.canonical_name is None
    assert result.match_method == "unknown"
    assert result.confidence <= 0.35


def test_fuzzy_matching_does_not_conflate_distinct_drugs() -> None:
    """Distinct drugs in different or related classes must not cross-match."""
    # Even if a completely novel drug resembles another slightly, it must not match below threshold
    assert normalize_drug_name("penicillin").canonical_name == "penicillin"
    assert normalize_drug_name("amoxicillin").canonical_name == "amoxicillin"
    assert normalize_drug_name("atenolol").canonical_name == "atenolol"
    assert normalize_drug_name("metoprolol").canonical_name == "metoprolol"
    # High threshold blocks loose matches
    strict = normalize_drug_name("penicilamine", fuzzy_threshold=95.0)
    assert strict.matched is False
    assert strict.canonical_name is None


def test_lab_unit_normalization_standard_units() -> None:
    """Glucose, creatinine, hemoglobin, lipids, HbA1c, and electrolytes normalize cleanly."""
    # Glucose mg/dL <-> mmol/L (standard: mmol/L)
    glu_mg = normalize_lab_result("Fasting Glucose", 108.0, "mg/dL")
    assert glu_mg.matched is True
    assert glu_mg.canonical_test_name == "glucose"
    assert glu_mg.normalized_unit == "mmol/L"
    assert glu_mg.normalized_value == pytest.approx(5.99, abs=0.01)
    assert glu_mg.confidence == 1.0

    glu_mmol = normalize_lab_result("Glucose", 6.2, "mmol/L")
    assert glu_mmol.matched is True
    assert glu_mmol.normalized_value == 6.2
    assert glu_mmol.normalized_unit == "mmol/L"

    # Bidirectional glucose conversion
    assert convert_lab_value("glucose", 6.0, "mmol/L", "mg/dL") == pytest.approx(108.11, abs=0.1)
    assert convert_lab_value("glucose", 108.0, "mg/dL", "mmol/L") == pytest.approx(5.99, abs=0.01)

    # Creatinine mg/dL <-> umol/L (standard: mg/dL), including unicode micro sign
    cr_umol = normalize_lab_result("Serum Creatinine", 88.4, "umol/L")
    assert cr_umol.matched is True
    assert cr_umol.normalized_unit == "mg/dL"
    assert cr_umol.normalized_value == pytest.approx(1.0, abs=0.01)

    cr_unicode = normalize_lab_result("Creatinine", 176.8, "µmol/L")
    assert cr_unicode.matched is True
    assert cr_unicode.normalized_value == pytest.approx(2.0, abs=0.01)
    assert convert_lab_value("creatinine", 2.0, "mg/dL", "umol/L") == pytest.approx(176.8, abs=0.1)

    # Hemoglobin g/dL <-> g/L (standard: g/dL)
    hb_gl = normalize_lab_result("Hemoglobin", 146.0, "g/L")
    assert hb_gl.matched is True
    assert hb_gl.normalized_unit == "g/dL"
    assert hb_gl.normalized_value == 14.6
    assert convert_lab_value("Hgb", 14.6, "g/dL", "g/L") == 146.0

    # LDL Cholesterol (standard: mmol/L)
    ldl = normalize_lab_result("LDL Cholesterol", 92.0, "mg/dL")
    assert ldl.matched is True
    assert ldl.normalized_unit == "mmol/L"
    assert ldl.normalized_value == pytest.approx(2.38, abs=0.01)

    # HbA1c IFCC mmol/mol -> % (48 mmol/mol ~= 6.54%)
    a1c = normalize_lab_result("HbA1c", 48.0, "mmol/mol")
    assert a1c.matched is True
    assert a1c.normalized_unit == "%"
    assert a1c.normalized_value == pytest.approx(6.54, abs=0.02)

    # Electrolytes mEq/L <-> mmol/L
    k = normalize_lab_result("Potassium", 4.3, "mEq / L")
    assert k.matched is True
    assert k.normalized_unit == "mmol/L"
    assert k.normalized_value == 4.3


def test_lab_unit_normalization_edge_cases() -> None:
    """Unknown tests, ambiguous units, empty strings, and invalid numbers are not guessed."""
    assert resolve_canonical_lab_test("Nonexistent Biomarker") is None

    unk_test = normalize_lab_result("Mystery Marker", 42.0, "mg/dL")
    assert unk_test.matched is False
    assert unk_test.normalized_value is None
    assert unk_test.normalized_unit is None
    assert unk_test.confidence <= 0.3

    ambig_unit = normalize_lab_result("Glucose", 100.0, "units")
    assert ambig_unit.matched is False
    assert ambig_unit.normalized_value is None
    assert ambig_unit.normalized_unit is None
    assert ambig_unit.confidence <= 0.3

    empty_unit = normalize_lab_result("Glucose", 100.0, "  ")
    assert empty_unit.matched is False
    assert empty_unit.normalized_value is None
    assert empty_unit.confidence <= 0.2

    neg_val = normalize_lab_result("Glucose", -5.0, "mg/dL")
    assert neg_val.matched is False
    assert neg_val.normalized_value is None

    nan_val = normalize_lab_result("Glucose", math.nan, "mg/dL")
    assert nan_val.matched is False
    assert nan_val.normalized_value is None

    assert convert_lab_value("Glucose", 100.0, "mg/dL", "bogus_unit") is None


def test_normalize_all_records_updates_medications_and_labs(db_session: Session) -> None:
    """Batch DB normalization populates normalized fields for existing rows and keeps unknowns null."""
    seed_database(db_session, ground_truth_path=None)

    # Clear normalized fields on two seeded rows and add unnormalized edge-case rows
    patient = db_session.scalar(select(Patient).where(Patient.patient_id == "PAT-SYNTH-001"))
    assert patient is not None
    doc = db_session.scalar(
        select(MedicalDocument).where(MedicalDocument.patient_id == "PAT-SYNTH-001")
    )
    assert doc is not None

    lipitor_med = db_session.scalar(select(Medication).where(Medication.drug_name == "Lipitor"))
    assert lipitor_med is not None
    lipitor_med.normalized_name = None

    med_typo = Medication(
        patient_id="PAT-SYNTH-001",
        document_id=doc.document_id,
        drug_name="Glucophage",
        normalized_name=None,
        dose_value=500.0,
        dose_unit="mg",
        frequency="twice daily",
        start_date=date(2026, 2, 1),
        prescriber="Dr. Test",
    )
    med_unknown = Medication(
        patient_id="PAT-SYNTH-001",
        document_id=doc.document_id,
        drug_name="UnknownExperimentalX99",
        normalized_name="should_clear",
        dose_value=10.0,
        dose_unit="mg",
        frequency="daily",
        start_date=date(2026, 2, 1),
        prescriber="Dr. Test",
    )
    lab_creatinine_umol = LabResult(
        patient_id="PAT-SYNTH-001",
        document_id=doc.document_id,
        test_name="Serum Creatinine",
        value=176.8,
        unit="umol/L",
        normalized_value=None,
        normalized_unit=None,
        reference_low=53.0,
        reference_high=106.0,
        result_date=date(2026, 2, 1),
    )
    lab_unknown_unit = LabResult(
        patient_id="PAT-SYNTH-001",
        document_id=doc.document_id,
        test_name="Glucose",
        value=95.0,
        unit="ambiguous_units",
        normalized_value=None,
        normalized_unit=None,
        result_date=date(2026, 2, 1),
    )
    db_session.add_all([med_typo, med_unknown, lab_creatinine_umol, lab_unknown_unit])
    db_session.commit()

    summary = normalize_all_records(db_session)
    assert summary.medications_processed >= 21
    assert summary.medications_unknown == 1
    assert summary.labs_unknown == 1
    assert summary.medications_updated >= 3
    assert summary.labs_updated >= 1

    db_session.refresh(lipitor_med)
    db_session.refresh(med_typo)
    db_session.refresh(med_unknown)
    db_session.refresh(lab_creatinine_umol)
    db_session.refresh(lab_unknown_unit)

    assert lipitor_med.normalized_name == "atorvastatin"
    assert med_typo.normalized_name == "metformin"
    assert med_unknown.normalized_name is None
    assert lab_creatinine_umol.normalized_value == pytest.approx(2.0, abs=0.01)
    assert lab_creatinine_umol.normalized_unit == "mg/dL"
    assert lab_unknown_unit.normalized_value is None
    assert lab_unknown_unit.normalized_unit is None
