
import os
from pathlib import Path

import numpy as np

from camera_pose import CameraPose
from geometry import (
    create_bbox_corners,
    rotation_matrix_from_rpy,
    world_to_camera,
    project_points,
    bounding_box_from_points,
    bbox_to_yolo,
)
from object_extractor import ObjectExtractor


class GroundTruthGenerator:
    """Turn Gazebo obstacle positions into YOLO annotations."""

    def __init__(
        self,
        image_width=640,
        image_height=480,
        horizontal_fov=np.deg2rad(90.0),
        taxonomy_path=None,
    ):
        self.image_width = image_width
        self.image_height = image_height

        self.camera_pose = CameraPose()
        self.object_extractor = ObjectExtractor(taxonomy_path)

        # Simple pinhole camera matrix.
        focal_length = image_width / (2.0 * np.tan(horizontal_fov / 2.0))

        self.camera_matrix = np.array(
            [
                [
                    focal_length,
                    0.0,
                    image_width / 2.0,
                ],
                [
                    0.0,
                    focal_length,
                    image_height / 2.0,
                ],
                [
                    0.0,
                    0.0,
                    1.0,
                ],
            ],
            dtype=float,
        )

    def update_camera_pose(self, position, orientation):
        """Update the camera using the current drone pose."""
        self.camera_pose.update_drone_pose(position, orientation)

    def generate_object_bbox(
        self,
        position,
        dimensions,
        orientation_rpy=(0.0, 0.0, 0.0),
    ):
        """Project one 3D obstacle box into image pixels."""
        corners = create_bbox_corners(position, dimensions)

        # Rotate the box around its centre when the model is rotated.
        if orientation_rpy != (0.0, 0.0, 0.0):
            rotation = rotation_matrix_from_rpy(*orientation_rpy)
            corners = (rotation @ (corners - position).T).T + position

        points_camera = world_to_camera(
            corners,
            self.camera_pose.camera_position_world,
            self.camera_pose.camera_rotation_world,
        )

        points_2d = project_points(points_camera, self.camera_matrix)
        return bounding_box_from_points(points_2d, self.image_width, self.image_height)

    def generate_annotation(self, object_data):
        """Create one annotation, or ``None`` when it is not visible."""

        obstacle = self.object_extractor.extract_object(
            model_name=object_data["name"],
            position=object_data["position"],
        )

        if obstacle is None:
            return None

        orientation_rpy = object_data.get("orientation_rpy", (0.0, 0.0, 0.0))

        bbox = self.generate_object_bbox(
            position=object_data["position"],
            dimensions=object_data["dimensions"],
            orientation_rpy=orientation_rpy,
        )

        if bbox is None:
            return None

        return obstacle.class_id, *bbox_to_yolo(bbox, self.image_width, self.image_height)

    def generate_annotations(self, objects):
        """Create annotations for every recognised, visible object."""
        return [annotation for obj in objects if (annotation := self.generate_annotation(obj))]

    def save_annotations(
        self,
        annotations,
        output_path,
    ):
        """Save annotations, one YOLO box per line."""
        output_path = Path(output_path)

        output_path.parent.mkdir(parents=True, exist_ok=True)

        with output_path.open("w") as file:

            for class_id, x, y, width, height in annotations:
                file.write(f"{class_id} {x:.6f} {y:.6f} {width:.6f} {height:.6f}\n")

    def print_annotations(self, annotations):
        """Print annotations in a readable form."""
        for class_id, x, y, width, height in annotations:
            print(f"  class={class_id}, x={x:.6f}, y={y:.6f}, width={width:.6f}, height={height:.6f}")


def main():

    generator = GroundTruthGenerator()

    # Example drone pose obtained from Gazebo.
    drone_position = [
        -0.032033,
        -0.002058,
        19.965100,
    ]

    drone_orientation = [
        -0.0014079822,
        -0.0025484024,
        0.1162504017,
        0.9932156701,
    ]

    generator.update_camera_pose(
        drone_position,
        drone_orientation,
    )

    # Example obstacles.
    #
    # These dimensions are currently placeholders for testing.
    # Later they will be obtained automatically from Gazebo.

    objects = [
        {
            "name": "tree_001",
            "position": [
                -6.96,
                7.33,
                2.0,
            ],
            "dimensions": [
                1.5,
                1.5,
                4.0,
            ],
        },
        {
            "name": "human_001",
            "position": [
                -10.79,
                -2.14,
                0.9,
            ],
            "dimensions": [
                0.6,
                0.6,
                1.8,
            ],
        },
        {
            "name": "vehicle_001",
            "position": [
                -6.16,
                -7.55,
                0.04,
            ],
            "dimensions": [
                2.0,
                4.5,
                1.8,
            ],
            "orientation_rpy": [
                1.5708,
                0.0,
                0.0,
            ],
        },
    ]

    annotations = generator.generate_annotations(
        objects
    )

    print("==============================================")
    print(" Ground Truth Annotation Test")
    print("==============================================")

    print("\nCamera position:")
    print(
        generator.camera_pose.camera_position_world
    )

    print("\nGenerated annotations:")

    if annotations:
        generator.print_annotations(
            annotations
        )
    else:
        print("  No visible obstacles.")

    output_path = (
        "~/Thesis-Project/"
        "datasets/annotations/test.txt"
    )

    output_path = os.path.expanduser(
        output_path
    )

    generator.save_annotations(
        annotations,
        output_path,
    )

    print("\nSaved annotations to:")
    print(output_path)

    print("\n==============================================")


if __name__ == "__main__":
    main()
