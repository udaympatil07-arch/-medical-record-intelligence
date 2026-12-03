"""Structured clinical data extraction and document ingestion pipeline."""

from __future__ import annotations

from abc import ABC, abstractmethod
import base64
from dataclasses import dataclass
from datetime import date, datetime, timezone
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Any
from uuid import uuid4
import zlib

logger = logging.getLogger(__name__)

import httpx
from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.database.models import (
    Allergy,
    Diagnosis,
    DiagnosisStatus,
    DocumentType,
    LabResult,
    MedicalDocument,
    Medication,
    ProcessingStatus,
    RecordProvenance,
)
from app.services.conflict_engine import PatientAnalysisResult, analyze_patient
from app.services.normalization import normalize_drug_name, normalize_lab_result


class DocumentExtractionError(Exception):
    """Raised when document text extraction or schema validation fails."""

    def __init__(self, message: str, *, document_id: str | None = None) -> None:
        super().__init__(message)
        self.document_id = document_id


class ExtractedMedication(BaseModel):
    """Strict schema for a medication extracted from document text."""

    drug_name: str = Field(min_length=1)
    dose_value: float | None = None
    dose_unit: str | None = None
    frequency: str | None = None
    start_date: date | None = None
    prescriber: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    source_excerpt: str = Field(min_length=1)

    @field_validator("drug_name", "source_excerpt")
    @classmethod
    def _strip_nonempty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty.")
        return cleaned


class ExtractedLabResult(BaseModel):
    """Strict schema for a laboratory result extracted from document text."""

    test_name: str = Field(min_length=1)
    value: float
    unit: str = Field(min_length=1)
    reference_low: float | None = None
    reference_high: float | None = None
    result_date: date | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    source_excerpt: str = Field(min_length=1)

    @field_validator("test_name", "unit", "source_excerpt")
    @classmethod
    def _strip_nonempty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty.")
        return cleaned


class ExtractedDiagnosis(BaseModel):
    """Strict schema for a diagnosis extracted from document text."""

    name: str = Field(min_length=1)
    status: DiagnosisStatus = DiagnosisStatus.ACTIVE
    recorded_date: date | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    source_excerpt: str = Field(min_length=1)

    @field_validator("name", "source_excerpt")
    @classmethod
    def _strip_nonempty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty.")
        return cleaned


class ExtractedAllergy(BaseModel):
    """Strict schema for an allergy extracted from document text."""

    substance: str = Field(min_length=1)
    reaction: str | None = None
    severity: str = Field(default="moderate", min_length=1)
    recorded_date: date | None = None
    confidence: float = Field(ge=0.0, le=1.0)
    source_excerpt: str = Field(min_length=1)

    @field_validator("substance", "severity", "source_excerpt")
    @classmethod
    def _strip_nonempty(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field must not be empty.")
        return cleaned


class DocumentExtractionPayload(BaseModel):
    """Strict JSON contract returned by any DocumentExtractor implementation."""

    medications: list[ExtractedMedication] = Field(default_factory=list)
    labs: list[ExtractedLabResult] = Field(default_factory=list)
    diagnoses: list[ExtractedDiagnosis] = Field(default_factory=list)
    allergies: list[ExtractedAllergy] = Field(default_factory=list)
    extraction_notes: list[str] = Field(default_factory=list)
    raw_text: str | None = None
    is_medical_imaging_without_report: bool = False
    extractor_used: str | None = None
    ocr_unavailable: bool = False


class DocumentExtractor(ABC):
    """Interface for extracting structured clinical records from document text."""

    @abstractmethod
    def extract(
        self,
        document_text: str,
        *,
        document_type: DocumentType,
        document_date: date | None = None,
    ) -> DocumentExtractionPayload:
        """Extract medications, labs, diagnoses, and allergies with source excerpts."""


_ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
_UNCERTAIN_CUE_RE = re.compile(
    r"\b(possible|uncertain|unclear|unverified|suspected|illegible|approx)\b|\?",
    re.IGNORECASE,
)
_DOSE_RE = re.compile(
    r"(?P<val>\d+(?:\.\d+)?)\s*(?P<unit>mg|mcg|ug|g|mL|ml|IU|units?)\b",
    re.IGNORECASE,
)
_PRESCRIBER_RE = re.compile(r"\b(?:by|prescribed by|provider|md)\s*:?\s*(Dr\.?\s+[A-Z][A-Za-z.\- ]+)", re.IGNORECASE)
_DR_FALLBACK_RE = re.compile(r"\b(Dr\.?\s+[A-Z][A-Za-z.\-]+(?:\s+[A-Z][A-Za-z.\-]+)?)\b")
_REF_RANGE_RE = re.compile(
    r"(?:ref(?:erence)?\s*(?:range)?\s*[:=]?\s*|\[|\()\s*(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)\s*(?:\]|\)|[A-Za-z/%^0-9]*)"
    r"|(?:\s(\d+(?:\.\d+)?)\s*[-–]\s*(\d+(?:\.\d+)?)\s*$)",
    re.IGNORECASE,
)
_LAB_VALUE_RE = re.compile(
    r"^(?:lab|result|test)\s*:\s*(?P<name>[A-Za-z0-9\s\-+/()]+?)\s*(?:[:=]\s*|\s+)"
    r"(?P<val>-?\d+(?:\.\d+)?)\s*(?P<unit>%|mmol/mol|mmol/L|umol/L|µmol/L|μmol/L|mg/dL|g/dL|g/L|mEq/L|uIU/mL|mIU/L|ng/mL|pg/mL|U/L|IU/L|10\^9/L|10\^3/uL|cells/uL|/cumm|/uL|fL|pg|mm/hr|mL/min/1\.73m2|mL/min|[A-Za-z/%^0-9]+)",
    re.IGNORECASE,
)
_LAB_COLON_RE = re.compile(
    r"^(?P<name>[A-Za-z][A-Za-z0-9\s\-+/()]{1,45}?)\s*:\s*(?P<val>-?\d+(?:\.\d+)?)\s*"
    r"(?P<unit>%|mmol/mol|mmol/L|umol/L|µmol/L|μmol/L|mg/dL|g/dL|g/L|mEq/L|uIU/mL|mIU/L|ng/mL|pg/mL|U/L|IU/L|10\^9/L|10\^3/uL|cells/uL|/cumm|/uL|fL|pg|mm/hr|mL/min/1\.73m2|mL/min|[A-Za-z/%^0-9]+)",
    re.IGNORECASE,
)
_FREQUENCY_RE = re.compile(
    r"\b(once daily(?: at bedtime| before breakfast)?|twice daily|three times daily|four times daily|"
    r"every \d+ hours(?: as needed)?|q\d+h|daily|bid|tid|qid|qd|od|bd|tds|hs|prn|as needed|at bedtime)\b",
    re.IGNORECASE,
)
_MED_PREFIX_RE = re.compile(
    r"^(?:rx|medication|med|prescribed|prescription|discharge rx|active rx)\s*[:\-–]\s*(.+)$",
    re.IGNORECASE,
)
_MED_FORM_PREFIX_RE = re.compile(
    r"^(?:\d+[.)]\s*)?(?:tab\.?|tablet|cap\.?|capsule|inj\.?|injection|syr\.?|syrup|susp\.?|ointment|drops?)\s+(.+)$",
    re.IGNORECASE,
)
_MED_NATURAL_RE = re.compile(
    r"^(?:\d+[.)]\s*)?(?P<body>[A-Za-z][A-Za-z0-9\s\-+()]{1,50}?\b\d+(?:\.\d+)?\s*(?:mg|mcg|ug|g|mL|ml|IU|units?)\b(?![/%]).*)$",
    re.IGNORECASE,
)
_DIAG_PREFIX_RE = re.compile(
    r"^(?:diagnosis|diagnoses|dx|assessment|problem|impression|k/c/o|known case of|diagnosed with)\s*(?:[:\-–]|\s)\s*(.+)$",
    re.IGNORECASE,
)
_ALLERGY_PREFIX_RE = re.compile(
    r"^(?:allergy|allergies|adverse reaction)\s*[:\-–]\s*(.+)$",
    re.IGNORECASE,
)
_ALLERGY_NATURAL_RE = re.compile(
    r"^(?:allergic to|allergy to)\s+(.+)$",
    re.IGNORECASE,
)
_LAB_NATURAL_RE = re.compile(
    r"^(?P<name>[A-Za-z][A-Za-z0-9\s\-+/()]{1,45}?)\s*(?:[:=\-–]\s*|\s+)"
    r"(?P<val>-?\d+(?:\.\d+)?)\s*"
    r"(?P<unit>%|mmol/mol|mmol/L|umol/L|µmol/L|μmol/L|mg/dL|g/dL|g/L|mEq/L|uIU/mL|mIU/L|ng/mL|pg/mL|U/L|IU/L|10\^9/L|10\^3/uL|cells/uL|/cumm|/uL|fL|pg|mm/hr|mL/min/1\.73m2|mL/min)(?=\s|$|[),;])",
    re.IGNORECASE,
)
_METADATA_FIELD_NAMES = frozenset(
    {
        "age",
        "dob",
        "date",
        "report date",
        "upload date",
        "phone",
        "fax",
        "mrn",
        "patient",
        "patient id",
        "id",
        "sample id",
        "page",
        "doctor",
        "physician",
        "hospital",
        "clinic",
        "weight",
        "height",
    }
)
_LAB_VALUE_LINE_RE = re.compile(
    r"^(?P<val>-?\d+(?:\.\d+)?)\s*"
    r"(?P<unit>%|mmol/mol|mmol/L|umol/L|µmol/L|μmol/L|mg/dL|g/dL|g/L|mEq/L|uIU/mL|mIU/L|ng/mL|pg/mL|U/L|IU/L|10\^9/L|10\^3/uL|cells/uL|/cumm|/uL|fL|pg|mm/hr|mL/min/1\.73m2|mL/min)\b",
    re.IGNORECASE,
)
_SECTION_HEADER_RE = re.compile(
    r"^(?P<sec>medications?|prescriptions?|rx|labs?|lab results?|tests?|diagnos[ei]s|allerg(?:y|ies))\s*:\s*$",
    re.IGNORECASE,
)


def _mime_to_extension(mime_type: str | None) -> str:
    lowered = (mime_type or "").split(";", 1)[0].strip().lower()
    return {
        "image/png": ".png",
        "image/jpeg": ".jpg",
        "image/jpg": ".jpg",
        "image/bmp": ".bmp",
        "image/tiff": ".tiff",
        "image/webp": ".webp",
    }.get(lowered, ".png")


def compute_text_quality(text: str | None) -> float:
    """Compute a normalized readability/quality score (0.0-1.0) for extracted text."""
    if not text or not text.strip():
        return 0.0
    stripped = text.strip()
    non_ws = [ch for ch in stripped if not ch.isspace()]
    if not non_ws:
        return 0.0
    alnum_count = sum(1 for ch in non_ws if ch.isalnum())
    alnum_ratio = alnum_count / len(non_ws)
    words = [w.strip(".,:;!?()[]{}\"'") for w in stripped.split()]
    valid_words = [
        w for w in words
        if len(w) >= 2 and any(ch.isalpha() for ch in w)
    ]
    if not words:
        return 0.0
    word_ratio = len(valid_words) / len(words)
    length_factor = min(1.0, len(valid_words) / 8.0)
    score = (0.45 * alnum_ratio) + (0.35 * word_ratio) + (0.20 * length_factor)
    return round(max(0.0, min(1.0, score)), 2)


def _find_tesseract_binary() -> str | None:
    """Locate the Tesseract CLI executable on PATH or standard Windows install directories."""
    on_path = shutil.which("tesseract")
    if on_path:
        return on_path
    if sys.platform == "win32":
        candidates = (
            os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Tesseract-OCR", "tesseract.exe"),
            os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Tesseract-OCR", "tesseract.exe"),
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Tesseract-OCR", "tesseract.exe"),
        )
        for path in candidates:
            if path and os.path.isfile(path):
                return path
    return None


def get_available_ocr_engine(mime_type: str | None = None) -> str | None:
    """Return the name of an available local OCR/text extractor for the MIME type, or None."""
    lowered = (mime_type or "").split(";", 1)[0].strip().lower()
    if lowered == "text/plain":
        return "utf8_text"
    if lowered == "application/pdf":
        return "pdf_text"
    if _find_tesseract_binary():
        return "tesseract"
    if sys.platform == "win32":
        return "windows_ocr"
    return None


def _extract_text_with_tesseract(image_bytes: bytes, mime_type: str | None = None) -> tuple[str, bool]:
    """Run local Tesseract CLI/pytesseract OCR if installed; returns (text, engine_available)."""
    tesseract_bin = _find_tesseract_binary()
    if not tesseract_bin or not image_bytes:
        return "", False
    suffix = _mime_to_extension(mime_type)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
            handle.write(image_bytes)
            tmp_path = handle.name
        proc = subprocess.run(
            [tesseract_bin, tmp_path, "stdout"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            check=False,
        )
        if proc.returncode != 0:
            logger.warning("Tesseract OCR exited with %s: %s", proc.returncode, proc.stderr.strip())
            return "", True
        return "\n".join(line.strip() for line in proc.stdout.splitlines() if line.strip()), True
    except Exception as exc:
        logger.warning("Tesseract OCR failed: %s", exc)
        return "", False
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _extract_ocr_text_from_image_bytes(image_bytes: bytes, mime_type: str | None = None) -> str:
    """Extract readable text from an image locally using Tesseract (preferred) or Windows WinRT OCR."""
    tess_text, tess_available = _extract_text_with_tesseract(image_bytes, mime_type=mime_type)
    if tess_available:
        return tess_text
    if not image_bytes or sys.platform != "win32":
        return ""
    suffix = _mime_to_extension(mime_type)
    tmp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as handle:
            handle.write(image_bytes)
            tmp_path = handle.name

        escaped = tmp_path.replace("'", "''")
        ps_script = f"""
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {{ $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' }})[0]
function Await($WinRtTask, $ResultType) {{
    $asTask = $asTaskGeneric.MakeGenericMethod($ResultType)
    $netTask = $asTask.Invoke($null, @($WinRtTask))
    $netTask.Wait(-1) | Out-Null
    $netTask.Result
}}
[Windows.Storage.StorageFile, Windows.Storage, ContentType=WindowsRuntime] | Out-Null
[Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType=WindowsRuntime] | Out-Null
[Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType=WindowsRuntime] | Out-Null
$file = Await ([Windows.Storage.StorageFile]::GetFileFromPathAsync('{escaped}')) ([Windows.Storage.StorageFile])
$stream = Await ($file.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
$decoder = Await ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
$bitmap = Await ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
$engine = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if ($null -eq $engine) {{ exit 0 }}
$result = Await ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
foreach ($line in $result.Lines) {{
    [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
    Write-Output $line.Text
}}
"""
        proc = subprocess.run(
            ["powershell", "-NoProfile", "-Command", ps_script],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=20,
            check=False,
        )
        if proc.returncode != 0:
            logger.warning("Local image OCR exited with %s: %s", proc.returncode, proc.stderr.strip())
            return ""
        return "\n".join(line.strip() for line in proc.stdout.splitlines() if line.strip())
    except Exception as exc:
        logger.warning("Local image OCR failed: %s", exc)
        return ""
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _extract_pdf_literals(content: bytes) -> list[str]:
    text = content.decode("latin-1", errors="ignore")
    chunks: list[str] = []
    for match in re.finditer(r"\(([^()\\]*(?:\\.[^()\\]*)*)\)\s*(?:Tj|'|\"|\])", text):
        raw = match.group(1)
        unescaped = (
            raw.replace(r"\(", "(")
            .replace(r"\)", ")")
            .replace(r"\\", "\\")
            .replace(r"\n", "\n")
            .replace(r"\r", "\n")
            .replace(r"\t", " ")
        )
        cleaned = unescaped.strip()
        if cleaned and any(ch.isalpha() for ch in cleaned):
            chunks.append(cleaned)
    return chunks


def _extract_text_from_pdf_bytes(pdf_bytes: bytes) -> str:
    """Best-effort pure-Python text extraction from PDF content streams."""
    if not pdf_bytes:
        return ""
    fragments: list[str] = []
    for stream_match in re.finditer(rb"stream[\r\n]+(.*?)[\r\n]+endstream", pdf_bytes, re.DOTALL):
        stream_data = stream_match.group(1)
        candidates = [stream_data]
        try:
            candidates.append(zlib.decompress(stream_data))
        except zlib.error:
            pass
        for cand in candidates:
            fragments.extend(_extract_pdf_literals(cand))
    if not fragments:
        fragments.extend(_extract_pdf_literals(pdf_bytes))
    return "\n".join(fragments)


def extract_text_from_binary(file_base64: str, mime_type: str | None = None) -> str:
    """Decode base64 image/PDF/text payload and extract readable text locally."""
    if not file_base64 or not file_base64.strip():
        return ""
    try:
        raw_bytes = base64.b64decode(file_base64.strip(), validate=False)
    except Exception:
        return ""
    lowered = (mime_type or "").split(";", 1)[0].strip().lower()
    if lowered == "text/plain":
        return raw_bytes.decode("utf-8", errors="replace").strip()
    if lowered == "application/pdf":
        return _extract_text_from_pdf_bytes(raw_bytes).strip()
    if lowered.startswith("image/") or not lowered:
        return _extract_ocr_text_from_image_bytes(raw_bytes, mime_type=lowered or "image/png").strip()
    return ""


def _extract_date(line: str, fallback: date | None) -> date | None:
    match = _ISO_DATE_RE.search(line)
    if match:
        try:
            return date.fromisoformat(match.group(1))
        except ValueError:
            return fallback
    return fallback


def _adjust_confidence(base: float, line: str) -> float:
    if _UNCERTAIN_CUE_RE.search(line):
        return round(min(base, 0.55), 2)
    return round(base, 2)


def _coalesce_ocr_lines(raw_lines: list[str]) -> list[str]:
    """Merge vertically split OCR table rows (e.g. test name on line i, value+unit on line i+1)."""
    cleaned = [ln.strip().lstrip("-*• ").strip() for ln in raw_lines]
    merged: list[str] = []
    i = 0
    while i < len(cleaned):
        cur = cleaned[i]
        if not cur:
            merged.append("")
            i += 1
            continue
        if (
            i + 1 < len(cleaned)
            and cleaned[i + 1]
            and len(cur) <= 45
            and not cur.endswith(":")
            and not any(ch.isdigit() for ch in cur)
            and not _SECTION_HEADER_RE.match(cur)
            and _LAB_VALUE_LINE_RE.match(cleaned[i + 1])
        ):
            combined = f"{cur}: {cleaned[i + 1]}"
            i += 2
            merged.append(combined)
            continue
        merged.append(cur)
        i += 1
    return merged


class MockDocumentExtractor(DocumentExtractor):
    """Offline deterministic rule-based extractor implementing DocumentExtractor."""

    def extract(
        self,
        document_text: str,
        *,
        document_type: DocumentType,
        document_date: date | None = None,
    ) -> DocumentExtractionPayload:
        if not isinstance(document_text, str) or not document_text.strip():
            raise DocumentExtractionError("Document text cannot be empty.")

        medications: list[ExtractedMedication] = []
        labs: list[ExtractedLabResult] = []
        diagnoses: list[ExtractedDiagnosis] = []
        allergies: list[ExtractedAllergy] = []
        notes: list[str] = [
            f"Extracted offline via MockDocumentExtractor for document_type={document_type.value}."
        ]

        current_section: str | None = None
        for line in _coalesce_ocr_lines(document_text.splitlines()):
            if not line:
                current_section = None
                continue

            sec_match = _SECTION_HEADER_RE.match(line)
            if sec_match:
                sec = sec_match.group("sec").lower()
                if sec.startswith(("med", "presc", "rx")):
                    current_section = "medications"
                elif sec.startswith(("lab", "test")):
                    current_section = "labs"
                elif sec.startswith("diag"):
                    current_section = "diagnoses"
                elif sec.startswith("allerg"):
                    current_section = "allergies"
                continue

            # 1. Allergies (explicit prefix, standalone NKDA, or natural phrasing)
            allergy_match = _ALLERGY_PREFIX_RE.match(line) or _ALLERGY_NATURAL_RE.match(line)
            if allergy_match or re.match(r"^(?:nkda|no known (?:drug )?allergies)\b", line, re.IGNORECASE):
                body = allergy_match.group(1).strip() if allergy_match else line
                allergy_item = self._parse_allergy_line(body, line, document_date)
                if allergy_item is not None:
                    allergies.append(allergy_item)
                continue

            # 2. Diagnoses (explicit prefix or natural diagnosis cues)
            diag_match = _DIAG_PREFIX_RE.match(line)
            if diag_match:
                diag_item = self._parse_diagnosis_line(diag_match.group(1).strip(), line, document_date)
                if diag_item is not None:
                    diagnoses.append(diag_item)
                continue

            # 3. Labs before unprefixed medication matching so concentration units (mg/dL, %) win cleanly
            lab_match = _LAB_VALUE_RE.match(line) or _LAB_COLON_RE.match(line) or _LAB_NATURAL_RE.match(line)
            if lab_match:
                lab_item = self._parse_lab_match(lab_match, line, document_date)
                if lab_item is not None:
                    labs.append(lab_item)
                continue

            # 4. Medications (explicit prefix, dosage-form prefix like Tab./Cap., or `<Drug> <dose><unit>`)
            med_match = (
                _MED_PREFIX_RE.match(line)
                or _MED_FORM_PREFIX_RE.match(line)
                or _MED_NATURAL_RE.match(line)
            )
            if med_match:
                med_body = (
                    med_match.group("body").strip()
                    if "body" in med_match.re.groupindex
                    else med_match.group(1).strip()
                )
                med_item = self._parse_medication_line(med_body, line, document_date)
                if med_item is not None:
                    medications.append(med_item)
                continue

            # 5. Section-scoped fallback items under explicit Allergies/Diagnoses/Medications headers
            if current_section == "allergies":
                allergy_item = self._parse_allergy_line(line, line, document_date)
                if allergy_item is not None:
                    allergies.append(allergy_item)
            elif current_section == "diagnoses":
                diag_item = self._parse_diagnosis_line(line, line, document_date)
                if diag_item is not None:
                    diagnoses.append(diag_item)
            elif current_section == "medications":
                med_item = self._parse_medication_line(line, line, document_date)
                if med_item is not None:
                    medications.append(med_item)

        return DocumentExtractionPayload(
            medications=medications,
            labs=labs,
            diagnoses=diagnoses,
            allergies=allergies,
            extraction_notes=notes,
            raw_text=document_text,
            extractor_used="offline_rule_parser",
        )

    def _parse_medication_line(
        self,
        body: str,
        source_excerpt: str,
        document_date: date | None,
    ) -> ExtractedMedication | None:
        cleaned_body = body.strip()
        if not cleaned_body:
            return None

        start_dt = _extract_date(cleaned_body, document_date)
        dose_match = _DOSE_RE.search(cleaned_body)
        dose_val = float(dose_match.group("val")) if dose_match else None
        dose_unit = dose_match.group("unit") if dose_match else None

        freq_match = _FREQUENCY_RE.search(cleaned_body)
        frequency = freq_match.group(1).strip() if freq_match else None

        presc_match = _PRESCRIBER_RE.search(cleaned_body) or _DR_FALLBACK_RE.search(cleaned_body)
        prescriber = presc_match.group(1).strip().rstrip(".,;)") if presc_match else None

        # Drug name precedes dose, parenthetical metadata, frequency, or comma.
        cutoff = len(cleaned_body)
        for pattern_match in (dose_match, freq_match, presc_match):
            if pattern_match and pattern_match.start() < cutoff:
                cutoff = pattern_match.start()
        paren_idx = cleaned_body.find("(")
        if paren_idx != -1 and paren_idx < cutoff:
            cutoff = paren_idx
        comma_idx = cleaned_body.find(",")
        if comma_idx != -1 and comma_idx < cutoff:
            cutoff = comma_idx

        drug_name = cleaned_body[:cutoff].strip(" -:;,.")
        drug_name = _UNCERTAIN_CUE_RE.sub("", drug_name).strip(" -:;,.")
        if not drug_name:
            drug_name = cleaned_body.split()[0]

        drug_norm = normalize_drug_name(drug_name)
        base_conf = 0.94 if drug_norm.matched else 0.45
        if dose_val is None or frequency is None or prescriber is None:
            base_conf = min(base_conf, 0.78)
        confidence = _adjust_confidence(base_conf, source_excerpt)

        return ExtractedMedication(
            drug_name=drug_name,
            dose_value=dose_val,
            dose_unit=dose_unit,
            frequency=frequency,
            start_date=start_dt,
            prescriber=prescriber,
            confidence=confidence,
            source_excerpt=source_excerpt,
        )

    def _parse_lab_match(
        self,
        match: re.Match[str],
        source_excerpt: str,
        document_date: date | None,
    ) -> ExtractedLabResult | None:
        test_name = match.group("name").strip(" -:")
        if test_name.lower() in _METADATA_FIELD_NAMES:
            return None
        val = float(match.group("val"))
        unit = match.group("unit").strip()
        ref_match = _REF_RANGE_RE.search(source_excerpt)
        if ref_match:
            low_str = ref_match.group(1) or ref_match.group(3)
            high_str = ref_match.group(2) or ref_match.group(4)
            ref_low = float(low_str) if low_str is not None else None
            ref_high = float(high_str) if high_str is not None else None
        else:
            ref_low = None
            ref_high = None
        result_dt = _extract_date(source_excerpt, document_date)

        lab_norm = normalize_lab_result(test_name, val, unit)
        base_conf = 0.95 if lab_norm.matched else 0.45
        confidence = _adjust_confidence(base_conf, source_excerpt)

        return ExtractedLabResult(
            test_name=test_name,
            value=val,
            unit=unit,
            reference_low=ref_low,
            reference_high=ref_high,
            result_date=result_dt,
            confidence=confidence,
            source_excerpt=source_excerpt,
        )

    def _parse_diagnosis_line(
        self,
        body: str,
        source_excerpt: str,
        document_date: date | None,
    ) -> ExtractedDiagnosis | None:
        if not body:
            return None
        recorded_dt = _extract_date(body, document_date)
        lowered = body.lower()
        status = DiagnosisStatus.ACTIVE
        if "resolved" in lowered:
            status = DiagnosisStatus.RESOLVED
        elif "revised" in lowered or "ruled out" in lowered:
            status = DiagnosisStatus.REVISED

        name = re.split(r"\s*(?:\(|\[|—|--|-|;)", body, maxsplit=1)[0].strip()
        if not name:
            name = body.strip()

        confidence = _adjust_confidence(0.92, source_excerpt)
        return ExtractedDiagnosis(
            name=name,
            status=status,
            recorded_date=recorded_dt,
            confidence=confidence,
            source_excerpt=source_excerpt,
        )

    def _parse_allergy_line(
        self,
        body: str,
        source_excerpt: str,
        document_date: date | None,
    ) -> ExtractedAllergy | None:
        if not body:
            return None
        recorded_dt = _extract_date(body, document_date)
        lowered = body.lower()

        if "nkda" in lowered or "no known" in lowered:
            return ExtractedAllergy(
                substance="No Known Drug Allergies (NKDA)",
                reaction="None",
                severity="none",
                recorded_date=recorded_dt,
                confidence=0.96,
                source_excerpt=source_excerpt,
            )

        severity = "moderate"
        for candidate_sev in ("severe", "moderate", "mild", "none"):
            if re.search(rf"\b{candidate_sev}\b", lowered):
                severity = candidate_sev
                break

        # Extract substance before reaction separator or parenthetical details.
        cleaned_main = re.split(r"\s*(?:\(|\[)", body, maxsplit=1)[0].strip()
        parts = re.split(r"\s*(?:—|--|-|:|,)\s*", cleaned_main, maxsplit=1)
        substance = parts[0].strip()
        reaction = parts[1].strip() if len(parts) > 1 and parts[1].strip() else None

        if not reaction:
            paren = re.search(r"\(([^)]+)\)", body)
            if paren:
                tokens = [
                    tok.strip()
                    for tok in paren.group(1).split(",")
                    if tok.strip()
                    and tok.strip().lower() not in {"severe", "moderate", "mild", "none"}
                    and not _ISO_DATE_RE.fullmatch(tok.strip())
                ]
                if tokens:
                    reaction = ", ".join(tokens)

        confidence = _adjust_confidence(0.93, source_excerpt)
        return ExtractedAllergy(
            substance=substance,
            reaction=reaction,
            severity=severity,
            recorded_date=recorded_dt,
            confidence=confidence,
            source_excerpt=source_excerpt,
        )


class LLMDocumentExtractor(DocumentExtractor):
    """External LLM-backed structured extractor behind the DocumentExtractor interface."""

    def __init__(
        self,
        *,
        provider: str,
        api_key: str,
        model: str,
        base_url: str | None = None,
        timeout_seconds: float = 30.0,
    ) -> None:
        if not api_key or not api_key.strip():
            raise DocumentExtractionError(
                f"LLM_API_KEY is required when LLM_PROVIDER='{provider}'."
            )
        self.provider = provider.strip().lower()
        self.api_key = api_key.strip()
        self.model = model
        self.base_url = base_url.strip().rstrip("/") if base_url else None
        self.timeout_seconds = timeout_seconds

    def extract(
        self,
        document_text: str,
        *,
        document_type: DocumentType,
        document_date: date | None = None,
        file_base64: str | None = None,
        mime_type: str | None = None,
    ) -> DocumentExtractionPayload:
        has_text = isinstance(document_text, str) and bool(document_text.strip())
        has_file = isinstance(file_base64, str) and bool(file_base64.strip())
        if not has_text and not has_file:
            raise DocumentExtractionError("Document text or binary file payload cannot be empty.")

        schema = DocumentExtractionPayload.model_json_schema()
        system_prompt = (
            "You are a clinical information extraction assistant. Extract only explicitly "
            "stated medications, lab results, diagnoses, and allergies from the provided document. "
            "Never invent missing values or guess uncertain terms; reflect uncertainty with a "
            "lower confidence score (0.0-1.0). Include the exact verbatim source_excerpt for "
            "every extracted item. If reading an image or scanned PDF, also include the full verbatim "
            "transcribed text in raw_text, and set is_medical_imaging_without_report=true ONLY if it "
            "is a diagnostic imaging study (X-ray, CT, MRI, ultrasound) with no readable report text. "
            "Return strictly valid JSON matching the schema."
        )
        user_prompt = (
            f"Document type: {document_type.value}\n"
            f"Document date: {document_date.isoformat() if document_date else 'unknown'}\n\n"
            + (f"Document text:\n{document_text}" if has_text else "Extract all clinical items visible in the attached image or PDF.")
        )

        try:
            if self.provider == "openai":
                raw_json = self._call_openai(
                    system_prompt,
                    user_prompt,
                    schema,
                    file_base64=file_base64 if has_file else None,
                    mime_type=mime_type,
                )
            elif self.provider == "gemini":
                raw_json = self._call_gemini(
                    system_prompt,
                    user_prompt,
                    schema,
                    file_base64=file_base64 if has_file else None,
                    mime_type=mime_type,
                )
            else:
                raise DocumentExtractionError(f"Unsupported LLM provider '{self.provider}'.")
            parsed = DocumentExtractionPayload.model_validate_json(raw_json)
            return parsed.model_copy(
                update={
                    "raw_text": parsed.raw_text or (document_text if has_text else None),
                    "extractor_used": parsed.extractor_used or f"{self.provider}:{self.model}",
                }
            )
        except (httpx.TimeoutException, httpx.ConnectError) as exc:
            return self._handle_llm_binary_or_text_fallback(
                document_text=document_text,
                document_type=document_type,
                document_date=document_date,
                has_file=has_file,
                file_base64=file_base64,
                mime_type=mime_type,
                reason=type(exc).__name__,
                exc=exc,
            )
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code in {401, 403, 404, 429, 500, 502, 503, 504}:
                return self._handle_llm_binary_or_text_fallback(
                    document_text=document_text,
                    document_type=document_type,
                    document_date=document_date,
                    has_file=has_file,
                    file_base64=file_base64,
                    mime_type=mime_type,
                    reason=f"HTTP {exc.response.status_code}",
                    exc=exc,
                )
            raise DocumentExtractionError(f"LLM extraction failed: {exc}") from exc
        except (httpx.HTTPError, KeyError, IndexError, TypeError, ValidationError, json.JSONDecodeError) as exc:
            raise DocumentExtractionError(f"LLM extraction failed: {exc}") from exc

    def _handle_llm_binary_or_text_fallback(
        self,
        *,
        document_text: str,
        document_type: DocumentType,
        document_date: date | None,
        has_file: bool,
        file_base64: str | None,
        mime_type: str | None,
        reason: str,
        exc: Exception,
    ) -> DocumentExtractionPayload:
        ocr_text = extract_text_from_binary(file_base64 or "", mime_type) if has_file else ""
        ocr_engine = get_available_ocr_engine(mime_type) if has_file else None
        combined_text = "\n".join(part for part in (document_text.strip(), ocr_text.strip()) if part)

        if combined_text:
            resolved_engine = ocr_engine if ocr_text else "offline_rule_parser"
            logger.warning(
                "LLM extraction unavailable (%s); falling back to %s.",
                reason,
                resolved_engine,
            )
            payload = self._fallback_extract(
                combined_text,
                document_type=document_type,
                document_date=document_date,
                reason=f"{reason} + {resolved_engine}" if ocr_text else reason,
            )
            return payload.model_copy(
                update={
                    "raw_text": combined_text,
                    "extractor_used": resolved_engine,
                }
            )

        if has_file:
            if ocr_engine is None:
                logger.warning(
                    "Vision LLM failed (%s) and no local OCR engine (Tesseract / Windows OCR) is installed/available.",
                    reason,
                )
                return DocumentExtractionPayload(
                    raw_text=None,
                    ocr_unavailable=True,
                    extractor_used="none",
                    extraction_notes=[
                        f"Vision LLM unavailable ({reason}) and no local OCR engine (Tesseract/Windows OCR) is available."
                    ],
                )
            logger.warning(
                "Vision LLM unavailable (%s); local OCR (%s) extracted no readable text.",
                reason,
                ocr_engine,
            )
            return DocumentExtractionPayload(
                raw_text="",
                is_medical_imaging_without_report=True,
                extractor_used=ocr_engine,
                extraction_notes=[
                    f"Vision LLM unavailable ({reason}); local OCR ({ocr_engine}) found no readable text in this image."
                ],
            )

        raise DocumentExtractionError(f"LLM extraction failed ({reason}): {exc}") from exc

    @staticmethod
    def _fallback_extract(
        document_text: str,
        *,
        document_type: DocumentType,
        document_date: date | None,
        reason: str,
    ) -> DocumentExtractionPayload:
        fallback = MockDocumentExtractor().extract(
            document_text,
            document_type=document_type,
            document_date=document_date,
        )
        return fallback.model_copy(
            update={
                "extraction_notes": [
                    *fallback.extraction_notes,
                    f"Fell back to offline rule extractor after transient LLM error ({reason}).",
                ],
                "raw_text": document_text,
            }
        )

    def _call_openai(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
        *,
        file_base64: str | None = None,
        mime_type: str | None = None,
    ) -> str:
        url = f"{self.base_url or 'https://api.openai.com/v1'}/chat/completions"
        if file_base64 and mime_type and mime_type.startswith("image/"):
            user_content: Any = [
                {"type": "text", "text": user_prompt},
                {"type": "image_url", "image_url": {"url": f"data:{mime_type};base64,{file_base64}"}},
            ]
        else:
            user_content = user_prompt
        payload = {
            "model": self.model,
            "temperature": 0.0,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "document_extraction",
                    "strict": False,
                    "schema": schema,
                },
            },
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        return str(data["choices"][0]["message"]["content"])

    def _call_gemini(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any],
        *,
        file_base64: str | None = None,
        mime_type: str | None = None,
    ) -> str:
        base = self.base_url or "https://generativelanguage.googleapis.com/v1beta"
        url = f"{base}/models/{self.model}:generateContent"
        parts: list[dict[str, Any]] = [{"text": user_prompt}]
        if file_base64 and mime_type:
            parts.append({"inlineData": {"mimeType": mime_type, "data": file_base64}})
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": parts}],
            "generationConfig": {
                "temperature": 0.0,
                "responseMimeType": "application/json",
                "responseJsonSchema": schema,
            },
        }
        headers = {"x-goog-api-key": self.api_key}
        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        return str(data["candidates"][0]["content"]["parts"][0]["text"])


def get_document_extractor(settings: Settings | None = None) -> DocumentExtractor:
    """Resolve the configured DocumentExtractor implementation."""
    cfg = settings or get_settings()
    provider = cfg.llm_provider.strip().lower()
    if provider == "mock" or (provider == "auto" and not cfg.llm_api_key):
        return MockDocumentExtractor()
    effective_provider = "openai" if provider == "auto" else provider
    return LLMDocumentExtractor(
        provider=effective_provider,
        api_key=cfg.llm_api_key or "",
        model=cfg.llm_model,
        base_url=cfg.llm_base_url,
        timeout_seconds=cfg.llm_timeout_seconds,
    )


@dataclass(frozen=True)
class ExtractedRecordItem:
    """Persisted extracted record paired with provenance metadata."""

    record_id: int
    source_excerpt: str
    confidence: float
    record: Any


@dataclass(frozen=True)
class IngestDocumentResult:
    """Outcome of ingesting, extracting, normalizing, and analyzing a medical document."""

    document: MedicalDocument
    status_transitions: tuple[ProcessingStatus, ...]
    medications: tuple[ExtractedRecordItem, ...]
    labs: tuple[ExtractedRecordItem, ...]
    diagnoses: tuple[ExtractedRecordItem, ...]
    allergies: tuple[ExtractedRecordItem, ...]
    extraction_notes: tuple[str, ...]
    analysis: PatientAnalysisResult


def ingest_document(
    db: Session,
    *,
    patient_id: str,
    document_type: DocumentType,
    document_text: str = "",
    original_filename: str | None = None,
    document_date: date | None = None,
    file_base64: str | None = None,
    mime_type: str | None = None,
    extractor: DocumentExtractor | None = None,
) -> IngestDocumentResult:
    """Ingest raw document text or base64 image/PDF, extract records, normalize, and detect conflicts."""
    resolved_text = document_text if isinstance(document_text, str) else ""
    resolved_b64 = file_base64.strip() if isinstance(file_base64, str) and file_base64.strip() else None
    resolved_mime = mime_type.strip().lower() if isinstance(mime_type, str) and mime_type.strip() else None

    if resolved_b64 and not resolved_text.strip() and resolved_mime == "text/plain":
        try:
            resolved_text = base64.b64decode(resolved_b64).decode("utf-8", errors="replace")
            resolved_b64 = None
        except Exception as exc:
            raise DocumentExtractionError(f"Invalid base64 text payload: {exc}") from exc

    if not resolved_text.strip() and not resolved_b64:
        raise DocumentExtractionError("Document text or binary file payload cannot be empty.")

    effective_date = document_date or datetime.now(timezone.utc).date()
    doc_id = f"DOC-ING-{uuid4().hex[:10].upper()}"
    filename = (
        original_filename.strip()
        if original_filename and original_filename.strip()
        else f"{effective_date.isoformat()}_{document_type.value}.txt"
    )
    upload_dt = (
        datetime(document_date.year, document_date.month, document_date.day, 9, 0, 0, tzinfo=timezone.utc)
        if document_date
        else datetime.now(timezone.utc)
    )

    transitions: list[ProcessingStatus] = [ProcessingStatus.PENDING]
    doc = MedicalDocument(
        document_id=doc_id,
        patient_id=patient_id,
        document_type=document_type,
        original_filename=filename,
        upload_date=upload_dt,
        processing_status=ProcessingStatus.PENDING,
    )
    db.add(doc)
    db.commit()

    transitions.append(ProcessingStatus.PROCESSING)
    doc.processing_status = ProcessingStatus.PROCESSING
    db.commit()

    active_extractor = extractor or get_document_extractor()
    try:
        if resolved_b64:
            inferred_mime = resolved_mime or (
                "application/pdf"
                if filename.lower().endswith(".pdf")
                else "image/jpeg"
                if filename.lower().endswith((".jpg", ".jpeg"))
                else "image/png"
            )
            if isinstance(active_extractor, LLMDocumentExtractor):
                extracted = active_extractor.extract(
                    resolved_text,
                    document_type=document_type,
                    document_date=effective_date,
                    file_base64=resolved_b64,
                    mime_type=inferred_mime,
                )
            else:
                ocr_text = extract_text_from_binary(resolved_b64, inferred_mime)
                ocr_engine = get_available_ocr_engine(inferred_mime)
                combined_text = "\n".join(
                    part for part in (resolved_text.strip(), ocr_text.strip()) if part
                )
                if not combined_text:
                    if ocr_engine is None:
                        logger.warning(
                            "No vision LLM or local OCR engine available for '%s' (%s).",
                            filename,
                            inferred_mime,
                        )
                        extracted = DocumentExtractionPayload(
                            raw_text=None,
                            ocr_unavailable=True,
                            extractor_used="none",
                            extraction_notes=[
                                "Neither an active vision LLM nor a local OCR engine (Tesseract / Windows OCR) is available."
                            ],
                        )
                    else:
                        extracted = DocumentExtractionPayload(
                            raw_text="",
                            is_medical_imaging_without_report=True,
                            extractor_used=ocr_engine,
                            extraction_notes=[
                                f"Local OCR ({ocr_engine}) found no readable clinical report text in this image."
                            ],
                        )
                else:
                    extracted = active_extractor.extract(
                        combined_text,
                        document_type=document_type,
                        document_date=effective_date,
                    )
                    extracted = extracted.model_copy(
                        update={
                            "raw_text": extracted.raw_text or combined_text,
                            "extractor_used": ocr_engine if ocr_text else (extracted.extractor_used or "offline_rule_parser"),
                        }
                    )
        else:
            extracted = active_extractor.extract(
                resolved_text,
                document_type=document_type,
                document_date=effective_date,
            )

        stored_raw_text = (
            extracted.raw_text if extracted.raw_text is not None else resolved_text
        )
        doc.raw_text = stored_raw_text if stored_raw_text != "" else None
        doc.text_quality = (
            0.0 if extracted.ocr_unavailable else compute_text_quality(stored_raw_text)
        )
        doc.extractor_used = extracted.extractor_used or type(active_extractor).__name__
        doc.extraction_notes = list(extracted.extraction_notes)

        med_items: list[ExtractedRecordItem] = []
        for med_in in extracted.medications:
            med_row = Medication(
                patient_id=patient_id,
                document_id=doc.document_id,
                drug_name=med_in.drug_name,
                normalized_name=None,
                dose_value=med_in.dose_value,
                dose_unit=med_in.dose_unit,
                frequency=med_in.frequency,
                start_date=med_in.start_date or effective_date,
                prescriber=med_in.prescriber,
            )
            db.add(med_row)
            db.flush()
            db.add(
                RecordProvenance(
                    document_id=doc.document_id,
                    record_type="medication",
                    record_id=med_row.id,
                    source_excerpt=med_in.source_excerpt,
                    extraction_confidence=med_in.confidence,
                )
            )
            med_items.append(
                ExtractedRecordItem(
                    record_id=med_row.id,
                    source_excerpt=med_in.source_excerpt,
                    confidence=med_in.confidence,
                    record=med_row,
                )
            )

        lab_items: list[ExtractedRecordItem] = []
        for lab_in in extracted.labs:
            lab_row = LabResult(
                patient_id=patient_id,
                document_id=doc.document_id,
                test_name=lab_in.test_name,
                value=lab_in.value,
                unit=lab_in.unit,
                normalized_value=None,
                normalized_unit=None,
                reference_low=lab_in.reference_low,
                reference_high=lab_in.reference_high,
                result_date=lab_in.result_date or effective_date,
            )
            db.add(lab_row)
            db.flush()
            db.add(
                RecordProvenance(
                    document_id=doc.document_id,
                    record_type="lab_result",
                    record_id=lab_row.id,
                    source_excerpt=lab_in.source_excerpt,
                    extraction_confidence=lab_in.confidence,
                )
            )
            lab_items.append(
                ExtractedRecordItem(
                    record_id=lab_row.id,
                    source_excerpt=lab_in.source_excerpt,
                    confidence=lab_in.confidence,
                    record=lab_row,
                )
            )

        diag_items: list[ExtractedRecordItem] = []
        for diag_in in extracted.diagnoses:
            diag_row = Diagnosis(
                patient_id=patient_id,
                document_id=doc.document_id,
                name=diag_in.name,
                status=diag_in.status,
                recorded_date=diag_in.recorded_date or effective_date,
            )
            db.add(diag_row)
            db.flush()
            db.add(
                RecordProvenance(
                    document_id=doc.document_id,
                    record_type="diagnosis",
                    record_id=diag_row.id,
                    source_excerpt=diag_in.source_excerpt,
                    extraction_confidence=diag_in.confidence,
                )
            )
            diag_items.append(
                ExtractedRecordItem(
                    record_id=diag_row.id,
                    source_excerpt=diag_in.source_excerpt,
                    confidence=diag_in.confidence,
                    record=diag_row,
                )
            )

        allergy_items: list[ExtractedRecordItem] = []
        for allergy_in in extracted.allergies:
            allergy_row = Allergy(
                patient_id=patient_id,
                document_id=doc.document_id,
                substance=allergy_in.substance,
                reaction=allergy_in.reaction,
                severity=allergy_in.severity,
                recorded_date=allergy_in.recorded_date or effective_date,
            )
            db.add(allergy_row)
            db.flush()
            db.add(
                RecordProvenance(
                    document_id=doc.document_id,
                    record_type="allergy",
                    record_id=allergy_row.id,
                    source_excerpt=allergy_in.source_excerpt,
                    extraction_confidence=allergy_in.confidence,
                )
            )
            allergy_items.append(
                ExtractedRecordItem(
                    record_id=allergy_row.id,
                    source_excerpt=allergy_in.source_excerpt,
                    confidence=allergy_in.confidence,
                    record=allergy_row,
                )
            )

        extracted_count = len(med_items) + len(lab_items) + len(diag_items) + len(allergy_items)
        if extracted.ocr_unavailable:
            final_status = ProcessingStatus.OCR_UNAVAILABLE
            doc.failure_reason = (
                extracted.extraction_notes[-1]
                if extracted.extraction_notes
                else "Neither an active vision LLM nor local OCR (Tesseract / Windows OCR) is available."
            )
        elif extracted_count == 0 and (
            extracted.is_medical_imaging_without_report
            or document_type == DocumentType.IMAGING_REPORT
            or (
                resolved_b64 is not None
                and (not (doc.raw_text or "").strip() or (doc.text_quality or 0.0) < 0.35)
            )
        ):
            final_status = ProcessingStatus.COMPLETED_NO_REPORT
            doc.failure_reason = (
                "No readable clinical report text or structured clinical entities were detected "
                "(imaging study or low-readability scan — flagged for clinician review)."
            )
        else:
            final_status = ProcessingStatus.COMPLETED

        doc.processing_status = final_status
        db.flush()

        analysis = analyze_patient(db, patient_id=patient_id, commit=False)
        transitions.append(final_status)
        db.commit()
        db.refresh(doc)
        for item in med_items + lab_items:
            db.refresh(item.record)
    except Exception as exc:
        db.rollback()
        persisted_doc = db.get(MedicalDocument, doc.id)
        if persisted_doc is not None:
            persisted_doc.processing_status = ProcessingStatus.FAILED
            persisted_doc.failure_reason = str(exc)
            db.commit()
        if isinstance(exc, DocumentExtractionError):
            raise DocumentExtractionError(str(exc), document_id=doc.document_id) from exc
        raise DocumentExtractionError(
            f"Document ingestion failed: {exc}",
            document_id=doc.document_id,
        ) from exc

    return IngestDocumentResult(
        document=doc,
        status_transitions=tuple(transitions),
        medications=tuple(med_items),
        labs=tuple(lab_items),
        diagnoses=tuple(diag_items),
        allergies=tuple(allergy_items),
        extraction_notes=tuple(extracted.extraction_notes),
        analysis=analysis,
    )
