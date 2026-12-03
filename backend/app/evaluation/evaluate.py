"""Evaluate the conflict detection engine against synthetic ground_truth.json.

Usage:
    python -m app.evaluation.evaluate
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload, sessionmaker

from app.database.connection import build_engine, create_tables
from app.database.models import Finding, FindingType, Patient
from app.database.seed import DEFAULT_GROUND_TRUTH_PATH, seed_database
from app.services.conflict_engine import analyze_all_patients


@dataclass(frozen=True)
class DetectedConflict:
    """A planted ground-truth conflict successfully matched by an engine finding."""

    patient_id: str
    finding_type: str
    conflict_category: str
    description: str
    matched_finding_id: int
    matched_document_ids: tuple[str, ...]


@dataclass(frozen=True)
class MissedConflict:
    """A planted ground-truth conflict that the engine failed to detect."""

    patient_id: str
    finding_type: str
    conflict_category: str
    description: str
    expected_document_ids: tuple[str, ...]


@dataclass(frozen=True)
class FalseAlarm:
    """An engine finding that does not correspond to any planted conflict."""

    finding_id: int
    patient_id: str
    finding_type: str
    severity: str
    explanation: str
    document_ids: tuple[str, ...]


@dataclass(frozen=True)
class NormalVariationResult:
    """Verification outcome for a benign normal-variation control patient."""

    patient_id: str
    case_category: str
    expected_findings: int
    actual_findings: int
    passed: bool
    description: str


@dataclass(frozen=True)
class TypeMetrics:
    """Precision, recall, and F1 metrics for a single FindingType."""

    finding_type: str
    true_positives: int
    false_positives: int
    false_negatives: int
    precision: float
    recall: float
    f1_score: float


@dataclass(frozen=True)
class EvaluationReport:
    """Full ground-truth evaluation report across all synthetic patients."""

    evaluated_at: datetime
    ground_truth_path: str
    patients_evaluated: int
    total_planted: int
    total_detected: int
    total_missed: int
    total_false_alarms: int
    overall_precision: float
    overall_recall: float
    overall_f1_score: float
    detected: tuple[DetectedConflict, ...]
    missed: tuple[MissedConflict, ...]
    false_alarms: tuple[FalseAlarm, ...]
    normal_variation_results: tuple[NormalVariationResult, ...]
    per_type: tuple[TypeMetrics, ...]


def _safe_div(num: int, den: int) -> float:
    return round(num / den, 4) if den > 0 else 0.0


def _compute_f1(precision: float, recall: float) -> float:
    if precision + recall == 0:
        return 0.0
    return round(2 * precision * recall / (precision + recall), 4)


def _evidence_overlap_score(finding: Finding, gt_case: dict) -> int:
    """Score how closely a Finding's evidence overlaps a ground-truth entry."""
    expected_records = {
        (rec["record_type"], int(rec["record_id"]))
        for rec in gt_case.get("records", [])
        if "record_type" in rec and "record_id" in rec
    }
    expected_docs = set(gt_case.get("document_ids", []))

    actual_records = {(ev.record_type, ev.record_id) for ev in finding.evidence}
    actual_docs = {ev.document_id for ev in finding.evidence}

    record_overlap = len(expected_records & actual_records)
    doc_overlap = len(expected_docs & actual_docs)
    if expected_records:
        return record_overlap * 10 + doc_overlap
    if expected_docs:
        return doc_overlap
    return 1


def evaluate_against_ground_truth(
    db: Session,
    *,
    ground_truth_path: Path = DEFAULT_GROUND_TRUTH_PATH,
    run_analysis: bool = True,
) -> EvaluationReport:
    """Run conflict detection and evaluate precision/recall against ground_truth.json."""
    if not ground_truth_path.exists():
        raise FileNotFoundError(f"Ground truth manifest not found at '{ground_truth_path}'.")

    gt_payload = json.loads(ground_truth_path.read_text(encoding="utf-8"))
    planted_conflicts: list[dict] = list(gt_payload.get("planted_conflicts", []))
    normal_cases: list[dict] = list(gt_payload.get("normal_variation_cases", []))

    patients_evaluated = 0
    if run_analysis:
        analysis_summary = analyze_all_patients(db, commit=True)
        patients_evaluated = analysis_summary.patients_analyzed

    all_findings = list(
        db.scalars(
            select(Finding)
            .options(selectinload(Finding.evidence))
            .order_by(Finding.patient_id.asc(), Finding.id.asc())
        ).all()
    )
    if not run_analysis:
        patients_evaluated = int(db.scalar(select(func.count()).select_from(Patient)) or 0)

    if patients_evaluated == 0:
        return EvaluationReport(
            evaluated_at=datetime.now(timezone.utc),
            ground_truth_path=str(ground_truth_path),
            patients_evaluated=0,
            total_planted=0,
            total_detected=0,
            total_missed=0,
            total_false_alarms=0,
            overall_precision=0.0,
            overall_recall=0.0,
            overall_f1_score=0.0,
            detected=(),
            missed=(),
            false_alarms=(),
            normal_variation_results=(),
            per_type=(),
        )

    findings_by_patient: dict[str, list[Finding]] = {}
    for finding in all_findings:
        findings_by_patient.setdefault(finding.patient_id, []).append(finding)

    matched_finding_ids: set[int] = set()
    detected: list[DetectedConflict] = []
    missed: list[MissedConflict] = []

    for gt_case in planted_conflicts:
        pid = gt_case["patient_id"]
        ftype = gt_case["finding_type"]
        candidates = [
            f
            for f in findings_by_patient.get(pid, [])
            if f.id not in matched_finding_ids and f.finding_type.value == ftype
        ]

        best_finding: Finding | None = None
        best_score = 0
        for cand in candidates:
            score = _evidence_overlap_score(cand, gt_case)
            if score > best_score:
                best_score = score
                best_finding = cand

        if best_finding is not None:
            matched_finding_ids.add(best_finding.id)
            detected.append(
                DetectedConflict(
                    patient_id=pid,
                    finding_type=ftype,
                    conflict_category=gt_case.get("conflict_category", ""),
                    description=gt_case.get("description", ""),
                    matched_finding_id=best_finding.id,
                    matched_document_ids=tuple(sorted({ev.document_id for ev in best_finding.evidence})),
                )
            )
        else:
            missed.append(
                MissedConflict(
                    patient_id=pid,
                    finding_type=ftype,
                    conflict_category=gt_case.get("conflict_category", ""),
                    description=gt_case.get("description", ""),
                    expected_document_ids=tuple(gt_case.get("document_ids", [])),
                )
            )

    false_alarms: list[FalseAlarm] = []
    for finding in all_findings:
        if finding.id not in matched_finding_ids:
            false_alarms.append(
                FalseAlarm(
                    finding_id=finding.id,
                    patient_id=finding.patient_id,
                    finding_type=finding.finding_type.value,
                    severity=finding.severity,
                    explanation=finding.explanation,
                    document_ids=tuple(sorted({ev.document_id for ev in finding.evidence})),
                )
            )

    normal_results: list[NormalVariationResult] = []
    for case in normal_cases:
        pid = case["patient_id"]
        expected = int(case.get("expected_findings", 0))
        actual = len(findings_by_patient.get(pid, []))
        normal_results.append(
            NormalVariationResult(
                patient_id=pid,
                case_category=case.get("case_category", ""),
                expected_findings=expected,
                actual_findings=actual,
                passed=(actual == expected),
                description=case.get("description", ""),
            )
        )

    per_type: list[TypeMetrics] = []
    for member in FindingType:
        ftype_val = member.value
        tp = sum(1 for d in detected if d.finding_type == ftype_val)
        fn = sum(1 for m in missed if m.finding_type == ftype_val)
        fp = sum(1 for fa in false_alarms if fa.finding_type == ftype_val)
        prec = _safe_div(tp, tp + fp)
        rec = _safe_div(tp, tp + fn)
        per_type.append(
            TypeMetrics(
                finding_type=ftype_val,
                true_positives=tp,
                false_positives=fp,
                false_negatives=fn,
                precision=prec,
                recall=rec,
                f1_score=_compute_f1(prec, rec),
            )
        )

    total_tp = len(detected)
    total_fn = len(missed)
    total_fp = len(false_alarms)
    overall_prec = _safe_div(total_tp, total_tp + total_fp)
    overall_rec = _safe_div(total_tp, total_tp + total_fn)

    return EvaluationReport(
        evaluated_at=datetime.now(timezone.utc),
        ground_truth_path=str(ground_truth_path),
        patients_evaluated=patients_evaluated,
        total_planted=len(planted_conflicts),
        total_detected=total_tp,
        total_missed=total_fn,
        total_false_alarms=total_fp,
        overall_precision=overall_prec,
        overall_recall=overall_rec,
        overall_f1_score=_compute_f1(overall_prec, overall_rec),
        detected=tuple(detected),
        missed=tuple(missed),
        false_alarms=tuple(false_alarms),
        normal_variation_results=tuple(normal_results),
        per_type=tuple(per_type),
    )


def format_evaluation_report(report: EvaluationReport) -> str:
    """Format an EvaluationReport as a clear human-readable CLI summary."""
    lines = [
        "=== Conflict Detection Evaluation Report ===",
        f"Patients evaluated : {report.patients_evaluated}",
        f"Planted conflicts  : {report.total_planted}",
        f"Detected (TP)      : {report.total_detected}",
        f"Missed (FN)        : {report.total_missed}",
        f"False alarms (FP)  : {report.total_false_alarms}",
        f"Overall precision  : {report.overall_precision:.2%}",
        f"Overall recall     : {report.overall_recall:.2%}",
        f"Overall F1         : {report.overall_f1_score:.2%}",
        "",
        "--- Detected ---",
    ]
    for item in report.detected:
        lines.append(
            f"  [OK] {item.patient_id} | {item.finding_type} | {item.conflict_category} "
            f"(finding_id={item.matched_finding_id}, docs={list(item.matched_document_ids)})"
        )

    lines.append("")
    lines.append("--- Missed ---")
    if not report.missed:
        lines.append("  (none)")
    else:
        for item in report.missed:
            lines.append(
                f"  [MISS] {item.patient_id} | {item.finding_type} | {item.conflict_category}"
            )

    lines.append("")
    lines.append("--- False Alarms ---")
    if not report.false_alarms:
        lines.append("  (none)")
    else:
        for item in report.false_alarms:
            lines.append(
                f"  [FP] {item.patient_id} | {item.finding_type} ({item.severity}) | {item.explanation}"
            )

    lines.append("")
    lines.append("--- Normal Variation Checks ---")
    if not report.normal_variation_results:
        lines.append("  (none)")
    else:
        for item in report.normal_variation_results:
            tag = "PASS" if item.passed else "FAIL"
            lines.append(
                f"  [{tag}] {item.patient_id} | {item.case_category} "
                f"(expected={item.expected_findings}, actual={item.actual_findings})"
            )

    lines.append("")
    lines.append("--- Per-Type Precision / Recall ---")
    for tm in report.per_type:
        lines.append(
            f"  {tm.finding_type:24s} | TP={tm.true_positives} FP={tm.false_positives} "
            f"FN={tm.false_negatives} | P={tm.precision:.2%} R={tm.recall:.2%} F1={tm.f1_score:.2%}"
        )

    return "\n".join(lines)


def evaluate_in_isolated_db(
    *,
    ground_truth_path: Path = DEFAULT_GROUND_TRUTH_PATH,
    run_analysis: bool = True,
) -> EvaluationReport:
    """Run synthetic benchmark evaluation in an isolated in-memory database.

    Never reads from or writes to the application's primary database.
    """
    if not ground_truth_path.exists():
        raise FileNotFoundError(f"Ground truth manifest not found at '{ground_truth_path}'.")

    eval_engine = build_engine("sqlite:///:memory:")
    eval_session_local = sessionmaker(
        bind=eval_engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
        class_=Session,
    )
    try:
        create_tables(eval_engine)
        with eval_session_local() as eval_db:
            seed_database(eval_db, force=True, ground_truth_path=None)
            return evaluate_against_ground_truth(
                eval_db,
                ground_truth_path=ground_truth_path,
                run_analysis=run_analysis,
            )
    finally:
        eval_engine.dispose()


def main() -> None:
    """CLI entry point to run evaluation against ground_truth.json in an isolated DB."""
    parser = argparse.ArgumentParser(
        description="Evaluate conflict detection precision & recall against ground_truth.json."
    )
    parser.add_argument(
        "--ground-truth-path",
        type=Path,
        default=DEFAULT_GROUND_TRUTH_PATH,
        help="Path to ground_truth.json.",
    )
    parser.add_argument(
        "--no-run-analysis",
        action="store_true",
        help="Evaluate seeded ground-truth findings without re-running the conflict engine.",
    )
    args = parser.parse_args()

    report = evaluate_in_isolated_db(
        ground_truth_path=args.ground_truth_path,
        run_analysis=not args.no_run_analysis,
    )
    print(format_evaluation_report(report))


if __name__ == "__main__":
    main()
