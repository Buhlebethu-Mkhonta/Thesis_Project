# ============================================================
# Imports
# ============================================================
import csv
import json

import pytest

from experimental_pipeline.evaluate_run import calculate_iou, evaluate_run, match_frame


# ============================================================
# Shared detection fixture
# ============================================================
def box(class_id=0, confidence=None):
    """Create a simple test box."""
    result = {
        "class_id": class_id,
        "class_name": "person" if class_id == 0 else "vehicle",
        "x1": 10.0,
        "y1": 10.0,
        "x2": 30.0,
        "y2": 30.0,
    }

    if confidence is None:
        result["model_name"] = "generated_obstacle_test"
    else:
        result["confidence"] = confidence

    return result


# ============================================================
# Box overlap and one-to-one matching
# ============================================================
def test_identical_boxes_have_iou_one():
    test_box = {"x1": 0, "y1": 0, "x2": 10, "y2": 10}
    assert calculate_iou(test_box, test_box) == pytest.approx(1.0)


# ============================================================
# Test: Non overlapping boxes have zero IOU
# ============================================================
def test_non_overlapping_boxes_have_zero_iou():
    a = {"x1": 0, "y1": 0, "x2": 10, "y2": 10}
    b = {"x1": 20, "y1": 20, "x2": 30, "y2": 30}
    assert calculate_iou(a, b) == 0.0


# ============================================================
# Test: Partial overlap
# ============================================================
def test_partial_overlap():
    a = {"x1": 0, "y1": 0, "x2": 2, "y2": 2}
    b = {"x1": 1, "y1": 1, "x2": 3, "y2": 3}
    assert calculate_iou(a, b) == pytest.approx(1 / 7)


# ============================================================
# Test: One GT can only match once
# ============================================================
def test_one_gt_can_only_match_once():
    ground_truth = [box()]
    predictions = [box(confidence=0.9), box(confidence=0.8)]
    results = match_frame(ground_truth, predictions)
    outcomes = [result["outcome"] for result in results]

    assert outcomes.count("TP") == 1
    assert outcomes.count("FP") == 1
    assert outcomes.count("FN") == 0


# ============================================================
# Test: Wrong class does not match
# ============================================================
def test_wrong_class_does_not_match():
    ground_truth = [box(class_id=0)]
    predictions = [box(class_id=1, confidence=0.9)]
    results = match_frame(ground_truth, predictions)
    outcomes = sorted(result["outcome"] for result in results)

    assert outcomes == ["FN", "FP"]


# ============================================================
# Test: Prediction without GT is false positive
# ============================================================
def test_prediction_without_gt_is_false_positive():
    results = match_frame([], [box(confidence=0.44)])

    assert len(results) == 1
    assert results[0]["outcome"] == "FP"


# ============================================================
# Recorded-run fixture and end-to-end evaluation
# ============================================================
def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)

    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


# ============================================================
# Test: Complete run evaluation
# ============================================================
def test_complete_run_evaluation(tmp_path):
    run = tmp_path / "run"
    frames = run / "frames"
    frames.mkdir(parents=True)
    (frames / "frame_000001.png").touch()

    write_csv(
        run / "ground_truth" / "annotations.csv",
        ["frame_id", "model_name", "class_id", "class_name", "x_center", "y_center", "width", "height"],
        [
            {
                "frame_id": 1,
                "model_name": "generated_obstacle_person",
                "class_id": 0,
                "class_name": "person",
                "x_center": 0.5,
                "y_center": 0.5,
                "width": 0.2,
                "height": 0.2,
            }
        ],
    )

    write_csv(
        run / "predictions" / "predictions.csv",
        ["frame_id", "class_id", "class_name", "confidence", "x1", "y1", "x2", "y2"],
        [
            {
                "frame_id": 1,
                "class_id": 0,
                "class_name": "person",
                "confidence": 0.9,
                "x1": 40,
                "y1": 40,
                "x2": 60,
                "y2": 60,
            },
            {
                "frame_id": 1,
                "class_id": 1,
                "class_name": "vehicle",
                "confidence": 0.8,
                "x1": 40,
                "y1": 40,
                "x2": 60,
                "y2": 60,
            },
        ],
    )

    write_csv(
        run / "timing" / "inference.csv",
        ["inference_time_ms", "inference_throughput_fps"],
        [{"inference_time_ms": 500, "inference_throughput_fps": 2}],
    )

    (run / "run_metadata.json").write_text(
        json.dumps({"run_id": "test_run", "git_commit": "a" * 40, "git_dirty": False, "confidence_threshold": 0.25}),
        encoding="utf-8",
    )

    camera_config = tmp_path / "camera.yaml"

    camera_config.write_text("camera:\n  resolution:\n    width: 100\n    height: 100\n", encoding="utf-8")

    summary = evaluate_run(run, camera_config=camera_config)

    assert summary["tp"] == 1
    assert summary["fp"] == 1
    assert summary["fn"] == 0
    assert summary["precision"] == pytest.approx(0.5)
    assert summary["recall"] == pytest.approx(1.0)


# ============================================================
# Threshold boundaries and confidence ordering
# ============================================================
def test_iou_exactly_at_threshold_matches():
    ground_truth = [box()]
    prediction = box(confidence=0.9)

    # Shift prediction so IoU is exactly 0.50.
    prediction["x1"] = 10.0
    prediction["x2"] = 30.0
    prediction["y1"] = 10.0
    prediction["y2"] = 20.0
    ground_truth[0]["x1"] = 10.0
    ground_truth[0]["x2"] = 30.0
    ground_truth[0]["y1"] = 10.0
    ground_truth[0]["y2"] = 30.0
    results = match_frame(ground_truth, [prediction], iou_threshold=0.50)

    assert results[0]["outcome"] == "TP"


# ============================================================
# Test: IOU below threshold does not match
# ============================================================
def test_iou_below_threshold_does_not_match():
    ground_truth = [box()]
    prediction = box(confidence=0.9)
    prediction["x1"] = 10.0
    prediction["x2"] = 30.0
    prediction["y1"] = 10.0
    prediction["y2"] = 19.9
    results = match_frame(ground_truth, [prediction], iou_threshold=0.50)
    outcomes = sorted(result["outcome"] for result in results)

    assert outcomes == ["FN", "FP"]


# ============================================================
# Test: Predictions are processed highest confidence first
# ============================================================
def test_predictions_are_processed_highest_confidence_first():
    ground_truth = [box()]
    predictions = [box(confidence=0.40), box(confidence=0.90)]
    results = match_frame(ground_truth, predictions)

    assert results[0]["outcome"] == "TP"
    assert results[0]["confidence"] == pytest.approx(0.90)
    assert results[1]["outcome"] == "FP"
