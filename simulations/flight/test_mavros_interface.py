"""
test_mavros_interface.py

Small validation program for the MAVROS command interface.

This program tests whether our MavrosInterface class can
successfully communicate with PX4 through MAVROS.

The test only performs:
    1. ARM
    2. DISARM

It does NOT perform takeoff or flight.
"""

import time
import rclpy
from rclpy.node import Node

from mavros_interface import MavrosInterface


class MavrosInterfaceTest(Node):

    def __init__(self):
        """
        Create the ROS 2 node and initialise the MAVROS
        command interface.
        """

        super().__init__('mavros_interface_test')

        # Create our MAVROS command interface.
        self.mavros = MavrosInterface(self)

        self.get_logger().info(
            'MAVROS interface test started.'
        )


def main():

    # Initialise the ROS 2 client library.
    rclpy.init()

    # Create the test node.
    node = MavrosInterfaceTest()

    try:

        # ---------------------------------------------------------
        # ARM TEST
        # ---------------------------------------------------------

        # Send an ARM command to PX4 through MAVROS.
        arm_success = node.mavros.arm()

        # Check whether MAVROS accepted the command.
        if not arm_success:

            node.get_logger().error(
                'ARM test failed.'
            )

            return

        node.get_logger().info(
            'ARM test passed.'
        )


        # ---------------------------------------------------------
        # WAIT
        # ---------------------------------------------------------

        # Give PX4 a short amount of time to remain armed.
        #
        # This is only a simple validation delay.
        # The actual experiment controller will use vehicle
        # state information rather than fixed delays.
        time.sleep(2.0)


        # ---------------------------------------------------------
        # DISARM TEST
        # ---------------------------------------------------------

        # Send a DISARM command to PX4 through MAVROS.
        disarm_success = node.mavros.disarm()

        # Check whether MAVROS accepted the command.
        if not disarm_success:

            node.get_logger().error(
                'DISARM test failed.'
            )

            return

        node.get_logger().info(
            'DISARM test passed.'
        )


    except KeyboardInterrupt:

        node.get_logger().info(
            'MAVROS interface test stopped.'
        )


    finally:

        # Destroy the ROS 2 node before shutting down ROS.
        node.destroy_node()

        # Only shut down ROS if it has not already been shut down.
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()