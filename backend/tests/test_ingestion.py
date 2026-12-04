"""Tests for Phase 4 document ingestion, extraction, provenance, and status transitions."""

from datetime import date
import json

from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.documents import get_extractor_dependency
from app.core.config import Settings
from app.database.models import (
    DiagnosisStatus,
    DocumentType,
    MedicalDocument,
    ProcessingStatus,
    RecordProvenance,
)
from app.services.extraction import (
    DocumentExtractionError,
    DocumentExtractionPayload,
    DocumentExtractor,
    LLMDocumentExtractor,
    MockDocumentExtractor,
    get_document_extractor,
)


def test_mock_extractor_parses_all_entity_types_with_excerpts() -> None:
    """MockDocumentExtractor parses meds, labs, diagnoses, allergies, and keeps verbatim excerpts."""
    text = (
        "Allergy: Penicillin - Anaphylaxis (severe, 2024-03-14)\n"
        "Rx: Lipitor 20 mg once daily by Dr. Evelyn Reed (2026-01-18)\n"
        "Lab: Serum Creatinine: 176.8 umol/L (ref 53-106) on 2026-02-01\n"
        "Diagnosis: Type 2 Diabetes Mellitus (revised, 2026-02-02)\n"
        "Rx: UnknownExperimentalX ? possible\n"
    )
    extractor = MockDocumentExtractor()
    payload = extractor.extract(
        text,
        document_type=DocumentType.CLINICAL_RECORD,
        document_date=date(2026, 2, 2),
    )

    assert len(payload.allergies) == 1
    assert payload.allergies[0].substance == "Penicillin"
    assert payload.allergies[0].severity == "severe"
    assert "Penicillin - Anaphylaxis" in payload.allergies[0].source_excerpt

    assert len(payload.medications) == 2
    assert payload.medications[0].drug_name == "Lipitor"
    assert payload.medications[0].dose_value == 20.0
    assert payload.medications[0].dose_unit == "mg"
    assert payload.medications[0].prescriber == "Dr. Evelyn Reed"
    assert payload.medications[0].confidence >= 0.9
    assert "Lipitor 20 mg" in payload.medications[0].source_excerpt

    # Unknown/uncertain medication receives explicitly low confidence
    assert payload.medications[1].drug_name == "UnknownExperimentalX"
    assert payload.medications[1].confidence <= 0.55

    assert len(payload.labs) == 1
    assert payload.labs[0].test_name == "Serum Creatinine"
    assert payload.labs[0].value == 176.8
    assert payload.labs[0].unit == "umol/L"
    assert payload.labs[0].reference_low == 53.0
    assert payload.labs[0].reference_high == 106.0

    assert len(payload.diagnoses) == 1
    assert payload.diagnoses[0].name == "Type 2 Diabetes Mellitus"
    assert payload.diagnoses[0].status == DiagnosisStatus.REVISED


def test_get_document_extractor_and_llm_strict_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    """Factory defaults to MockDocumentExtractor with no key and validates LLM JSON strictly."""
    assert isinstance(get_document_extractor(Settings(llm_provider="mock")), MockDocumentExtractor)
    assert isinstance(
        get_document_extractor(Settings(llm_provider="auto", llm_api_key=None)),
        MockDocumentExtractor,
    )

    with pytest.raises(DocumentExtractionError):
        LLMDocumentExtractor(provider="openai", api_key="", model="gpt-4o-mini")

    # Verify LLMDocumentExtractor validates strict JSON via mocked httpx transport
    valid_json = json.dumps(
        {
            "medications": [
                {
                    "drug_name": "Metformin",
                    "dose_value": 500.0,
                    "dose_unit": "mg",
                    "frequency": "twice daily",
                    "start_date": "2026-02-01",
                    "prescriber": "Dr. Test",
                    "confidence": 0.93,
                    "source_excerpt": "Metformin 500 mg twice daily",
                }
            ],
            "labs": [],
            "diagnoses": [],
            "allergies": [],
            "extraction_notes": ["Mocked OpenAI response"],
        }
    )

    class _FakeResponse:
        def __init__(self, body: dict) -> None:
            self._body = body

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return self._body

    class _FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def post(self, *args, **kwargs):
            return _FakeResponse({"choices": [{"message": {"content": valid_json}}]})

    monkeypatch.setattr(httpx, "Client", _FakeClient)
    llm_ext = get_document_extractor(
        Settings(llm_provider="openai", llm_api_key="test-key-from-env", llm_model="gpt-4o-mini")
    )
    assert isinstance(llm_ext, LLMDocumentExtractor)
    parsed = llm_ext.extract(
        "Metformin 500 mg twice daily",
        document_type=DocumentType.PRESCRIPTION,
        document_date=date(2026, 2, 1),
    )
    assert len(parsed.medications) == 1
    assert parsed.medications[0].source_excerpt == "Metformin 500 mg twice daily"

    # Malformed JSON from LLM must fail with DocumentExtractionError
    class _BadClient(_FakeClient):
        def post(self, *args, **kwargs):
            return _FakeResponse({"choices": [{"message": {"content": "{not-valid-json"}}]})

    monkeypatch.setattr(httpx, "Client", _BadClient)
    with pytest.raises(DocumentExtractionError):
        llm_ext.extract("text", document_type=DocumentType.PRESCRIPTION)


def test_ingest_document_endpoint_extracts_normalizes_and_detects_conflicts(
    client: TestClient,
    db_engine,
) -> None:
    """POST /api/v1/patients/{id}/documents extracts items, normalizes, and updates findings."""
    # PAT-SYNTH-008 starts with Lisinopril (idx 8 % 5 == 3 -> Amlodipine, wait let's check idx=10 -> Lisinopril!)
    # Use PAT-SYNTH-010 (has Lisinopril + Latex allergy, 0 initial findings)
    doc_payload = {
        "document_type": "clinical_record",
        "original_filename": "2026-02-20_cardiology_consult.txt",
        "document_date": "2026-02-20",
        "document_text": (
            "Cardiology Consult Note\n"
            "Rx: Klor-Con 20 mg once daily by Dr. Marcus Chen\n"
            "Lab: Serum Creatinine: 221.0 umol/L (ref 53-106) on 2026-02-20\n"
            "Diagnosis: Acute Kidney Injury - active\n"
        ),
    }
    resp = client.post("/api/v1/patients/PAT-SYNTH-010/documents", json=doc_payload)
    assert resp.status_code == 201
    body = resp.json()

    assert body["processing_status"] == ProcessingStatus.COMPLETED.value
    assert body["status_transitions"] == ["pending", "processing", "completed"]
    assert body["document"]["patient_id"] == "PAT-SYNTH-010"
    assert body["document"]["original_filename"] == "2026-02-20_cardiology_consult.txt"

    # Extracted items preserve verbatim source excerpts and normalized values
    assert len(body["extracted"]["medications"]) == 1
    ext_med = body["extracted"]["medications"][0]
    assert ext_med["medication"]["normalized_name"] == "potassium chloride"
    assert "Klor-Con 20 mg" in ext_med["source_excerpt"]

    assert len(body["extracted"]["labs"]) == 1
    ext_lab = body["extracted"]["labs"][0]
    assert ext_lab["lab"]["normalized_unit"] == "mg/dL"
    assert ext_lab["lab"]["normalized_value"] == pytest.approx(2.5, abs=0.01)
    assert "221.0 umol/L" in ext_lab["source_excerpt"]

    assert len(body["extracted"]["diagnoses"]) == 1
    assert body["extracted"]["diagnoses"][0]["diagnosis"]["name"] == "Acute Kidney Injury"

    # Conflict engine automatically flagged Lisinopril + Potassium Chloride interaction and high Creatinine
    finding_types = {f["finding_type"] for f in body["findings"]}
    assert "drug_interaction" in finding_types
    assert "abnormal_lab" in finding_types

    # FindingEvidence carries the verbatim source_excerpt persisted in RecordProvenance
    interaction_finding = next(f for f in body["findings"] if f["finding_type"] == "drug_interaction")
    assert any("Klor-Con 20 mg once daily" in ev["excerpt"] for ev in interaction_finding["evidence"])

    with Session(db_engine) as verify_db:
        provenance_rows = verify_db.scalars(
            select(RecordProvenance).where(
                RecordProvenance.document_id == body["document"]["document_id"]
            )
        ).all()
        assert len(provenance_rows) == 3


def test_ingest_document_failure_marks_status_failed_and_validates_errors(
    client: TestClient,
    db_engine,
) -> None:
    """Failed extraction marks MedicalDocument as FAILED; missing patient returns 404."""
    missing = client.post(
        "/api/v1/patients/PAT-MISSING-999/documents",
        json={"document_type": "prescription", "document_text": "Rx: Aspirin 81 mg daily"},
    )
    assert missing.status_code == 404

    blank = client.post(
        "/api/v1/patients/PAT-SYNTH-008/documents",
        json={"document_type": "prescription", "document_text": "   "},
    )
    assert blank.status_code == 422

    class _FailingExtractor(DocumentExtractor):
        def extract(
            self,
            document_text: str,
            *,
            document_type: DocumentType,
            document_date: date | None = None,
        ) -> DocumentExtractionPayload:
            raise DocumentExtractionError("Simulated extractor schema failure.")

    app = client.app
    app.dependency_overrides[get_extractor_dependency] = lambda: _FailingExtractor()
    try:
        resp = client.post(
            "/api/v1/patients/PAT-SYNTH-008/documents",
            json={
                "document_type": "clinical_record",
                "original_filename": "corrupted_note.txt",
                "document_text": "Unparseable corrupted text",
            },
        )
        assert resp.status_code == 422
    finally:
        app.dependency_overrides.pop(get_extractor_dependency, None)

    with Session(db_engine) as verify_db:
        failed_doc = verify_db.scalar(
            select(MedicalDocument).where(MedicalDocument.original_filename == "corrupted_note.txt")
        )
        assert failed_doc is not None
        assert failed_doc.processing_status == ProcessingStatus.FAILED


def test_llm_extractor_falls_back_on_transient_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    """Transient network timeouts/503s fall back to MockDocumentExtractor with an explicit note."""

    class _TimeoutClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def post(self, *args, **kwargs):
            raise httpx.ReadTimeout("Simulated upstream LLM read timeout")

    monkeypatch.setattr(httpx, "Client", _TimeoutClient)
    llm_ext = LLMDocumentExtractor(
        provider="gemini",
        api_key="test-key-from-env",
        model="gemini-3-flash-preview",
    )
    payload = llm_ext.extract(
        "Rx: Ibuprofen 400 mg PRN for knee pain. Allergy: Penicillin (hives).",
        document_type=DocumentType.PRESCRIPTION,
        document_date=date(2026, 2, 10),
    )
    assert any(m.drug_name.lower() == "ibuprofen" for m in payload.medications)
    assert any("Fell back to offline rule extractor" in note for note in payload.extraction_notes)


def test_mock_extractor_parses_natural_photo_ocr_lines() -> None:
    """Natural prescription/lab phrasing extracted by photo OCR parses without colons."""
    text = (
        "Allergic to Penicillin\n"
        "K/C/O Type 2 Diabetes Mellitus\n"
        "Tab. Amoxicillin 500 mg TID\n"
        "1. Metformin 500 mg twice daily\n"
        "HbA1c 8.2 %\n"
        "Serum Creatinine 1.9 mg/dL\n"
    )
    payload = MockDocumentExtractor().extract(
        text,
        document_type=DocumentType.PRESCRIPTION,
        document_date=date(2026, 3, 5),
    )
    assert len(payload.allergies) == 1
    assert payload.allergies[0].substance.lower() == "penicillin"
    assert len(payload.diagnoses) == 1
    assert "diabetes" in payload.diagnoses[0].name.lower()
    assert len(payload.medications) == 2
    assert payload.medications[0].drug_name.lower() == "amoxicillin"
    assert payload.medications[1].drug_name.lower() == "metformin"
    assert len(payload.labs) == 2
    assert payload.labs[0].test_name == "HbA1c"
    assert payload.labs[1].unit == "mg/dL"


def test_binary_image_falls_back_to_local_ocr_on_llm_429(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When multimodal LLM returns 429 on an uploaded image, local OCR fallback completes ingestion."""
    from fastapi import FastAPI
    from app.api.routes.documents import get_extractor_dependency
    from app.services import extraction as extraction_mod

    class _RateLimitedResponse:
        status_code = 429

        def raise_for_status(self) -> None:
            raise httpx.HTTPStatusError(
                "429 Too Many Requests",
                request=httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/models/gemini:generateContent"),
                response=httpx.Response(429),
            )

    class _RateLimitedClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def post(self, url, json, headers):
            return _RateLimitedResponse()

    monkeypatch.setattr(httpx, "Client", _RateLimitedClient)
    monkeypatch.setattr(
        extraction_mod,
        "extract_text_from_binary",
        lambda file_b64, mime: "Allergic to Penicillin\nTab. Amoxicillin 500 mg TID\nHbA1c 8.4 %\n",
    )

    llm_ext = LLMDocumentExtractor(
        provider="gemini",
        api_key="test-key",
        model="gemini-3-flash-preview",
    )

    app = client.app
    assert isinstance(app, FastAPI)
    app.dependency_overrides[get_extractor_dependency] = lambda: llm_ext
    try:
        resp = client.post(
            "/api/v1/patients/PAT-SYNTH-001/documents",
            json={
                "document_type": "prescription",
                "original_filename": "rx_photo.jpg",
                "file_base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
                "mime_type": "image/jpeg",
            },
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["processing_status"] == "completed"
        assert len(body["extracted"]["medications"]) == 1
        assert body["extracted"]["medications"][0]["medication"]["normalized_name"] == "amoxicillin"
        assert len(body["extracted"]["allergies"]) == 1
        assert body["document"]["raw_text"] is not None
        assert body["document"]["text_quality"] is not None and body["document"]["text_quality"] > 0.5
        assert any("offline rule extractor" in note.lower() for note in body["extracted"]["extraction_notes"])
    finally:
        app.dependency_overrides.pop(get_extractor_dependency, None)


def _render_pillow_png_base64(lines: list[str], *, blank: bool = False) -> str:
    """Generate a synthetic PNG image in memory via Pillow and return base64 string."""
    import base64
    from io import BytesIO
    from PIL import Image, ImageDraw, ImageFont

    img = Image.new("RGB", (920, 440), color=(255, 255, 255))
    if not blank:
        draw = ImageDraw.Draw(img)
        font = ImageFont.load_default(size=20) if hasattr(ImageFont, "load_default") else ImageFont.load_default()
        y = 28
        for line in lines:
            draw.text((28, y), line, fill=(0, 0, 0), font=font)
            y += 46
    buf = BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def test_pillow_synthetic_report_image_full_pipeline_and_report_endpoint(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Pillow report image with fake labs & Rx extracts items, normalizes, runs conflicts, and stores raw_text."""
    from fastapi import FastAPI
    from app.api.routes.documents import get_extractor_dependency
    from app.services import extraction as extraction_mod

    report_lines = [
        "Allergy: Penicillin (severe)",
        "Rx: Amoxicillin 500 mg TID",
        "Fasting Glucose: 215 mg/dL (ref 70-100)",
        "Hemoglobin: 10.2 g/dL (ref 12.0-16.0)",
    ]
    img_b64 = _render_pillow_png_base64(report_lines)

    # Simulate vision LLM returning 429 so offline OCR fallback must read the Pillow image.
    class _QuotaClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def post(self, *args, **kwargs):
            return type(
                "_Resp",
                (),
                {
                    "raise_for_status": lambda self: (_ for _ in ()).throw(
                        httpx.HTTPStatusError(
                            "429",
                            request=httpx.Request("POST", "https://example.test"),
                            response=httpx.Response(429),
                        )
                    )
                },
            )()

    monkeypatch.setattr(httpx, "Client", _QuotaClient)
    if extraction_mod.get_available_ocr_engine("image/png") is None:
        monkeypatch.setattr(extraction_mod, "get_available_ocr_engine", lambda _m=None: "mock_ocr")
        monkeypatch.setattr(extraction_mod, "extract_text_from_binary", lambda _b, _m=None: "\n".join(report_lines))

    app = client.app
    assert isinstance(app, FastAPI)
    llm_ext = LLMDocumentExtractor(provider="gemini", api_key="test-key", model="gemini-3-flash-preview")
    app.dependency_overrides[get_extractor_dependency] = lambda: llm_ext
    try:
        resp = client.post(
            "/api/v1/patients/PAT-SYNTH-010/documents",
            json={
                "document_type": "lab_report",
                "original_filename": "pillow_lab_and_rx.png",
                "file_base64": img_b64,
                "mime_type": "image/png",
            },
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["processing_status"] == "completed"
        assert body["document"]["raw_text"]
        assert body["document"]["text_quality"] >= 0.5
        assert len(body["extracted"]["medications"]) >= 1
        assert len(body["extracted"]["labs"]) >= 2
        assert len(body["extracted"]["allergies"]) >= 1
        assert body["findings_count"] >= 1

        doc_id = body["document"]["document_id"]
        detail_resp = client.get(f"/api/v1/patients/PAT-SYNTH-010/documents/{doc_id}")
        assert detail_resp.status_code == 200
        detail = detail_resp.json()
        assert detail["document"]["raw_text"] == body["document"]["raw_text"]
        assert detail["findings_count"] == body["findings_count"]
    finally:
        app.dependency_overrides.pop(get_extractor_dependency, None)


def test_blank_or_gibberish_image_produces_completed_no_report_and_finding(
    client: TestClient,
) -> None:
    """Blank/unreadable medical image ends in completed_no_report with clinician-review finding in timeline."""
    blank_b64 = _render_pillow_png_base64([], blank=True)
    resp = client.post(
        "/api/v1/patients/PAT-SYNTH-010/documents",
        json={
            "document_type": "imaging_report",
            "original_filename": "chest_xray_no_text.png",
            "file_base64": blank_b64,
            "mime_type": "image/png",
        },
    )
    assert resp.status_code == 201
    body = resp.json()
    assert body["processing_status"] == "completed_no_report"
    assert body["findings_count"] >= 1
    assert any(
        "imaging study without a report - needs clinician review" in f["explanation"].lower()
        for f in body["findings"]
    )

    summary_resp = client.get("/api/v1/patients/PAT-SYNTH-010/summary")
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    doc_events = [
        item
        for item in summary["timeline"]
        if item["record_type"] == "document" and item["document_id"] == body["document"]["document_id"]
    ]
    assert len(doc_events) == 1
    assert any(
        "imaging study without a report - needs clinician review" in f["explanation"].lower()
        for f in doc_events[0]["findings"]
    )


def test_image_upload_sets_ocr_unavailable_when_no_vision_or_ocr_engine(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When neither Vision LLM nor local OCR is available, document gets visible status ocr_unavailable."""
    from fastapi import FastAPI
    from app.api.routes.documents import get_extractor_dependency
    from app.services import extraction as extraction_mod

    class _UnavailableClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def post(self, *args, **kwargs):
            raise httpx.ReadTimeout("Simulated unreachable LLM")

    monkeypatch.setattr(httpx, "Client", _UnavailableClient)
    monkeypatch.setattr(extraction_mod, "get_available_ocr_engine", lambda _m=None: None)
    monkeypatch.setattr(extraction_mod, "extract_text_from_binary", lambda _b, _m=None: "")

    app = client.app
    assert isinstance(app, FastAPI)
    llm_ext = LLMDocumentExtractor(provider="gemini", api_key="test-key", model="gemini-3-flash-preview")
    app.dependency_overrides[get_extractor_dependency] = lambda: llm_ext
    try:
        resp = client.post(
            "/api/v1/patients/PAT-SYNTH-010/documents",
            json={
                "document_type": "lab_report",
                "original_filename": "unreadable_scan.png",
                "file_base64": _render_pillow_png_base64(["Test 1 2 3"]),
                "mime_type": "image/png",
            },
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["processing_status"] == "ocr_unavailable"
        assert body["document"]["text_quality"] == 0.0
        assert body["document"]["failure_reason"]
    finally:
        app.dependency_overrides.pop(get_extractor_dependency, None)


def test_ingest_binary_image_base64_with_multimodal_llm(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Uploading an image (.png) via file_base64 + mime_type extracts entities without document_text."""
    from fastapi import FastAPI
    from app.api.routes.documents import get_extractor_dependency

    valid_json = json.dumps(
        {
            "medications": [
                {
                    "drug_name": "Amoxicillin",
                    "dose_value": 500.0,
                    "dose_unit": "mg",
                    "frequency": "TID",
                    "start_date": "2026-03-01",
                    "prescriber": "Dr. Lee",
                    "confidence": 0.94,
                    "source_excerpt": "Rx: Amoxicillin 500 mg TID",
                }
            ],
            "labs": [],
            "diagnoses": [],
            "allergies": [],
            "extraction_notes": ["Extracted from uploaded PNG screenshot"],
        }
    )

    class _FakeGeminiResponse:
        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict:
            return {"candidates": [{"content": {"parts": [{"text": valid_json}]}}]}

    captured: list[dict] = []

    class _FakeClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def post(self, url, json, headers):
            captured.append(json)
            return _FakeGeminiResponse()

    monkeypatch.setattr(httpx, "Client", _FakeClient)
    llm_ext = LLMDocumentExtractor(
        provider="gemini",
        api_key="test-key",
        model="gemini-3-flash-preview",
    )

    app = client.app
    assert isinstance(app, FastAPI)
    app.dependency_overrides[get_extractor_dependency] = lambda: llm_ext
    try:
        resp = client.post(
            "/api/v1/patients/PAT-SYNTH-001/documents",
            json={
                "document_type": "prescription",
                "original_filename": "Screenshot_2026.png",
                "file_base64": "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
                "mime_type": "image/png",
            },
        )
        assert resp.status_code == 201
        body = resp.json()
        assert body["processing_status"] == "completed"
        assert len(body["extracted"]["medications"]) == 1
        assert body["extracted"]["medications"][0]["medication"]["normalized_name"] == "amoxicillin"
        parts = captured[0]["contents"][0]["parts"]
        assert any("inlineData" in p and p["inlineData"]["mimeType"] == "image/png" for p in parts)
    finally:
        app.dependency_overrides.pop(get_extractor_dependency, None)


def test_multimodal_llm_retries_transient_503_and_succeeds(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Transient 503 Service Unavailable from Gemini retries cleanly instead of failing immediately."""
    from app.services import http_utils

    attempts = {"count": 0}
    monkeypatch.setattr(http_utils.time, "sleep", lambda _: None)

    class _RetryingResponse:
        def __init__(self, attempt: int) -> None:
            self._attempt = attempt

        def raise_for_status(self) -> None:
            if self._attempt == 1:
                raise httpx.HTTPStatusError(
                    "503 Service Unavailable",
                    request=httpx.Request("POST", "https://generativelanguage.googleapis.com/v1beta/models/gemini:generateContent"),
                    response=httpx.Response(503),
                )

        def json(self) -> dict:
            return {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": json.dumps(
                                        {
                                            "raw_text": "Tab. Metformin 500 mg BID",
                                            "medications": [
                                                {
                                                    "drug_name": "Metformin",
                                                    "dose_value": 500,
                                                    "dose_unit": "mg",
                                                    "frequency": "BID",
                                                    "source_excerpt": "Tab. Metformin 500 mg BID",
                                                    "confidence": 0.95,
                                                }
                                            ],
                                            "labs": [],
                                            "diagnoses": [],
                                            "allergies": [],
                                            "extraction_notes": [],
                                        }
                                    )
                                }
                            ]
                        }
                    }
                ]
            }

    class _RetryingClient:
        def __init__(self, *args, **kwargs) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args) -> None:
            return None

        def post(self, url, json, headers):
            attempts["count"] += 1
            return _RetryingResponse(attempts["count"])

    monkeypatch.setattr(httpx, "Client", _RetryingClient)
    llm_ext = LLMDocumentExtractor(
        provider="gemini",
        api_key="test-key",
        model="gemini-3.5-flash-lite",
    )
    payload = llm_ext.extract(
        "",
        document_type=DocumentType.PRESCRIPTION,
        file_base64="iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=",
        mime_type="image/png",
    )
    assert attempts["count"] == 2
    assert payload.ocr_unavailable is False
    assert len(payload.medications) == 1
    assert payload.medications[0].drug_name == "Metformin"
