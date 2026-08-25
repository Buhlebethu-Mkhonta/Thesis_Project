import sys
import rclpy

from rclpy.node import Node

from camera_interface import CameraInterface


class CameraTest(Node):

    def __init__(self, world):
        """
        Create the ROS 2 node and initialise the camera interface.

        world:
            Name of the Gazebo world being tested.
        """

        super().__init__('camera_test')

        # Create the camera interface for the selected world.
        self.camera = CameraInterface(self, world)

        self.get_logger().info(
            'Camera test started.'
        )

        self.get_logger().info(
            'Waiting for camera images...'
        )

        # Check the camera status once every second.
        self.create_timer(
            1.0,
            self.print_camera_status
        )


    def print_camera_status(self):
        """
        Print the current camera status and image properties.
        """

        # Check whether at least one image has been received.
        if not self.camera.image_received:

            self.get_logger().warn(
                'No camera images received yet.'
            )

            return

        # Check whether camera calibration information
        # has also been received.
        if self.camera.camera_info.k[0] == 0:

            self.get_logger().warn(
                'Camera image received, but CameraInfo '
                'has not been received yet.'
            )

            return

        self.get_logger().info(
            f'Camera active | '
            f'Frames received: {self.camera.frame_count} | '
            f'Resolution: '
            f'{self.camera.image_width}x{self.camera.image_height} | '
            f'fx: {self.camera.fx:.4f} | '
            f'fy: {self.camera.fy:.4f} | '
            f'cx: {self.camera.cx:.1f} | '
            f'cy: {self.camera.cy:.1f}'
        )


def main():

    # The world name is supplied from the command line.
    #
    # Example:
    #
    # python3 test_camera.py open_field
    #
    if len(sys.argv) < 2:

        print(
            'Usage: python3 test_camera.py <world>'
        )

        return

    # Get the world name from the command line.
    world = sys.argv[1]

    # Initialise ROS 2.
    rclpy.init()

    # Create the camera test node.
    node = CameraTest(world)

    try:

        # Keep the node running so that ROS 2 can
        # receive camera messages.
        rclpy.spin(node)

    except KeyboardInterrupt:

        node.get_logger().info(
            'Camera test stopped.'
        )

    finally:

        # Destroy the ROS 2 node.
        node.destroy_node()

        # Shut down ROS 2.
        #
        # Check whether the context is still active first
        # to avoid the shutdown error we encountered earlier.
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()