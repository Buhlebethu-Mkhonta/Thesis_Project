import sys

import cv2
import rclpy

from rclpy.node import Node
from cv_bridge import CvBridge
from sensor_msgs.msg import Image

from camera_interface import CameraInterface


class CameraOpenCVTest(Node):

    def __init__(self, world):
        super().__init__('camera_opencv_test')

        self.world = world
        self.bridge = CvBridge()
        self.camera = CameraInterface(self, world)

        self.frame_count = 0
        self.start_time = self.get_clock().now()

        self.get_logger().info(
            f'OpenCV camera test started for world: {world}'
        )

        self.subscription = self.create_subscription(
            Image,
            self.camera.camera_topic,
            self.image_callback,
            10
        )

    def image_callback(self, msg):

        try:
            # Convert ROS image to OpenCV image
            frame = self.bridge.imgmsg_to_cv2(
                msg,
                desired_encoding='bgr8'
            )

        except Exception as e:
            self.get_logger().error(
                f'Image conversion failed: {e}'
            )
            return

        self.frame_count += 1

        # Display image
        cv2.imshow('Gazebo Camera - OpenCV', frame)

        # ESC closes the window
        key = cv2.waitKey(1) & 0xFF

        if key == 27:
            rclpy.shutdown()

        # Print information every 100 frames
        if self.frame_count % 100 == 0:

            elapsed = (
                self.get_clock().now() - self.start_time
            ).nanoseconds / 1e9

            fps = self.frame_count / elapsed

            self.get_logger().info(
                f'Frames: {self.frame_count} | '
                f'Resolution: {frame.shape[1]}x{frame.shape[0]} | '
                f'FPS: {fps:.2f}'
            )


def main():

    if len(sys.argv) != 2:
        print('Usage: python3 camera_opencv_test.py <world>')
        print('Example: python3 camera_opencv_test.py exp_test')
        return

    world = sys.argv[1]

    rclpy.init()

    node = CameraOpenCVTest(world)

    try:
        rclpy.spin(node)

    except KeyboardInterrupt:
        pass

    finally:
        cv2.destroyAllWindows()
        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()