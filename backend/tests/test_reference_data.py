"""Tests for reference-data loader, raw importers, finding sources, unrecognised items, and coverage."""

from datetime import date
import logging
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.orm import Session

from app.data.import_allergies import import_allergies_from_raw
from app.data.import_drugs import import_drugs_from_raw
from app.data.import_interactions import import_interactions_from_raw
from app.data.import_labs import import_labs_from_raw
from app.database.models import DocumentType, FindingType, LabResult, MedicalDocument, Medication, Patient
from app.services.conflict_engine import analyze_patient
from app.services.normalization import normalize_drug_name, normalize_lab_result
from app.services.reference_data import build_reference_data_registry


def test_missing_reference_files_fall_back_with_clear_warnings(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Missing JSON files log clear warnings, fall back to internal tables, and report honestly."""
    with caplog.at_level(logging.WARNING):
        registry = build_reference_data_registry(tmp_path)

    cov = registry.get_coverage()
    assert cov.drugs.using_fallback is True
    assert cov.interactions.using_fallback is True
    assert cov.allergy_cross_reactivity.using_fallback is True
    assert cov.labs.using_fallback is True
    assert cov.all_sources == ("internal table",)
    assert len(cov.warnings) == 4
    assert any("falling back to internal table" in rec.message for rec in caplog.records)

    # Indian brand fallback check
    indian_brand = normalize_drug_name("Dolo-650", registry=registry)
    assert indian_brand.matched is True
    assert indian_brand.canonical_name == "acetaminophen"


def test_importers_convert_raw_files_and_power_engine_sources(
    tmp_path: Path,
    db_session: Session,
) -> None:
    """Importer scripts convert raw CSVs into clean JSONs loaded with real source attribution."""
    raw_dir = tmp_path / "raw"
    out_dir = tmp_path / "cleaned"
    raw_dir.mkdir(parents=True)

    drugs_csv = raw_dir / "drugs_raw.csv"
    drugs_csv.write_text(
        "drug_id,canonical_name,generic_names,brand_names,indian_brands,misspellings,rxnorm_id,drug_classes,renally_cleared,source\n"
        "RXNORM:11289,warfarin,warfarin|warfarin sodium,coumadin,warf,warfrin,11289,,false,RxNorm\n"
        "RXNORM:5640,ibuprofen,ibuprofen,advil|motrin,combiflam,ibuprofin,5640,nsaid_family,false,RxNorm\n",
        encoding="utf-8",
    )
    indian_csv = raw_dir / "indian_brands.csv"
    indian_csv.write_text(
        "brand_name,generic_name\n"
        "Brufen India,ibuprofen\n",
        encoding="utf-8",
    )
    drug_master_json = import_drugs_from_raw(
        drugs_csv,
        indian_brands_path=indian_csv,
        output_path=out_dir / "drug_master.json",
        source="RxNorm",
    )

    ddinter_csv = raw_dir / "ddinter_interactions.csv"
    ddinter_csv.write_text(
        "DDInterID_A,Drug_A,DDInterID_B,Drug_B,Level,Description\n"
        "DDInter1950,Warfarin,DDInter915,Ibuprofen,Major,Major bleeding risk when combining warfarin and ibuprofen.\n",
        encoding="utf-8",
    )
    import_interactions_from_raw(
        ddinter_csv,
        drug_master_path=drug_master_json,
        output_path=out_dir / "interactions.json",
        source="DDInter",
    )

    allergies_csv = raw_dir / "allergy_cross_reactivity_raw.csv"
    allergies_csv.write_text(
        "class_id,display_name,allergen_keywords,member_drugs,cross_reactive_classes,source\n"
        "nsaid_family,NSAIDs,nsaid|aspirin,ibuprofen,[] ,RxClass\n",
        encoding="utf-8",
    )
    import_allergies_from_raw(
        allergies_csv,
        output_path=out_dir / "allergy_cross_reactivity.json",
        source="RxClass",
    )

    labs_csv = raw_dir / "lab_references_raw.csv"
    labs_csv.write_text(
        "canonical_test_name,aliases,standard_unit,unit,factor,offset,normal_low,normal_high,decimals,source\n"
        "glucose,glucose|fasting glucose,mmol/L,mmol/L,1.0,0.0,3.9,5.5,2,LOINC / UCUM\n"
        "glucose,glucose|fasting glucose,mmol/L,mg/dL,0.0554994,0.0,3.9,5.5,2,LOINC / UCUM\n",
        encoding="utf-8",
    )
    import_labs_from_raw(
        labs_csv,
        output_path=out_dir / "lab_references.json",
        source="LOINC / UCUM",
    )

    registry = build_reference_data_registry(out_dir)
    cov = registry.get_coverage()
    assert cov.drugs.using_fallback is False
    assert cov.drugs.count == 2
    assert cov.drugs.sources == ("RxNorm",)
    assert cov.interactions.using_fallback is False
    assert cov.interactions.count == 1
    assert cov.interactions.sources == ("DDInter",)
    assert cov.allergy_cross_reactivity.sources == ("RxClass",)
    assert cov.labs.sources == ("LOINC / UCUM",)
    assert cov.warnings == ()

    # Verify imported Indian brand and LOINC conversion
    assert normalize_drug_name("Brufen India", registry=registry).canonical_name == "ibuprofen"
    lab_norm = normalize_lab_result("Fasting Glucose", 108.0, "mg/dL", registry=registry)
    assert lab_norm.matched is True
    assert lab_norm.normalized_value == pytest.approx(5.99, abs=0.01)
    assert lab_norm.source == "LOINC / UCUM"

    # Verify conflict engine stores DDInter reference_source and shows it in explanation
    patient = Patient(
        patient_id="PAT-REF-001",
        full_name="Synthetic Ref Test",
        date_of_birth=date(1975, 1, 1),
        gender="Male",
    )
    doc = MedicalDocument(
        document_id="DOC-REF-001",
        patient_id="PAT-REF-001",
        document_type=DocumentType.PRESCRIPTION,
        original_filename="ref_test.txt",
    )
    db_session.add_all([patient, doc])
    db_session.flush()
    db_session.add_all(
        [
            Medication(
                patient_id="PAT-REF-001",
                document_id="DOC-REF-001",
                drug_name="Coumadin",
                normalized_name=None,
                dose_value=5.0,
                dose_unit="mg",
                frequency="daily",
                start_date=date(2026, 1, 1),
                prescriber="Dr. Test",
            ),
            Medication(
                patient_id="PAT-REF-001",
                document_id="DOC-REF-001",
                drug_name="Brufen India",
                normalized_name=None,
                dose_value=400.0,
                dose_unit="mg",
                frequency="PRN",
                start_date=date(2026, 1, 2),
                prescriber="Dr. Test",
            ),
        ]
    )
    db_session.commit()

    result = analyze_patient(db_session, "PAT-REF-001", registry=registry)
    ddi = next(f for f in result.findings if f.finding_type == FindingType.DRUG_INTERACTION)
    assert ddi.reference_source == "DDInter"
    assert "[Source: DDInter]" in ddi.explanation


def test_importers_reject_missing_raw_files(tmp_path: Path) -> None:
    """Importers raise FileNotFoundError instead of fabricating data when raw files are absent."""
    missing = tmp_path / "missing.csv"
    with pytest.raises(FileNotFoundError):
        import_drugs_from_raw(missing, output_path=tmp_path / "d.json")
    with pytest.raises(FileNotFoundError):
        import_interactions_from_raw(missing, output_path=tmp_path / "i.json")
    with pytest.raises(FileNotFoundError):
        import_allergies_from_raw(missing, output_path=tmp_path / "a.json")
    with pytest.raises(FileNotFoundError):
        import_labs_from_raw(missing, output_path=tmp_path / "l.json")


def test_unrecognised_drug_and_lab_create_low_confidence_findings(
    client: TestClient,
) -> None:
    """Unknown drug names or lab tests/units produce low-confidence UNRECOGNISED_ITEM findings."""
    ingest_resp = client.post(
        "/api/v1/patients/PAT-SYNTH-008/documents",
        json={
            "document_type": "clinical_record",
            "document_date": "2026-02-22",
            "document_text": (
                "Rx: NovelExperimentalMab99 100 mg once daily by Dr. Reed\n"
                "Lab: MysteryBiomarker: 42.0 bogusun/L on 2026-02-22\n"
            ),
        },
    )
    assert ingest_resp.status_code == 201
    findings = ingest_resp.json()["findings"]
    unrec = [f for f in findings if f["finding_type"] == FindingType.UNRECOGNISED_ITEM.value]
    assert len(unrec) == 2

    for item in unrec:
        assert item["severity"] == "low"
        assert item["confidence"] <= 0.35
        assert item["status"] == "needs_clinician_review"
        assert "not recognised - manual review needed" in item["explanation"].lower()
        assert item["reference_source"]
        assert f"[Source: {item['reference_source']}]" in item["explanation"]
        assert len(item["evidence"]) == 1


def test_reference_coverage_endpoint_reports_honest_counts_and_sources(client: TestClient) -> None:
    """GET /api/v1/reference/coverage reports counts, sources, and fallback status honestly."""
    resp = client.get("/api/v1/reference/coverage")
    assert resp.status_code == 200
    payload = resp.json()

    assert payload["drugs"]["count"] >= 40
    assert payload["interactions"]["count"] >= 20
    assert payload["allergy_cross_reactivity"]["count"] >= 5
    assert payload["labs"]["count"] >= 20
    assert "internal table" in payload["all_sources"]
    # Missing cleaned JSON files (drug_master, allergy_cross_reactivity, lab_references) report fallback honestly
    assert payload["drugs"]["using_fallback"] is True
    assert len(payload["warnings"]) >= 1
