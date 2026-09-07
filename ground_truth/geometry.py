"""Geometry helpers for projecting 3D simulation data into camera images."""

import numpy as np


def create_bbox_corners(center,dimensions):
    """Return the eight corners of a box centred at ``center``."""

    cx,cy,cz = center
    width,depth,height = dimensions

    hx = width/2.0
    hy = depth/2.0
    hz = height/2.0

    return np.array([
        [cx-hx,cy-hy,cz-hz],
        [cx-hx,cy-hy,cz+hz],
        [cx-hx,cy+hy,cz-hz],
        [cx-hx,cy+hy,cz+hz],
        [cx+hx,cy-hy,cz-hz],
        [cx+hx,cy-hy,cz+hz],
        [cx+hx,cy+hy,cz-hz],
        [cx+hx,cy+hy,cz+hz],
    ],dtype=float)


def create_bbox_corners_from_bounds(bbox_min,bbox_max):
    """Return eight mesh-local corners from measured minimum and maximum bounds."""

    bbox_min = np.asarray(bbox_min,dtype=float)
    bbox_max = np.asarray(bbox_max,dtype=float)

    if bbox_min.shape != (3,) or bbox_max.shape != (3,):
        raise ValueError("Bounding-box minimum and maximum must contain three values.")

    if np.any(bbox_max <= bbox_min):
        raise ValueError("Bounding-box maximum must be greater than minimum on every axis.")

    xmin,ymin,zmin = bbox_min
    xmax,ymax,zmax = bbox_max

    return np.array([
        [xmin,ymin,zmin],
        [xmin,ymin,zmax],
        [xmin,ymax,zmin],
        [xmin,ymax,zmax],
        [xmax,ymin,zmin],
        [xmax,ymin,zmax],
        [xmax,ymax,zmin],
        [xmax,ymax,zmax],
    ],dtype=float)


def rotation_matrix_from_rpy(roll,pitch,yaw):
    """Return the rotation matrix for roll, pitch and yaw in radians."""

    cr = np.cos(roll)
    sr = np.sin(roll)

    cp = np.cos(pitch)
    sp = np.sin(pitch)

    cy = np.cos(yaw)
    sy = np.sin(yaw)

    rx = np.array([
        [1.0,0.0,0.0],
        [0.0,cr,-sr],
        [0.0,sr,cr],
    ])

    ry = np.array([
        [cp,0.0,sp],
        [0.0,1.0,0.0],
        [-sp,0.0,cp],
    ])

    rz = np.array([
        [cy,-sy,0.0],
        [sy,cy,0.0],
        [0.0,0.0,1.0],
    ])

    return rz@ry@rx


def transform_points(points,rotation,translation):
    """Rotate local points about the model origin, then translate into world space."""

    points = np.asarray(points,dtype=float)
    translation = np.asarray(translation,dtype=float)

    return (rotation@points.T).T+translation


def world_to_camera(points_world,camera_position,camera_rotation):
    """Convert world points to pinhole coordinates: right, down, forward."""

    points_world = np.asarray(points_world,dtype=float)
    camera_position = np.asarray(camera_position,dtype=float)

    translated = points_world-camera_position
    camera_link = camera_rotation.inv().apply(translated)

    # Gazebo link axes are forward, left, up.
    # Optical coordinates are right, down, forward.
    points_optical = np.column_stack((
        -camera_link[:,1],
        -camera_link[:,2],
        camera_link[:,0],
    ))

    return points_optical


def project_point(point_camera,camera_matrix):
    """Project one visible camera point onto the image."""

    x,y,z = point_camera

    if z <= 0:
        return None

    fx = camera_matrix[0,0]
    fy = camera_matrix[1,1]
    cx = camera_matrix[0,2]
    cy = camera_matrix[1,2]

    u = fx*x/z+cx
    v = fy*y/z+cy

    return float(u),float(v)


def project_points(points_camera,camera_matrix):
    """Project every point in front of the camera."""

    return [
        point_2d
        for point in points_camera
        if (point_2d := project_point(point,camera_matrix)) is not None
    ]


def bounding_box_from_points(points_2d,image_width,image_height):
    """Make a pixel box around projected points and clip it to the image."""

    if not points_2d:
        return None

    xs = [point[0] for point in points_2d]
    ys = [point[1] for point in points_2d]

    x_min = max(0.0,min(xs))
    y_min = max(0.0,min(ys))

    x_max = min(float(image_width-1),max(xs))
    y_max = min(float(image_height-1),max(ys))

    if x_min >= x_max or y_min >= y_max:
        return None

    return x_min,y_min,x_max,y_max


def bbox_to_yolo(bbox,image_width,image_height):
    """Convert a pixel box to normalized YOLO centre, width and height."""

    x_min,y_min,x_max,y_max = bbox

    x_center = (x_min+x_max)/(2.0*image_width)
    y_center = (y_min+y_max)/(2.0*image_height)
    width = (x_max-x_min)/image_width
    height = (y_max-y_min)/image_height

    return x_center,y_center,width,height