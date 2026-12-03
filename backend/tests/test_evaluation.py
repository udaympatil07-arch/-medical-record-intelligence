"""Tests for Phase 3 ground-truth evaluation, recall guarantee, and normal-variation cases."""

from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database.models import Finding, FindingType
from app.database.seed import seed_database
from app.evaluation.evaluate import (
    evaluate_against_ground_truth,
    format_evaluation_report,
)


def test_planted_conflicts_recall_is_100_percent(db_session: Session, tmp_path: Path) -> None:
    """Engine must achieve 100% recall on all 7 planted conflicts after clearing pre-seeded findings."""
    gt_path = tmp_path / "ground_truth.json"
    seed_database(db_session, ground_truth_path=gt_path)

    # Delete seeded findings so evaluation strictly tests the conflict engine itself.
    db_session.execute(delete(Finding))
    db_session.commit()

    report = evaluate_against_ground_truth(
        db_session,
        ground_truth_path=gt_path,
        run_analysis=True,
    )

    assert report.total_planted == 7
    assert report.total_detected == 7
    assert report.total_missed == 0
    assert report.overall_recall == 1.0, (
        f"Recall below 100%: {report.overall_recall:.2%}; missed={report.missed}"
    )
    for tm in report.per_type:
        if tm.true_positives + tm.false_negatives > 0:
            assert tm.recall == 1.0
        else:
            assert tm.false_positives == 0


def test_normal_variation_and_baseline_patients_do_not_over_flag(
    db_session: Session,
    tmp_path: Path,
) -> None:
    """Normal-variation cases (PAT-SYNTH-018..020) and clean baselines produce zero findings."""
    gt_path = tmp_path / "ground_truth.json"
    seed_database(db_session, ground_truth_path=gt_path)
    db_session.execute(delete(Finding))
    db_session.commit()

    report = evaluate_against_ground_truth(
        db_session,
        ground_truth_path=gt_path,
        run_analysis=True,
    )

    assert len(report.normal_variation_results) == 3
    for nv in report.normal_variation_results:
        assert nv.passed is True, f"Normal variation over-flagged: {nv}"
        assert nv.actual_findings == 0

    clean_patient_ids = [f"PAT-SYNTH-{i:03d}" for i in range(8, 21)]
    clean_findings = db_session.scalars(
        select(Finding).where(Finding.patient_id.in_(clean_patient_ids))
    ).all()
    assert clean_findings == []


def test_evaluation_report_endpoint_returns_metrics(client: TestClient) -> None:
    """GET /api/v1/evaluation/report returns full precision/recall breakdown and normal checks."""
    resp = client.get("/api/v1/evaluation/report")
    assert resp.status_code == 200
    payload = resp.json()

    assert payload["patients_evaluated"] == 20
    assert payload["total_planted"] == 7
    assert payload["total_detected"] == 7
    assert payload["total_missed"] == 0
    assert payload["overall_recall"] == 1.0
    assert len(payload["detected"]) == 7
    assert payload["missed"] == []
    assert len(payload["per_type"]) == len(FindingType)
    assert "reference_sources" in payload
    assert len(payload["normal_variation_results"]) == 3
    assert all(item["passed"] is True for item in payload["normal_variation_results"])


def test_evaluation_missing_ground_truth_raises_and_formats_report(
    db_session: Session,
    tmp_path: Path,
) -> None:
    """Missing ground_truth.json raises FileNotFoundError; format_evaluation_report renders sections."""
    missing_path = tmp_path / "does_not_exist.json"
    with pytest.raises(FileNotFoundError):
        evaluate_against_ground_truth(db_session, ground_truth_path=missing_path)

    gt_path = tmp_path / "ground_truth.json"
    seed_database(db_session, ground_truth_path=gt_path)
    report = evaluate_against_ground_truth(db_session, ground_truth_path=gt_path, run_analysis=True)
    rendered = format_evaluation_report(report)
    assert "Conflict Detection Evaluation Report" in rendered
    assert "Overall recall     : 100.00%" in rendered
    assert "Normal Variation Checks" in rendered
    assert "Per-Type Precision / Recall" in rendered
