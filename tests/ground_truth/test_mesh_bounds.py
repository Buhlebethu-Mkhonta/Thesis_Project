"""Tests for measured mesh-local bounding-box transformations."""

import numpy as np

from ground_truth.generate_annotations import GroundTruthGenerator
from ground_truth.geometry import (
    create_bbox_corners_from_bounds,
    rotation_matrix_from_rpy,
    transform_points,
)


def test_create_bbox_corners_from_measured_bounds():
    """Measured minimum and maximum values must produce eight exact corners."""

    corners = create_bbox_corners_from_bounds(
        bbox_min=[-1.0,0.0,-2.0],
        bbox_max=[1.0,2.0,3.0]
    )

    assert corners.shape == (8,3)

    assert any(
        np.allclose(corner,[-1.0,0.0,-2.0])
        for corner in corners
    )

    assert any(
        np.allclose(corner,[1.0,2.0,3.0])
        for corner in corners
    )


def test_mesh_bounds_rotate_about_model_origin():
    """Off-centre mesh geometry must remain offset after model rotation."""

    bbox_min = [-0.3,0.0,-0.3]
    bbox_max = [0.3,1.6,0.3]

    corners_local = create_bbox_corners_from_bounds(
        bbox_min,
        bbox_max
    )

    rotation = rotation_matrix_from_rpy(
        np.pi/2.0,
        0.0,
        0.0
    )

    corners_world = transform_points(
        corners_local,
        rotation,
        [0.0,0.0,0.0]
    )

    local_center = np.mean(
        corners_local,
        axis=0
    )

    world_center = np.mean(
        corners_world,
        axis=0
    )

    assert np.allclose(
        local_center,
        [0.0,0.8,0.0]
    )

    assert np.allclose(
        world_center,
        [0.0,0.0,0.8],
        atol=1e-7
    )


def test_mesh_bounds_apply_rotation_then_translation():
    """Model translation must be applied after rotation."""

    corners_local = create_bbox_corners_from_bounds(
        bbox_min=[-1.0,0.0,-2.0],
        bbox_max=[1.0,2.0,3.0]
    )

    rotation = rotation_matrix_from_rpy(
        np.pi/2.0,
        0.0,
        0.0
    )

    corners_world = transform_points(
        corners_local,
        rotation,
        [10.0,20.0,30.0]
    )

    assert any(
        np.allclose(
            corner,
            [9.0,22.0,30.0],
            atol=1e-7
        )
        for corner in corners_world
    )

    assert any(
        np.allclose(
            corner,
            [11.0,17.0,32.0],
            atol=1e-7
        )
        for corner in corners_world
    )


def test_ground_truth_accepts_measured_person_bounds():
    """Ground-truth generation must work without invented object dimensions."""

    generator = GroundTruthGenerator(
        taxonomy_path="configs/pilot_obstacle_classes.yaml"
    )

    generator.update_camera_pose(
        position=[0.0,0.0,20.0],
        orientation=[0.0,0.0,0.0,1.0]
    )

    object_data = {
        "name":"generated_obstacle_person_01_obstacle_001",
        "position":[0.0,0.0,0.001],
        "orientation_rpy":[1.5708,0.0,0.0],
        "bbox_min_m":[-0.303425,-0.000575,-0.307056],
        "bbox_max_m":[0.266284,1.618089,0.300959],
    }

    annotation = generator.generate_annotation(
        object_data
    )

    assert annotation is not None

    class_id,x,y,width,height = annotation

    assert class_id == 0

    assert 0.0 <= x <= 1.0
    assert 0.0 <= y <= 1.0
    assert 0.0 < width <= 1.0
    assert 0.0 < height <= 1.0