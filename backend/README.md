# Intelligent Medical Record Analysis and Diagnostic Conflict Detection — Backend

Backend API built with Python, FastAPI, SQLAlchemy 2.0, Pydantic v2, RapidFuzz, SQLite, Uvicorn, and Pytest.

> **Clinical Safety Notice:** This platform surfaces potential diagnostic conflicts, missing clinical context, and supporting document evidence (`status="needs_clinician_review"`). It does **not** make independent diagnoses or treatment decisions. All synthetic records are de-identified test fixtures.

## Key Capabilities

1. **Deterministic Normalization (`app/services/normalization.py`)** — Maps 60+ canonical drugs (brands, generics, salts, misspellings, and `rapidfuzz` fuzzy matching) and standardizes 21 laboratory tests across mixed units (`mg/dL <-> mmol/L`, `mg/dL <-> umol/L`, `g/dL <-> g/L`, `% <-> mmol/mol`, etc.). Unknown drugs and ambiguous units are never guessed and receive explicit low confidence.
2. **Rules-First Conflict Engine (`app/services/conflict_engine.py`)** — Detects `allergy_conflict` (including family/beta-lactam cross-reactivity), `drug_interaction` (from `app/data/interactions.json`), `contradictory_diagnosis`, `abnormal_lab`, `missing_info`, and `duplicate` (merged across documents) with traceable `FindingEvidence` rows and idempotent re-analysis.
3. **Document Ingestion (`app/services/extraction.py`)** — Accepts raw document text, extracts medications, labs, diagnoses, and allergies behind a `DocumentExtractor` interface (`MockDocumentExtractor` offline default or `LLMDocumentExtractor` via `.env`), preserves verbatim `source_excerpt`s in `record_provenance`, tracks `ProcessingStatus` (`pending -> processing -> completed | failed`), normalizes, and runs conflict detection automatically.
4. **Unified Timeline & Grounded Explanations (`app/services/summary_service.py`)** — Builds a date-sorted patient timeline with attached findings and optional plain-language explanations grounded strictly in `FindingEvidence` and labelled as AI-generated decision support, not a diagnosis.
5. **Ground-Truth Evaluation (`app/evaluation/evaluate.py`)** — Measures precision, recall, and F1 per finding type against `ground_truth.json` (7 planted conflicts + 3 normal-variation control cases).

## Project Structure

```text
backend/
    app/
        main.py                     # FastAPI app, CORS, Swagger/ReDoc, error handlers, lifespan
        api/routes/                 # Versioned v1 endpoints (health, patients, documents, analysis, summary, evaluation)
        core/
            config.py               # Environment settings (.env)
            openapi_export.py       # CLI exporter for openapi.json
        data/
            interactions.json       # Curated drug-drug interaction table
        database/
            connection.py           # SQLAlchemy 2.0 engine, SQLite PRAGMA foreign_keys=ON, get_db
            models.py               # ORM models + RecordProvenance
            seed.py                 # Synthetic 20-patient seeder + ground_truth.json generator
        evaluation/
            evaluate.py             # Precision/recall evaluation against ground_truth.json
        schemas/                    # Pydantic v2 response/request models & OpenAPI examples
        services/                   # Normalization, conflict engine, extraction, summary, patient queries
    tests/                          # Pytest suite
    ground_truth.json               # Planted conflict + normal-variation evaluation manifest
    openapi.json                    # Exported OpenAPI 3.1 schema with examples for every endpoint
    requirements.txt
    .env.example
    README.md
```

## Setup & Installation

From the `backend/` directory:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

On macOS/Linux:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### Environment Variables (`.env`)

- `DATABASE_URL` — SQLite URL (default: `sqlite:///./medical_records.db`)
- `CORS_ORIGINS` — JSON array or comma-separated origins for frontend dev servers (defaults include `http://localhost:3000`, `http://127.0.0.1:3000`, `http://localhost:5173`, `http://127.0.0.1:5173`)
- `SEED_SYNTHETIC_DATA` — Auto-seed synthetic patients on startup when DB is empty (`true`/`false`)
- `LLM_PROVIDER` — `mock` (default offline extractor/explainer), `openai`, `gemini`, or `auto`
- `LLM_API_KEY` — API key for external LLM provider (never hardcoded; leave empty for offline mock mode)
- `LLM_MODEL` — Model name when using an external provider (default: `gpt-4o-mini`)

## Seeding Synthetic Data

Populate 20 synthetic patients, 60 documents, clinical records, 7 planted conflicts, 3 normal-variation controls, and `ground_truth.json`:

```powershell
.\.venv\Scripts\python.exe -m app.database.seed --force
```

## Running the Server

```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --reload
```

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- Live OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`
- Regenerate static [openapi.json](openapi.json) at repo root:

```powershell
.\.venv\Scripts\python.exe -m app.core.openapi_export
```

## Running Tests & Evaluation

Run the full Pytest suite (runs offline with no API key required):

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Run the ground-truth evaluation report from CLI:

```powershell
.\.venv\Scripts\python.exe -m app.evaluation.evaluate
```

## API Endpoints

All routes are mounted under `/api/v1`. Every error response uses the standardized `ErrorResponse` schema (`error_code`, `message`, `details`, `timestamp`).

| Method | Path | Query / Body Parameters | Response Schema | Description |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | — | `HealthResponse` | Service & SQLite connectivity check |
| `GET` | `/api/v1/patients` | `skip`, `limit`, `search` | `PatientListResponse` | Paginated list of patients with optional ID/name search |
| `GET` | `/api/v1/patients/{patient_id}` | — | `PatientDetailResponse` | Patient demographics and linked medical documents |
| `GET` | `/api/v1/patients/{patient_id}/medications` | `skip`, `limit`, `drug_name`, `normalized_name` | `PatientMedicationsResponse` | Paginated medications with raw/normalized name filters |
| `GET` | `/api/v1/patients/{patient_id}/labs` | `skip`, `limit`, `test_name`, `date_from`, `date_to` | `PatientLabsResponse` | Paginated lab results with test name and date filters |
| `GET` | `/api/v1/patients/{patient_id}/diagnoses` | `skip`, `limit`, `status`, `name` | `PatientDiagnosesResponse` | Paginated diagnoses filtered by status (`active`/`revised`/`resolved`) or name |
| `GET` | `/api/v1/patients/{patient_id}/allergies` | `skip`, `limit`, `severity`, `substance` | `PatientAllergiesResponse` | Paginated allergies filtered by severity or substance |
| `GET` | `/api/v1/patients/{patient_id}/findings` | `skip`, `limit`, `severity`, `finding_type`, `status` | `PatientFindingsResponse` | Paginated conflict findings and evidence filtered by severity, type, or status |
| `POST` | `/api/v1/patients/{patient_id}/documents` | JSON body: `DocumentIngestRequest` | `DocumentIngestResponse` (`201`) | Ingest document text, extract records with excerpts, normalize, and analyze |
| `POST` | `/api/v1/patients/{patient_id}/analyze` | — | `PatientAnalysisResponse` | Idempotently normalize and run conflict detection for one patient |
| `POST` | `/api/v1/analyze-all` | — | `AnalyzeAllResponse` | Idempotently normalize and run conflict detection across all patients |
| `GET` | `/api/v1/patients/{patient_id}/summary` | `sort_order` (`asc`/`desc`), `include_explanations` | `PatientUnifiedSummaryResponse` | Unified chronological timeline with findings and optional AI-labelled explanations |
| `GET` | `/api/v1/evaluation/report` | `run_analysis` (`true`/`false`) | `EvaluationReportResponse` | Precision, recall, F1, false alarms, and normal-variation report vs `ground_truth.json` |
| `GET` | `/api/v1/reference/coverage` | — | `ReferenceCoverageResponse` | Reports loaded drug, interaction, allergy, and lab counts, sources, and fallback warnings |

## Importing External Reference Data

See [app/data/README.md](app/data/README.md) for dataset download links, license details, expected raw CSV/TSV schemas in `app/data/raw/`, and importer commands (`python -m app.data.import_drugs`, `import_interactions`, `import_allergies`, `import_labs`).
