"""Export the FastAPI OpenAPI 3.x specification to openapi.json at the repo root.

Usage:
    python -m app.core.openapi_export
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from app.main import app

DEFAULT_OPENAPI_PATH = Path(__file__).resolve().parents[2] / "openapi.json"


def export_openapi(output_path: Path = DEFAULT_OPENAPI_PATH) -> Path:
    """Serialize the FastAPI OpenAPI schema to disk with deterministic formatting."""
    schema = app.openapi()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(schema, indent=2) + "\n", encoding="utf-8")
    return output_path


def main() -> None:
    """CLI entry point for regenerating openapi.json."""
    parser = argparse.ArgumentParser(description="Export FastAPI OpenAPI schema to JSON.")
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OPENAPI_PATH,
        help="Destination path for openapi.json.",
    )
    args = parser.parse_args()
    written = export_openapi(args.output)
    print(f"Exported OpenAPI schema to {written}")


if __name__ == "__main__":
    main()
