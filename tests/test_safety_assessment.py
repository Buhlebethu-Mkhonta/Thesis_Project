"""Tests for deterministic landing-zone safety geometry."""

from pathlib import Path

import numpy as np
import pytest

from experimental_pipeline.safety_assessment import (
    bounding_box_bottom_center,
    footprint_overlaps_landing_zone,
    load_camera_matrix,
    load_class_footprint_radii,
    pixel_to_ground,
)


ROOT = Path(__file__).resolve().parents[1]


def test_camera_matrix_matches_frozen_projection_configuration():
    matrix = load_camera_matrix(ROOT / "configs" / "camera_config.yaml")

    assert matrix == pytest.approx(
        np.array(
            [
                [320.0, 0.0, 320.0],
                [0.0, 320.0, 240.0],
                [0.0, 0.0, 1.0],
            ]
        )
    )


def test_centre_pixel_projects_below_level_vehicle():
    matrix = load_camera_matrix(ROOT / "configs" / "camera_config.yaml")

    point = pixel_to_ground(
        320.0,
        240.0,
        vehicle_position=(2.0, -3.0, 20.0),
        vehicle_orientation=(0.0, 0.0, 0.0, 1.0),
        camera_matrix=matrix,
    )

    assert point is not None
    assert point == pytest.approx(np.array([2.0, -3.0, 0.0]), abs=2e-3)


def test_right_image_edge_projects_to_expected_ground_side():
    matrix = load_camera_matrix(ROOT / "configs" / "camera_config.yaml")

    point = pixel_to_ground(
        640.0,
        240.0,
        vehicle_position=(2.0, -3.0, 20.0),
        vehicle_orientation=(0.0, 0.0, 0.0, 1.0),
        camera_matrix=matrix,
    )

    assert point is not None
    assert point == pytest.approx(np.array([2.0, -23.1, 0.0]), abs=3e-3)


def test_bottom_centre_is_used_as_ground_contact_pixel():
    assert bounding_box_bottom_center(100.0, 40.0, 180.0, 220.0) == (140.0, 220.0)


def test_invalid_bounding_box_is_rejected():
    with pytest.raises(ValueError):
        bounding_box_bottom_center(180.0, 40.0, 100.0, 220.0)


def test_footprint_overlap_includes_boundary_contact():
    assert footprint_overlaps_landing_zone((3.43, 0.0), 0.43, 3.0)
    assert not footprint_overlaps_landing_zone((3.44, 0.0), 0.43, 3.0)


def test_class_footprints_are_loaded_from_frozen_asset_configuration():
    radii = load_class_footprint_radii(ROOT / "configs" / "obstacle_assets.yaml")

    assert radii == pytest.approx({"person": 0.43, "vehicle": 3.08})
