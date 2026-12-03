"""Importer converting raw DDInter or generic DDI CSV/TSV files into interactions.json.

Usage:
    python -m app.data.import_interactions --input app/data/raw/ddinter_interactions.csv
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

DEFAULT_DATA_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT_PATH = DEFAULT_DATA_DIR / "raw" / "ddinter_interactions.csv"
DEFAULT_OUTPUT_PATH = DEFAULT_DATA_DIR / "interactions.json"
DEFAULT_DRUG_MASTER_PATH = DEFAULT_DATA_DIR / "drug_master.json"

_DDINTER_LEVEL_MAP: dict[str, tuple[str, float]] = {
    "major": ("high", 0.95),
    "moderate": ("medium", 0.88),
    "minor": ("low", 0.80),
}
_SEVERITY_RANK = {"critical": 4, "high": 3, "medium": 2, "low": 1}


def _load_drug_index(drug_master_path: Path | None) -> dict[str, str]:
    if drug_master_path is None or not drug_master_path.exists():
        return {}
    raw = json.loads(drug_master_path.read_text(encoding="utf-8"))
    index: dict[str, str] = {}
    for item in raw.get("drugs", []):
        canon = str(item["canonical_name"]).strip().lower()
        drug_id = str(item["drug_id"]).strip()
        index[canon] = drug_id
        for field in ("generic_names", "brand_names", "indian_brands"):
            for alias in item.get(field, ()):
                index.setdefault(str(alias).strip().lower(), drug_id)
    return index


def import_interactions_from_raw(
    input_path: Path = DEFAULT_INPUT_PATH,
    *,
    drug_master_path: Path | None = DEFAULT_DRUG_MASTER_PATH,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    source: str = "DDInter",
) -> Path:
    """Convert raw DDInter or generic interaction CSV/TSV into interactions.json."""
    if not input_path.exists():
        raise FileNotFoundError(
            f"Raw interaction file not found at '{input_path}'. See app/data/README.md for expected format."
        )

    delimiter = "\t" if input_path.suffix.lower() == ".tsv" else ","
    with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = [dict(row) for row in csv.DictReader(handle, delimiter=delimiter)]

    drug_id_index = _load_drug_index(drug_master_path)
    deduped: dict[tuple[str, str], dict[str, Any]] = {}

    for row in rows:
        drug_a = (row.get("Drug_A") or row.get("drug_a") or "").strip().lower()
        drug_b = (row.get("Drug_B") or row.get("drug_b") or "").strip().lower()
        if not drug_a or not drug_b or drug_a == drug_b:
            continue

        raw_level = (row.get("Level") or row.get("severity") or "").strip().lower()
        if raw_level in _DDINTER_LEVEL_MAP:
            severity, default_conf = _DDINTER_LEVEL_MAP[raw_level]
        elif raw_level in _SEVERITY_RANK:
            severity, default_conf = raw_level, 0.90
        else:
            # Skip ungraded/unknown interaction levels rather than inventing severity.
            continue

        confidence_raw = (row.get("confidence") or "").strip()
        confidence = float(confidence_raw) if confidence_raw else default_conf

        drug_a_id = (
            (row.get("DDInterID_A") or row.get("drug_a_id") or "").strip()
            or drug_id_index.get(drug_a)
            or f"DRUG:{drug_a.replace(' ', '_')}"
        )
        drug_b_id = (
            (row.get("DDInterID_B") or row.get("drug_b_id") or "").strip()
            or drug_id_index.get(drug_b)
            or f"DRUG:{drug_b.replace(' ', '_')}"
        )

        row_source = (row.get("source") or "").strip() or source
        description = (row.get("Description") or row.get("description") or "").strip()
        if not description:
            description = (
                f"Possible drug interaction ({raw_level}): concurrent {drug_a} and {drug_b} "
                f"listed in {row_source}. Needs clinician review."
            )

        pair_key = (min(drug_a, drug_b), max(drug_a, drug_b))
        candidate = {
            "drug_a_id": drug_a_id if drug_a <= drug_b else drug_b_id,
            "drug_b_id": drug_b_id if drug_a <= drug_b else drug_a_id,
            "drug_a": pair_key[0],
            "drug_b": pair_key[1],
            "severity": severity,
            "confidence": round(confidence, 4),
            "description": description,
            "source": row_source,
        }
        existing = deduped.get(pair_key)
        if existing is None or _SEVERITY_RANK[severity] > _SEVERITY_RANK[existing["severity"]]:
            deduped[pair_key] = candidate

    payload = {
        "schema_version": "1.0",
        "source": source,
        "interactions": list(deduped.values()),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Import raw DDInter/DDI CSV/TSV into interactions.json.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_PATH, help="Path to raw interactions CSV/TSV.")
    parser.add_argument("--drug-master", type=Path, default=DEFAULT_DRUG_MASTER_PATH, help="Optional drug_master.json.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH, help="Output JSON path.")
    parser.add_argument("--source", type=str, default="DDInter", help="Dataset source label.")
    args = parser.parse_args()

    written = import_interactions_from_raw(
        args.input,
        drug_master_path=args.drug_master,
        output_path=args.output,
        source=args.source,
    )
    print(f"Imported drug interactions to {written}")


if __name__ == "__main__":
    main()
