"""Database reset utility and CLI for wiping all clinical and patient records cleanly.

Use carefully: this removes all patients, documents, clinical records, provenance, and findings.
Guarded by `ALLOW_RESET=true` when invoked via the API or default CLI.
"""

from __future__ import annotations

import argparse
import json
import sys

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.connection import SessionLocal, create_tables
from app.database.models import (
    Allergy,
    Diagnosis,
    Finding,
    FindingEvidence,
    LabResult,
    MedicalDocument,
    Medication,
    Patient,
    RecordProvenance,
)


def reset_database(db: Session) -> dict[str, int]:
    """Delete all clinical, provenance, finding, document, and patient rows in FK order."""
    counts = {
        "finding_evidence": int(db.execute(delete(FindingEvidence)).rowcount or 0),
        "findings": int(db.execute(delete(Finding)).rowcount or 0),
        "record_provenance": int(db.execute(delete(RecordProvenance)).rowcount or 0),
        "allergies": int(db.execute(delete(Allergy)).rowcount or 0),
        "diagnoses": int(db.execute(delete(Diagnosis)).rowcount or 0),
        "lab_results": int(db.execute(delete(LabResult)).rowcount or 0),
        "medications": int(db.execute(delete(Medication)).rowcount or 0),
        "medical_documents": int(db.execute(delete(MedicalDocument)).rowcount or 0),
        "patients": int(db.execute(delete(Patient)).rowcount or 0),
    }
    db.commit()
    return counts


def main() -> None:
    """CLI entry point for wiping the main application database cleanly."""
    parser = argparse.ArgumentParser(
        description="Reset the application SQLite database to an empty state (requires ALLOW_RESET=true or --force)."
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Bypass ALLOW_RESET=false check for intentional manual CLI resets.",
    )
    args = parser.parse_args()

    settings = get_settings()
    if not settings.allow_reset and not args.force:
        print(
            json.dumps(
                {
                    "status": "blocked",
                    "detail": "Reset disabled (ALLOW_RESET=false). Pass --force or set ALLOW_RESET=true.",
                },
                indent=2,
            ),
            file=sys.stderr,
        )
        raise SystemExit(1)

    create_tables()
    db = SessionLocal()
    try:
        deleted = reset_database(db)
        print(json.dumps({"status": "reset", "deleted": deleted}, indent=2))
    finally:
        db.close()


if __name__ == "__main__":
    main()
