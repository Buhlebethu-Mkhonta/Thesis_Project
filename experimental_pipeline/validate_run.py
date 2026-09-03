"""Validate internal consistency of one recorded experiment run."""

import csv
import sys
from collections import Counter
from pathlib import Path


def validate_run(run_directory):
    """Check recorded frames, inference rows, and prediction rows."""

    run_directory = Path(run_directory)

    frames_directory = run_directory / "frames"
    timing_path = run_directory / "timing" / "inference.csv"
    predictions_path = (
        run_directory / "predictions" / "predictions.csv"
    )

    errors = []

    # -------------------------------------------------
    # Load frames
    # -------------------------------------------------

    frame_files = sorted(
        frames_directory.glob("frame_*.png")
    )

    frame_ids = {
        int(frame.stem.split("_")[1])
        for frame in frame_files
    }

    # -------------------------------------------------
    # Load inference rows
    # -------------------------------------------------

    with timing_path.open(
        "r",
        newline="",
        encoding="utf-8",
    ) as file:

        reader = csv.DictReader(file)
        inference_rows = list(reader)

    inference_ids = {
        int(row["frame_id"])
        for row in inference_rows
    }

    # -------------------------------------------------
    # Load prediction rows
    # -------------------------------------------------

    with predictions_path.open(
        "r",
        newline="",
        encoding="utf-8",
    ) as file:

        reader = csv.DictReader(file)
        prediction_rows = list(reader)

    prediction_ids = [
        int(row["frame_id"])
        for row in prediction_rows
    ]

    prediction_counts = Counter(
        prediction_ids
    )

    # -------------------------------------------------
    # Check frame count
    # -------------------------------------------------

    if len(frame_files) != len(inference_rows):

        errors.append(
            "Frame count does not match inference row count: "
            f"{len(frame_files)} frames vs "
            f"{len(inference_rows)} inference rows."
        )

    # -------------------------------------------------
    # Check frame IDs
    # -------------------------------------------------

    if frame_ids != inference_ids:

        errors.append(
            "Frame IDs do not exactly match "
            "inference frame IDs."
        )

    # -------------------------------------------------
    # Check prediction frame IDs
    # -------------------------------------------------

    invalid_prediction_ids = (
        set(prediction_ids)
        - inference_ids
    )

    if invalid_prediction_ids:

        errors.append(
            "Predictions reference missing frames: "
            f"{sorted(invalid_prediction_ids)}"
        )

    # -------------------------------------------------
    # Check detection counts
    # -------------------------------------------------

    for row in inference_rows:

        frame_id = int(
            row["frame_id"]
        )

        expected_count = int(
            row["detection_count"]
        )

        actual_count = (
            prediction_counts[frame_id]
        )

        if actual_count != expected_count:

            errors.append(
                f"Frame {frame_id}: "
                f"inference.csv reports "
                f"{expected_count} detections, "
                f"but predictions.csv contains "
                f"{actual_count} rows."
            )

    # -------------------------------------------------
    # Result
    # -------------------------------------------------

    if errors:

        print("RUN VALIDATION FAILED")

        for error in errors:
            print(f"- {error}")

        return False

    print("RUN VALIDATION PASSED")

    print(
        f"Frames: {len(frame_files)}"
    )

    print(
        f"Inference rows: "
        f"{len(inference_rows)}"
    )

    print(
        f"Prediction rows: "
        f"{len(prediction_rows)}"
    )

    return True


def main():
    """Validate the run directory supplied on the command line."""

    if len(sys.argv) != 2:

        print(
            "Usage: "
            "python -m experimental_pipeline.validate_run "
            "<run_directory>"
        )

        return

    success = validate_run(
        sys.argv[1]
    )

    if not success:
        raise SystemExit(1)


if __name__ == "__main__":
    main()