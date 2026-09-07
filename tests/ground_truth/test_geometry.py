"""Tests for converting Gazebo coordinates into camera optical coordinates."""

import numpy as np
from scipy.spatial.transform import Rotation

from ground_truth.geometry import (
    bounding_box_from_points,
    project_points,
    world_to_camera,
)


def test_world_to_camera_uses_gazebo_camera_link_axes():
    """Gazebo's +X-forward camera link maps to pinhole +Z depth."""

    # The points are forward, right, and down from the camera, respectively.
    points_world = np.array([[10.0, 0.0, 0.0], [10.0, -2.0, 0.0], [10.0, 0.0, -2.0]])

    points_camera = world_to_camera(points_world, camera_position=[0.0, 0.0, 0.0], camera_rotation=Rotation.identity())

    np.testing.assert_allclose(points_camera, [[0.0, 0.0, 10.0], [2.0, 0.0, 10.0], [0.0, 2.0, 10.0], ])


def test_mesh_projection_clips_box_to_image_boundaries():
    """Projected hull points are clipped to the valid image rectangle."""

    camera_matrix = np.array([
        [320.0,0.0,320.0],
        [0.0,320.0,240.0],
        [0.0,0.0,1.0],
    ])
    points_camera = np.array([
        [-20.0,-20.0,10.0],
        [20.0,20.0,10.0],
        [0.0,0.0,-1.0],
    ])

    points_2d = project_points(points_camera,camera_matrix)
    bbox = bounding_box_from_points(points_2d,640,480)

    assert bbox == (0.0,0.0,639.0,479.0)
