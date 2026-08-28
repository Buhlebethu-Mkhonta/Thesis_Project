from sensor_msgs.msg import Image, CameraInfo
import numpy as np

from rclpy.qos import ( 
            QoSProfile,
            ReliabilityPolicy,
            HistoryPolicy,
            DurabilityPolicy
        )

class CameraInterface:
    """
    THis class subscribes to the camera image topic for
    selected world and then stores the latest camera frame
    """

    def __init__(self,node,world):
        """
        node: The ROS2 node that will be used
        World: Nma eof the simulated world that os currently being simulated
        """

        self.node = node
        self.world = world

        #the cemara topic has the nae of the world.
        #{world} allows for code reusabilty for all worlds without changing the topic

        self.camera_topic = (
            f'/world/{world}/model/x500_mono_cam_down_0/'
            'link/camera_link/sensor/camera/image'
        )

        # Store the recent camera image. None means no frame received yet
        self.latest_image = None

        #Count the number of camera  frames received
        self.frame_count = 0

        # Store the most recent Camera calibration Information
        self.camera_info = CameraInfo()


        #create camera subscription
        #Gazebo uses the Best_reliabilty for cemara topics
        qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            durability=DurabilityPolicy.VOLATILE,
            history=HistoryPolicy.KEEP_LAST,
            depth=10
        )
        node.create_subscription(
            Image,
            self.camera_topic,
            self.image_callback,
            qos
        )

        #Camera information topic
        node.create_subscription(
            CameraInfo,
            f'/world/{world}/model/x500_mono_cam_down_0/'
            'link/camera_link/sensor/camera/camera_info',
            self.camera_info_callback,
            qos
        )

        self.node.get_logger().info(f'Camera Interface started for world: {world}')
        self.node.get_logger().info(f'Camera topic:{self.camera_topic}')

    def image_callback(self,msg):
        """
        THis function is called when when a new image is gotten from gazebo,and the
        latest images replaces the previous one.
        """
        self.latest_image =msg
        self.frame_count += 1

    def camera_info_callback(self,msg):
        """Called when new camera calibration information is received"""
        self.camera_info = msg

    @property
    def image_received(self):
        """
        Returns True if one or more images have been received
        """
        return self.latest_image is not None

    @property
    def image_width(self):
        if self.latest_image is None:
            return 0

        return self.latest_image.width

    @property
    def image_height(self):
        if self.latest_image is None:
            return 0
        
        return self.latest_image.height

    @property
    def fx(self):
        """Returns horizontal focal length"""
        return self.camera_info.k[0]

    @property
    def fy(self):
        """Returns vertical focal length of the camera"""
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
        """
        Returns True once valid camera calibration
        information has been received.
        """

        return (
            self.camera_info.width > 0
            and self.camera_info.height > 0
            and self.camera_info.k[0] > 0
            and self.camera_info.k[4] > 0
        )

    @property
    def camera_matrix(self):
        """
        Returns the 3x3 camera intrinsic matrix
        from the current CameraInfo message.
        """

        return np.array(
            [
                [self.fx, 0.0, self.cx],
                [0.0, self.fy, self.cy],
                [0.0, 0.0, 1.0],
            ],
            dtype=float,
        )

    