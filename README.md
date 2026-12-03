# Medical Record Intelligence

Evidence-first clinical record analysis platform with a FastAPI backend (`/backend`) and React/TypeScript frontend (`/frontend`).

> **Synthetic & de-identified records only.** Medical Record Intelligence organizes records into chronological, source-linked timelines and flags potential conflicts, duplicate prescriptions, lab anomalies, and missing follow-ups for human review. It is not a medical device and does not diagnose or recommend treatment.

---

## 1. Clean Start (Empty Database by Default)

By default, `SEED_SYNTHETIC_DATA=false` and `ALLOW_RESET=false` in `backend/app/core/config.py` and `backend/.env.example`. When starting with a clean database, the API and UI start completely empty (`0` patients).

### Backend Setup & Start
```powershell
cd backend
Copy-Item .env.example .env   # optional: configure LLM_PROVIDER & LLM_API_KEY
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

### Frontend Setup & Start
```powershell
cd frontend
corepack pnpm install
corepack pnpm dev
```

Open `http://127.0.0.1:5173`, click **Open Workspace**, use **+ New Patient** (or `POST /api/v1/patients`), and upload or paste clinical text via **Upload & Ingestion**.

---

## 2. Demo & Evaluation Tools (Opt-In Only)

If you intentionally want to load the 20 synthetic demo patients and regenerate `backend/ground_truth.json`:

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.database.seed --force
```

---

## 3. Running Evaluation (Isolated Database)

Evaluation uses an isolated in-memory SQLite database seeded from `ground_truth.json` and **never modifies your main application database (`medical_records.db`)**:

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.evaluation.evaluate
```

Or via API:
- `GET /api/v1/evaluation/report?isolated=true` (default, safe on an empty workspace database)

---

## 4. Resetting the Main Database

To wipe all patient and clinical records cleanly back to an empty database:

```powershell
cd backend
.\.venv\Scripts\python.exe -m app.database.reset --force
```

Or enable the guarded HTTP endpoint (`ALLOW_RESET=true` in `backend/.env`, disabled `false` by default) and call:
- `POST /api/v1/reset`
