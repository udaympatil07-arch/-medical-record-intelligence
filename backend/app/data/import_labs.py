"""Importer converting raw LOINC/UCUM lab reference CSV/TSV into lab_references.json.

Usage:
    python -m app.data.import_labs --input app/data/raw/lab_references_raw.csv
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import re
from typing import Any

DEFAULT_DATA_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT_PATH = DEFAULT_DATA_DIR / "raw" / "lab_references_raw.csv"
DEFAULT_OUTPUT_PATH = DEFAULT_DATA_DIR / "lab_references.json"


def _split_multi(raw: str | None) -> list[str]:
    if not raw or not raw.strip():
        return []
    return [item.strip().lower() for item in re.split(r"[|;]+", raw) if item.strip()]


def import_labs_from_raw(
    input_path: Path = DEFAULT_INPUT_PATH,
    *,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    source: str = "LOINC / UCUM",
) -> Path:
    """Convert raw lab reference CSV/TSV into lab_references.json."""
    if not input_path.exists():
        raise FileNotFoundError(
            f"Raw lab reference file not found at '{input_path}'. See app/data/README.md for expected format."
        )

    delimiter = "\t" if input_path.suffix.lower() == ".tsv" else ","
    with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = [dict(row) for row in csv.DictReader(handle, delimiter=delimiter)]

    by_test: dict[str, dict[str, Any]] = {}
    for row in rows:
        canonical = (row.get("canonical_test_name") or "").strip().lower()
        standard_unit = (row.get("standard_unit") or "").strip()
        if not canonical or not standard_unit:
            continue

        row_source = (row.get("source") or "").strip() or source
        entry = by_test.get(canonical)
        if entry is None:
            low_raw = (row.get("normal_low") or "").strip()
            high_raw = (row.get("normal_high") or "").strip()
            dec_raw = (row.get("decimals") or "").strip()
            entry = {
                "canonical_test_name": canonical,
                "aliases": [canonical],
                "standard_unit": standard_unit,
                "conversions": {standard_unit: {"factor": 1.0, "offset": 0.0}},
                "normal_low": float(low_raw) if low_raw else None,
                "normal_high": float(high_raw) if high_raw else None,
                "decimals": int(dec_raw) if dec_raw else 2,
                "source": row_source,
            }
            by_test[canonical] = entry

        existing_aliases = set(entry["aliases"])
        for alias in _split_multi(row.get("aliases")):
            if alias not in existing_aliases:
                entry["aliases"].append(alias)
                existing_aliases.add(alias)

        unit = (row.get("unit") or "").strip()
        factor_raw = (row.get("factor") or "").strip()
        offset_raw = (row.get("offset") or "").strip()
        if unit and factor_raw:
            factor = float(factor_raw)
            if factor <= 0:
                raise ValueError(f"Conversion factor must be positive for {canonical} ({unit}).")
            entry["conversions"][unit] = {
                "factor": factor,
                "offset": float(offset_raw) if offset_raw else 0.0,
            }

    payload = {
        "schema_version": "1.0",
        "source": source,
        "labs": list(by_test.values()),
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Import raw lab reference CSV/TSV into lab_references.json.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_PATH, help="Path to raw labs CSV/TSV.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH, help="Output JSON path.")
    parser.add_argument("--source", type=str, default="LOINC / UCUM", help="Dataset source label.")
    args = parser.parse_args()

    written = import_labs_from_raw(args.input, output_path=args.output, source=args.source)
    print(f"Imported lab references to {written}")


if __name__ == "__main__":
    main()
