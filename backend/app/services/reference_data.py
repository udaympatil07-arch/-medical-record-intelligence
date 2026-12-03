"""Central reference-data loader with explicit source tracking and safe fallbacks."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import json
import logging
from pathlib import Path
import re
from typing import Any

logger = logging.getLogger(__name__)

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[1] / "data"


def clean_reference_text(value: str) -> str:
    """Normalize case and whitespace for reference lookups."""
    return re.sub(r"[\s_]+", " ", value.strip().lower())


def normalize_unit_key(unit: str) -> str:
    """Normalize lab unit formatting (casing, whitespace, micro symbols)."""
    cleaned = unit.strip()
    cleaned = cleaned.replace("\u00b5", "u").replace("\u03bc", "u")
    cleaned = re.sub(r"\s*/\s*", "/", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned)
    return cleaned.lower()


@dataclass(frozen=True)
class DrugRecord:
    """Normalized master drug record loaded from reference data or fallback table."""

    drug_id: str
    canonical_name: str
    generic_names: tuple[str, ...]
    brand_names: tuple[str, ...]
    indian_brands: tuple[str, ...]
    misspellings: tuple[str, ...]
    rxnorm_id: str | None
    drug_classes: tuple[str, ...]
    renally_cleared: bool
    source: str


@dataclass(frozen=True)
class InteractionRecord:
    """Drug-drug interaction entry with explicit reference source."""

    drug_a_id: str
    drug_b_id: str
    drug_a: str
    drug_b: str
    severity: str
    confidence: float
    description: str
    source: str


@dataclass(frozen=True)
class CrossReactiveTarget:
    """Target allergy class for cross-class reactivity."""

    target_class: str
    risk_level: str
    confidence: float


@dataclass(frozen=True)
class AllergyClassRecord:
    """Allergy cross-reactivity class mapping with source provenance."""

    class_id: str
    display_name: str
    allergen_keywords: tuple[str, ...]
    member_drugs: tuple[str, ...]
    cross_reactive_classes: tuple[CrossReactiveTarget, ...]
    source: str


@dataclass(frozen=True)
class LabUnitConversion:
    """Affine conversion (standard_val = value * factor + offset) to standard unit."""

    factor: float
    offset: float = 0.0

    def to_standard(self, value: float) -> float:
        return (value * self.factor) + self.offset

    def from_standard(self, standard_value: float) -> float:
        return (standard_value - self.offset) / self.factor


@dataclass(frozen=True)
class LabReferenceRecord:
    """Laboratory reference specification with aliases, conversions, and adult normal bounds."""

    canonical_test_name: str
    aliases: tuple[str, ...]
    standard_unit: str
    conversions: dict[str, LabUnitConversion]
    normal_low: float | None
    normal_high: float | None
    decimals: int
    source: str


@dataclass(frozen=True)
class DatasetCoverage:
    """Honest loading status and source metadata for one reference dataset."""

    name: str
    count: int
    aliases_count: int
    sources: tuple[str, ...]
    using_fallback: bool
    file_path: str | None
    warning: str | None = None


@dataclass(frozen=True)
class ReferenceCoverageSummary:
    """Aggregate coverage report across all four reference datasets."""

    drugs: DatasetCoverage
    interactions: DatasetCoverage
    allergy_cross_reactivity: DatasetCoverage
    labs: DatasetCoverage
    all_sources: tuple[str, ...]
    warnings: tuple[str, ...]


class ReferenceDataRegistry:
    """In-memory indexed view of all reference tables and their source coverage."""

    def __init__(
        self,
        *,
        drugs: tuple[DrugRecord, ...],
        interactions: tuple[InteractionRecord, ...],
        allergy_classes: tuple[AllergyClassRecord, ...],
        labs: tuple[LabReferenceRecord, ...],
        drugs_coverage: DatasetCoverage,
        interactions_coverage: DatasetCoverage,
        allergies_coverage: DatasetCoverage,
        labs_coverage: DatasetCoverage,
    ) -> None:
        self.drugs = drugs
        self.interactions = interactions
        self.allergy_classes = allergy_classes
        self.labs = labs
        self.drugs_coverage = drugs_coverage
        self.interactions_coverage = interactions_coverage
        self.allergies_coverage = allergies_coverage
        self.labs_coverage = labs_coverage

        # Drug indexes
        self.drugs_by_canonical: dict[str, DrugRecord] = {}
        self.drugs_by_id: dict[str, DrugRecord] = {}
        self.drug_lookup: dict[str, tuple[str, str]] = {}
        renally_cleared: set[str] = set()

        for drug in drugs:
            canon = clean_reference_text(drug.canonical_name)
            self.drugs_by_canonical[canon] = drug
            self.drugs_by_id[drug.drug_id.strip().upper()] = drug
            self.drug_lookup[canon] = (canon, "canonical")
            if drug.renally_cleared:
                renally_cleared.add(canon)

            for alias in (*drug.generic_names, *drug.brand_names, *drug.indian_brands):
                key = clean_reference_text(alias)
                if key and key not in self.drug_lookup:
                    self.drug_lookup[key] = (canon, "alias")

            for typo in drug.misspellings:
                key = clean_reference_text(typo)
                if key and key not in self.drug_lookup:
                    self.drug_lookup[key] = (canon, "misspelling")

        self.drug_search_corpus: list[str] = list(self.drug_lookup.keys())
        self.renally_cleared_drugs: frozenset[str] = frozenset(renally_cleared)

        # Interaction indexes (by canonical name pair and by drug_id pair)
        self.interactions_by_name_pair: dict[tuple[str, str], InteractionRecord] = {}
        self.interactions_by_id_pair: dict[tuple[str, str], InteractionRecord] = {}
        for inter in interactions:
            a = clean_reference_text(inter.drug_a)
            b = clean_reference_text(inter.drug_b)
            if a and b:
                self.interactions_by_name_pair[(min(a, b), max(a, b))] = inter
            id_a = inter.drug_a_id.strip().upper()
            id_b = inter.drug_b_id.strip().upper()
            if id_a and id_b:
                self.interactions_by_id_pair[(min(id_a, id_b), max(id_a, id_b))] = inter

        # Allergy indexes
        self.allergy_classes_by_id: dict[str, AllergyClassRecord] = {
            ac.class_id: ac for ac in allergy_classes
        }
        self.drug_to_allergy_classes: dict[str, set[str]] = {}
        self.keyword_to_allergy_classes: dict[str, set[str]] = {}
        for drug in drugs:
            canon = clean_reference_text(drug.canonical_name)
            for cls_id in drug.drug_classes:
                self.drug_to_allergy_classes.setdefault(canon, set()).add(cls_id)
        for ac in allergy_classes:
            for member in ac.member_drugs:
                self.drug_to_allergy_classes.setdefault(clean_reference_text(member), set()).add(ac.class_id)
            for kw in ac.allergen_keywords:
                self.keyword_to_allergy_classes.setdefault(clean_reference_text(kw), set()).add(ac.class_id)

        # Lab indexes
        self.labs_by_canonical: dict[str, LabReferenceRecord] = {}
        self.lab_lookup: dict[str, LabReferenceRecord] = {}
        for lab in labs:
            canon = clean_reference_text(lab.canonical_test_name)
            self.labs_by_canonical[canon] = lab
            self.lab_lookup[canon] = lab
            for alias in lab.aliases:
                self.lab_lookup[clean_reference_text(alias)] = lab

    def find_interaction(self, drug_a_canonical: str, drug_b_canonical: str) -> InteractionRecord | None:
        """Look up an interaction by canonical names or linked master drug IDs."""
        a = clean_reference_text(drug_a_canonical)
        b = clean_reference_text(drug_b_canonical)
        rec = self.interactions_by_name_pair.get((min(a, b), max(a, b)))
        if rec is not None:
            return rec

        drug_a = self.drugs_by_canonical.get(a)
        drug_b = self.drugs_by_canonical.get(b)
        if drug_a is not None and drug_b is not None:
            id_a = drug_a.drug_id.strip().upper()
            id_b = drug_b.drug_id.strip().upper()
            return self.interactions_by_id_pair.get((min(id_a, id_b), max(id_a, id_b)))
        return None

    def get_coverage(self) -> ReferenceCoverageSummary:
        """Return an honest summary of loaded record counts, sources, and fallback warnings."""
        datasets = (
            self.drugs_coverage,
            self.interactions_coverage,
            self.allergies_coverage,
            self.labs_coverage,
        )
        all_sources = tuple(sorted({src for ds in datasets for src in ds.sources}))
        warnings = tuple(ds.warning for ds in datasets if ds.warning)
        return ReferenceCoverageSummary(
            drugs=self.drugs_coverage,
            interactions=self.interactions_coverage,
            allergy_cross_reactivity=self.allergies_coverage,
            labs=self.labs_coverage,
            all_sources=all_sources,
            warnings=warnings,
        )


def _fallback_drugs() -> tuple[DrugRecord, ...]:
    """Built-in small fallback drug table used only when drug_master.json is absent."""
    # Format: (canonical, brands/generics, indian_brands, misspellings, classes, renally_cleared)
    specs: tuple[tuple[str, tuple[str, ...], tuple[str, ...], tuple[str, ...], tuple[str, ...], bool], ...] = (
        ("amoxicillin", ("amoxil", "moxatag", "amoxicillin trihydrate"), ("mox", "novamox"), ("amoxicilin", "amoxycillin", "amoxacillin", "amoxicilln"), ("penicillin_family",), False),
        ("warfarin", ("coumadin", "jantoven", "warfarin sodium"), ("warf",), ("warfrin", "warferin", "warfirin"), (), False),
        ("ibuprofen", ("advil", "motrin", "nurofen", "brufen"), ("combiflam",), ("ibuprophen", "ibuprufen", "ibuprofin", "ibprofen"), ("nsaid_family",), False),
        ("atorvastatin", ("lipitor", "atorvastatin calcium"), ("atorva", "tonact", "storvas"), ("atorvastin", "atorvastatine", "atrovastatin", "lipator"), ("statin_family",), False),
        ("metformin", ("glucophage", "fortamet", "glumetza", "metformin hcl", "metformin hydrochloride"), ("glycomet", "gluconorm"), ("metformine", "metfromin", "metfomin"), (), True),
        ("lisinopril", ("prinivil", "zestril"), ("listril", "lipril"), ("lysinopril", "lisinopryl", "lisonopril"), ("ace_inhibitor_family",), False),
        ("levothyroxine", ("synthroid", "levoxyl", "tirosint", "l-thyroxine", "levothyroxine sodium"), ("thyronorm", "eltroxin"), ("levothyroxin", "levothryoxine", "synthriod"), (), False),
        ("omeprazole", ("prilosec", "losec"), ("omez", "omez-20"), ("omeprazol", "omperazole", "omeprozole"), (), False),
        ("amlodipine", ("norvasc", "amlodipine besylate"), ("amlong", "stamlo"), ("amlodepine", "amlodopine", "amlodipin"), (), False),
        ("metoprolol", ("lopressor", "toprol", "toprol xl", "metoprolol succinate", "metoprolol tartrate"), ("metolar", "betaloc"), ("metaprolol", "metoprol", "metroprolol"), (), False),
        ("penicillin", ("penicillin v", "penicillin g", "pen-vk", "penicillin vk"), (), ("penicilin", "pencillin", "penecillin"), ("penicillin_family",), False),
        ("ampicillin", ("principen", "ampicillin sodium"), (), ("ampicilin", "ampicllin"), ("penicillin_family",), False),
        ("amoxicillin-clavulanate", ("augmentin", "co-amoxiclav", "amoxicillin clavulanate"), ("clavam", "moxclav"), ("amoxicilin-clavulanate", "augmenten"), ("penicillin_family",), False),
        ("cephalexin", ("keflex", "cefalexin"), ("sporidex",), ("cephalexine", "cefalexine"), ("cephalosporin_family",), False),
        ("ceftriaxone", ("rocephin", "ceftriaxone sodium"), ("monocef",), ("ceftriaxon",), ("cephalosporin_family",), False),
        ("azithromycin", ("zithromax", "z-pak", "zpak"), ("azithral", "azee"), ("azithromycine", "azythromycin", "azithromyicn"), (), False),
        ("ciprofloxacin", ("cipro", "ciprofloxacin hcl"), ("ciplox",), ("ciprofloxacine", "ciprofloxcin", "ciproflaxin"), (), False),
        ("levofloxacin", ("levaquin",), ("levoflox",), ("levofloxacine", "levaqiun"), (), False),
        ("doxycycline", ("vibramycin", "doryx", "doxycycline hyclate"), ("doxy-1",), ("doxycyclin", "doxicycline"), (), False),
        ("trimethoprim-sulfamethoxazole", ("bactrim", "septra", "tmp-smx", "co-trimoxazole", "sulfamethoxazole-trimethoprim"), ("septran",), ("bactrum", "trimethoprim sulfamethoxazol"), ("sulfonamide_antibiotic",), False),
        ("clindamycin", ("cleocin",), ("dalacin",), ("clindamycine", "clindamyicn"), (), False),
        ("vancomycin", ("vancocin",), (), ("vancomycine", "vancomicin"), (), True),
        ("metronidazole", ("flagyl",), ("metrogyl",), ("metronidazol", "metronidizole"), (), False),
        ("rosuvastatin", ("crestor", "rosuvastatin calcium"), ("rosuvas", "rozavel"), ("rosuvastin", "rosuvastatine"), ("statin_family",), False),
        ("simvastatin", ("zocor",), (), ("simvastin", "simvastatine"), ("statin_family",), False),
        ("pravastatin", ("pravachol",), (), ("pravastin",), ("statin_family",), False),
        ("enalapril", ("vasotec", "enalapril maleate"), ("envas",), ("enalapryl",), ("ace_inhibitor_family",), False),
        ("losartan", ("cozaar", "losartan potassium"), ("losar", "repacet"), ("losarten", "losartin"), (), False),
        ("valsartan", ("diovan",), (), ("valsarten", "valsartin"), (), False),
        ("atenolol", ("tenormin",), ("aten",), ("atenalol",), (), False),
        ("carvedilol", ("coreg",), ("carca",), ("carvidilol", "carvedalol"), (), False),
        ("furosemide", ("lasix", "frusemide"), (), ("furosimide", "furosemid"), (), False),
        ("hydrochlorothiazide", ("microzide", "hctz"), ("aquazide",), ("hydrochlorthiazide", "hydrochlorothiazid"), (), False),
        ("spironolactone", ("aldactone",), (), ("spirinolactone", "spironolacton"), (), False),
        ("apixaban", ("eliquis",), ("apigat",), ("apixiban",), (), True),
        ("rivaroxaban", ("xarelto",), ("xaroban",), ("rivaroxiban", "rivaroxabn"), (), True),
        ("clopidogrel", ("plavix", "clopidogrel bisulfate"), ("clopilet", "plagril"), ("clopidogril",), (), False),
        ("aspirin", ("bayer", "ecotrin", "asa", "acetylsalicylic acid"), ("ecosprin", "disprin"), ("asprin", "aspirine", "asiprin"), ("nsaid_family",), False),
        ("digoxin", ("lanoxin",), ("lanoxin",), ("digoxine", "digoxn"), (), True),
        ("amiodarone", ("cordarone", "pacerone"), (), ("amiodaron", "amioderone"), (), False),
        ("nitroglycerin", ("nitrostat", "glyceryl trinitrate"), ("sorbitrate",), ("nitroglycerine",), (), False),
        ("glipizide", ("glucotrol",), (), ("glipizid", "glipazide"), (), False),
        ("glimepiride", ("amaryl",), ("glimy",), ("glimepirid",), (), False),
        ("sitagliptin", ("januvia",), (), ("sitagliptine",), (), False),
        ("empagliflozin", ("jardiance",), (), ("empagliflozine",), (), False),
        ("insulin glargine", ("lantus", "basaglar", "toujeo"), (), ("insuline glargine",), (), False),
        ("insulin lispro", ("humalog",), (), ("insuline lispro",), (), False),
        ("pantoprazole", ("protonix", "pantoprazole sodium"), ("pan-40", "pantocid"), ("pantoprazol", "pantoprozole"), (), False),
        ("famotidine", ("pepcid",), (), ("famotidin",), (), False),
        ("naproxen", ("aleve", "naprosyn", "anaprox", "naproxen sodium"), ("naprosyn",), ("naproxyn", "naproxan"), ("nsaid_family",), False),
        ("acetaminophen", ("tylenol", "panadol", "paracetamol", "apap"), ("dolo-650", "crocin", "calpol"), ("acetominophen", "acetamenophen"), (), False),
        ("celecoxib", ("celebrex",), (), ("celecoxibe",), ("nsaid_family",), False),
        ("tramadol", ("ultram", "tramadol hcl"), ("ultracet",), (), (), False),
        ("prednisone", ("deltasone", "rayos"), ("wysolone",), ("prednison",), (), False),
        ("albuterol", ("proair", "ventolin", "proventil", "salbutamol", "albuterol sulfate"), ("asthalin",), ("albutrol",), (), False),
        ("fluticasone", ("flonase", "flovent"), ("flomist",), ("fluticason",), (), False),
        ("montelukast", ("singulair",), ("montair",), ("montelucast",), (), False),
        ("cetirizine", ("zyrtec",), ("cetzine", "okacet"), ("cetrizine",), (), False),
        ("loratadine", ("claritin",), (), ("loratidine",), (), False),
        ("sertraline", ("zoloft",), ("serta",), ("sertralin", "sertrline"), (), False),
        ("fluoxetine", ("prozac",), ("fludac",), ("fluoxetin", "fluxetine"), (), False),
        ("escitalopram", ("lexapro",), ("nexito",), ("escitaloprame",), (), False),
        ("gabapentin", ("neurontin",), ("gabantin",), ("gabapentine",), (), True),
        ("alprazolam", ("xanax",), ("alprax",), (), (), False),
        ("lithium", ("lithobid", "eskalith", "lithium carbonate"), ("licab",), ("lithum",), (), True),
        ("potassium chloride", ("klor-con", "k-dur", "kcl"), ("potklor",), ("potasium chloride",), (), False),
        ("dabigatran", ("pradaxa",), (), ("dabigatran etexilate",), (), True),
        ("allopurinol", ("zyloprim",), ("zyloric",), ("alopurinol",), (), True),
        ("methotrexate", ("trexall",), ("folitrax",), ("methotrexat",), (), True),
        ("enoxaparin", ("lovenox",), ("clexane",), ("enoxaparine",), (), True),
    )
    return tuple(
        DrugRecord(
            drug_id=f"INTERNAL:{canonical.replace(' ', '_')}",
            canonical_name=canonical,
            generic_names=(canonical,),
            brand_names=aliases,
            indian_brands=indian,
            misspellings=typos,
            rxnorm_id=None,
            drug_classes=classes,
            renally_cleared=renal,
            source="internal table",
        )
        for canonical, aliases, indian, typos, classes, renal in specs
    )


def _fallback_interactions() -> tuple[InteractionRecord, ...]:
    """Minimal fallback interaction pairs used only if interactions.json is missing."""
    return (
        InteractionRecord(
            drug_a_id="INTERNAL:warfarin",
            drug_b_id="INTERNAL:ibuprofen",
            drug_a="warfarin",
            drug_b="ibuprofen",
            severity="high",
            confidence=0.95,
            description=(
                "Concurrent warfarin (anticoagulant) and ibuprofen (NSAID) may increase "
                "gastrointestinal and systemic bleeding risk."
            ),
            source="internal table",
        ),
        InteractionRecord(
            drug_a_id="INTERNAL:lisinopril",
            drug_b_id="INTERNAL:potassium_chloride",
            drug_a="lisinopril",
            drug_b="potassium chloride",
            severity="high",
            confidence=0.93,
            description=(
                "Concurrent ACE inhibitor (lisinopril) and potassium supplementation may "
                "increase hyperkalemia risk."
            ),
            source="internal table",
        ),
    )


def _fallback_allergy_classes() -> tuple[AllergyClassRecord, ...]:
    """Built-in fallback allergy cross-reactivity classes used if JSON file is missing."""
    return (
        AllergyClassRecord(
            class_id="penicillin_family",
            display_name="Penicillins",
            allergen_keywords=("penicillin", "penicillins", "amoxicillin", "ampicillin", "beta-lactam", "beta lactam"),
            member_drugs=("penicillin", "amoxicillin", "ampicillin", "amoxicillin-clavulanate"),
            cross_reactive_classes=(CrossReactiveTarget("cephalosporin_family", "cross_class", 0.84),),
            source="internal table",
        ),
        AllergyClassRecord(
            class_id="cephalosporin_family",
            display_name="Cephalosporins",
            allergen_keywords=("cephalosporin", "cephalosporins", "beta-lactam", "beta lactam"),
            member_drugs=("cephalexin", "ceftriaxone"),
            cross_reactive_classes=(CrossReactiveTarget("penicillin_family", "cross_class", 0.84),),
            source="internal table",
        ),
        AllergyClassRecord(
            class_id="sulfonamide_antibiotic",
            display_name="Sulfonamide Antibiotics",
            allergen_keywords=("sulfa", "sulfonamide", "sulfonamides", "sulfamethoxazole"),
            member_drugs=("trimethoprim-sulfamethoxazole",),
            cross_reactive_classes=(),
            source="internal table",
        ),
        AllergyClassRecord(
            class_id="nsaid_family",
            display_name="NSAIDs",
            allergen_keywords=("nsaid", "nsaids", "aspirin"),
            member_drugs=("ibuprofen", "naproxen", "aspirin", "celecoxib"),
            cross_reactive_classes=(),
            source="internal table",
        ),
        AllergyClassRecord(
            class_id="statin_family",
            display_name="Statins",
            allergen_keywords=("statin", "statins"),
            member_drugs=("atorvastatin", "rosuvastatin", "simvastatin", "pravastatin"),
            cross_reactive_classes=(),
            source="internal table",
        ),
        AllergyClassRecord(
            class_id="ace_inhibitor_family",
            display_name="ACE Inhibitors",
            allergen_keywords=("ace inhibitor", "ace inhibitors"),
            member_drugs=("lisinopril", "enalapril"),
            cross_reactive_classes=(),
            source="internal table",
        ),
    )


def _fallback_labs() -> tuple[LabReferenceRecord, ...]:
    """Built-in fallback lab reference ranges & conversions used if JSON file is missing."""
    return (
        LabReferenceRecord(
            "glucose",
            ("glucose", "fasting glucose", "blood glucose", "serum glucose", "plasma glucose", "random glucose", "fbg", "rbg"),
            "mmol/L",
            {"mmol/l": LabUnitConversion(1.0), "mg/dl": LabUnitConversion(1.0 / 18.0182)},
            3.9, 5.5, 2, "internal table",
        ),
        LabReferenceRecord(
            "creatinine",
            ("creatinine", "serum creatinine", "blood creatinine", "scr", "cr"),
            "mg/dL",
            {"mg/dl": LabUnitConversion(1.0), "umol/l": LabUnitConversion(1.0 / 88.4), "mcmol/l": LabUnitConversion(1.0 / 88.4), "mmol/l": LabUnitConversion(1000.0 / 88.4)},
            0.6, 1.2, 2, "internal table",
        ),
        LabReferenceRecord(
            "hemoglobin",
            ("hemoglobin", "haemoglobin", "hb", "hgb"),
            "g/dL",
            {"g/dl": LabUnitConversion(1.0), "gm/dl": LabUnitConversion(1.0), "g/l": LabUnitConversion(0.1), "mg/dl": LabUnitConversion(0.001), "mmol/l": LabUnitConversion(1.611)},
            12.0, 17.5, 2, "internal table",
        ),
        LabReferenceRecord(
            "ldl_cholesterol",
            ("ldl cholesterol", "ldl", "ldl-c", "low density lipoprotein"),
            "mmol/L",
            {"mmol/l": LabUnitConversion(1.0), "mg/dl": LabUnitConversion(0.02586)},
            0.0, 2.59, 2, "internal table",
        ),
        LabReferenceRecord(
            "hdl_cholesterol",
            ("hdl cholesterol", "hdl", "hdl-c", "high density lipoprotein"),
            "mmol/L",
            {"mmol/l": LabUnitConversion(1.0), "mg/dl": LabUnitConversion(0.02586)},
            1.0, 2.5, 2, "internal table",
        ),
        LabReferenceRecord(
            "total_cholesterol",
            ("total cholesterol", "cholesterol", "cholesterol total"),
            "mmol/L",
            {"mmol/l": LabUnitConversion(1.0), "mg/dl": LabUnitConversion(0.02586)},
            0.0, 5.17, 2, "internal table",
        ),
        LabReferenceRecord(
            "triglycerides",
            ("triglycerides", "triglyceride", "tg"),
            "mmol/L",
            {"mmol/l": LabUnitConversion(1.0), "mg/dl": LabUnitConversion(0.01129)},
            0.0, 1.69, 2, "internal table",
        ),
        LabReferenceRecord(
            "hba1c",
            ("hba1c", "hemoglobin a1c", "haemoglobin a1c", "a1c", "glycated hemoglobin"),
            "%",
            {"%": LabUnitConversion(1.0), "percent": LabUnitConversion(1.0), "mmol/mol": LabUnitConversion(1.0 / 10.929, 2.15)},
            4.0, 5.6, 2, "internal table",
        ),
        LabReferenceRecord(
            "potassium",
            ("potassium", "serum potassium", "k", "k+"),
            "mmol/L",
            {"mmol/l": LabUnitConversion(1.0), "meq/l": LabUnitConversion(1.0)},
            3.5, 5.1, 2, "internal table",
        ),
        LabReferenceRecord(
            "sodium",
            ("sodium", "serum sodium", "na", "na+"),
            "mmol/L",
            {"mmol/l": LabUnitConversion(1.0), "meq/l": LabUnitConversion(1.0)},
            135.0, 145.0, 2, "internal table",
        ),
        LabReferenceRecord(
            "chloride",
            ("chloride", "serum chloride", "cl", "cl-"),
            "mmol/L",
            {"mmol/l": LabUnitConversion(1.0), "meq/l": LabUnitConversion(1.0)},
            98.0, 107.0, 2, "internal table",
        ),
        LabReferenceRecord(
            "bicarbonate",
            ("bicarbonate", "serum bicarbonate", "hco3", "co2"),
            "mmol/L",
            {"mmol/l": LabUnitConversion(1.0), "meq/l": LabUnitConversion(1.0)},
            22.0, 29.0, 2, "internal table",
        ),
        LabReferenceRecord(
            "calcium",
            ("calcium", "serum calcium", "ca"),
            "mg/dL",
            {"mg/dl": LabUnitConversion(1.0), "mmol/l": LabUnitConversion(4.008)},
            8.5, 10.5, 2, "internal table",
        ),
        LabReferenceRecord(
            "urea_bun",
            ("bun", "blood urea nitrogen", "urea nitrogen", "urea"),
            "mg/dL",
            {"mg/dl": LabUnitConversion(1.0), "mmol/l": LabUnitConversion(2.801)},
            7.0, 20.0, 2, "internal table",
        ),
        LabReferenceRecord(
            "bilirubin",
            ("bilirubin", "total bilirubin", "serum bilirubin", "tbil"),
            "mg/dL",
            {"mg/dl": LabUnitConversion(1.0), "umol/l": LabUnitConversion(1.0 / 17.104), "mcmol/l": LabUnitConversion(1.0 / 17.104)},
            0.1, 1.2, 2, "internal table",
        ),
        LabReferenceRecord(
            "albumin",
            ("albumin", "serum albumin"),
            "g/dL",
            {"g/dl": LabUnitConversion(1.0), "gm/dl": LabUnitConversion(1.0), "g/l": LabUnitConversion(0.1)},
            3.5, 5.0, 2, "internal table",
        ),
        LabReferenceRecord(
            "wbc",
            ("wbc", "white blood cell count", "white blood cells", "leukocytes"),
            "10^9/L",
            {"10^9/l": LabUnitConversion(1.0), "10^3/ul": LabUnitConversion(1.0), "k/ul": LabUnitConversion(1.0), "/ul": LabUnitConversion(0.001), "cells/ul": LabUnitConversion(0.001)},
            4.0, 11.0, 2, "internal table",
        ),
        LabReferenceRecord(
            "platelets",
            ("platelets", "platelet count", "plt"),
            "10^9/L",
            {"10^9/l": LabUnitConversion(1.0), "10^3/ul": LabUnitConversion(1.0), "k/ul": LabUnitConversion(1.0), "/ul": LabUnitConversion(0.001), "cells/ul": LabUnitConversion(0.001)},
            150.0, 400.0, 2, "internal table",
        ),
        LabReferenceRecord(
            "alt",
            ("alt", "alanine aminotransferase", "sgpt"),
            "U/L",
            {"u/l": LabUnitConversion(1.0), "iu/l": LabUnitConversion(1.0)},
            7.0, 56.0, 2, "internal table",
        ),
        LabReferenceRecord(
            "ast",
            ("ast", "aspartate aminotransferase", "sgot"),
            "U/L",
            {"u/l": LabUnitConversion(1.0), "iu/l": LabUnitConversion(1.0)},
            10.0, 40.0, 2, "internal table",
        ),
        LabReferenceRecord(
            "egfr",
            ("egfr", "estimated gfr", "gfr"),
            "mL/min/1.73m2",
            {"ml/min/1.73m2": LabUnitConversion(1.0), "ml/min": LabUnitConversion(1.0)},
            60.0, 140.0, 2, "internal table",
        ),
    )


def _read_json_if_exists(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _load_drugs(data_dir: Path) -> tuple[tuple[DrugRecord, ...], DatasetCoverage]:
    path = data_dir / "drug_master.json"
    raw = _read_json_if_exists(path)
    if raw is None or not raw.get("drugs"):
        warning = (
            f"Reference drug master file '{path}' not found or empty; falling back to internal table."
        )
        logger.warning(warning)
        records = _fallback_drugs()
        aliases_count = sum(
            1 + len(d.generic_names) + len(d.brand_names) + len(d.indian_brands) + len(d.misspellings)
            for d in records
        )
        return records, DatasetCoverage(
            name="drugs",
            count=len(records),
            aliases_count=aliases_count,
            sources=("internal table",),
            using_fallback=True,
            file_path=None,
            warning=warning,
        )

    default_source = str(raw.get("source", "external")).strip() or "external"
    records_list: list[DrugRecord] = []
    for item in raw["drugs"]:
        canonical = clean_reference_text(item["canonical_name"])
        drug_id = str(item.get("drug_id") or f"RX:{canonical}").strip()
        records_list.append(
            DrugRecord(
                drug_id=drug_id,
                canonical_name=canonical,
                generic_names=tuple(item.get("generic_names", (canonical,))),
                brand_names=tuple(item.get("brand_names", ())),
                indian_brands=tuple(item.get("indian_brands", ())),
                misspellings=tuple(item.get("misspellings", ())),
                rxnorm_id=item.get("rxnorm_id"),
                drug_classes=tuple(item.get("drug_classes", ())),
                renally_cleared=bool(item.get("renally_cleared", False)),
                source=str(item.get("source") or default_source).strip(),
            )
        )
    records = tuple(records_list)
    sources = tuple(sorted({d.source for d in records}))
    aliases_count = sum(
        1 + len(d.generic_names) + len(d.brand_names) + len(d.indian_brands) + len(d.misspellings)
        for d in records
    )
    return records, DatasetCoverage(
        name="drugs",
        count=len(records),
        aliases_count=aliases_count,
        sources=sources,
        using_fallback=False,
        file_path=str(path),
        warning=None,
    )


def _load_interactions(data_dir: Path) -> tuple[tuple[InteractionRecord, ...], DatasetCoverage]:
    path = data_dir / "interactions.json"
    raw = _read_json_if_exists(path)
    if raw is None or not raw.get("interactions"):
        warning = (
            f"Reference interactions file '{path}' not found or empty; falling back to internal table."
        )
        logger.warning(warning)
        records = _fallback_interactions()
        return records, DatasetCoverage(
            name="interactions",
            count=len(records),
            aliases_count=len(records),
            sources=("internal table",),
            using_fallback=True,
            file_path=None,
            warning=warning,
        )

    default_source = str(raw.get("source", "internal table")).strip() or "internal table"
    records_list: list[InteractionRecord] = []
    for item in raw["interactions"]:
        drug_a = clean_reference_text(item["drug_a"])
        drug_b = clean_reference_text(item["drug_b"])
        records_list.append(
            InteractionRecord(
                drug_a_id=str(item.get("drug_a_id") or f"INTERNAL:{drug_a.replace(' ', '_')}").strip(),
                drug_b_id=str(item.get("drug_b_id") or f"INTERNAL:{drug_b.replace(' ', '_')}").strip(),
                drug_a=drug_a,
                drug_b=drug_b,
                severity=str(item["severity"]).strip().lower(),
                confidence=float(item.get("confidence", 0.9)),
                description=str(item.get("description") or item.get("explanation") or "").strip(),
                source=str(item.get("source") or default_source).strip(),
            )
        )
    records = tuple(records_list)
    sources = tuple(sorted({r.source for r in records}))
    using_fallback = sources == ("internal table",)
    return records, DatasetCoverage(
        name="interactions",
        count=len(records),
        aliases_count=len(records),
        sources=sources,
        using_fallback=using_fallback,
        file_path=str(path),
        warning=None,
    )


def _load_allergy_classes(data_dir: Path) -> tuple[tuple[AllergyClassRecord, ...], DatasetCoverage]:
    path = data_dir / "allergy_cross_reactivity.json"
    raw = _read_json_if_exists(path)
    if raw is None or not raw.get("classes"):
        warning = (
            f"Reference allergy cross-reactivity file '{path}' not found or empty; "
            f"falling back to internal table."
        )
        logger.warning(warning)
        records = _fallback_allergy_classes()
        return records, DatasetCoverage(
            name="allergy_cross_reactivity",
            count=len(records),
            aliases_count=sum(len(c.member_drugs) + len(c.allergen_keywords) for c in records),
            sources=("internal table",),
            using_fallback=True,
            file_path=None,
            warning=warning,
        )

    default_source = str(raw.get("source", "external")).strip() or "external"
    records_list: list[AllergyClassRecord] = []
    for item in raw["classes"]:
        targets = tuple(
            CrossReactiveTarget(
                target_class=str(t["target_class"]).strip(),
                risk_level=str(t.get("risk_level", "cross_class")).strip(),
                confidence=float(t.get("confidence", 0.84)),
            )
            for t in item.get("cross_reactive_classes", ())
        )
        records_list.append(
            AllergyClassRecord(
                class_id=str(item["class_id"]).strip(),
                display_name=str(item.get("display_name", item["class_id"])).strip(),
                allergen_keywords=tuple(item.get("allergen_keywords", ())),
                member_drugs=tuple(item.get("member_drugs", ())),
                cross_reactive_classes=targets,
                source=str(item.get("source") or default_source).strip(),
            )
        )
    records = tuple(records_list)
    sources = tuple(sorted({c.source for c in records}))
    return records, DatasetCoverage(
        name="allergy_cross_reactivity",
        count=len(records),
        aliases_count=sum(len(c.member_drugs) + len(c.allergen_keywords) for c in records),
        sources=sources,
        using_fallback=False,
        file_path=str(path),
        warning=None,
    )


def _load_labs(data_dir: Path) -> tuple[tuple[LabReferenceRecord, ...], DatasetCoverage]:
    path = data_dir / "lab_references.json"
    raw = _read_json_if_exists(path)
    if raw is None or not raw.get("labs"):
        warning = (
            f"Reference lab table '{path}' not found or empty; falling back to internal table."
        )
        logger.warning(warning)
        records = _fallback_labs()
        return records, DatasetCoverage(
            name="labs",
            count=len(records),
            aliases_count=sum(len(l.aliases) for l in records),
            sources=("internal table",),
            using_fallback=True,
            file_path=None,
            warning=warning,
        )

    default_source = str(raw.get("source", "external")).strip() or "external"
    records_list: list[LabReferenceRecord] = []
    for item in raw["labs"]:
        conversions = {
            normalize_unit_key(unit): LabUnitConversion(
                factor=float(conv["factor"]),
                offset=float(conv.get("offset", 0.0)),
            )
            for unit, conv in item.get("conversions", {}).items()
        }
        std_unit = str(item["standard_unit"]).strip()
        conversions.setdefault(normalize_unit_key(std_unit), LabUnitConversion(1.0, 0.0))
        records_list.append(
            LabReferenceRecord(
                canonical_test_name=clean_reference_text(item["canonical_test_name"]),
                aliases=tuple(item.get("aliases", (item["canonical_test_name"],))),
                standard_unit=std_unit,
                conversions=conversions,
                normal_low=float(item["normal_low"]) if item.get("normal_low") is not None else None,
                normal_high=float(item["normal_high"]) if item.get("normal_high") is not None else None,
                decimals=int(item.get("decimals", 2)),
                source=str(item.get("source") or default_source).strip(),
            )
        )
    records = tuple(records_list)
    sources = tuple(sorted({l.source for l in records}))
    return records, DatasetCoverage(
        name="labs",
        count=len(records),
        aliases_count=sum(len(l.aliases) for l in records),
        sources=sources,
        using_fallback=False,
        file_path=str(path),
        warning=None,
    )


def build_reference_data_registry(data_dir: Path = DEFAULT_DATA_DIR) -> ReferenceDataRegistry:
    """Load all reference datasets from data_dir, falling back with warnings if missing."""
    drugs, drugs_cov = _load_drugs(data_dir)
    interactions, inter_cov = _load_interactions(data_dir)
    allergies, allergies_cov = _load_allergy_classes(data_dir)
    labs, labs_cov = _load_labs(data_dir)
    return ReferenceDataRegistry(
        drugs=drugs,
        interactions=interactions,
        allergy_classes=allergies,
        labs=labs,
        drugs_coverage=drugs_cov,
        interactions_coverage=inter_cov,
        allergies_coverage=allergies_cov,
        labs_coverage=labs_cov,
    )


@lru_cache(maxsize=4)
def get_reference_data(data_dir: Path | None = None) -> ReferenceDataRegistry:
    """Return a cached ReferenceDataRegistry for the given data directory."""
    return build_reference_data_registry(data_dir or DEFAULT_DATA_DIR)


def clear_reference_data_cache() -> None:
    """Clear cached reference-data registries (useful after running importers or in tests)."""
    get_reference_data.cache_clear()
