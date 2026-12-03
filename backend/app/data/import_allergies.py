"""Importer converting raw allergy cross-reactivity CSV/TSV into allergy_cross_reactivity.json.

Usage:
    python -m app.data.import_allergies --input app/data/raw/allergy_cross_reactivity_raw.csv
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import re
from typing import Any

DEFAULT_DATA_DIR = Path(__file__).resolve().parent
DEFAULT_INPUT_PATH = DEFAULT_DATA_DIR / "raw" / "allergy_cross_reactivity_raw.csv"
DEFAULT_OUTPUT_PATH = DEFAULT_DATA_DIR / "allergy_cross_reactivity.json"


def _split_multi(raw: str | None) -> list[str]:
    if not raw or not raw.strip():
        return []
    return [item.strip().lower() for item in re.split(r"[|;]+", raw) if item.strip()]


def _parse_cross_reactive_targets(raw: str | None) -> list[dict[str, Any]]:
    if not raw or not raw.strip():
        return []
    stripped = raw.strip()
    if stripped.startswith("["):
        return list(json.loads(stripped))
    targets: list[dict[str, Any]] = []
    for item in stripped.split(";"):
        parts = [p.strip() for p in item.split(":") if p.strip()]
        if not parts:
            continue
        targets.append(
            {
                "target_class": parts[0],
                "risk_level": parts[1] if len(parts) > 1 else "cross_class",
                "confidence": float(parts[2]) if len(parts) > 2 else 0.84,
            }
        )
    return targets


def import_allergies_from_raw(
    input_path: Path = DEFAULT_INPUT_PATH,
    *,
    output_path: Path = DEFAULT_OUTPUT_PATH,
    source: str = "RxClass",
) -> Path:
    """Convert raw allergy class cross-reactivity CSV/TSV into allergy_cross_reactivity.json."""
    if not input_path.exists():
        raise FileNotFoundError(
            f"Raw allergy file not found at '{input_path}'. See app/data/README.md for expected format."
        )

    delimiter = "\t" if input_path.suffix.lower() == ".tsv" else ","
    with input_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = [dict(row) for row in csv.DictReader(handle, delimiter=delimiter)]

    classes: list[dict[str, Any]] = []
    for row in rows:
        class_id = (row.get("class_id") or "").strip()
        if not class_id:
            continue
        classes.append(
            {
                "class_id": class_id,
                "display_name": (row.get("display_name") or class_id).strip(),
                "allergen_keywords": _split_multi(row.get("allergen_keywords")),
                "member_drugs": _split_multi(row.get("member_drugs")),
                "cross_reactive_classes": _parse_cross_reactive_targets(
                    row.get("cross_reactive_classes")
                ),
                "source": (row.get("source") or "").strip() or source,
            }
        )

    payload = {
        "schema_version": "1.0",
        "source": source,
        "classes": classes,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    return output_path


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Import raw allergy cross-reactivity CSV/TSV into allergy_cross_reactivity.json."
    )
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT_PATH, help="Path to raw allergies CSV/TSV.")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT_PATH, help="Output JSON path.")
    parser.add_argument("--source", type=str, default="RxClass", help="Dataset source label.")
    args = parser.parse_args()

    written = import_allergies_from_raw(args.input, output_path=args.output, source=args.source)
    print(f"Imported allergy cross-reactivity classes to {written}")


if __name__ == "__main__":
    main()
