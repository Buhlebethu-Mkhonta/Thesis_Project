"""Deterministic geometry for offline landing-zone safety assessment.

This module derives ground-plane obstacle estimates from the live YOLO
predictions saved during the formal experiment. It deliberately contains no
PX4 control logic: the resulting safe/unsafe label is an analysis output and
must not be described as a closed-loop landing command.
"""

# ============================================================
# Imports
# ============================================================
from __future__ import annotations

from pathlib import Path

import numpy as np
import yaml

from ground_truth.camera_pose import CameraPose


# ============================================================
# Build the same pinhole matrix used by the ground-truth generator
# ============================================================
def load_camera_matrix(camera_config_path: str | Path) -> np.ndarray:
    """Build the same pinhole matrix used by the ground-truth generator."""

    with Path(camera_config_path).open("r", encoding="utf-8") as file:
        camera = yaml.safe_load(file)["camera"]

    width = float(camera["resolution"]["width"])
    height = float(camera["resolution"]["height"])
    horizontal_fov = np.deg2rad(float(camera["field_of_view"]["horizontal_degrees"]))
    focal_length = width / (2.0 * np.tan(horizontal_fov / 2.0))

    return np.array(
        [
            [focal_length, 0.0, width / 2.0],
            [0.0, focal_length, height / 2.0],
            [0.0, 0.0, 1.0],
        ],
        dtype=float,
    )


# ============================================================
# Return the largest configured footprint radius for each detector class
# ============================================================
def load_class_footprint_radii(asset_config_path: str | Path) -> dict[str, float]:
    """Return the largest configured footprint radius for each detector class."""

    with Path(asset_config_path).open("r", encoding="utf-8") as file:
        assets = yaml.safe_load(file)["assets"]

    radii: dict[str, float] = {}

    for asset in assets.values():
        class_name = str(asset["class"])
        radius = float(asset["footprint_radius_m"])
        radii[class_name] = max(radius, radii.get(class_name, 0.0))

    return radii


# ============================================================
# Back-project one image pixel to the horizontal simulated ground plane
# ============================================================
def pixel_to_ground(
    u: float,
    v: float,
    vehicle_position: tuple[float, float, float] | np.ndarray,
    vehicle_orientation: tuple[float, float, float, float] | np.ndarray,
    camera_matrix: np.ndarray,
    *,
    ground_z_m: float = 0.0,
) -> np.ndarray | None:
    """Back-project one image pixel to the horizontal simulated ground plane.

    The optical-frame convention exactly inverts ``world_to_camera`` from
    ``ground_truth.geometry``. ``None`` is returned when the ray is parallel to
    the plane or points away from it.
    """

    fx = float(camera_matrix[0, 0])
    fy = float(camera_matrix[1, 1])
    cx = float(camera_matrix[0, 2])
    cy = float(camera_matrix[1, 2])

    if fx <= 0.0 or fy <= 0.0:
        raise ValueError("Camera focal lengths must be positive.")

    # Pinhole optical coordinates: right, down, forward.
    optical_ray = np.array(
        [
            (float(u) - cx) / fx,
            (float(v) - cy) / fy,
            1.0,
        ],
        dtype=float,
    )

    # Invert the forward conversion used by world_to_camera:
    # optical = [-camera_link_y, -camera_link_z, camera_link_x].
    camera_link_ray = np.array(
        [optical_ray[2], -optical_ray[0], -optical_ray[1]],
        dtype=float,
    )

    camera_pose = CameraPose()
    camera_pose.update_drone_pose(vehicle_position, vehicle_orientation)

    origin_world = camera_pose.camera_position_world
    direction_world = camera_pose.camera_rotation_world.apply(camera_link_ray)

    if origin_world is None:
        raise ValueError("Camera pose is unavailable.")

    vertical_component = float(direction_world[2])

    if abs(vertical_component) <= 1e-12:
        return None

    scale = (float(ground_z_m) - float(origin_world[2])) / vertical_component

    if scale <= 0.0:
        return None

    ground_point = origin_world + scale * direction_world
    ground_point[2] = float(ground_z_m)

    return ground_point


# ============================================================
# Return the image point used as the obstacle's estimated ground contact
# ============================================================
def bounding_box_bottom_center(
    x1: float,
    y1: float,
    x2: float,
    y2: float,
) -> tuple[float, float]:
    """Return the image point used as the obstacle's estimated ground contact."""

    if float(x2) < float(x1) or float(y2) < float(y1):
        raise ValueError("Bounding-box maximum coordinates must not be below their minima.")

    return (float(x1) + float(x2)) / 2.0, float(y2)


# ============================================================
# Return whether the estimated circular footprint overlaps the landing zone
# ============================================================
def footprint_overlaps_landing_zone(
    ground_point: tuple[float, float] | np.ndarray,
    obstacle_footprint_radius_m: float,
    landing_zone_radius_m: float,
    *,
    landing_zone_center_xy: tuple[float, float] = (0.0, 0.0),
) -> bool:
    """Return whether the estimated circular footprint overlaps the landing zone."""

    obstacle_radius = float(obstacle_footprint_radius_m)
    landing_radius = float(landing_zone_radius_m)

    if obstacle_radius < 0.0 or landing_radius < 0.0:
        raise ValueError("Footprint and landing-zone radii must be non-negative.")

    point = np.asarray(ground_point, dtype=float)

    if point.size < 2:
        raise ValueError("Ground point must contain at least x and y coordinates.")

    centre = np.asarray(landing_zone_center_xy, dtype=float)
    distance = float(np.linalg.norm(point[:2] - centre))

    return distance <= landing_radius + obstacle_radius
