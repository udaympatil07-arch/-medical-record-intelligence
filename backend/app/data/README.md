# Clinical Reference Data & Importers

This directory stores clean, structured reference data loaded by `app/services/reference_data.py` and raw-dataset importer scripts (`app/data/import_*.py`).

> **Important:** Do **not** commit raw downloaded dataset files inside `app/data/raw/`. That folder is gitignored (only `.gitkeep` is tracked). If any cleaned reference JSON file is absent, the backend logs a clear warning, falls back to its built-in small tables tagged as `"internal table"`, and reports coverage honestly via `GET /api/v1/reference/coverage`.

## Recommended External Datasets & Licenses

| Dataset | Purpose | Download Source | License / Redistribution Notes |
| :--- | :--- | :--- | :--- |
| **RxNorm** | Canonical generic/brand drug names & RxCUI IDs | https://www.nlm.nih.gov/research/umls/rxnorm/ | UMLS Metathesaurus License (free registration; check UMLS terms before redistributing derived files) |
| **Indian Medicine Dataset** (optional) | Common Indian brand-to-generic mappings | Open-source/CDSCO/Kaggle Indian medicine CSVs | Verify dataset-specific license before redistributing |
| **DDInter 2.0** | Curated drug-drug interactions & severity | https://ddinter2.scbdd.com/download/ | Academic / non-commercial research use (do not redistribute raw files without permission) |
| **LOINC / UCUM** | Standardized laboratory test names, aliases, units & conversion factors | https://loinc.org/downloads/ & https://ucum.org/ | LOINC License (free; attribution required) / UCUM BSD-style license |
| **Drug Allergy Cross-Reactivity** | Beta-lactam, sulfonamide, NSAID, ACEi, statin class mappings | RxClass / DailyMed / clinical formulary CSV | Verify source license |

---

## Expected Raw File Formats (`app/data/raw/`)

Place raw files into `backend/app/data/raw/` and run the corresponding importer from `backend/`.

### 1. Drug Master Importer (`python -m app.data.import_drugs`)
- **Expected raw file:** `app/data/raw/drugs_raw.csv` (or `.tsv`)
- **Required/supported columns:**
  - `drug_id` (e.g. `RXNORM:83367`)
  - `canonical_name` (generic lowercase name, e.g. `atorvastatin`)
  - `generic_names` (pipe `|` or semicolon `;` separated aliases)
  - `brand_names` (pipe/semicolon separated brand names)
  - `indian_brands` (optional pipe/semicolon separated Indian brand names)
  - `misspellings` (optional pipe/semicolon separated common typos)
  - `rxnorm_id` (optional numeric/string RxCUI)
  - `drug_classes` (optional pipe/semicolon separated classes, e.g. `statin_family`)
  - `renally_cleared` (`true`/`false`, optional)
  - `source` (optional; defaults to `--source` CLI arg)
- **Optional supplementary Indian brands CSV (`--indian-brands app/data/raw/indian_brands.csv`):**
  - Columns: `brand_name`, `generic_name` (or `composition`)
- **Output:** `app/data/drug_master.json`

### 2. Drug-Drug Interaction Importer (`python -m app.data.import_interactions`)
- **Expected raw file:** `app/data/raw/ddinter_interactions.csv` (supports standard DDInter CSV columns)
- **Supported columns:**
  - DDInter format: `DDInterID_A`, `Drug_A`, `DDInterID_B`, `Drug_B`, `Level` (`Major`/`Moderate`/`Minor`), optional `Description`
  - Or generic format: `drug_a_id`, `drug_b_id`, `drug_a`, `drug_b`, `severity`, `description`, `confidence`, `source`
- **Output:** `app/data/interactions.json`

### 3. Allergy Cross-Reactivity Importer (`python -m app.data.import_allergies`)
- **Expected raw file:** `app/data/raw/allergy_cross_reactivity_raw.csv`
- **Supported columns:**
  - `class_id`, `display_name`, `allergen_keywords` (`|` separated), `member_drugs` (`|` separated), optional `cross_reactive_classes` (JSON or `target_class:risk_level:confidence` separated by `;`), `source`
- **Output:** `app/data/allergy_cross_reactivity.json`

### 4. Lab Reference Importer (`python -m app.data.import_labs`)
- **Expected raw file:** `app/data/raw/lab_references_raw.csv`
- **Supported columns:**
  - `canonical_test_name`, `aliases` (`|` separated), `standard_unit`, `unit`, `factor` (to standard unit), `offset` (default `0.0`), `normal_low`, `normal_high`, `decimals` (default `2`), `source`
  - Multiple unit rows for the same `canonical_test_name` are merged automatically into one lab entry.
- **Output:** `app/data/lab_references.json`
