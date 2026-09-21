"""Exercise run validation with complete fixtures and deliberate corruption."""

# ============================================================
# Imports
# ============================================================
import csv
import json

import pytest

from experimental_pipeline.validate_run import validate_run
from experimental_pipeline.run_metadata import record_confirmed_takeoff_altitude
from test_run_metadata import _create


# ============================================================
# Write a test CSV file with a header
# ============================================================
def write_csv(path, fields, rows):
    # Create the parent directory and write the requested schema and rows
    # so individual tests can construct both valid and invalid run files.
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


# ============================================================
# Create a complete sample run for validation
# ============================================================
@pytest.fixture
def run(tmp_path):
    # Construct just the files and records needed by the validator. Image
    # bytes are placeholders because this validator checks file bookkeeping.
    model = tmp_path / "selected.pt"
    model.write_bytes(b"fixture model")
    run = tmp_path / "run"
    _create(str(model)).save(run)
    record_confirmed_takeoff_altitude(run, 20.0)
    (run / "world").mkdir()
    (run / "world/test.sdf").write_text('<sdf version="1.9"><world name="test"/></sdf>')
    (run / "frames").mkdir()
    for frame in (1, 2):
        (run / f"frames/frame_{frame:06d}.png").write_bytes(b"fixture frame")
    rows = [
        dict(
            frame_id=i,
            sim_time_sec=i,
            sim_time_nanosec=0,
            inference_time_ms=10,
            inference_throughput_fps=100,
            detection_count=0,
        )
        for i in (1, 2)
    ]
    write_csv(run / "timing/inference.csv", list(rows[0]), rows)
    write_csv(
        run / "predictions/predictions.csv",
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
        [],
    )
    write_csv(
        run / "telemetry/gazebo_pose.csv",
        ["sim_time_sec", "sim_time_nanosec"],
        [{"sim_time_sec": i, "sim_time_nanosec": 0} for i in (0, 1, 2, 3)],
    )
    (run / "telemetry/flight.csv").write_text("fixture flight telemetry\n")
    return run


# ============================================================
# Change selected CSV values to test validation failures
# ============================================================
def mutate_csv(path, mutate):
    # Read the existing schema before editing rows so a test can introduce
    # a targeted data error while keeping the remaining file structure.
    with path.open() as file:
        reader = csv.DictReader(file)
        fields, rows = reader.fieldnames, list(reader)
    mutate(rows)
    write_csv(path, fields, rows)


# ============================================================
# Test: complete run passes without modifying files
# ============================================================
def test_complete_run_passes_without_modifying_files(run):
    # Snapshot every file's bytes before validation and compare afterward
    # to check that validation is read-only.
    before = {p: p.read_bytes() for p in run.rglob("*") if p.is_file()}
    assert validate_run(run)
    assert before == {p: p.read_bytes() for p in run.rglob("*") if p.is_file()}


# ============================================================
# Test: missing required files fail
# ============================================================
@pytest.mark.parametrize(
    "relative",
    [
        "run_metadata.json",
        "world/test.sdf",
        "predictions/predictions.csv",
        "timing/inference.csv",
        "telemetry/flight.csv",
        "telemetry/gazebo_pose.csv",
    ],
)
def test_missing_required_files_fail(run, relative, capsys):
    # Each parameterized case removes one required file from a valid run.
    (run / relative).unlink()
    assert not validate_run(run)
    assert "RUN VALIDATION FAILED" in capsys.readouterr().out


# ============================================================
# Test: empty or missing frames fail
# ============================================================
def test_empty_or_missing_frames_fail(run):
    # Check an empty frames directory first, then remove the directory itself
    # to exercise both forms of missing image data.
    for file in (run / "frames").iterdir():
        file.unlink()
    assert not validate_run(run)
    (run / "frames").rmdir()
    assert not validate_run(run)


# ============================================================
# Test: multiple world snapshots fail
# ============================================================
def test_multiple_world_snapshots_fail(run):
    # An extra SDF makes the run's world identity ambiguous to postprocessing.
    (run / "world/second.sdf").write_text("<sdf/>")
    assert not validate_run(run)


# ============================================================
# Test: missing metadata fields fail
# ============================================================
@pytest.mark.parametrize(
    "field",
    [
        "model_path",
        "model_sha256",
        "taxonomy_sha256",
        "asset_config_sha256",
        "camera_config_sha256",
        "experiment_config_sha256",
        "confidence_threshold",
        "image_size",
        "device",
        "inference_backend",
        "git_commit",
        "git_dirty",
        "world",
        "scenario_id",
        "seed",
        "visual_condition",
        "obstacle_density",
        "landing_status",
        "target_altitude_m",
    ],
)
def test_missing_metadata_fields_fail(run, field, capsys):
    # Remove one required key at a time while leaving the other metadata valid.
    path = run / "run_metadata.json"
    data = json.loads(path.read_text())
    del data[field]
    path.write_text(json.dumps(data))
    assert not validate_run(run)
    assert field in capsys.readouterr().out


# ============================================================
# Test: invalid metadata fails
# ============================================================
@pytest.mark.parametrize(
    "field,value",
    [
        ("model_sha256", "A" * 64),
        ("taxonomy_sha256", "a" * 63),
        ("asset_config_sha256", "g" * 64),
        ("camera_config_sha256", 42),
        ("experiment_config_sha256", ""),
        ("git_dirty", "false"),
        ("git_dirty", 0),
        ("git_commit", "unknown"),
        ("image_size", True),
        ("confidence_threshold", float("nan")),
        ("confirmed_px4_takeoff_altitude_m", None),
        ("confirmed_px4_takeoff_altitude_m", 3.0),
        ("visual_condition", []),
        ("seed", "1001"),
    ],
)
def test_invalid_metadata_fails(run, field, value):
    # Replace a field with an invalid value to exercise type and value checks.
    path = run / "run_metadata.json"
    data = json.loads(path.read_text())
    data[field] = value
    path.write_text(json.dumps(data))
    assert not validate_run(run)


# ============================================================
# Test: malformed metadata fails
# ============================================================
@pytest.mark.parametrize("content", ["{bad json", "[]", "null"])
def test_malformed_metadata_fails(run, content):
    # Invalid JSON must produce a validation failure rather than an uncaught
    # parsing error.
    (run / "run_metadata.json").write_text(content)
    assert not validate_run(run)


# ============================================================
# Test: invalid inference fails
# ============================================================
@pytest.mark.parametrize(
    "column,value",
    [
        ("frame_id", "1"),
        ("frame_id", "9"),
        ("frame_id", "bad"),
        ("sim_time_sec", "1"),
        ("sim_time_sec", "0"),
        ("sim_time_sec", "bad"),
        ("sim_time_nanosec", "1000000000"),
        ("detection_count", "1"),
    ],
)
def test_invalid_inference_fails(run, column, value):
    # Change the inference rows while preserving their CSV header so the
    # validator reaches its per-frame consistency checks.
    mutate_csv(run / "timing/inference.csv", lambda rows: rows[1].update({column: value}))
    assert not validate_run(run)


# ============================================================
# Test: frame count mismatch fails
# ============================================================
def test_frame_count_mismatch_fails(run):
    # Removing an inference row leaves an image without a corresponding
    # processed-frame record.
    (run / "frames/frame_000002.png").unlink()
    assert not validate_run(run)


# ============================================================
# Test: duplicate file frame ids fail
# ============================================================
def test_duplicate_file_frame_ids_fail(run):
    # Different zero padding can produce different filenames with the same
    # numeric frame ID; those must still count as duplicates.
    (run / "frames/frame_1.png").write_bytes(b"duplicate")
    assert not validate_run(run)


# ============================================================
# Test: unknown prediction frame fails
# ============================================================
def test_unknown_prediction_frame_fails(run):
    # A prediction must reference an image that belongs to the same run.
    mutate_csv(
        run / "predictions/predictions.csv",
        lambda rows: rows.append(
            dict(
                frame_id=99,
                sim_time_sec=1,
                sim_time_nanosec=0,
                class_id=0,
                class_name="person",
                confidence=0.5,
                x1=0,
                y1=0,
                x2=10,
                y2=10,
            )
        ),
    )
    assert not validate_run(run)


# ============================================================
# Test: pose duplicates order and coverage fail
# ============================================================
@pytest.mark.parametrize("stamps", [[0, 1, 1, 3], [0, 2, 1, 3], [2, 3, 4, 5], [0, 1], []])
def test_pose_duplicates_order_and_coverage_fail(run, stamps):
    # Exercise repeated, out-of-order, or insufficient pose timestamps while
    # keeping the basic run structure present.
    write_csv(
        run / "telemetry/gazebo_pose.csv",
        ["sim_time_sec", "sim_time_nanosec"],
        [{"sim_time_sec": stamp, "sim_time_nanosec": 0} for stamp in stamps],
    )
    assert not validate_run(run)


# ============================================================
# Test: malformed csv fails
# ============================================================
@pytest.mark.parametrize(
    "content",
    ["", "wrong,header\n1,2\n", "sim_time_sec,sim_time_nanosec\n1\n", "sim_time_sec,sim_time_nanosec\n1,0,extra\n"],
)
def test_malformed_csv_fails(run, content):
    # A row with the wrong field count must be rejected before its values
    # are used for cross-file comparisons.
    (run / "telemetry/gazebo_pose.csv").write_text(content)
    assert not validate_run(run)
