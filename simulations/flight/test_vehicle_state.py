"""
test_vehicle_state.py

Small validation program for Phase 2.2.

This program does NOT send any commands to PX4.

Its only purpose is to verify that our rclpy node can correctly
receive and interpret the MAVROS vehicle-state topics.

This makes debugging easier before we introduce flight commands.
"""

import rclpy
from rclpy.node import Node

from vehicle_state import VehicleState


class VehicleStateTest(Node):

    def __init__(self):
        """
        Create the ROS 2 node and initialise the vehicle-state
        interface.
        """

        super().__init__('vehicle_state_test')

        # VehicleState creates the MAVROS subscriptions for us.
        self.vehicle = VehicleState(self)

        self.get_logger().info(
            'Vehicle state monitor started.'
        )

    def print_state(self):
        """
        Print the latest vehicle state.

        VehicleState receives the MAVROS messages through ROS 2
        subscriptions and exposes the relevant information through
        its properties.
        """

        self.get_logger().info(
            f'Connected: {self.vehicle.is_connected} | '
            f'Armed: {self.vehicle.is_armed} | '
            f'Mode: {self.vehicle.mode} | '
            f'Altitude: {self.vehicle.altitude:.2f} m | '
            f'Velocity Z: {self.vehicle.velocity.z:.2f} m/s | '
            f'Landed: {self.vehicle.landed_state}'
        )


def main():

    # Initialise the ROS 2 client library.
    rclpy.init()

    # Create our test node.
    node = VehicleStateTest()

    # Call print_state() once every second.
    node.create_timer(
        1.0,
        node.print_state
    )

    try:

        # Keep the node running so that ROS 2 can process
        # incoming MAVROS messages.
        rclpy.spin(node)

    except KeyboardInterrupt:

        # Ctrl+C stops the test cleanly.
        pass

    finally:

        # Destroy the node before shutting down ROS 2.
        node.destroy_node()

        # Only shut down ROS 2 if it is still running.
        if rclpy.ok():
            rclpy.shutdown()
            
if __name__ == '__main__':
    main()