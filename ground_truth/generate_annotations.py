"""Project simulated obstacles into images and save YOLO annotations."""

from pathlib import Path

import numpy as np

from experimental_pipeline.asset_config import (
    load_obstacle_assets,
)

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

from .mesh_geometry import (
    load_convex_hull_vertices,
)

from .object_extractor import (
    ObjectExtractor,
)


REPOSITORY_ROOT = Path(
    __file__
).resolve().parents[1]


DEFAULT_GT_ASSET_CONFIG_PATH = (
    REPOSITORY_ROOT
    / "configs"
    / "pilot_obstacle_assets.yaml"
)


class GroundTruthGenerator:
    """Turn Gazebo obstacle poses into image-space annotations."""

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


    def generate_object_bbox(
        self,
        position,
        orientation_rpy=(0.0, 0.0, 0.0),
        mesh_vertices_local=None,
        bbox_min_m=None,
        bbox_max_m=None,
        dimensions=None,
    ):
        """
        Project one obstacle into an axis-aligned image bounding box.

        Preferred geometry:
            convex-hull vertices from the actual mesh.

        Compatibility fallbacks:
            measured mesh-local 3D bounding box;
            legacy centred dimensions.
        """

        position = np.asarray(
            position,
            dtype=float,
        )


        rotation = (
            rotation_matrix_from_rpy(
                *orientation_rpy
            )
        )


        # =========================================================
        # Preferred path: actual mesh convex-hull vertices
        # =========================================================

        if mesh_vertices_local is not None:

            points_local = np.asarray(
                mesh_vertices_local,
                dtype=float,
            )


            if (
                points_local.ndim != 2
                or points_local.shape[1] != 3
            ):

                raise ValueError(
                    "mesh_vertices_local must have shape (N, 3)."
                )


            points_world = transform_points(
                points_local,
                rotation,
                position,
            )


        # =========================================================
        # Fallback: measured mesh-local AABB
        # =========================================================

        elif (
            bbox_min_m is not None
            and bbox_max_m is not None
        ):

            points_local = (
                create_bbox_corners_from_bounds(
                    bbox_min_m,
                    bbox_max_m,
                )
            )


            points_world = transform_points(
                points_local,
                rotation,
                position,
            )


        # =========================================================
        # Legacy compatibility: centred dimensions
        # =========================================================

        elif dimensions is not None:

            points_world = (
                create_bbox_corners(
                    position,
                    dimensions,
                )
            )


            if (
                orientation_rpy
                != (0.0, 0.0, 0.0)
            ):

                points_world = (
                    rotation
                    @ (
                        points_world
                        - position
                    ).T
                ).T + position


        else:

            raise ValueError(
                "Object geometry requires mesh vertices, "
                "bbox_min_m/bbox_max_m, "
                "or legacy dimensions."
            )


        # =========================================================
        # World -> camera optical frame
        # =========================================================

        points_camera = world_to_camera(
            points_world,
            self.camera_pose.camera_position_world,
            self.camera_pose.camera_rotation_world,
        )


        # =========================================================
        # Camera -> image
        # =========================================================

        points_2d = project_points(
            points_camera,
            self.camera_matrix,
        )


        return bounding_box_from_points(
            points_2d,
            self.image_width,
            self.image_height,
        )


    def _mesh_vertices_for_object(
        self,
        object_data,
    ):
        """Return cached mesh hull vertices for a configured asset."""

        asset_id = object_data.get(
            "asset_id"
        )


        if asset_id is None:

            return None


        asset = self.assets.get(
            asset_id
        )


        if asset is None:

            return None


        mesh_path = asset.get(
            "mesh"
        )


        if not mesh_path:

            return None


        return load_convex_hull_vertices(
            mesh_path
        )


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


        bbox = self.generate_object_bbox(
            position=object_data[
                "position"
            ],
            orientation_rpy=orientation_rpy,
            mesh_vertices_local=mesh_vertices_local,
            bbox_min_m=object_data.get(
                "bbox_min_m"
            ),
            bbox_max_m=object_data.get(
                "bbox_max_m"
            ),
            dimensions=object_data.get(
                "dimensions"
            ),
        )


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


        with output_path.open(
            "w",
            encoding="utf-8",
        ) as file:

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