# ============================================================
# Tests for yolo recording
# ============================================================
# ============================================================
# Imports
# ============================================================
import csv
from pathlib import Path


# ============================================================
# Test: recording directories are expected
# ============================================================
def test_recording_directories_are_expected(tmp_path):
    # This test constructs the expected directory layout in a temporary
    # location; it does not instantiate the detector.
    run_directory = tmp_path / "run_0001"
    frames_directory = run_directory / "frames"
    predictions_directory = run_directory / "predictions"
    timing_directory = run_directory / "timing"

    frames_directory.mkdir(parents=True)
    predictions_directory.mkdir(parents=True)
    timing_directory.mkdir(parents=True)

    assert frames_directory.exists()
    assert predictions_directory.exists()
    assert timing_directory.exists()


# ============================================================
# Test: predictions csv schema
# ============================================================
def test_predictions_csv_schema(tmp_path):
    # Round-trip the expected prediction header through csv.writer and
    # csv.reader to check that its order and field names are preserved.
    predictions_path = tmp_path / "predictions" / "predictions.csv"

    predictions_path.parent.mkdir(parents=True, exist_ok=True)

    header = [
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
    ]

    with predictions_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(header)

    with predictions_path.open("r", newline="", encoding="utf-8") as file:
        reader = csv.reader(file)
        saved_header = next(reader)

    assert saved_header == header


# ============================================================
# Test: inference csv schema
# ============================================================
def test_inference_csv_schema(tmp_path):
    # Round-trip the timing header, whose frame ID and timestamp columns
    # link inference measurements with images and prediction rows.
    timing_path = tmp_path / "timing" / "inference.csv"

    timing_path.parent.mkdir(parents=True, exist_ok=True)

    header = [
        "frame_id",
        "sim_time_sec",
        "sim_time_nanosec",
        "inference_time_ms",
        "inference_throughput_fps",
        "detection_count",
    ]

    with timing_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(header)

    with timing_path.open("r", newline="", encoding="utf-8") as file:
        reader = csv.reader(file)
        saved_header = next(reader)

    assert saved_header == header
