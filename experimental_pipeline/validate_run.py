"""Validate recorded run completeness and integrity without repairing data."""

# ============================================================
# Imports
# ============================================================
from collections import Counter
import csv
import json
import math
from pathlib import Path
import re
import sys

from experimental_pipeline.run_metadata import CONFIG_HASH_PATHS


# ============================================================
# Expected SHA256 fingerprint format
# ============================================================
# Expected format for file hashes
SHA256 = re.compile(r"[0-9a-f]{64}")


# ============================================================
# Return all metadata problems, including missing PX4 height confirmation
# ============================================================
def _metadata_errors(data):
    """Return all metadata problems, including missing PX4 height confirmation."""
    # Accumulate diagnostics so the caller can see all detected metadata
    # problems in one report.
    errors = []
    if not isinstance(data, dict):
        return ["run_metadata.json must contain a JSON object"]

    # ============================================================
    # Check saved file hashes
    # ============================================================
    for field in ("model_sha256", *CONFIG_HASH_PATHS):
        if not isinstance(data.get(field), str) or not SHA256.fullmatch(data[field]):
            errors.append(f"Metadata {field} must be 64 lowercase hexadecimal characters")
    for field in (
        "model_path",
        "device",
        "inference_backend",
        "run_id",
        "world",
        "scenario_id",
        "visual_condition",
        "obstacle_density",
        "landing_status",
        "target_landing_status",
    ):
        if not isinstance(data.get(field), str) or not data[field].strip():
            errors.append(f"Metadata {field} must be a nonempty string")

    # ============================================================
    # Check Git history and numeric settings
    # ============================================================
    if not isinstance(data.get("git_commit"), str) or not re.fullmatch(
        r"(?:[0-9a-f]{40}|[0-9a-f]{64})", data["git_commit"]
    ):
        errors.append("Metadata git_commit must be a full Git HEAD SHA")
    # Use exact types where needed: Python treats bool as a subclass of int,
    # but a Boolean flag and a numeric setting mean different things.
    if type(data.get("git_dirty")) is not bool:
        errors.append("Metadata git_dirty must be Boolean")
    for field in ("image_size", "seed"):
        if type(data.get(field)) is not int or data[field] < (1 if field == "image_size" else 0):
            errors.append(f"Metadata {field} must be a valid integer")
    for field in ("confidence_threshold", "target_altitude_m", "evaluation_min_altitude_m"):
        value = data.get(field)
        if type(value) not in (int, float) or not math.isfinite(value) or value <= 0:
            errors.append(f"Metadata {field} must be positive and finite")
    confidence = data.get("confidence_threshold")
    if type(confidence) in (int, float) and confidence > 1:
        errors.append("Metadata confidence_threshold must not exceed 1")
    if data.get("landing_status") != data.get("target_landing_status"):
        errors.append("Metadata landing_status and target_landing_status disagree")

    # ============================================================
    # Check the supported scenario choices
    # ============================================================
    for field, allowed in (
        ("visual_condition", {"nominal", "reduced_visibility", "low_light"}),
        ("obstacle_density", {"low", "medium", "high"}),
        ("landing_status", {"clear", "blocked"}),
    ):
        if not isinstance(data.get(field), str) or data[field] not in allowed:
            errors.append(f"Metadata {field} is not a supported scenario value")

    # ============================================================
    # Compare the requested height with the PX4 readback
    # ============================================================
    confirmed = data.get("confirmed_px4_takeoff_altitude_m")
    intended = data.get("target_altitude_m")
    if type(confirmed) not in (int, float) or not math.isfinite(confirmed):
        errors.append("Metadata confirmed_px4_takeoff_altitude_m must contain runtime PX4 confirmation")
    elif type(intended) in (int, float) and not math.isclose(confirmed, intended, rel_tol=0, abs_tol=1e-3):
        errors.append("Confirmed PX4 takeoff altitude does not match target_altitude_m")
    return errors


# ============================================================
# Read valid CSV rows, appending file/column errors to the caller's list
# ============================================================
def _read_csv(path, required, errors):
    """Read valid CSV rows, appending file/column errors to the caller's list."""
    try:
        with path.open(newline="", encoding="utf-8") as file:
            reader = csv.DictReader(file, strict=True)
            # The CSV may have extra columns, but all columns required by this check
            # must be present before rows can be interpreted.
            if not required.issubset(reader.fieldnames or []):
                errors.append(f"{path.name}: missing required columns {sorted(required)}")
                return []
            rows = list(reader)
            # DictReader uses None for extra columns or missing values caused by
            # a row with the wrong number of fields.
            if any(None in row or any(value is None for value in row.values()) for row in rows):
                errors.append(f"{path.name}: malformed CSV row width")
                return []
            return rows
    except (OSError, UnicodeError, csv.Error) as exc:
        errors.append(f"Cannot read {path}: {exc}")
        return []


# ============================================================
# Convert one column to integers and report invalid values by CSV line
# ============================================================
def _integers(rows, column, label, errors, minimum=0):
    """Convert one column to integers and report invalid values by CSV line."""
    values = []
    # The header is CSV line 1, so data-row diagnostics start at line 2.
    for index, row in enumerate(rows, start=2):
        try:
            value = int(row[column])
            if value < minimum:
                raise ValueError("below minimum")
            values.append(value)
        except (ValueError, TypeError, KeyError):
            errors.append(f"{label} row {index}: invalid {column}")
    return values


# ============================================================
# Return integer nanosecond timestamps and report duplicates/order errors
# ============================================================
def _timestamps(rows, label, errors):
    """Return integer nanosecond timestamps and report duplicates/order errors."""
    seconds = _integers(rows, "sim_time_sec", label, errors)
    nanoseconds = _integers(rows, "sim_time_nanosec", label, errors)
    if len(seconds) != len(rows) or len(nanoseconds) != len(rows):
        return []
    if any(value >= 1_000_000_000 for value in nanoseconds):
        errors.append(f"{label}: sim_time_nanosec must be below 1000000000")
        return []
    # Use integer nanoseconds so timestamp comparisons stay exact.
    stamps = [sec * 1_000_000_000 + ns for sec, ns in zip(seconds, nanoseconds)]
    if len(stamps) != len(set(stamps)):
        errors.append(f"{label}: duplicate timestamps")
    # Compare adjacent timestamps in recorded order; sorting first would
    # hide samples that arrived out of sequence.
    if any(current <= previous for previous, current in zip(stamps, stamps[1:])):
        errors.append(f"{label}: timestamps must be strictly increasing in recorded order")
    return stamps


# ============================================================
# Return False with actionable diagnostics for incomplete/malformed runs
# ============================================================
def validate_run(run_directory):
    """Return False with actionable diagnostics for incomplete/malformed runs."""
    run = Path(run_directory)
    errors = []
    try:
        metadata = json.loads((run / "run_metadata.json").read_text(encoding="utf-8"))
        errors.extend(_metadata_errors(metadata))
        if isinstance(metadata, dict) and metadata.get("git_dirty") is True:
            print("WARNING: Run was prepared from a dirty Git tree; final experiments should be clean.")
    except (OSError, UnicodeError, ValueError) as exc:
        errors.append(f"Cannot read run_metadata.json: {exc}")

    # ============================================================
    # Check the saved world and camera frames
    # ============================================================
    worlds = [path for path in (run / "world").glob("*.sdf") if path.is_file()]
    if len(worlds) != 1:
        errors.append(f"Expected exactly one world SDF snapshot; found {len(worlds)}")
    frames = sorted(path for path in (run / "frames").glob("frame_*.png") if path.is_file())
    if not (run / "frames").is_dir() or not frames:
        errors.append("frames directory must exist and contain recorded frames")
    frame_ids = []
    for frame in frames:
        match = re.fullmatch(r"frame_([0-9]+)\.png", frame.name)
        if not match or int(match[1]) < 1:
            errors.append(f"Invalid frame filename: {frame.name}")
        else:
            frame_ids.append(int(match[1]))
    if len(frame_ids) != len(set(frame_ids)):
        errors.append("Frame IDs must be unique")

    # ============================================================
    # Load timing, prediction, and telemetry records
    # ============================================================
    time_columns = {"sim_time_sec", "sim_time_nanosec"}
    inference = _read_csv(
        run / "timing/inference.csv",
        time_columns | {"frame_id", "detection_count", "inference_time_ms", "inference_throughput_fps"},
        errors,
    )
    predictions = _read_csv(
        run / "predictions/predictions.csv",
        time_columns | {"frame_id", "class_id", "class_name", "confidence", "x1", "y1", "x2", "y2"},
        errors,
    )
    poses = _read_csv(run / "telemetry/gazebo_pose.csv", time_columns, errors)
    if not poses:
        errors.append("telemetry/gazebo_pose.csv must contain pose rows")
    if not (run / "telemetry/flight.csv").is_file():
        errors.append("Missing telemetry/flight.csv")

    # ============================================================
    # Match recorded frames to detector records
    # ============================================================
    inference_ids = _integers(inference, "frame_id", "inference.csv", errors, minimum=1)
    prediction_ids = _integers(predictions, "frame_id", "predictions.csv", errors, minimum=1)
    if len(frames) != len(inference):
        errors.append(
            f"Frame count does not match inference row count: {len(frames)} frames vs {len(inference)} inference rows"
        )
    if len(inference_ids) != len(set(inference_ids)):
        errors.append("Inference frame IDs must be unique")
    # Equal counts alone are insufficient: each saved image must have the
    # same frame ID as exactly one inference record.
    if set(frame_ids) != set(inference_ids):
        errors.append("Frame IDs do not exactly match inference frame IDs")
    invalid_ids = set(prediction_ids) - set(frame_ids)
    if invalid_ids:
        errors.append(f"Predictions reference missing frames: {sorted(invalid_ids)}")

    # ============================================================
    # Compare detection counts with prediction rows
    # ============================================================
    # A prediction row represents one detected object. Several rows may
    # share a frame ID, and a frame with no detections has no prediction rows.
    counts = Counter(prediction_ids)
    detections = _integers(inference, "detection_count", "inference.csv", errors)
    if len(inference_ids) == len(detections) == len(inference):
        for frame_id, expected in zip(inference_ids, detections):
            if counts[frame_id] != expected:
                errors.append(
                    f"Frame {frame_id}: inference.csv reports {expected} detections, but predictions.csv contains {counts[frame_id]} rows"
                )

    # ============================================================
    # Check that pose timestamps cover every processed frame
    # ============================================================
    frame_stamps = _timestamps(inference, "inference.csv", errors)
    pose_stamps = _timestamps(poses, "gazebo_pose.csv", errors)
    # Require poses at or beyond both ends of the frame interval so later
    # postprocessing has simulator coverage for the processed images.
    if frame_stamps and pose_stamps and (pose_stamps[0] > min(frame_stamps) or pose_stamps[-1] < max(frame_stamps)):
        errors.append("Gazebo pose interval does not cover all processed-frame timestamps")

    # ============================================================
    # Report all problems or confirm the run passed
    # ============================================================
    if errors:
        print("RUN VALIDATION FAILED")
        for error in errors:
            print(f"- {error}")
        return False
    print("RUN VALIDATION PASSED")
    print(f"Frames: {len(frames)}")
    print(f"Inference rows: {len(inference)}")
    print(f"Prediction rows: {len(predictions)}")
    return True


# ============================================================
# Command-line interface
# ============================================================
def main():
    """Validate a run from the command line, exiting with status 1 on failure."""
    if len(sys.argv) != 2:
        print("Usage: python -m experimental_pipeline.validate_run <run_directory>")
        raise SystemExit(1)
    if not validate_run(sys.argv[1]):
        raise SystemExit(1)


# ============================================================
# Run the program
# ============================================================
# Start the program when run directly
if __name__ == "__main__":
    main()
