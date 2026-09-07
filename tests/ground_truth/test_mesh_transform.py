"""Tests for transforming mesh convex-hull vertices into world coordinates."""

import numpy as np

from ground_truth.geometry import (
    rotation_matrix_from_rpy,
    transform_points,
)


def test_mesh_vertices_rotate_about_model_origin():
    """Off-centre mesh vertices retain their offset after model rotation."""

    vertices_local = np.array([
        [-0.3,0.0,-0.3],
        [0.3,0.0,0.3],
        [-0.3,1.6,0.3],
        [0.3,1.6,-0.3],
    ])

    rotation = rotation_matrix_from_rpy(
        np.pi/2.0,
        0.0,
        0.0,
    )

    vertices_world = transform_points(
        vertices_local,
        rotation,
        [0.0,0.0,0.0],
    )

    np.testing.assert_allclose(
        np.mean(vertices_local,axis=0),
        [0.0,0.8,0.0],
    )

    np.testing.assert_allclose(
        np.mean(vertices_world,axis=0),
        [0.0,0.0,0.8],
        atol=1e-7,
    )


def test_mesh_vertices_apply_rotation_then_translation():
    """Model translation is applied after rotating convex-hull vertices."""

    vertices_local = np.array([
        [-1.0,0.0,-2.0],
        [1.0,2.0,3.0],
    ])

    rotation = rotation_matrix_from_rpy(
        np.pi/2.0,
        0.0,
        0.0,
    )

    vertices_world = transform_points(
        vertices_local,
        rotation,
        [10.0,20.0,30.0],
    )

    np.testing.assert_allclose(
        vertices_world,
        [
            [9.0,22.0,30.0],
            [11.0,17.0,32.0],
        ],
        atol=1e-7,
    )
