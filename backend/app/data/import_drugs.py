"""Importer converting raw drug formulary / RxNorm / Indian brand CSVs into drug_master.json.

Usage:
    python -m app.data.import_drugs --input app/data/raw/drugs_raw.csv
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import re
from typing import Any

DEFAULT_DATA_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT_PATH = DEFAULT_DATA_DIR / "raw" / "drugs_raw.csv"
DEFAULT_OUTPUT_PATH = DEFAULT_DATA_DIR / "drug_master.json"


def _split_multi(raw: str | None) -> list[str]:
    if not raw or not raw.strip():
        return []
    parts = re.split(r"[|;]+", raw)
    return [p.strip().lower() for p in parts if p.strip()]


def _parse_bool(raw: str | None) -> bool:
    if not raw:
        return False
    return raw.strip().lower() in {"1", "true", "yes", "y"}


def _open_dict_reader(path: Path) -> tuple[list[dict[str, str]], list[str]]:
    delimiter = "\t" if path.suffix.lower() == ".tsv" else ","
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle, delimiter=delimiter)
        fieldnames = list(reader.fieldnames or [])
        rows = [dict(row) for row in reader]
    return rows, fieldnames


def import_drugs_from_raw(
    input_path: Path = DEFAULT_INPUT_PATH,
    *,
    indian_brands_path: Path | None = None,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    source: str = "RxNorm",
) -> Path:
    """Convert raw drug CSV/TSV (and optional Indian brands CSV) into drug_master.json."""
    if not input_path.exists():
        raise FileNotFoundError(
            f"Raw drug file not found at '{input_path}'. See app/data/README.md for expected format."
        )

    rows, _ = _open_dict_reader(input_path)
    by_canonical: dict[str, dict[str, Any]] = {}

    for row in rows:
        canonical = (row.get("canonical_name") or "").strip().lower()
        if not canonical:
            continue

        rxnorm_id = (row.get("rxnorm_id") or "").strip() or None
        drug_id = (row.get("drug_id") or "").strip() or (
            f"RXNORM:{rxnorm_id}" if rxnorm_id else f"DRUG:{canonical.replace(' ', '_')}"
        )
        row_source = (row.get("source") or "").strip() or source

        entry = by_canonical.get(canonical)
        if entry is None:
            entry = {
                "drug_id": drug_id,
                "canonical_name": canonical,
                "generic_names": [canonical],
                "brand_names": [],
                "indian_brands": [],
                "misspellings": [],
                "rxnorm_id": rxnorm_id,
                "drug_classes": [],
                "renally_cleared": _parse_bool(row.get("renally_cleared")),
                "source": row_source,
            }
            by_canonical[canonical] = entry

        for field in ("generic_names", "brand_names", "indian_brands", "misspellings", "drug_classes"):
            existing = set(entry[field])
            for val in _split_multi(row.get(field)):
                if val not in existing:
                    entry[field].append(val)
                    existing.add(val)

    if indian_brands_path is not None:
        if not indian_brands_path.exists():
            raise FileNotFoundError(f"Indian brands file not found at '{indian_brands_path}'.")
        brand_rows, _ = _open_dict_reader(indian_brands_path)
        for row in brand_rows:
            brand = (row.get("brand_name") or "").strip().lower()
            generic = (row.get("generic_name") or row.get("composition") or "").strip().lower()
            if not brand or not generic:
                continue
            target = by_canonical.get(generic)
            if target is not None and brand not in target["indian_brands"]:
                target["indian_brands"].append(brand)

    payload = {
        "schema_version": "1.0",
        "source": source,
        "drugs": list(by_canonical.values()),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Import raw drug master CSV/TSV into drug_master.json.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_PATH, help="Path to raw drugs CSV/TSV.")
    parser.add_argument("--indian-brands", type=Path, default=None, help="Optional Indian brands CSV.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH, help="Output JSON path.")
    parser.add_argument("--source", type=str, default="RxNorm", help="Dataset source label.")
    args = parser.parse_args()

    written = import_drugs_from_raw(
        args.input,
        indian_brands_path=args.indian_brands,
        output_path=args.output,
        source=args.source,
    )
    print(f"Imported drug master data to {written}")


if __name__ == "__main__":
    main()
