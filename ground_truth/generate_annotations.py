"""Project simulated obstacles into images and save YOLO annotations."""

from pathlib import Path

import numpy as np

from .camera_pose import CameraPose
from .geometry import (
    bbox_to_yolo,
    bounding_box_from_points,
    create_bbox_corners,
    create_bbox_corners_from_bounds,
    project_points,
    rotation_matrix_from_rpy,
    transform_points,
    world_to_camera,
)
from .object_extractor import ObjectExtractor


class GroundTruthGenerator:
    """Turn Gazebo obstacle poses and calibrated geometry into YOLO annotations."""

    def __init__(
        self,
        image_width=640,
        image_height=480,
        horizontal_fov=np.deg2rad(90.0),
        taxonomy_path=None
    ):
        """Configure image geometry, camera pose tracking, and object taxonomy."""

        self.image_width = image_width
        self.image_height = image_height

        self.camera_pose = CameraPose()
        self.object_extractor = ObjectExtractor(taxonomy_path)

        focal_length = image_width/(2.0*np.tan(horizontal_fov/2.0))

        self.camera_matrix = np.array([
            [focal_length,0.0,image_width/2.0],
            [0.0,focal_length,image_height/2.0],
            [0.0,0.0,1.0],
        ],dtype=float)


    def update_camera_pose(self,position,orientation):
        """Update the camera using the current drone pose."""

        self.camera_pose.update_drone_pose(position,orientation)


    def generate_object_bbox(
        self,
        position,
        orientation_rpy=(0.0,0.0,0.0),
        bbox_min_m=None,
        bbox_max_m=None,
        dimensions=None
    ):
        """Project one calibrated 3D obstacle bounding box into image pixels."""

        position = np.asarray(position,dtype=float)

        rotation = rotation_matrix_from_rpy(*orientation_rpy)


        # -------------------------------------------------
        # Preferred path: measured mesh-local bounds
        # -------------------------------------------------

        if bbox_min_m is not None and bbox_max_m is not None:

            corners_local = create_bbox_corners_from_bounds(
                bbox_min_m,
                bbox_max_m
            )

            corners_world = transform_points(
                corners_local,
                rotation,
                position
            )


        # -------------------------------------------------
        # Legacy compatibility path: centred dimensions
        # -------------------------------------------------

        elif dimensions is not None:

            corners_world = create_bbox_corners(
                position,
                dimensions
            )

            if orientation_rpy != (0.0,0.0,0.0):

                corners_world = (
                    rotation@(corners_world-position).T
                ).T+position


        else:

            raise ValueError(
                "Object geometry requires bbox_min_m/bbox_max_m "
                "or legacy dimensions."
            )


        # -------------------------------------------------
        # World -> camera -> image
        # -------------------------------------------------

        points_camera = world_to_camera(
            corners_world,
            self.camera_pose.camera_position_world,
            self.camera_pose.camera_rotation_world
        )

        points_2d = project_points(
            points_camera,
            self.camera_matrix
        )

        return bounding_box_from_points(
            points_2d,
            self.image_width,
            self.image_height
        )


    def generate_annotation(self,object_data):
        """Create one annotation, or ``None`` when the object is not visible."""

        obstacle = self.object_extractor.extract_object(
            model_name=object_data["name"],
            position=object_data["position"]
        )

        if obstacle is None:
            return None

        orientation_rpy = object_data.get(
            "orientation_rpy",
            (0.0,0.0,0.0)
        )

        bbox = self.generate_object_bbox(
            position=object_data["position"],
            orientation_rpy=orientation_rpy,
            bbox_min_m=object_data.get("bbox_min_m"),
            bbox_max_m=object_data.get("bbox_max_m"),
            dimensions=object_data.get("dimensions"),
        )

        if bbox is None:
            return None

        return (
            obstacle.class_id,
            *bbox_to_yolo(
                bbox,
                self.image_width,
                self.image_height
            )
        )


    def generate_annotations(self,objects):
        """Create annotations for every recognised and visible object."""

        return [
            annotation
            for obj in objects
            if (annotation := self.generate_annotation(obj))
        ]


    def save_annotations(self,annotations,output_path):
        """Save annotations, one YOLO box per line."""

        output_path = Path(output_path)

        output_path.parent.mkdir(
            parents=True,
            exist_ok=True
        )

        with output_path.open(
            "w",
            encoding="utf-8"
        ) as file:

            for class_id,x,y,width,height in annotations:
                file.write(
                    f"{class_id} {x:.6f} {y:.6f} "
                    f"{width:.6f} {height:.6f}\n"
                )


    def print_annotations(self,annotations):
        """Print annotations in a readable form."""

        for class_id,x,y,width,height in annotations:

            print(
                f"class={class_id}, "
                f"x={x:.6f}, "
                f"y={y:.6f}, "
                f"width={width:.6f}, "
                f"height={height:.6f}"
            )