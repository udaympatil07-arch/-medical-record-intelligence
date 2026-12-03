"""Patient summary timeline builder and evidence-grounded finding explanation service."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date
import logging
from typing import Any, Literal

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import Settings, get_settings
from app.database.models import (
    Allergy,
    Diagnosis,
    DocumentType,
    Finding,
    LabResult,
    MedicalDocument,
    Medication,
    Patient,
    ProcessingStatus,
    RecordProvenance,
)

AI_DECISION_SUPPORT_LABEL = (
    "AI-generated decision support — not a diagnosis. Needs clinician review."
)
CLINICAL_SAFETY_NOTICE = (
    "This summary surfaces record timelines and possible conflicts for clinician review. "
    "It does not establish a medical diagnosis or recommend treatment."
)


class FindingExplanationError(Exception):
    """Raised when generating an LLM plain-language explanation fails."""


@dataclass(frozen=True)
class FindingPlainExplanation:
    """Plain-language finding explanation grounded strictly in FindingEvidence."""

    text: str
    label: str
    ai_generated: bool
    is_diagnosis: bool
    provider: str
    grounded_evidence_ids: tuple[int, ...]


class FindingExplainer(ABC):
    """Interface for generating evidence-grounded plain-language finding explanations."""

    @abstractmethod
    def explain(self, finding: Finding) -> FindingPlainExplanation:
        """Generate a plain-language summary grounded solely in the finding's evidence."""


def _safe_grounding_lines(finding: Finding) -> list[str]:
    if not finding.evidence:
        return ["No supporting source excerpts were attached to this finding."]
    return [f"[{ev.document_id} | {ev.record_type}#{ev.record_id}] {ev.excerpt}" for ev in finding.evidence]


class MockFindingExplainer(FindingExplainer):
    """Offline deterministic plain-language explainer grounded strictly in recorded evidence."""

    def explain(self, finding: Finding) -> FindingPlainExplanation:
        evidence_ids = tuple(ev.id for ev in finding.evidence)
        doc_ids = sorted({ev.document_id for ev in finding.evidence})
        doc_list = ", ".join(doc_ids) if doc_ids else "recorded documents"
        excerpt_snippets = "; ".join(ev.excerpt for ev in finding.evidence) if finding.evidence else "no excerpts"

        ftype_label = finding.finding_type.value.replace("_", " ")
        text = (
            f"Summary ({ftype_label}, severity: {finding.severity}, confidence: {finding.confidence:.0%}): "
            f"{finding.explanation} "
            f"Supporting evidence from {doc_list}: {excerpt_snippets}"
        )
        return FindingPlainExplanation(
            text=text,
            label=AI_DECISION_SUPPORT_LABEL,
            ai_generated=True,
            is_diagnosis=False,
            provider="mock",
            grounded_evidence_ids=evidence_ids,
        )


class LLMFindingExplainer(FindingExplainer):
    """External LLM plain-language explainer grounded strictly in FindingEvidence."""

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
            raise FindingExplanationError(
                f"LLM_API_KEY is required when LLM_PROVIDER='{provider}'."
            )
        self.provider = provider.strip().lower()
        self.api_key = api_key.strip()
        self.model = model
        self.base_url = base_url.strip().rstrip("/") if base_url else None
        self.timeout_seconds = timeout_seconds

    def explain(self, finding: Finding) -> FindingPlainExplanation:
        evidence_ids = tuple(ev.id for ev in finding.evidence)
        evidence_block = "\n".join(_safe_grounding_lines(finding))
        system_prompt = (
            "You summarize clinical record discrepancies in plain language for clinicians. "
            "Use ONLY the provided finding metadata and evidence excerpts. Do NOT state or imply "
            "a medical diagnosis, do NOT invent facts not in the excerpts, and do NOT prescribe "
            "treatments. Keep the explanation concise (2-3 sentences) and neutral."
        )
        user_prompt = (
            f"Finding type: {finding.finding_type.value}\n"
            f"Severity: {finding.severity}\n"
            f"Confidence: {finding.confidence:.2f}\n"
            f"Rule summary: {finding.explanation}\n"
            f"Evidence excerpts:\n{evidence_block}\n\n"
            "Write a clear, plain-language explanation grounded strictly in these excerpts."
        )

        try:
            if self.provider == "openai":
                text = self._call_openai(system_prompt, user_prompt)
            elif self.provider == "gemini":
                text = self._call_gemini(system_prompt, user_prompt)
            else:
                raise FindingExplanationError(f"Unsupported LLM provider '{self.provider}'.")
        except (httpx.HTTPError, KeyError, IndexError, TypeError) as exc:
            raise FindingExplanationError(f"LLM explanation request failed: {exc}") from exc

        cleaned = text.strip()
        if not cleaned:
            raise FindingExplanationError("LLM returned an empty explanation.")

        return FindingPlainExplanation(
            text=cleaned,
            label=AI_DECISION_SUPPORT_LABEL,
            ai_generated=True,
            is_diagnosis=False,
            provider=self.provider,
            grounded_evidence_ids=evidence_ids,
        )

    def _call_openai(self, system_prompt: str, user_prompt: str) -> str:
        url = f"{self.base_url or 'https://api.openai.com/v1'}/chat/completions"
        payload = {
            "model": self.model,
            "temperature": 0.0,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        return str(data["choices"][0]["message"]["content"])

    def _call_gemini(self, system_prompt: str, user_prompt: str) -> str:
        base = self.base_url or "https://generativelanguage.googleapis.com/v1beta"
        url = f"{base}/models/{self.model}:generateContent"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {"temperature": 0.0},
        }
        headers = {"x-goog-api-key": self.api_key}
        with httpx.Client(timeout=self.timeout_seconds) as client:
            resp = client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        return str(data["candidates"][0]["content"]["parts"][0]["text"])


def get_finding_explainer(settings: Settings | None = None) -> FindingExplainer:
    """Resolve the configured FindingExplainer implementation."""
    cfg = settings or get_settings()
    provider = cfg.llm_provider.strip().lower()
    if provider == "mock" or (provider == "auto" and not cfg.llm_api_key):
        return MockFindingExplainer()
    effective_provider = "openai" if provider == "auto" else provider
    return LLMFindingExplainer(
        provider=effective_provider,
        api_key=cfg.llm_api_key or "",
        model=cfg.llm_model,
        base_url=cfg.llm_base_url,
        timeout_seconds=cfg.llm_timeout_seconds,
    )


@dataclass(frozen=True)
class SummaryFindingItem:
    """Finding bundled with optional grounded plain-language explanation."""

    finding: Finding
    plain_explanation: FindingPlainExplanation | None


@dataclass(frozen=True)
class TimelineEntry:
    """Chronological clinical or document record with attached findings."""

    event_id: str
    event_date: date
    record_type: Literal["document", "medication", "lab_result", "diagnosis", "allergy"]
    record_id: int
    document_id: str
    document_type: DocumentType | None
    title: str
    summary: str
    details: dict[str, Any]
    findings: tuple[SummaryFindingItem, ...]


@dataclass(frozen=True)
class PatientSummaryBundle:
    """Complete unified patient summary data."""

    patient: Patient
    document_count: int
    medications_count: int
    labs_count: int
    diagnoses_count: int
    allergies_count: int
    findings: tuple[SummaryFindingItem, ...]
    timeline: tuple[TimelineEntry, ...]


_TYPE_SORT_ORDER = {
    "document": 0,
    "allergy": 1,
    "diagnosis": 2,
    "lab_result": 3,
    "medication": 4,
}


def build_patient_summary(
    db: Session,
    patient_id: str,
    *,
    sort_order: Literal["asc", "desc"] = "asc",
    include_explanations: bool = False,
    explainer: FindingExplainer | None = None,
) -> PatientSummaryBundle | None:
    """Build a date-sorted unified timeline of all patient records with findings attached."""
    patient = db.scalar(
        select(Patient)
        .options(selectinload(Patient.documents))
        .where(Patient.patient_id == patient_id)
    )
    if patient is None:
        return None

    docs_by_id: dict[str, MedicalDocument] = {doc.document_id: doc for doc in patient.documents}

    meds = list(
        db.scalars(select(Medication).where(Medication.patient_id == patient_id)).all()
    )
    labs = list(
        db.scalars(select(LabResult).where(LabResult.patient_id == patient_id)).all()
    )
    diags = list(
        db.scalars(select(Diagnosis).where(Diagnosis.patient_id == patient_id)).all()
    )
    allergies = list(
        db.scalars(select(Allergy).where(Allergy.patient_id == patient_id)).all()
    )
    findings = list(
        db.scalars(
            select(Finding)
            .options(selectinload(Finding.evidence))
            .where(Finding.patient_id == patient_id)
            .order_by(Finding.id.asc())
        ).all()
    )

    provenance_rows = list(
        db.scalars(
            select(RecordProvenance)
            .join(MedicalDocument, RecordProvenance.document_id == MedicalDocument.document_id)
            .where(MedicalDocument.patient_id == patient_id)
        ).all()
    )
    excerpt_map: dict[tuple[str, int], str] = {
        (row.record_type, row.record_id): row.source_excerpt
        for row in provenance_rows
    }

    active_explainer = (explainer or get_finding_explainer()) if include_explanations else None
    fallback_explainer = MockFindingExplainer() if include_explanations else None
    finding_items: list[SummaryFindingItem] = []
    finding_by_id: dict[int, SummaryFindingItem] = {}
    findings_by_record: dict[tuple[str, int], list[SummaryFindingItem]] = {}
    findings_by_doc: dict[str, list[SummaryFindingItem]] = {}

    for finding in findings:
        if active_explainer is not None:
            try:
                plain = active_explainer.explain(finding)
            except FindingExplanationError as exc:
                logging.getLogger(__name__).warning(
                    "Falling back to mock explanation for finding %s: %s",
                    finding.id,
                    exc,
                )
                plain = fallback_explainer.explain(finding) if fallback_explainer else None
        else:
            plain = None
        item = SummaryFindingItem(finding=finding, plain_explanation=plain)
        finding_items.append(item)
        finding_by_id[finding.id] = item

        seen_docs: set[str] = set()
        seen_records: set[tuple[str, int]] = set()
        for ev in finding.evidence:
            rec_key = (ev.record_type, ev.record_id)
            if rec_key not in seen_records:
                findings_by_record.setdefault(rec_key, []).append(item)
                seen_records.add(rec_key)
            if ev.document_id not in seen_docs:
                findings_by_doc.setdefault(ev.document_id, []).append(item)
                seen_docs.add(ev.document_id)

    entries: list[TimelineEntry] = []

    for doc in patient.documents:
        doc_date = doc.upload_date.date()
        status_val = doc.processing_status.value
        doc_findings = tuple(findings_by_doc.get(doc.document_id, ()))
        if doc.processing_status == ProcessingStatus.COMPLETED_NO_REPORT:
            doc_summary = (
                f"Uploaded {doc.document_type.value} ({doc.original_filename}) — "
                f"no readable report text extracted (needs clinician review)."
            )
        elif doc.processing_status == ProcessingStatus.OCR_UNAVAILABLE:
            doc_summary = (
                f"Uploaded {doc.document_type.value} ({doc.original_filename}) — "
                f"OCR unavailable: {doc.failure_reason or 'no vision LLM or local OCR engine available'}."
            )
        elif doc.processing_status == ProcessingStatus.FAILED:
            doc_summary = (
                f"Uploaded {doc.document_type.value} ({doc.original_filename}) — "
                f"failed: {doc.failure_reason or 'extraction failed'}."
            )
        else:
            doc_summary = (
                f"Uploaded {doc.document_type.value} ({doc.original_filename}) — "
                f"status: {status_val}."
            )
        entries.append(
            TimelineEntry(
                event_id=f"document:{doc.id}",
                event_date=doc_date,
                record_type="document",
                record_id=doc.id,
                document_id=doc.document_id,
                document_type=doc.document_type,
                title=f"{doc.document_type.value.replace('_', ' ').title()}: {doc.original_filename}",
                summary=doc_summary,
                details={
                    "original_filename": doc.original_filename,
                    "upload_date": doc.upload_date.isoformat(),
                    "processing_status": status_val,
                    "raw_text": doc.raw_text,
                    "text_quality": doc.text_quality,
                    "extractor_used": doc.extractor_used,
                    "extraction_notes": doc.extraction_notes,
                    "failure_reason": doc.failure_reason,
                },
                findings=doc_findings,
            )
        )

    for med in meds:
        doc = docs_by_id.get(med.document_id)
        event_date = med.start_date or (doc.upload_date.date() if doc else date.today())
        dose_text = (
            f" {med.dose_value:g} {med.dose_unit}"
            if med.dose_value is not None and med.dose_unit
            else ""
        )
        default_summary = (
            f"Medication: {med.drug_name}{dose_text}"
            + (f" ({med.frequency})" if med.frequency else "")
            + (f", prescribed by {med.prescriber}" if med.prescriber else "")
            + "."
        )
        entries.append(
            TimelineEntry(
                event_id=f"medication:{med.id}",
                event_date=event_date,
                record_type="medication",
                record_id=med.id,
                document_id=med.document_id,
                document_type=doc.document_type if doc else None,
                title=f"{med.drug_name}{dose_text}".strip(),
                summary=excerpt_map.get(("medication", med.id), default_summary),
                details={
                    "drug_name": med.drug_name,
                    "normalized_name": med.normalized_name,
                    "dose_value": med.dose_value,
                    "dose_unit": med.dose_unit,
                    "frequency": med.frequency,
                    "prescriber": med.prescriber,
                },
                findings=tuple(findings_by_record.get(("medication", med.id), ())),
            )
        )

    for lab in labs:
        doc = docs_by_id.get(lab.document_id)
        norm_text = (
            f" (normalized: {lab.normalized_value:g} {lab.normalized_unit})"
            if lab.normalized_value is not None and lab.normalized_unit
            else ""
        )
        default_summary = f"Lab: {lab.test_name} = {lab.value:g} {lab.unit}{norm_text}."
        entries.append(
            TimelineEntry(
                event_id=f"lab_result:{lab.id}",
                event_date=lab.result_date,
                record_type="lab_result",
                record_id=lab.id,
                document_id=lab.document_id,
                document_type=doc.document_type if doc else None,
                title=f"{lab.test_name}: {lab.value:g} {lab.unit}",
                summary=excerpt_map.get(("lab_result", lab.id), default_summary),
                details={
                    "test_name": lab.test_name,
                    "value": lab.value,
                    "unit": lab.unit,
                    "normalized_value": lab.normalized_value,
                    "normalized_unit": lab.normalized_unit,
                    "reference_low": lab.reference_low,
                    "reference_high": lab.reference_high,
                },
                findings=tuple(findings_by_record.get(("lab_result", lab.id), ())),
            )
        )

    for diag in diags:
        doc = docs_by_id.get(diag.document_id)
        default_summary = f"Diagnosis: {diag.name} ({diag.status.value})."
        entries.append(
            TimelineEntry(
                event_id=f"diagnosis:{diag.id}",
                event_date=diag.recorded_date,
                record_type="diagnosis",
                record_id=diag.id,
                document_id=diag.document_id,
                document_type=doc.document_type if doc else None,
                title=f"{diag.name} ({diag.status.value})",
                summary=excerpt_map.get(("diagnosis", diag.id), default_summary),
                details={
                    "name": diag.name,
                    "status": diag.status.value,
                },
                findings=tuple(findings_by_record.get(("diagnosis", diag.id), ())),
            )
        )

    for allergy in allergies:
        doc = docs_by_id.get(allergy.document_id)
        reaction_part = f" — {allergy.reaction}" if allergy.reaction else ""
        default_summary = f"Allergy: {allergy.substance}{reaction_part} ({allergy.severity})."
        entries.append(
            TimelineEntry(
                event_id=f"allergy:{allergy.id}",
                event_date=allergy.recorded_date,
                record_type="allergy",
                record_id=allergy.id,
                document_id=allergy.document_id,
                document_type=doc.document_type if doc else None,
                title=f"Allergy: {allergy.substance} ({allergy.severity})",
                summary=excerpt_map.get(("allergy", allergy.id), default_summary),
                details={
                    "substance": allergy.substance,
                    "reaction": allergy.reaction,
                    "severity": allergy.severity,
                },
                findings=tuple(findings_by_record.get(("allergy", allergy.id), ())),
            )
        )

    reverse = sort_order == "desc"
    entries.sort(
        key=lambda e: (e.event_date, _TYPE_SORT_ORDER[e.record_type], e.record_id),
        reverse=reverse,
    )

    return PatientSummaryBundle(
        patient=patient,
        document_count=len(patient.documents),
        medications_count=len(meds),
        labs_count=len(labs),
        diagnoses_count=len(diags),
        allergies_count=len(allergies),
        findings=tuple(finding_items),
        timeline=tuple(entries),
    )
