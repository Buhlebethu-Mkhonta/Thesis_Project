"""Tests for post-run simulator ground-truth reconstruction."""

import csv
from pathlib import Path

import numpy as np

from ground_truth.postprocess_run import (
    TelemetryInterpolator,
    process_run,
    timestamp_to_ns,
)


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


def test_timestamp_to_ns():
    """ROS seconds and nanoseconds must produce one exact timestamp."""

    assert timestamp_to_ns(
        10,
        500_000_000
    ) == 10_500_000_000


def test_vehicle_pose_is_interpolated_to_frame_timestamp():
    """Position and orientation must be interpolated between telemetry samples."""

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


def create_fake_run(run_directory):
    """Create one minimal recorded run for postprocessing tests."""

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


    # -----------------------------------------------------
    # One recorded camera frame
    # -----------------------------------------------------

    (
        frames_directory
        / "frame_000001.png"
    ).touch()


    # -----------------------------------------------------
    # Camera timestamp
    # -----------------------------------------------------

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


    # -----------------------------------------------------
    # Telemetry bracketing the frame
    # -----------------------------------------------------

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
            "sim_time_sec",
            "sim_time_nanosec",
            "x",
            "y",
            "z",
            "qx",
            "qy",
            "qz",
            "qw",
            "vx",
            "vy",
            "vz",
            "mode",
            "armed",
            "landed",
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
            0.0,
            0.0,
            -1.0,
            "AUTO.LAND",
            True,
            False,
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
            0.0,
            0.0,
            -1.0,
            "AUTO.LAND",
            True,
            False,
        ])


    # -----------------------------------------------------
    # One calibrated person directly below the camera
    # -----------------------------------------------------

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


def test_complete_fake_run_generates_ground_truth(tmp_path):
    """A complete recorded run must produce labels and audit files."""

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
