import numpy as np
from scipy.spatial.transform import Rotation

from ground_truth.geometry import world_to_camera


def test_world_to_camera_uses_gazebo_camera_link_axes():
    """Gazebo's +X-forward camera link maps to pinhole +Z depth."""

    points_world = np.array(
        [
            [10.0, 0.0, 0.0],   # forward
            [10.0, -2.0, 0.0],  # right
            [10.0, 0.0, -2.0],  # down
        ]
    )

    points_camera = world_to_camera(
        points_world,
        camera_position=[0.0, 0.0, 0.0],
        camera_rotation=Rotation.identity(),
    )

    np.testing.assert_allclose(
        points_camera,
        [
            [0.0, 0.0, 10.0],
            [2.0, 0.0, 10.0],
            [0.0, 2.0, 10.0],
        ],
    )
