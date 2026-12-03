"""Deterministic drug name and laboratory unit normalization services."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import math
import re

from rapidfuzz import fuzz, process
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database.models import LabResult, Medication

DEFAULT_DRUG_FUZZY_THRESHOLD = 84.0
MIN_FUZZY_QUERY_LENGTH = 4


@dataclass(frozen=True)
class DrugSpec:
    """Canonical drug definition with known brands/synonyms and misspellings."""

    canonical_name: str
    aliases: tuple[str, ...] = ()
    misspellings: tuple[str, ...] = ()


@dataclass(frozen=True)
class DrugNormalizationResult:
    """Outcome of normalizing a raw medication or substance name."""

    raw_name: str
    canonical_name: str | None
    confidence: float
    matched: bool
    match_method: str
    matched_alias: str | None = None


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


# Curated dictionary covering >= 50 common clinical drugs (including all seed drugs),
# their brand names, salt/synonym forms, and frequent clinical misspellings.
_DRUG_SPECS: tuple[DrugSpec, ...] = (
    # Seed data drugs (explicitly guaranteed)
    DrugSpec(
        "amoxicillin",
        aliases=("amoxil", "moxatag", "amoxicillin trihydrate"),
        misspellings=("amoxicilin", "amoxycillin", "amoxacillin", "amoxicilln"),
    ),
    DrugSpec(
        "warfarin",
        aliases=("coumadin", "jantoven", "warfarin sodium"),
        misspellings=("warfrin", "warferin", "warfirin"),
    ),
    DrugSpec(
        "ibuprofen",
        aliases=("advil", "motrin", "nurofen", "brufen"),
        misspellings=("ibuprophen", "ibuprufen", "ibuprofin", "ibprofen"),
    ),
    DrugSpec(
        "atorvastatin",
        aliases=("lipitor", "atorvastatin calcium"),
        misspellings=("atorvastin", "atorvastatine", "atrovastatin", "lipator"),
    ),
    DrugSpec(
        "metformin",
        aliases=("glucophage", "fortamet", "glumetza", "metformin hcl", "metformin hydrochloride"),
        misspellings=("metformine", "metfromin", "metfomin"),
    ),
    DrugSpec(
        "lisinopril",
        aliases=("prinivil", "zestril"),
        misspellings=("lysinopril", "lisinopryl", "lisonopril"),
    ),
    DrugSpec(
        "levothyroxine",
        aliases=("synthroid", "levoxyl", "tirosint", "l-thyroxine", "levothyroxine sodium"),
        misspellings=("levothyroxin", "levothryoxine", "synthriod"),
    ),
    DrugSpec(
        "omeprazole",
        aliases=("prilosec", "losec"),
        misspellings=("omeprazol", "omperazole", "omeprozole"),
    ),
    DrugSpec(
        "amlodipine",
        aliases=("norvasc", "amlodipine besylate"),
        misspellings=("amlodepine", "amlodopine", "amlodipin"),
    ),
    DrugSpec(
        "metoprolol",
        aliases=("lopressor", "toprol", "toprol xl", "metoprolol succinate", "metoprolol tartrate"),
        misspellings=("metaprolol", "metoprol", "metroprolol"),
    ),
    # Beta-lactams and other common antibiotics
    DrugSpec(
        "penicillin",
        aliases=("penicillin v", "penicillin g", "pen-vk", "penicillin vk"),
        misspellings=("penicilin", "pencillin", "penecillin"),
    ),
    DrugSpec(
        "ampicillin",
        aliases=("principen", "ampicillin sodium"),
        misspellings=("ampicilin", "ampicllin"),
    ),
    DrugSpec(
        "amoxicillin-clavulanate",
        aliases=("augmentin", "co-amoxiclav", "amoxicillin clavulanate"),
        misspellings=("amoxicilin-clavulanate", "augmenten"),
    ),
    DrugSpec(
        "cephalexin",
        aliases=("keflex", "cefalexin"),
        misspellings=("cephalexine", "cefalexine"),
    ),
    DrugSpec(
        "ceftriaxone",
        aliases=("rocephin", "ceftriaxone sodium"),
        misspellings=("ceftriaxon", "ceftriaxone"),
    ),
    DrugSpec(
        "azithromycin",
        aliases=("zithromax", "z-pak", "zpak"),
        misspellings=("azithromycine", "azythromycin", "azithromyicn"),
    ),
    DrugSpec(
        "ciprofloxacin",
        aliases=("cipro", "ciprofloxacin hcl"),
        misspellings=("ciprofloxacine", "ciprofloxcin", "ciproflaxin"),
    ),
    DrugSpec(
        "levofloxacin",
        aliases=("levaquin",),
        misspellings=("levofloxacine", "levaqiun"),
    ),
    DrugSpec(
        "doxycycline",
        aliases=("vibramycin", "doryx", "doxycycline hyclate"),
        misspellings=("doxycyclin", "doxicycline"),
    ),
    DrugSpec(
        "trimethoprim-sulfamethoxazole",
        aliases=("bactrim", "septra", "tmp-smx", "co-trimoxazole", "sulfamethoxazole-trimethoprim"),
        misspellings=("bactrum", "trimethoprim sulfamethoxazol"),
    ),
    DrugSpec(
        "clindamycin",
        aliases=("cleocin",),
        misspellings=("clindamycine", "clindamyicn"),
    ),
    DrugSpec(
        "vancomycin",
        aliases=("vancocin",),
        misspellings=("vancomycine", "vancomicin"),
    ),
    DrugSpec(
        "metronidazole",
        aliases=("flagyl",),
        misspellings=("metronidazol", "metronidizole"),
    ),
    # Cardiovascular, anticoagulants, and lipids
    DrugSpec(
        "rosuvastatin",
        aliases=("crestor", "rosuvastatin calcium"),
        misspellings=("rosuvastin", "rosuvastatine"),
    ),
    DrugSpec(
        "simvastatin",
        aliases=("zocor",),
        misspellings=("simvastin", "simvastatine"),
    ),
    DrugSpec(
        "pravastatin",
        aliases=("pravachol",),
        misspellings=("pravastin",),
    ),
    DrugSpec(
        "enalapril",
        aliases=("vasotec", "enalapril maleate"),
        misspellings=("enalapril", "enalapryl"),
    ),
    DrugSpec(
        "losartan",
        aliases=("cozaar", "losartan potassium"),
        misspellings=("losarten", "losartin"),
    ),
    DrugSpec(
        "valsartan",
        aliases=("diovan",),
        misspellings=("valsarten", "valsartin"),
    ),
    DrugSpec(
        "atenolol",
        aliases=("tenormin",),
        misspellings=("atenalol", "atenalol"),
    ),
    DrugSpec(
        "carvedilol",
        aliases=("coreg",),
        misspellings=("carvidilol", "carvedalol"),
    ),
    DrugSpec(
        "furosemide",
        aliases=("lasix", "frusemide"),
        misspellings=("furosimide", "furosemid"),
    ),
    DrugSpec(
        "hydrochlorothiazide",
        aliases=("microzide", "hctz"),
        misspellings=("hydrochlorthiazide", "hydrochlorothiazid"),
    ),
    DrugSpec(
        "spironolactone",
        aliases=("aldactone",),
        misspellings=("spirinolactone", "spironolacton"),
    ),
    DrugSpec(
        "apixaban",
        aliases=("eliquis",),
        misspellings=("apixiban", "apixiban"),
    ),
    DrugSpec(
        "rivaroxaban",
        aliases=("xarelto",),
        misspellings=("rivaroxiban", "rivaroxabn"),
    ),
    DrugSpec(
        "clopidogrel",
        aliases=("plavix", "clopidogrel bisulfate"),
        misspellings=("clopidogril", "clopidogrel"),
    ),
    DrugSpec(
        "aspirin",
        aliases=("bayer", "ecotrin", "asa", "acetylsalicylic acid"),
        misspellings=("asprin", "aspirine", "asiprin"),
    ),
    DrugSpec(
        "digoxin",
        aliases=("lanoxin",),
        misspellings=("digoxine", "digoxn"),
    ),
    DrugSpec(
        "amiodarone",
        aliases=("cordarone", "pacerone"),
        misspellings=("amiodaron", "amioderone"),
    ),
    DrugSpec(
        "nitroglycerin",
        aliases=("nitrostat", "glyceryl trinitrate"),
        misspellings=("nitroglycerine",),
    ),
    # Diabetes and endocrine
    DrugSpec(
        "glipizide",
        aliases=("glucotrol",),
        misspellings=("glipizid", "glipazide"),
    ),
    DrugSpec(
        "glimepiride",
        aliases=("amaryl",),
        misspellings=("glimepirid",),
    ),
    DrugSpec(
        "sitagliptin",
        aliases=("januvia",),
        misspellings=("sitagliptine",),
    ),
    DrugSpec(
        "empagliflozin",
        aliases=("jardiance",),
        misspellings=("empagliflozine",),
    ),
    DrugSpec(
        "insulin glargine",
        aliases=("lantus", "basaglar", "toujeo"),
        misspellings=("insuline glargine",),
    ),
    DrugSpec(
        "insulin lispro",
        aliases=("humalog",),
        misspellings=("insuline lispro",),
    ),
    # GI and analgesics
    DrugSpec(
        "pantoprazole",
        aliases=("protonix", "pantoprazole sodium"),
        misspellings=("pantoprazol", "pantoprozole"),
    ),
    DrugSpec(
        "famotidine",
        aliases=("pepcid",),
        misspellings=("famotidin",),
    ),
    DrugSpec(
        "naproxen",
        aliases=("aleve", "naprosyn", "anaprox", "naproxen sodium"),
        misspellings=("naproxyn", "naproxan"),
    ),
    DrugSpec(
        "acetaminophen",
        aliases=("tylenol", "panadol", "paracetamol", "apap"),
        misspellings=("acetominophen", "acetamenophen", "acetaminophen"),
    ),
    DrugSpec(
        "celecoxib",
        aliases=("celebrex",),
        misspellings=("celecoxibe",),
    ),
    DrugSpec(
        "tramadol",
        aliases=("ultram", "tramadol hcl"),
        misspellings=("tramadol", "tramadol"),
    ),
    DrugSpec(
        "prednisone",
        aliases=("deltasone", "rayos"),
        misspellings=("prednison", "prednisone"),
    ),
    # Respiratory, allergy, CNS
    DrugSpec(
        "albuterol",
        aliases=("proair", "ventolin", "proventil", "salbutamol", "albuterol sulfate"),
        misspellings=("albuterol", "albutrol"),
    ),
    DrugSpec(
        "fluticasone",
        aliases=("flonase", "flovent"),
        misspellings=("fluticason",),
    ),
    DrugSpec(
        "montelukast",
        aliases=("singulair",),
        misspellings=("montelukast", "montelucast"),
    ),
    DrugSpec(
        "cetirizine",
        aliases=("zyrtec",),
        misspellings=("cetrizine", "cetirizine"),
    ),
    DrugSpec(
        "loratadine",
        aliases=("claritin",),
        misspellings=("loratidine",),
    ),
    DrugSpec(
        "sertraline",
        aliases=("zoloft",),
        misspellings=("sertralin", "sertrline"),
    ),
    DrugSpec(
        "fluoxetine",
        aliases=("prozac",),
        misspellings=("fluoxetin", "fluxetine"),
    ),
    DrugSpec(
        "escitalopram",
        aliases=("lexapro",),
        misspellings=("escitaloprame",),
    ),
    DrugSpec(
        "gabapentin",
        aliases=("neurontin",),
        misspellings=("gabapentine", "gabapentin"),
    ),
    DrugSpec(
        "alprazolam",
        aliases=("xanax",),
        misspellings=("alprazolam",),
    ),
    DrugSpec(
        "lithium",
        aliases=("lithobid", "eskalith", "lithium carbonate"),
        misspellings=("lithum",),
    ),
    DrugSpec(
        "potassium chloride",
        aliases=("klor-con", "k-dur", "kcl"),
        misspellings=("potasium chloride",),
    ),
)

_SALT_OR_FORM_SUFFIXES_RE = re.compile(
    r"\b("
    r"\d+(?:\.\d+)?\s*(?:mg|mcg|ug|g|ml|l|iu|units?)|"
    r"tablets?|capsules?|oral|extended[\s-]release|er|xr|sr|"
    r"hcl|hydrochloride|sodium|potassium|calcium|besylate|"
    r"succinate|tartrate|maleate|sulfate|trihydrate|hyclate|bisulfate"
    r")\b",
    re.IGNORECASE,
)


def _clean_text(value: str) -> str:
    """Normalize case, punctuation spacing, and whitespace for lookup."""
    collapsed = re.sub(r"[\s_]+", " ", value.strip().lower())
    return collapsed


def _strip_dosage_and_salts(cleaned: str) -> str:
    """Strip common dosage strengths, dosage forms, and salt descriptors."""
    stripped = _SALT_OR_FORM_SUFFIXES_RE.sub(" ", cleaned)
    stripped = re.sub(r"[\s,;/]+", " ", stripped).strip()
    return stripped


def _build_drug_lookup() -> tuple[dict[str, tuple[str, str]], list[str]]:
    """Build exact alias -> (canonical_name, match_kind) table."""
    lookup: dict[str, tuple[str, str]] = {}
    for spec in _DRUG_SPECS:
        canonical = _clean_text(spec.canonical_name)
        lookup[canonical] = (canonical, "canonical")
        for alias in spec.aliases:
            key = _clean_text(alias)
            if key and key not in lookup:
                lookup[key] = (canonical, "alias")
        for misspelling in spec.misspellings:
            key = _clean_text(misspelling)
            if key and key not in lookup:
                lookup[key] = (canonical, "misspelling")
    return lookup, list(lookup.keys())


_DRUG_LOOKUP, _DRUG_SEARCH_CORPUS = _build_drug_lookup()


def get_supported_canonical_drugs() -> tuple[str, ...]:
    """Return all canonical drug names registered in the normalization dictionary."""
    return tuple(spec.canonical_name for spec in _DRUG_SPECS)


def normalize_drug_name(
    raw_name: str,
    *,
    fuzzy_threshold: float = DEFAULT_DRUG_FUZZY_THRESHOLD,
) -> DrugNormalizationResult:
    """Normalize a raw drug name (brand, generic, or misspelled) to a canonical name.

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

    cleaned = _clean_text(raw_name)
    stripped = _strip_dosage_and_salts(cleaned)

    for candidate in (cleaned, stripped):
        if candidate and candidate in _DRUG_LOOKUP:
            canonical, kind = _DRUG_LOOKUP[candidate]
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
            )

    query = stripped or cleaned
    if len(query) < MIN_FUZZY_QUERY_LENGTH:
        return DrugNormalizationResult(
            raw_name=raw_name,
            canonical_name=None,
            confidence=0.1,
            matched=False,
            match_method="unknown",
        )

    match = process.extractOne(
        query,
        _DRUG_SEARCH_CORPUS,
        scorer=fuzz.ratio,
    )
    if match is not None:
        matched_term, score, _ = match
        if score >= fuzzy_threshold:
            canonical, _ = _DRUG_LOOKUP[matched_term]
            confidence = round(min(0.92, max(0.70, (score / 100.0) * 0.95)), 4)
            return DrugNormalizationResult(
                raw_name=raw_name,
                canonical_name=canonical,
                confidence=confidence,
                matched=True,
                match_method="fuzzy",
                matched_alias=matched_term,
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


@dataclass(frozen=True)
class _LabUnitSpec:
    """Conversion functions to and from a canonical lab test's standard unit."""

    to_standard: Callable[[float], float]
    from_standard: Callable[[float], float]


@dataclass(frozen=True)
class _LabTestSpec:
    """Standard unit and supported unit conversions for a canonical lab test."""

    canonical_test_name: str
    standard_unit: str
    aliases: tuple[str, ...]
    units: dict[str, _LabUnitSpec]
    decimals: int = 2


def _linear_unit(factor_to_standard: float) -> _LabUnitSpec:
    return _LabUnitSpec(
        to_standard=lambda v: v * factor_to_standard,
        from_standard=lambda v: v / factor_to_standard,
    )


def _identity_unit() -> _LabUnitSpec:
    return _LabUnitSpec(to_standard=lambda v: v, from_standard=lambda v: v)


_LAB_TEST_SPECS: tuple[_LabTestSpec, ...] = (
    _LabTestSpec(
        canonical_test_name="glucose",
        standard_unit="mmol/L",
        aliases=(
            "glucose",
            "fasting glucose",
            "blood glucose",
            "serum glucose",
            "plasma glucose",
            "random glucose",
            "fbg",
            "rbg",
        ),
        units={
            "mmol/l": _identity_unit(),
            "mg/dl": _linear_unit(1.0 / 18.0182),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="creatinine",
        standard_unit="mg/dL",
        aliases=("creatinine", "serum creatinine", "blood creatinine", "scr", "cr"),
        units={
            "mg/dl": _identity_unit(),
            "umol/l": _linear_unit(1.0 / 88.4),
            "mcmol/l": _linear_unit(1.0 / 88.4),
            "mmol/l": _linear_unit(1000.0 / 88.4),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="hemoglobin",
        standard_unit="g/dL",
        aliases=("hemoglobin", "haemoglobin", "hb", "hgb"),
        units={
            "g/dl": _identity_unit(),
            "gm/dl": _identity_unit(),
            "g/l": _linear_unit(0.1),
            "mg/dl": _linear_unit(0.001),
            "mmol/l": _linear_unit(1.611),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="ldl_cholesterol",
        standard_unit="mmol/L",
        aliases=("ldl cholesterol", "ldl", "ldl-c", "low density lipoprotein"),
        units={
            "mmol/l": _identity_unit(),
            "mg/dl": _linear_unit(0.02586),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="hdl_cholesterol",
        standard_unit="mmol/L",
        aliases=("hdl cholesterol", "hdl", "hdl-c", "high density lipoprotein"),
        units={
            "mmol/l": _identity_unit(),
            "mg/dl": _linear_unit(0.02586),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="total_cholesterol",
        standard_unit="mmol/L",
        aliases=("total cholesterol", "cholesterol", "cholesterol total"),
        units={
            "mmol/l": _identity_unit(),
            "mg/dl": _linear_unit(0.02586),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="triglycerides",
        standard_unit="mmol/L",
        aliases=("triglycerides", "triglyceride", "tg"),
        units={
            "mmol/l": _identity_unit(),
            "mg/dl": _linear_unit(0.01129),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="hba1c",
        standard_unit="%",
        aliases=("hba1c", "hemoglobin a1c", "haemoglobin a1c", "a1c", "glycated hemoglobin"),
        units={
            "%": _identity_unit(),
            "percent": _identity_unit(),
            "mmol/mol": _LabUnitSpec(
                to_standard=lambda v: (v / 10.929) + 2.15,
                from_standard=lambda v: (v - 2.15) * 10.929,
            ),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="potassium",
        standard_unit="mmol/L",
        aliases=("potassium", "serum potassium", "k", "k+"),
        units={
            "mmol/l": _identity_unit(),
            "meq/l": _identity_unit(),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="sodium",
        standard_unit="mmol/L",
        aliases=("sodium", "serum sodium", "na", "na+"),
        units={
            "mmol/l": _identity_unit(),
            "meq/l": _identity_unit(),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="chloride",
        standard_unit="mmol/L",
        aliases=("chloride", "serum chloride", "cl", "cl-"),
        units={
            "mmol/l": _identity_unit(),
            "meq/l": _identity_unit(),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="bicarbonate",
        standard_unit="mmol/L",
        aliases=("bicarbonate", "serum bicarbonate", "hco3", "co2"),
        units={
            "mmol/l": _identity_unit(),
            "meq/l": _identity_unit(),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="calcium",
        standard_unit="mg/dL",
        aliases=("calcium", "serum calcium", "ca"),
        units={
            "mg/dl": _identity_unit(),
            "mmol/l": _linear_unit(4.008),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="urea_bun",
        standard_unit="mg/dL",
        aliases=("bun", "blood urea nitrogen", "urea nitrogen", "urea"),
        units={
            "mg/dl": _identity_unit(),
            "mmol/l": _linear_unit(2.801),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="bilirubin",
        standard_unit="mg/dL",
        aliases=("bilirubin", "total bilirubin", "serum bilirubin", "tbil"),
        units={
            "mg/dl": _identity_unit(),
            "umol/l": _linear_unit(1.0 / 17.104),
            "mcmol/l": _linear_unit(1.0 / 17.104),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="albumin",
        standard_unit="g/dL",
        aliases=("albumin", "serum albumin"),
        units={
            "g/dl": _identity_unit(),
            "gm/dl": _identity_unit(),
            "g/l": _linear_unit(0.1),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="wbc",
        standard_unit="10^9/L",
        aliases=("wbc", "white blood cell count", "white blood cells", "leukocytes"),
        units={
            "10^9/l": _identity_unit(),
            "10^3/ul": _identity_unit(),
            "k/ul": _identity_unit(),
            "/ul": _linear_unit(0.001),
            "cells/ul": _linear_unit(0.001),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="platelets",
        standard_unit="10^9/L",
        aliases=("platelets", "platelet count", "plt"),
        units={
            "10^9/l": _identity_unit(),
            "10^3/ul": _identity_unit(),
            "k/ul": _identity_unit(),
            "/ul": _linear_unit(0.001),
            "cells/ul": _linear_unit(0.001),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="alt",
        standard_unit="U/L",
        aliases=("alt", "alanine aminotransferase", "sgpt"),
        units={
            "u/l": _identity_unit(),
            "iu/l": _identity_unit(),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="ast",
        standard_unit="U/L",
        aliases=("ast", "aspartate aminotransferase", "sgot"),
        units={
            "u/l": _identity_unit(),
            "iu/l": _identity_unit(),
        },
        decimals=2,
    ),
    _LabTestSpec(
        canonical_test_name="egfr",
        standard_unit="mL/min/1.73m2",
        aliases=("egfr", "estimated gfr", "gfr"),
        units={
            "ml/min/1.73m2": _identity_unit(),
            "ml/min": _identity_unit(),
        },
        decimals=2,
    ),
)


def _normalize_unit_key(unit: str) -> str:
    """Normalize unit formatting (whitespace, micro signs, casing)."""
    cleaned = unit.strip()
    cleaned = cleaned.replace("\u00b5", "u").replace("\u03bc", "u")
    cleaned = re.sub(r"\s*/\s*", "/", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.lower()


def _build_lab_lookup() -> dict[str, _LabTestSpec]:
    lookup: dict[str, _LabTestSpec] = {}
    for spec in _LAB_TEST_SPECS:
        lookup[_clean_text(spec.canonical_test_name)] = spec
        for alias in spec.aliases:
            lookup[_clean_text(alias)] = spec
    return lookup


_LAB_TEST_LOOKUP = _build_lab_lookup()


def resolve_canonical_lab_test(test_name: str) -> str | None:
    """Return canonical lab test key for a test name or alias, or None if unknown."""
    if not isinstance(test_name, str) or not test_name.strip():
        return None
    spec = _LAB_TEST_LOOKUP.get(_clean_text(test_name))
    return spec.canonical_test_name if spec is not None else None


def convert_lab_value(
    test_name: str,
    value: float,
    from_unit: str,
    to_unit: str,
) -> float | None:
    """Convert a lab value between two supported units for the given test.

    Returns ``None`` if the test, source unit, target unit, or value is invalid/unsupported.
    """
    if not isinstance(test_name, str) or not isinstance(from_unit, str) or not isinstance(to_unit, str):
        return None
    if not math.isfinite(value) or value < 0:
        return None

    spec = _LAB_TEST_LOOKUP.get(_clean_text(test_name))
    if spec is None:
        return None

    from_key = _normalize_unit_key(from_unit)
    to_key = _normalize_unit_key(to_unit)
    from_conv = spec.units.get(from_key)
    to_conv = spec.units.get(to_key)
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

    if not isinstance(unit, str) or not unit.strip():
        return LabNormalizationResult(
            raw_test_name=test_name,
            canonical_test_name=resolve_canonical_lab_test(test_name),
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
            canonical_test_name=resolve_canonical_lab_test(test_name),
            raw_value=value,
            raw_unit=unit,
            normalized_value=None,
            normalized_unit=None,
            confidence=0.1,
            matched=False,
            reason="Lab value must be a finite non-negative number.",
        )

    spec = _LAB_TEST_LOOKUP.get(_clean_text(test_name))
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

    unit_key = _normalize_unit_key(unit)
    unit_conv = spec.units.get(unit_key)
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
    )


def normalize_medications(
    db: Session,
    *,
    patient_id: str | None = None,
    overwrite: bool = True,
) -> tuple[int, int, int, int]:
    """Normalize existing Medication rows in the database.

    Returns ``(processed, matched, unknown, updated)``.
    """
    stmt = select(Medication)
    if patient_id is not None:
        stmt = stmt.where(Medication.patient_id == patient_id)
    rows = list(db.scalars(stmt).all())

    processed = len(rows)
    matched = 0
    unknown = 0
    updated = 0

    for med in rows:
        result = normalize_drug_name(med.drug_name)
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
) -> tuple[int, int, int, int]:
    """Normalize existing LabResult rows in the database.

    Returns ``(processed, matched, unknown, updated)``.
    """
    stmt = select(LabResult)
    if patient_id is not None:
        stmt = stmt.where(LabResult.patient_id == patient_id)
    rows = list(db.scalars(stmt).all())

    processed = len(rows)
    matched = 0
    unknown = 0
    updated = 0

    for lab in rows:
        result = normalize_lab_result(lab.test_name, lab.value, lab.unit)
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
) -> BatchNormalizationSummary:
    """Normalize all existing Medication and LabResult rows in the database."""
    med_proc, med_match, med_unk, med_upd = normalize_medications(
        db,
        patient_id=patient_id,
        overwrite=overwrite,
    )
    lab_proc, lab_match, lab_unk, lab_upd = normalize_lab_results(
        db,
        patient_id=patient_id,
        overwrite=overwrite,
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
