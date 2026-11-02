"""Tests for permanent safety-result reporting and error evidence."""

# ============================================================
# Imports
# ============================================================
import csv
import json
from pathlib import Path

import pytest

from experimental_pipeline.report_safety import generate_report


# ============================================================
# Write CSV
# ============================================================
def _write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


# ============================================================
# Create saved safety results and supporting evidence for report tests
# ============================================================
def _build_fixture(root: Path):
    results = root / "results"
    analysis = root / "analysis"
    output = root / "report"
    scoring_fields = [
        "run_id", "visual_condition", "obstacle_density",
        "target_landing_status", "true_status", "predicted_status", "outcome",
    ]
    prediction_fields = [
        "run_id", "predicted_status", "frame_count", "unsafe_frame_count",
        "detection_count", "valid_projection_count", "invalid_projection_count",
        "first_unsafe_frame_id", "first_unsafe_altitude_m",
    ]
    scoring = [
        {
            "run_id": "run_fp", "visual_condition": "low_light",
            "obstacle_density": "medium", "target_landing_status": "clear",
            "true_status": "safe", "predicted_status": "unsafe", "outcome": "FP",
        },
        {
            "run_id": "run_fn", "visual_condition": "reduced_visibility",
            "obstacle_density": "high", "target_landing_status": "blocked",
            "true_status": "unsafe", "predicted_status": "safe", "outcome": "FN",
        },
    ]
    predictions = [
        {
            "run_id": "run_fp", "predicted_status": "unsafe", "frame_count": 1,
            "unsafe_frame_count": 1, "detection_count": 1,
            "valid_projection_count": 1, "invalid_projection_count": 0,
            "first_unsafe_frame_id": 1, "first_unsafe_altitude_m": 5.3,
        },
        {
            "run_id": "run_fn", "predicted_status": "safe", "frame_count": 1,
            "unsafe_frame_count": 0, "detection_count": 0,
            "valid_projection_count": 0, "invalid_projection_count": 0,
            "first_unsafe_frame_id": "", "first_unsafe_altitude_m": "",
        },
    ]
    _write_csv(analysis / "run_scoring.csv", scoring_fields, scoring)
    _write_csv(analysis / "run_predictions.csv", prediction_fields, predictions)
    (analysis / "summary.json").write_text(
        json.dumps(
            {
                "analysis_git": {"commit": "frozen-analysis", "dirty": False},
                "prediction_ground_truth_separation": True,
                "metrics": {"runs": 2, "tp": 0, "tn": 0, "fp": 1, "fn": 1},
            }
        ),
        encoding="utf-8",
    )

    match_fields = [
        "frame_id", "class_id", "class_name", "outcome", "confidence", "iou",
        "gt_model_name",
    ]
    raw_prediction_fields = [
        "frame_id", "sim_time_sec", "sim_time_nanosec", "class_id", "class_name",
        "confidence", "x1", "y1", "x2", "y2",
    ]
    _write_csv(
        results / "run_fp" / "predictions" / "predictions.csv",
        raw_prediction_fields,
        [{
            "frame_id": 1, "sim_time_sec": 1, "sim_time_nanosec": 0,
            "class_id": 0, "class_name": "person", "confidence": 0.35,
            "x1": 10, "y1": 20, "x2": 30, "y2": 40,
        }],
    )
    _write_csv(
        results / "run_fp" / "evaluation" / "matches.csv",
        match_fields,
        [{
            "frame_id": 1, "class_id": 0, "class_name": "person", "outcome": "FP",
            "confidence": 0.35, "iou": 0.0, "gt_model_name": "",
        }],
    )
    _write_csv(
        results / "run_fn" / "predictions" / "predictions.csv",
        raw_prediction_fields,
        [],
    )
    _write_csv(
        results / "run_fn" / "evaluation" / "matches.csv",
        match_fields,
        [{
            "frame_id": 1, "class_id": 0, "class_name": "person", "outcome": "FN",
            "confidence": "", "iou": 0.0,
            "gt_model_name": "generated_obstacle_person_01_obstacle_001",
        }],
    )
    return results, analysis, output


# ============================================================
# Test: Report saves condition metrics and error evidence
# ============================================================
def test_report_saves_condition_metrics_and_error_evidence(tmp_path):
    results, analysis, output = _build_fixture(tmp_path)
    summary = generate_report(results, analysis, output, expected_runs=2)

    assert summary["misclassified_run_count"] == 2
    assert (output / "condition_metrics.csv").is_file()
    assert (output / "misclassified_runs.csv").is_file()
    assert (output / "error_evidence.csv").is_file()
    assert (output / "input_manifest.csv").is_file()
    assert (output / "SAFETY_RESULTS_REPORT.md").is_file()

    evidence = {
        row["run_id"]: row
        for row in csv.DictReader((output / "error_evidence.csv").open(newline=""))
    }
    assert evidence["run_fp"]["triggering_fp_count"] == "1"
    assert evidence["run_fn"]["designated_blocker_fn_count"] == "1"
    assert evidence["run_fn"]["evidence_interpretation"] == "designated_blocker_never_matched"


# ============================================================
# Test: Report rejects mismatched run sets
# ============================================================
def test_report_rejects_mismatched_run_sets(tmp_path):
    results, analysis, output = _build_fixture(tmp_path)
    rows = list(csv.DictReader((analysis / "run_predictions.csv").open(newline="")))
    rows.pop()
    _write_csv(analysis / "run_predictions.csv", list(rows[0]), rows)

    with pytest.raises(ValueError, match="same run IDs"):
        generate_report(results, analysis, output, expected_runs=2)


# ============================================================
# Test: Report does not overwrite existing output
# ============================================================
def test_report_does_not_overwrite_existing_output(tmp_path):
    results, analysis, output = _build_fixture(tmp_path)
    output.mkdir()
    (output / "keep.txt").write_text("preserve me", encoding="utf-8")

    with pytest.raises(FileExistsError):
        generate_report(results, analysis, output, expected_runs=2)

    assert (output / "keep.txt").read_text(encoding="utf-8") == "preserve me"
