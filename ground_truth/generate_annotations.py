#=====================================
#Project simulated obstacles into images and save YOLO annotations
#=====================================
"""Project simulated obstacles into images and save YOLO annotations."""

#=====================================
#Imports
#=====================================
from pathlib import Path

import numpy as np

from experimental_pipeline.asset_config import (
    load_obstacle_assets,
)

from .camera_pose import CameraPose

from .geometry import (
    bbox_to_yolo,
    bounding_box_from_points,
    project_points,
    rotation_matrix_from_rpy,
    transform_points,
    world_to_camera,
)

from .mesh_geometry import (
    load_convex_hull_vertices,
)

from .object_extractor import (
    ObjectExtractor,
)


#=====================================
#File paths and default values
#=====================================
REPOSITORY_ROOT = Path(
    __file__
).resolve().parents[1]


DEFAULT_GT_ASSET_CONFIG_PATH = (
    REPOSITORY_ROOT
    / "configs"
    / "obstacle_assets.yaml"
)


#=====================================
#Turn Gazebo obstacle poses into image-space annotations
#=====================================
class GroundTruthGenerator:
    """Turn Gazebo obstacle poses into image-space annotations."""

    #=====================================
    #Configure camera geometry and simulator obstacle assets
    #=====================================
    def __init__(
        self,
        image_width=640,
        image_height=480,
        horizontal_fov=np.deg2rad(90.0),
        taxonomy_path=None,
        asset_config_path=None,
    ):
        """Configure camera geometry and simulator obstacle assets."""

        self.image_width = int(
            image_width
        )

        self.image_height = int(
            image_height
        )


        self.camera_pose = (
            CameraPose()
        )


        self.object_extractor = (
            ObjectExtractor(
                taxonomy_path
            )
        )


        if asset_config_path is None:

            asset_config_path = (
                DEFAULT_GT_ASSET_CONFIG_PATH
            )


        self.assets = (
            load_obstacle_assets(
                asset_config_path
            )
        )


        #=====================================
        #Build the camera projection matrix from the field of view
        #=====================================
        # Convert the horizontal viewing angle into a focal length in pixels.
        focal_length = (
            self.image_width
            / (
                2.0
                * np.tan(
                    horizontal_fov
                    / 2.0
                )
            )
        )


        # Use the focal length on both image axes and place the optical centre
        # at half the image width and height.
        self.camera_matrix = np.array([
            [
                focal_length,
                0.0,
                self.image_width / 2.0,
            ],
            [
                0.0,
                focal_length,
                self.image_height / 2.0,
            ],
            [
                0.0,
                0.0,
                1.0,
            ],
        ], dtype=float)


    #=====================================
    #Update the camera from the current Gazebo vehicle pose
    #=====================================
    def update_camera_pose(
        self,
        position,
        orientation,
    ):
        """Update the camera from the current Gazebo vehicle pose."""

        self.camera_pose.update_drone_pose(
            position,
            orientation,
        )


    #=====================================
    #Project one mesh convex hull into an image-aligned bounding box
    #=====================================
    def generate_object_bbox(
        self,
        position,
        mesh_vertices_local,
        orientation_rpy=(0.0, 0.0, 0.0),
    ):
        """Project one mesh convex hull into an image-aligned bounding box."""

        position = np.asarray(
            position,
            dtype=float,
        )


        rotation = (
            rotation_matrix_from_rpy(
                *orientation_rpy
            )
        )


        points_local = np.asarray(
            mesh_vertices_local,
            dtype=float,
        )


        # Each row must contain exactly three coordinates before rotation and
        # translation can put these mesh points into the world.
        if (
            points_local.ndim != 2
            or points_local.shape[1] != 3
        ):

            raise ValueError(
                "mesh_vertices_local must have shape (N, 3)."
            )


        #=====================================
        #Rotate mesh points and place them in the world
        #=====================================
        points_world = transform_points(
            points_local,
            rotation,
            position,
        )


        #=====================================
        #World -> camera optical frame
        #=====================================

        points_camera = world_to_camera(
            points_world,
            self.camera_pose.camera_position_world,
            self.camera_pose.camera_rotation_world,
        )


        #=====================================
        #Camera -> image
        #=====================================

        points_2d = project_points(
            points_camera,
            self.camera_matrix,
        )


        return bounding_box_from_points(
            points_2d,
            self.image_width,
            self.image_height,
        )


    #=====================================
    #Return required cached mesh hull vertices for a configured asset
    #=====================================
    def _mesh_vertices_for_object(
        self,
        object_data,
    ):
        """Return required cached mesh hull vertices for a configured asset."""

        #=====================================
        #Find the mesh asset for this obstacle
        #=====================================
        asset_id = object_data.get(
            "asset_id"
        )

        model_name = object_data.get(
            "name",
            "<unknown>",
        )


        if asset_id is None:

            raise ValueError(
                "Cannot load convex-hull geometry for obstacle "
                f"'{model_name}': asset ID is missing; "
                "mesh path is unavailable."
            )


        asset = self.assets.get(
            asset_id
        )


        if asset is None:

            raise ValueError(
                "Cannot load convex-hull geometry for obstacle "
                f"'{model_name}': asset ID '{asset_id}' is not configured; "
                "mesh path is unavailable."
            )


        # Require the mesh configured for this asset; measured bounding-box
        # metadata is not used as replacement geometry.
        mesh_path = asset.get(
            "mesh"
        )


        if not mesh_path:

            raise ValueError(
                "Cannot load convex-hull geometry for obstacle "
                f"'{model_name}', asset ID '{asset_id}': "
                "mesh path is missing."
            )

        try:
            return load_convex_hull_vertices(
                mesh_path
            )
        except Exception as error:
            raise RuntimeError(
                "Failed to load convex-hull geometry for obstacle "
                f"'{model_name}', asset ID '{asset_id}', "
                f"mesh path '{mesh_path}': {error}"
            ) from error


    #=====================================
    #Create one annotation or None when the object is not visible
    #=====================================
    def generate_annotation(
        self,
        object_data,
    ):
        """Create one annotation or None when the object is not visible."""

        obstacle = (
            self.object_extractor.extract_object(
                model_name=object_data[
                    "name"
                ],
                position=object_data[
                    "position"
                ],
            )
        )


        # Ignore world objects whose names cannot be mapped to a supported class.
        if obstacle is None:

            return None


        orientation_rpy = (
            object_data.get(
                "orientation_rpy",
                (0.0, 0.0, 0.0),
            )
        )


        mesh_vertices_local = (
            self._mesh_vertices_for_object(
                object_data
            )
        )


        #=====================================
        #Project the obstacle and skip it if no image box is visible
        #=====================================
        bbox = self.generate_object_bbox(
            position=object_data[
                "position"
            ],
            orientation_rpy=orientation_rpy,
            mesh_vertices_local=mesh_vertices_local,
        )


        # The object produced no visible box, so it has no label in this frame.
        if bbox is None:

            return None


        return (
            obstacle.class_id,
            *bbox_to_yolo(
                bbox,
                self.image_width,
                self.image_height,
            ),
        )


    #=====================================
    #Create annotations for every recognised visible object
    #=====================================
    def generate_annotations(
        self,
        objects,
    ):
        """Create annotations for every recognised visible object."""

        return [
            annotation
            for obj in objects
            if (
                annotation
                := self.generate_annotation(
                    obj
                )
            )
        ]


    #=====================================
    #Save annotations in YOLO format
    #=====================================
    def save_annotations(
        self,
        annotations,
        output_path,
    ):
        """Save annotations in YOLO format."""

        output_path = Path(
            output_path
        )


        output_path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )


        #=====================================
        #Write one class and normalized box per line
        #=====================================
        with output_path.open(
            "w",
            encoding="utf-8",
        ) as file:

            # Each output line contains the numeric class ID followed by normalized
            # centre x, centre y, width, and height.
            for (
                class_id,
                x,
                y,
                width,
                height,
            ) in annotations:

                file.write(
                    f"{class_id} "
                    f"{x:.6f} "
                    f"{y:.6f} "
                    f"{width:.6f} "
                    f"{height:.6f}\n"
                )


    #=====================================
    #Print annotations in readable form
    #=====================================
    def print_annotations(
        self,
        annotations,
    ):
        """Print annotations in readable form."""

        for (
            class_id,
            x,
            y,
            width,
            height,
        ) in annotations:

            print(
                f"class={class_id}, "
                f"x={x:.6f}, "
                f"y={y:.6f}, "
                f"width={width:.6f}, "
                f"height={height:.6f}"
            )
