#=====================================
#Tests for post-run simulator ground-truth reconstruction
#=====================================
"""Tests for post-run simulator ground-truth reconstruction."""

#=====================================
#Imports
#=====================================
import csv
from pathlib import Path

import numpy as np
import pytest

from ground_truth.postprocess_run import (
    TelemetryInterpolator,
    load_gazebo_pose,
    process_run,
    timestamp_to_ns,
)


#=====================================
#Shared test values
#=====================================
REPOSITORY_ROOT = Path(__file__).resolve().parents[2]

TAXONOMY_CONFIG = (
    REPOSITORY_ROOT
    / "configs"
    / "obstacle_classes.yaml"
)

ASSET_CONFIG = (
    REPOSITORY_ROOT
    / "configs"
    / "obstacle_assets.yaml"
)

CAMERA_CONFIG = (
    REPOSITORY_ROOT
    / "configs"
    / "camera_config.yaml"
)


#=====================================
#Test: ROS seconds and nanoseconds must produce one exact timestamp
#=====================================
def test_timestamp_to_ns():
    """ROS seconds and nanoseconds must produce one exact timestamp."""

    # Use nonzero seconds and nanoseconds to check that conversion preserves
    # both parts in one exact integer timestamp.
    assert timestamp_to_ns(
        10,
        500_000_000
    ) == 10_500_000_000


#=====================================
#Test: Position and orientation must be interpolated between telemetry samples
#=====================================
def test_vehicle_pose_is_interpolated_to_frame_timestamp():
    """Position and orientation must be interpolated between telemetry samples."""

    # Place the requested frame between two known telemetry samples so
    # position, rotation, and reported timing separation can be checked.
    telemetry = [
        {
            "timestamp_ns":10_000_000_000,
            "position":np.array([
                0.0,
                0.0,
                20.0
            ]),
            "quaternion":np.array([
                0.0,
                0.0,
                0.0,
                1.0
            ]),
        },
        {
            "timestamp_ns":10_100_000_000,
            "position":np.array([
                1.0,
                0.0,
                18.0
            ]),
            "quaternion":np.array([
                0.0,
                0.0,
                0.0,
                1.0
            ]),
        },
    ]

    interpolator = TelemetryInterpolator(
        telemetry,
        max_alignment_ms=100.0
    )

    pose = interpolator.interpolate(
        10_050_000_000
    )

    assert pose["method"] == "interpolated"

    assert np.allclose(
        pose["position"],
        [0.5,0.0,19.0]
    )

    assert np.allclose(
        pose["quaternion"],
        [0.0,0.0,0.0,1.0]
    )

    assert pose[
        "nearest_sample_delta_ms"
    ] == 50.0


#=====================================
#Create one minimal recorded run for postprocessing tests
#=====================================
def create_fake_run(run_directory):
    """Create one minimal recorded run for postprocessing tests."""

    # Create one camera frame bracketed by simulator poses, plus a known
    # obstacle, to exercise postprocessing with a small controlled run.
    frames_directory = (
        run_directory
        / "frames"
    )

    timing_directory = (
        run_directory
        / "timing"
    )

    telemetry_directory = (
        run_directory
        / "telemetry"
    )

    world_directory = (
        run_directory
        / "world"
    )

    ground_truth_directory = (
        run_directory
        / "ground_truth"
    )

    frames_directory.mkdir(
        parents=True
    )

    timing_directory.mkdir(
        parents=True
    )

    telemetry_directory.mkdir(
        parents=True
    )

    world_directory.mkdir(
        parents=True
    )

    ground_truth_directory.mkdir(
        parents=True
    )


    #=====================================
    #One recorded camera frame
    #=====================================

    (
        frames_directory
        / "frame_000001.png"
    ).touch()


    #=====================================
    #Camera timestamp
    #=====================================

    with (
        timing_directory
        / "inference.csv"
    ).open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "frame_id",
            "sim_time_sec",
            "sim_time_nanosec",
            "inference_time_ms",
            "inference_throughput_fps",
            "detection_count",
        ])

        writer.writerow([
            1,
            10,
            50_000_000,
            100.0,
            10.0,
            0,
        ])


    #=====================================
    #Telemetry bracketing the frame
    #=====================================

    with (
        telemetry_directory
        / "gazebo_pose.csv"
    ).open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "sim_time_sec",
            "sim_time_nanosec",
            "x",
            "y",
            "z",
            "qx",
            "qy",
            "qz",
            "qw",
        ])

        writer.writerow([
            10,
            0,
            0.0,
            0.0,
            20.0,
            0.0,
            0.0,
            0.0,
            1.0,
        ])

        writer.writerow([
            10,
            100_000_000,
            0.0,
            0.0,
            19.9,
            0.0,
            0.0,
            0.0,
            1.0,
        ])


    # MAVROS/controller telemetry remains useful for flight diagnostics,
    # but it is deliberately unsuitable as simulator ground truth here.
    with (
        telemetry_directory
        / "flight.csv"
    ).open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.writer(file)

        writer.writerow([
            "diagnostic_only",
        ])

        writer.writerow([
            "must_not_be_used_for_ground_truth",
        ])

    #=====================================
    #One calibrated person directly below the camera
    #=====================================

    world_path = (
        world_directory
        / "test_world.sdf"
    )

    world_path.write_text(
        """<?xml version="1.0"?>
<sdf version="1.10">
  <world name="test_world">
    <model name="generated_obstacle_person_01_obstacle_001">
      <pose>0 0 0.001 1.5708 0 0</pose>
    </model>
  </world>
</sdf>
""",
        encoding="utf-8"
    )


#=====================================
#Test: A complete recorded run must produce labels and audit files
#=====================================
def test_complete_fake_run_generates_ground_truth(tmp_path):
    """A complete recorded run must produce labels and audit files."""

    # Run the real postprocessor on the sample run and inspect its labels,
    # alignment records, manifest, and handling of existing output files.
    run_directory = (
        tmp_path
        / "run_test"
    )

    create_fake_run(
        run_directory
    )

    manifest = process_run(
        run_directory=run_directory,
        taxonomy_path=TAXONOMY_CONFIG,
        asset_config_path=ASSET_CONFIG,
        camera_config_path=CAMERA_CONFIG,
        max_alignment_ms=100.0
    )

    ground_truth_directory = (
        run_directory
        / "ground_truth"
    )

    label_path = (
        ground_truth_directory
        / "frame_000001.txt"
    )

    annotations_path = (
        ground_truth_directory
        / "annotations.csv"
    )

    alignment_path = (
        ground_truth_directory
        / "alignment.csv"
    )

    manifest_path = (
        ground_truth_directory
        / "ground_truth_manifest.json"
    )

    assert label_path.exists()
    assert annotations_path.exists()
    assert alignment_path.exists()
    assert manifest_path.exists()

    with annotations_path.open(
        "r",
        newline="",
        encoding="utf-8",
    ) as file:

        annotations = list(
            csv.DictReader(file)
        )

    assert len(annotations) == 1
    assert float(annotations[0]["x_center"]) == pytest.approx(
        0.4999895050568785
    )
    assert float(annotations[0]["y_center"]) == pytest.approx(
        0.5007231730596295
    )
    assert float(annotations[0]["width"]) == pytest.approx(
        0.015952778847126137
    )
    assert float(annotations[0]["height"]) == pytest.approx(
        0.02006407409039479
    )

    labels = label_path.read_text(
        encoding="utf-8"
    ).strip()

    assert labels

    first_label = labels.split()

    assert first_label[0] == "0"

    assert manifest["frame_count"] == 1
    assert manifest["obstacle_count"] == 1
    assert manifest["annotation_count"] == 1

    assert manifest[
        "max_alignment_ms"
    ] == 50.0

    assert manifest[
        "alignment_methods"
    ] == {
        "interpolated":1
    }

    assert manifest["pose_source"] == "gazebo_dynamic_pose"
    assert manifest["geometry_method"] == "mesh_convex_hull"


#=====================================
#Test: Ground truth must load Gazebo truth while ignoring flight telemetry
#=====================================
def test_gazebo_pose_is_the_only_ground_truth_pose_source(tmp_path):
    """Ground truth must load Gazebo truth while ignoring flight telemetry."""

    # Provide different diagnostic flight data and verify that loaded poses
    # still come from the simulator-truth CSV.
    run_directory = tmp_path / "run_test"

    create_fake_run(run_directory)

    records = load_gazebo_pose(run_directory)

    assert len(records) == 2
    assert np.allclose(records[0]["position"], [0.0, 0.0, 20.0])


#=====================================
#Test: A diagnostic flight.csv cannot substitute for simulator truth
#=====================================
def test_missing_gazebo_pose_fails_without_flight_fallback(tmp_path):
    """A diagnostic flight.csv cannot substitute for simulator truth."""

    # Remove the simulator pose file while leaving diagnostic telemetry
    # available; the missing truth source must still cause an error.
    run_directory = tmp_path / "run_test"

    create_fake_run(run_directory)

    (
        run_directory
        / "telemetry"
        / "gazebo_pose.csv"
    ).unlink()

    assert (
        run_directory
        / "telemetry"
        / "flight.csv"
    ).exists()

    with pytest.raises(
        FileNotFoundError,
        match="Gazebo simulator pose telemetry not found",
    ):
        process_run(
            run_directory=run_directory,
            taxonomy_path=TAXONOMY_CONFIG,
            asset_config_path=ASSET_CONFIG,
            camera_config_path=CAMERA_CONFIG,
            max_alignment_ms=100.0,
        )
