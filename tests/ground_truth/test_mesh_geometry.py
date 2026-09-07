"""Tests for convex-hull mesh geometry used by ground truth."""

import numpy as np
import pytest
import trimesh

from experimental_pipeline.asset_config import load_obstacle_assets
from ground_truth.mesh_geometry import (
    load_convex_hull_vertices,
)


def test_convex_hull_vertices_load_from_glb(
    tmp_path,
):
    """A GLB mesh must produce finite mesh-local hull vertices."""

    mesh = trimesh.creation.box(
        extents=[
            2.0,
            4.0,
            6.0,
        ]
    )


    mesh_path = (
        tmp_path
        / "test_box.glb"
    )


    mesh.export(
        mesh_path
    )


    vertices = (
        load_convex_hull_vertices(
            str(mesh_path)
        )
    )


    assert (
        vertices.ndim
        == 2
    )

    assert (
        vertices.shape[1]
        == 3
    )

    assert (
        len(vertices)
        == 8
    )

    assert np.all(
        np.isfinite(
            vertices
        )
    )


    minimum = vertices.min(
        axis=0
    )

    maximum = vertices.max(
        axis=0
    )


    assert np.allclose(
        minimum,
        [-1.0, -2.0, -3.0],
    )

    assert np.allclose(
        maximum,
        [1.0, 2.0, 3.0],
    )


@pytest.mark.parametrize("asset_id", ["person_01", "van_01"])
def test_experiment_asset_convex_hull_loads(asset_id):
    """Each final experimental asset produces finite convex-hull vertices."""

    mesh_path = load_obstacle_assets()[asset_id]["mesh"]
    vertices = load_convex_hull_vertices(mesh_path)

    assert vertices.ndim == 2
    assert vertices.shape[1] == 3
    assert len(vertices) >= 4
    assert np.all(np.isfinite(vertices))
