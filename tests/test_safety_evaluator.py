"""Tests for the ground-truth-blind safety prediction and scoring stages."""

# ============================================================
# Imports
# ============================================================
import csv
import json
from pathlib import Path

from experimental_pipeline.evaluate_safety import (
    analyse_results,
    assess_run_predictions,
    calculate_safety_metrics,
    score_run_predictions,
)
from experimental_pipeline.safety_assessment import (
    load_camera_matrix,
    load_class_footprint_radii,
)


# ============================================================
# Repository root for evaluation fixtures
# ============================================================
ROOT = Path(__file__).resolve().parents[1]


# ============================================================
# Write CSV
# ============================================================
def _write_csv(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


# ============================================================
# Create a recorded run with aligned poses and detector predictions
# ============================================================
def _make_run(root: Path, name: str, *, with_centre_detection: bool) -> Path:
    run = root / name
    _write_csv(
        run / "ground_truth" / "alignment.csv",
        [
            "frame_id",
            "sim_time_sec",
            "sim_time_nanosec",
            "vehicle_x",
            "vehicle_y",
            "vehicle_z",
            "qx",
            "qy",
            "qz",
            "qw",
            "nearest_sample_delta_ms",
            "alignment_method",
        ],
        [
            {
                "frame_id": 1,
                "sim_time_sec": 10,
                "sim_time_nanosec": 0,
                "vehicle_x": 0.0,
                "vehicle_y": 0.0,
                "vehicle_z": 20.0,
                "qx": 0.0,
                "qy": 0.0,
                "qz": 0.0,
                "qw": 1.0,
                "nearest_sample_delta_ms": 0.0,
                "alignment_method": "exact",
            }
        ],
    )
    predictions = []

    if with_centre_detection:
        predictions.append(
            {
                "frame_id": 1,
                "sim_time_sec": 10,
                "sim_time_nanosec": 0,
                "class_id": 0,
                "class_name": "person",
                "confidence": 0.9,
                "x1": 300.0,
                "y1": 100.0,
                "x2": 340.0,
                "y2": 240.0,
            }
        )

    _write_csv(
        run / "predictions" / "predictions.csv",
        [
            "frame_id",
            "sim_time_sec",
            "sim_time_nanosec",
            "class_id",
            "class_name",
            "confidence",
            "x1",
            "y1",
            "x2",
            "y2",
        ],
        predictions,
    )

    return run


# ============================================================
# Write scenario labels for the scoring phase
# ============================================================
def _write_metadata(run: Path, target: str) -> None:
    data = {
        "run_id": run.name,
        "target_landing_status": target,
        "visual_condition": "nominal",
        "obstacle_density": "low",
    }
    (run / "run_metadata.json").write_text(json.dumps(data), encoding="utf-8")


# ============================================================
# Load camera and obstacle-footprint settings for assessment
# ============================================================
def _assessment_inputs():
    return {
        "camera_matrix": load_camera_matrix(ROOT / "configs" / "camera_config.yaml"),
        "class_footprint_radii": load_class_footprint_radii(
            ROOT / "configs" / "obstacle_assets.yaml"
        ),
        "landing_zone_radius_m": 3.0,
    }


# ============================================================
# Test: Prediction phase is ground truth blind
# ============================================================
def test_prediction_phase_is_ground_truth_blind(tmp_path):
    run = _make_run(tmp_path, "blocked_name_is_not_read", with_centre_detection=True)

    # Deliberately do not create run_metadata.json. Prediction must still work.
    frame_rows, run_prediction = assess_run_predictions(run, **_assessment_inputs())

    assert frame_rows[0]["predicted_status"] == "unsafe"
    assert run_prediction["predicted_status"] == "unsafe"


# ============================================================
# Test: No recorded detections produces safe prediction
# ============================================================
def test_no_recorded_detections_produces_safe_prediction(tmp_path):
    run = _make_run(tmp_path, "run_without_predictions", with_centre_detection=False)

    _, run_prediction = assess_run_predictions(run, **_assessment_inputs())

    assert run_prediction["predicted_status"] == "safe"
    assert run_prediction["detection_count"] == 0


# ============================================================
# Test: Ground truth is opened only by scoring phase
# ============================================================
def test_ground_truth_is_opened_only_by_scoring_phase(tmp_path):
    run = _make_run(tmp_path, "formal_test_run", with_centre_detection=True)
    _write_metadata(run, "blocked")
    _, run_prediction = assess_run_predictions(run, **_assessment_inputs())

    scored = score_run_predictions(tmp_path, [run_prediction])

    assert scored[0]["true_status"] == "unsafe"
    assert scored[0]["predicted_status"] == "unsafe"
    assert scored[0]["outcome"] == "TP"


# ============================================================
# Test: Metrics expose false safe rate
# ============================================================
def test_metrics_expose_false_safe_rate():
    metrics = calculate_safety_metrics(
        [
            {"outcome": "TP"},
            {"outcome": "FN"},
            {"outcome": "TN"},
            {"outcome": "FP"},
        ]
    )

    assert metrics["accuracy"] == 0.5
    assert metrics["unsafe_recall"] == 0.5
    assert metrics["safe_specificity"] == 0.5
    assert metrics["balanced_accuracy"] == 0.5
    assert metrics["false_safe_rate"] == 0.5


# ============================================================
# Test: Collection analysis writes separate prediction and scoring files
# ============================================================
def test_collection_analysis_writes_separate_prediction_and_scoring_files(tmp_path):
    results = tmp_path / "results"
    unsafe_run = _make_run(results, "formal_v3_blocked", with_centre_detection=True)
    safe_run = _make_run(results, "formal_v3_clear", with_centre_detection=False)
    _write_metadata(unsafe_run, "blocked")
    _write_metadata(safe_run, "clear")
    output = tmp_path / "analysis"

    summary = analyse_results(
        results,
        output,
        expected_runs=2,
        camera_config_path=ROOT / "configs" / "camera_config.yaml",
        asset_config_path=ROOT / "configs" / "obstacle_assets.yaml",
    )

    assert (output / "frame_decisions.csv").is_file()
    assert (output / "run_predictions.csv").is_file()
    assert (output / "run_scoring.csv").is_file()
    assert (output / "summary.json").is_file()
    assert summary["prediction_ground_truth_separation"] is True
    assert summary["metrics"]["accuracy"] == 1.0
