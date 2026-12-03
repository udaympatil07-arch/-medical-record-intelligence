# Medical Record Intelligence — Frontend

> **Synthetic & de-identified records only.** Surfaces possible clinical record discrepancies for clinician review and does not diagnose, prescribe, or provide medical advice.

## Run Instructions

```bash
pnpm install
pnpm dev
```

Typecheck and production build:

```bash
pnpm typecheck
pnpm build
```

## Live Backend Architecture

All workspace views (`Dashboard`, `Patient Workspace`, `Upload & Ingestion`, `Library & Search`, `Error Radar`, `Evidence Explorer`, `Handover & Portal`, `Validation & Benchmarks`) connect directly to the FastAPI backend via `/api/v1/*` (proxied to `http://127.0.0.1:8000` in [vite.config.ts](./vite.config.ts)):

- **Clean Empty Start:** On a fresh backend (`SEED_SYNTHETIC_DATA=false`), the workspace renders `"No patients yet. Add a patient or upload a document to begin"` and lets you create a patient (`+ New Patient` → `POST /api/v1/patients`) and upload clinical notes immediately.
- **Loading & Error States:** Displays loading states while connecting and retryable error states if the FastAPI backend is unreachable, with zero hardcoded sample patients or fallback fixtures.
- **Isolated Benchmarks:** `Validation & Benchmarks` triggers `GET /api/v1/evaluation/report`, which runs in an isolated in-memory evaluation database on the backend.
