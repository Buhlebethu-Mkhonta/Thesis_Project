#=====================================
#Transform simulated drone poses into world-space camera poses
#=====================================
"""Transform simulated drone poses into world-space camera poses."""

#=====================================
#Imports
#=====================================
import numpy as np

from scipy.spatial.transform import Rotation


#=====================================
#Convert the drone pose into the fixed camera pose
#=====================================
class CameraPose:
    """Convert the drone pose into the fixed camera pose."""

    #=====================================
    #Initialize the fixed X500 camera mount and empty drone pose
    #=====================================
    def __init__(self):
        """Initialize the fixed X500 camera mount and empty drone pose."""
        # X500 camera mount: 0.1 m above the drone origin.
        self.camera_position_body = np.array([0.0, 0.0, 0.1], dtype=float)

        # X500 camera mount: points down (pitch = 90 degrees).
        self.camera_rotation_body = Rotation.from_euler("xyz", [0.0, 1.5707, 0.0])

        # Latest pose received from Gazebo / MAVROS.
        self.drone_position_world = None
        self.drone_rotation_world = None

    #=====================================
    #Store a world position and quaternion [x, y, z, w]
    #=====================================
    def update_drone_pose(self, position, orientation):
        """Store a world position and quaternion ``[x, y, z, w]``."""
        self.drone_position_world = np.asarray(position, dtype=float)
        # SciPy expects quaternion components in x, y, z, w order, matching
        # the pose values supplied by the simulator recorder.
        self.drone_rotation_world = Rotation.from_quat(orientation)

    #=====================================
    #True after both parts of the drone pose are available
    #=====================================
    @property
    def pose_available(self):
        """True after both parts of the drone pose are available."""
        # Both translation and rotation are needed before the camera mount
        # can be transformed into world coordinates.
        return self.drone_position_world is not None and self.drone_rotation_world is not None

    #=====================================
    #Camera position in world coordinates
    #=====================================
    @property
    def camera_position_world(self):
        """Camera position in world coordinates."""

        if not self.pose_available:
            return None

        # The fixed mounting offset rotates with the drone.
        camera_offset = self.drone_rotation_world.apply(self.camera_position_body)
        return self.drone_position_world + camera_offset

    #=====================================
    #Camera orientation in world coordinates
    #=====================================
    @property
    def camera_rotation_world(self):
        """Camera orientation in world coordinates."""

        if not self.pose_available:
            return None

        # Combine the drone rotation with the camera's fixed mounting rotation.
        return self.drone_rotation_world * self.camera_rotation_body

    #=====================================
    #Camera orientation as [x, y, z, w]
    #=====================================
    @property
    def camera_quaternion_world(self):
        """Camera orientation as ``[x, y, z, w]``."""

        rotation = self.camera_rotation_world

        if rotation is None:
            return None

        return rotation.as_quat()

    #=====================================
    #Camera roll, pitch and yaw in radians
    #=====================================
    @property
    def camera_rpy_world(self):
        """Camera roll, pitch and yaw in radians."""

        rotation = self.camera_rotation_world

        if rotation is None:
            return None

        # Convert the combined camera rotation to roll, pitch, and yaw in radians
        # for callers that need angles instead of a quaternion.
        return rotation.as_euler("xyz")
