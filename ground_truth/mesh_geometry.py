#=====================================
#Load compact mesh geometry for simulator-derived ground truth
#=====================================
"""Load compact mesh geometry for simulator-derived ground truth."""

#=====================================
#Imports
#=====================================
from functools import lru_cache
from pathlib import Path

import numpy as np
import trimesh


#=====================================
#File paths and default values
#=====================================
REPOSITORY_ROOT = Path(
    __file__
).resolve().parents[1]


#=====================================
#Resolve an asset mesh path against the repository root
#=====================================
def resolve_mesh_path(mesh_path):
    """Resolve an asset mesh path against the repository root."""

    path = Path(
        mesh_path
    )

    if not path.is_absolute():

        path = (
            REPOSITORY_ROOT
            / path
        )

    path = path.resolve()


    if not path.exists():

        raise FileNotFoundError(
            f"Obstacle mesh not found: {path}"
        )


    return path


#=====================================
#Load one GLB mesh and return its mesh-local convex-hull vertices
#=====================================
# Reuse hull vertices across frames instead of reloading and rebuilding
# the same obstacle geometry for every projection.
@lru_cache(maxsize=None)
def load_convex_hull_vertices(mesh_path):
    """
    Load one GLB mesh and return its mesh-local convex-hull vertices.

    The result is cached because the same obstacle asset is projected
    repeatedly across many frames.
    """

    path = resolve_mesh_path(
        mesh_path
    )


    #=====================================
    #Load the obstacle mesh and reject empty geometry
    #=====================================
    scene = trimesh.load(
        path,
        force="scene",
    )


    if not isinstance(
        scene,
        trimesh.Scene,
    ):

        raise TypeError(
            f"Expected trimesh.Scene for {path}"
        )


    if not scene.geometry:

        raise ValueError(
            f"Mesh contains no geometry: {path}"
        )


    # Merge scene geometry while applying scene transforms.
    # Apply the transforms of mesh parts before combining them, preserving
    # their placement within the asset.
    combined = scene.to_geometry()


    if combined.vertices.size == 0:

        raise ValueError(
            f"Mesh contains no vertices: {path}"
        )


    #=====================================
    #Find the outer hull and validate its 3D points
    #=====================================
    # The convex hull is the outer envelope of the mesh. Its vertices provide
    # a compact set of points for computing projected image bounds.
    hull = combined.convex_hull


    vertices = np.asarray(
        hull.vertices,
        dtype=float,
    )


    if (
        vertices.ndim != 2
        or vertices.shape[1] != 3
    ):

        raise ValueError(
            "Convex-hull vertices must have shape (N, 3)."
        )


    # A 3D hull needs enough vertices to enclose a volume.
    if len(vertices) < 4:

        raise ValueError(
            f"Convex hull has too few vertices: {path}"
        )


    if not np.all(
        np.isfinite(vertices)
    ):

        raise ValueError(
            f"Convex hull contains non-finite coordinates: {path}"
        )


    # Prevent accidental modification of cached geometry.
    vertices.setflags(
        write=False
    )


    return vertices