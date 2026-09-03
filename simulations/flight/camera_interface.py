"""Subscribe to Gazebo camera images and intrinsic calibration data."""

from sensor_msgs.msg import Image, CameraInfo
import numpy as np

from rclpy.qos import (QoSProfile, ReliabilityPolicy, HistoryPolicy, DurabilityPolicy)

class CameraInterface:
    """Store the latest image and calibration from a world's Gazebo camera."""

    def __init__(self,node,world):
        """Create camera subscriptions through ``node`` for ``world``."""

        self.node = node
        self.world = world

        # The world name is part of Gazebo's camera topic, allowing the same
        # interface to work with every generated experiment world.

        self.camera_topic = (
            f'/world/{world}/model/x500_mono_cam_down_0/'
            'link/camera_link/sensor/camera/image'
       )

        # ``None`` indicates that no camera frame has arrived yet.
        self.latest_image = None

        # Count every received frame for monitoring and diagnostics.
        self.frame_count = 0

        # Store the most recent intrinsic camera calibration.
        self.camera_info = CameraInfo()


        # Gazebo camera streams use best-effort delivery rather than blocking
        # while waiting for dropped sensor messages.
        qos = QoSProfile(reliability=ReliabilityPolicy.BEST_EFFORT, durability=DurabilityPolicy.VOLATILE, history=HistoryPolicy.KEEP_LAST, depth=10)
        node.create_subscription(Image, self.camera_topic, self.image_callback, qos)

        # Subscribe separately to the camera's intrinsic calibration topic.
        node.create_subscription(CameraInfo, f'/world/{world}/model/x500_mono_cam_down_0/' 'link/camera_link/sensor/camera/camera_info', self.camera_info_callback, qos)

        self.node.get_logger().info(f'Camera Interface started for world: {world}')
        self.node.get_logger().info(f'Camera topic:{self.camera_topic}')

    def image_callback(self,msg):
        """Replace the stored frame when Gazebo publishes a new image."""
        self.latest_image =msg
        self.frame_count += 1

    def camera_info_callback(self,msg):
        """Store newly received camera calibration information."""
        self.camera_info = msg

    @property
    def image_received(self):
        """Return whether at least one image has been received."""
        return self.latest_image is not None

    @property
    def image_width(self):
        """Return the latest image width, or zero before the first frame."""
        if self.latest_image is None:
            return 0

        return self.latest_image.width

    @property
    def image_height(self):
        """Return the latest image height, or zero before the first frame."""
        if self.latest_image is None:
            return 0

        return self.latest_image.height

    @property
    def fx(self):
        """Return the horizontal focal length in pixels."""
        return self.camera_info.k[0]

    @property
    def fy(self):
        """Return the vertical focal length in pixels."""
        return self.camera_info.k[4]

    @property
    def cx(self):
        """Return the horizontal principal-point coordinate."""
        return self.camera_info.k[2]

    @property
    def cy(self):
        """Return the vertical principal-point coordinate."""
        return self.camera_info.k[5]


    @property
    def camera_calibrated(self):
        """Return whether valid image dimensions and focal lengths are known."""

        return (self.camera_info.width > 0 and self.camera_info.height > 0 and self.camera_info.k[0] > 0 and self.camera_info.k[4] > 0)

    @property
    def camera_matrix(self):
        """Return the 3-by-3 intrinsic matrix from the latest calibration."""

        return np.array([[self.fx, 0.0, self.cx], [0.0, self.fy, self.cy], [0.0, 0.0, 1.0], ], dtype=float)
