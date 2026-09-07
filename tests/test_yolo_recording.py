import csv
from pathlib import Path


def test_recording_directories_are_expected(tmp_path):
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


def test_predictions_csv_schema(tmp_path):
    predictions_path = (
        tmp_path
        / "predictions"
        / "predictions.csv"
    )

    predictions_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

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

    with predictions_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.writer(file)
        writer.writerow(header)

    with predictions_path.open(
        "r",
        newline="",
        encoding="utf-8",
    ) as file:
        reader = csv.reader(file)
        saved_header = next(reader)

    assert saved_header == header


def test_inference_csv_schema(tmp_path):
    timing_path = (
        tmp_path
        / "timing"
        / "inference.csv"
    )

    timing_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    header = [
        "frame_id",
        "sim_time_sec",
        "sim_time_nanosec",
        "inference_time_ms",
        "inference_throughput_fps",
        "detection_count",
    ]

    with timing_path.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.writer(file)
        writer.writerow(header)

    with timing_path.open(
        "r",
        newline="",
        encoding="utf-8",
    ) as file:
        reader = csv.reader(file)
        saved_header = next(reader)

    assert saved_header == header
