# MediTrace — Evidence-First Clinical Record Intelligence (Frontend Prototype)

> **Prototype — synthetic data only.** MediTrace organises fragmented clinical records into chronological, source-linked, reviewable information. It surfaces possible record issues for review by qualified healthcare professionals and does not diagnose, prescribe, or provide medical advice.

## Run Instructions

```bash
pnpm install
pnpm dev
```

To typecheck and build for production:

```bash
pnpm typecheck
pnpm build
```

## Interactive Demo Flow

1. **Overview Dashboard**: Inspect fictional patients (*Eleanor Vance*, *Marcus Thorne*, *Priya Nair*), record completeness scores, OCR failures awaiting retry, and the Priority Review Queue.
2. **Patient Workspace**: Open *Eleanor Vance* (`SYN-MRN-2041`) to inspect her chronological **Clinical Timeline**, **"What Changed?"** evolution diffs, **Patient History Time Machine**, **Imaging Reports**, and quarantined **Identity Verification Warning** (`doc-ev-7`).
3. **Upload & Document Library**: Test multi-document simulated upload, OCR failure & retry recovery (`doc-pn-3`), multilingual labels (`Spanish`, `Hindi`), version lineage (`original`, `revised`, `duplicate`, `superseded`), and **Natural-Language Record Search**.
4. **Reconciliation & Error Radar**: Inspect planted contradictions (Penicillin allergy vs. Amoxicillin-clavulanate, Warfarin + Clarithromycin, 6-week Chest CT with *"No result found in the records reviewed"*, SI-to-conventional Creatinine unit normalisation, and negation/family-history separation).
5. **Evidence, Graph & Audit**: Open the **Source-Page Evidence Viewer** (yellow `#FFF3B0` highlights on synthetic page previews), compare conflicting passages in **Evidence Duel**, explore **Evidence Constellation** and **Patient Knowledge Graph**, perform **Review Decisions** and **Mock Fact Corrections**, and watch the **Clinical Audit Trail** and mock re-evaluation update.
6. **Handover, Portal & Golden Bay**: Curate a source-linked **Smart Clinical Handover**, preview consent & RBAC controls, or run the **Golden Bay Emergency Simulation** (*Simulation only — no live emergency call, dispatch, GPS, hospital matching, or ambulance monitoring*).
7. **Near-Miss Replay & Benchmarks**: Step through the interactive Near-Miss Replay, try the Judge's Detective Challenge, and review labelled synthetic test-set benchmark metrics.

## Synthetic Data & Integration Boundaries

All patients, documents, extracted facts, knowledge rule references, and benchmark figures live in `src/data/syntheticFixtures.ts` and are accessed through `MediTraceDataAdapter` in `src/services/mediTraceAdapter.ts`.

Teammates' backend services can replace the `SyntheticMediTraceAdapter` implementation with HTTP calls to:
- **Document Ingestion & OCR**: PyMuPDF / Tesseract pipeline + schema-constrained LLM extraction (Pydantic).
- **Persistence & Graph Store**: PostgreSQL / Supabase + clinical graph model.
- **Reconciliation & Knowledge Services**: Validated drug–drug interaction, allergy, terminology, and follow-up engines.
- **Security & Sharing**: Authentication, server-side consent enforcement, encrypted transfer tokens, and persistent audit logging.
