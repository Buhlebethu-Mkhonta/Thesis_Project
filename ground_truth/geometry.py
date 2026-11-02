"""Geometry helpers for projecting 3D simulation data into camera images."""

# ============================================================
# Imports
# ============================================================
import numpy as np


# ============================================================
# Return the rotation matrix for roll, pitch and yaw in radians
# ============================================================
def rotation_matrix_from_rpy(roll, pitch, yaw):
    """Return the rotation matrix for roll, pitch and yaw in radians."""

    cr = np.cos(roll)
    sr = np.sin(roll)
    cp = np.cos(pitch)
    sp = np.sin(pitch)
    cy = np.cos(yaw)
    sy = np.sin(yaw)
    rx = np.array([[1.0, 0.0, 0.0], [0.0, cr, -sr], [0.0, sr, cr]])
    ry = np.array([[cp, 0.0, sp], [0.0, 1.0, 0.0], [-sp, 0.0, cp]])
    rz = np.array([[cy, -sy, 0.0], [sy, cy, 0.0], [0.0, 0.0, 1.0]])

    # Apply roll first, then pitch, then yaw.
    return rz @ ry @ rx


# ============================================================
# Rotate N local points, then translate them into world coordinates
# ============================================================
def transform_points(points, rotation, translation):
    """Rotate N local points, then translate them into world coordinates.

    Args:
        points: An N-by-3 array of mesh coordinates in metres.
        rotation: A 3-by-3 rotation matrix.
        translation: The model's world position (x, y, z), in metres.

    Returns:
        An N-by-3 array of world coordinates.
    """

    points = np.asarray(points, dtype=float)
    translation = np.asarray(translation, dtype=float)

    # Points are stored one per row. Transpose them for matrix multiplication,
    # then transpose back and add the model position to every point.
    return (rotation @ points.T).T + translation


# ============================================================
# Convert world points to pinhole coordinates: right, down, forward
# ============================================================
def world_to_camera(points_world, camera_position, camera_rotation):
    """Convert world points to pinhole coordinates: right, down, forward."""

    points_world = np.asarray(points_world, dtype=float)
    camera_position = np.asarray(camera_position, dtype=float)

    # Measure points from the camera origin, then undo the camera rotation.
    translated = points_world - camera_position
    camera_link = camera_rotation.inv().apply(translated)

    # Gazebo link axes are forward, left, up.
    # Optical coordinates are right, down, forward.
    points_optical = np.column_stack((-camera_link[:, 1], -camera_link[:, 2], camera_link[:, 0]))

    return points_optical


# ============================================================
# Return pixel coordinates (u, v), or None at/behind the camera
# ============================================================
def project_point(point_camera, camera_matrix):
    """Return pixel coordinates (u, v), or None at/behind the camera.

    The input point uses optical axes: x right, y down, z forward. The
    camera matrix supplies focal lengths and the image centre in pixels.
    """

    x, y, z = point_camera

    # Points at or behind the camera cannot be projected onto the image.
    if z <= 0:
        return None

    fx = camera_matrix[0, 0]
    fy = camera_matrix[1, 1]
    cx = camera_matrix[0, 2]
    cy = camera_matrix[1, 2]

    # Divide by depth to get perspective, then shift to the image centre.
    u = fx * x / z + cx
    v = fy * y / z + cy

    return float(u), float(v)


# ============================================================
# Project every point in front of the camera
# ============================================================
def project_points(points_camera, camera_matrix):
    """Project every point in front of the camera."""

    projected_points = []
    for point in points_camera:
        point_2d = project_point(point, camera_matrix)
        # A point behind the camera has no image coordinates.
        if point_2d is not None:
            projected_points.append(point_2d)
    return projected_points


# ============================================================
# Make a pixel box around projected points and clip it to the image
# ============================================================
def bounding_box_from_points(points_2d, image_width, image_height):
    """Make a pixel box around projected points and clip it to the image."""

    if not points_2d:
        return None

    xs = [point[0] for point in points_2d]
    ys = [point[1] for point in points_2d]

    # Clip the outermost projected points to the image edges.
    x_min = max(0.0, min(xs))
    y_min = max(0.0, min(ys))
    x_max = min(float(image_width - 1), max(xs))
    y_max = min(float(image_height - 1), max(ys))

    # Reject boxes with no visible area after clipping.
    if x_min >= x_max or y_min >= y_max:
        return None

    return x_min, y_min, x_max, y_max


# ============================================================
# Convert a pixel box to normalized YOLO centre, width and height
# ============================================================
def bbox_to_yolo(bbox, image_width, image_height):
    """Convert a pixel box to normalized YOLO centre, width and height."""

    x_min, y_min, x_max, y_max = bbox

    # YOLO stores the centre and size as fractions of the image dimensions.
    x_center = (x_min + x_max) / (2.0 * image_width)
    y_center = (y_min + y_max) / (2.0 * image_height)
    width = (x_max - x_min) / image_width
    height = (y_max - y_min) / image_height

    return x_center, y_center, width, height
