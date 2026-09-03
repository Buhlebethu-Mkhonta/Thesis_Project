"""Run the ROS 2 takeoff-to-emergency-landing experiment sequence."""

import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool

from .config import FlightConfig
from .vehicle_state import VehicleState
from .mavros_interface import MavrosInterface


class EmergencyLanding(Node):
    """Coordinate PX4 connection, takeoff, landing, and disarming steps."""

    def __init__(self):
        """Initialize the ROS node and its vehicle and MAVROS interfaces."""
        super().__init__('emergency_landing')

        # Load flight parameters from the central configuration.
        self.config = FlightConfig()

        # Interfaces to the simulated vehicle and PX4.
        self.vehicle = VehicleState(self)
        self.mavros = MavrosInterface(self)

        # Experiment recording trigger.
        self.recording_pub = self.create_publisher(
            Bool,
            '/thesis/experiment/record_active',
            10
        )

        self.get_logger().info('Emergency landing experiment initialized.')

    # ---------------------------------------------------------
    # Wait helper
    # ---------------------------------------------------------

    def wait_until(self, condition, timeout, timeout_message):
        """Process ROS events until ``condition`` succeeds or time expires."""

        start = time.monotonic()

        while time.monotonic() - start < timeout:

            rclpy.spin_once(self, timeout_sec=0.1)

            if condition():
                return True

        self.get_logger().error(timeout_message)
        return False

    # ---------------------------------------------------------
    # PX4/MAVROS connection
    # ---------------------------------------------------------

    def wait_for_connection(self):
        """Wait briefly for MAVROS to report an active PX4 connection."""

        self.get_logger().info('Waiting for MAVROS/PX4 connection...')

        success = self.wait_until(
            lambda: self.vehicle.is_connected,
            10.0,
            'MAVROS/PX4 connection timeout.'
        )

        if success:
            self.get_logger().info(
                'MAVROS/PX4 connection established.'
            )

        return success

    # ---------------------------------------------------------
    # Takeoff
    # ---------------------------------------------------------

    def takeoff(self):
        """Arm, request automatic takeoff, and wait for target altitude."""

        self.get_logger().info(
            f'Taking off to '
            f'{self.config.target_altitude:.1f} m...'
        )

        # Arm vehicle.
        if not self.mavros.arm():
            self.get_logger().error(
                'Failed to arm vehicle.'
            )
            return False

        # Request PX4 automatic takeoff.
        if not self.mavros.set_mode('AUTO.TAKEOFF'):
            self.get_logger().error(
                'Failed to enter AUTO.TAKEOFF.'
            )
            return False

        # Wait until target altitude is reached.
        success = self.wait_until(
            lambda: abs(
                self.vehicle.altitude
                - self.config.target_altitude
            ) <= self.config.altitude_tolerance,
            self.config.takeoff_timeout,
            'Takeoff timeout: target altitude was not reached.'
        )

        if success:
            self.get_logger().info(
                'Target altitude reached.'
            )

        return success

    # ---------------------------------------------------------
    # Stabilisation / hover
    # ---------------------------------------------------------

    def stabilize(self):
        """Keep processing ROS events during the configured hover period."""

        self.get_logger().info(
            f'Stabilising for '
            f'{self.config.stabilization_time:.1f} seconds...'
        )

        start = time.monotonic()

        while (
            time.monotonic() - start
            < self.config.stabilization_time
        ):

            rclpy.spin_once(
                self,
                timeout_sec=0.1
            )

        self.get_logger().info(
            'Stabilisation period complete.'
        )

        return True

    # ---------------------------------------------------------
    # Experiment recording trigger
    # ---------------------------------------------------------

    def set_record_active(self, active: bool):
        """Tell experiment recorders whether the evaluation window is active."""

        msg = Bool()
        msg.data = active

        self.recording_pub.publish(msg)

        state = (
            'STARTED'
            if active
            else 'STOPPED'
        )

        self.get_logger().info(
            f'Experiment recording {state}.'
        )

    # ---------------------------------------------------------
    # Emergency trigger
    # ---------------------------------------------------------

    def trigger_emergency(self):
        """Trigger the emergency response by requesting automatic landing."""

        self.get_logger().info(
            '========================================'
        )

        self.get_logger().info(
            'EMERGENCY LANDING TRIGGERED'
        )

        self.get_logger().info(
            'Requesting PX4 AUTO.LAND...'
        )

        self.get_logger().info(
            '========================================'
        )

        # Start the evaluation window before requesting
        # automatic landing so the first descent frames
        # are not missed.
        self.set_record_active(True)

        success = self.mavros.set_mode(
            'AUTO.LAND'
        )

        # Stop recording if the emergency landing
        # command fails.
        if not success:
            self.set_record_active(False)

        return success

    # ---------------------------------------------------------
    # Landing
    # ---------------------------------------------------------

    def wait_for_landing(self):
        """Wait for MAVROS to report that the vehicle has landed."""

        self.get_logger().info(
            'Waiting for vehicle to land...'
        )

        success = self.wait_until(
            lambda: self.vehicle.is_landed,
            self.config.landing_timeout,
            'Landing timeout: landed state was not detected.'
        )

        if success:
            self.get_logger().info(
                'Landing detected.'
            )

        # End the evaluation window whether landing
        # succeeds or times out.
        self.set_record_active(False)

        return success

    # ---------------------------------------------------------
    # Disarm
    # ---------------------------------------------------------

    def confirm_disarmed(self):
        """Wait for automatic disarming, then request it manually if needed."""

        self.get_logger().info(
            'Waiting for vehicle to disarm...'
        )

        success = self.wait_until(
            lambda: not self.vehicle.is_armed,
            10.0,
            'Vehicle did not automatically disarm.'
        )

        if success:
            self.get_logger().info(
                'Vehicle disarmed.'
            )
            return True

        # If PX4 did not automatically disarm,
        # request disarming through MAVROS.
        self.get_logger().info(
            'Sending manual DISARM command...'
        )

        return self.mavros.disarm()

    # ---------------------------------------------------------
    # Complete emergency landing experiment
    # ---------------------------------------------------------

    def run(self):
        """Run each experiment stage in order and stop on the first failure."""

        steps = [

            (
                'Connection',
                self.wait_for_connection
            ),

            (
                'Takeoff',
                self.takeoff
            ),

            (
                'Stabilisation',
                self.stabilize
            ),

            (
                'Emergency trigger',
                self.trigger_emergency
            ),

            (
                'Landing',
                self.wait_for_landing
            ),

            (
                'Disarm',
                self.confirm_disarmed
            ),
        ]

        for name, step in steps:

            self.get_logger().info(
                f'--- {name} ---'
            )

            if not step():

                self.get_logger().error(
                    f'FAILED at step: {name}'
                )

                return False

        self.get_logger().info(
            '========================================'
        )

        self.get_logger().info(
            'EMERGENCY LANDING TEST PASSED'
        )

        self.get_logger().info(
            'Takeoff -> Stabilisation -> Emergency '
            '-> Landing -> Disarm'
        )

        self.get_logger().info(
            '========================================'
        )

        return True


# ---------------------------------------------------------
# Main
# ---------------------------------------------------------

def main():
    """Initialize ROS 2, execute the experiment, and clean up the node."""

    rclpy.init()

    node = EmergencyLanding()

    try:

        success = node.run()

        if success:

            node.get_logger().info(
                'Emergency landing experiment PASSED.'
            )

        else:

            node.get_logger().error(
                'Emergency landing experiment FAILED.'
            )

    except KeyboardInterrupt:

        node.get_logger().info(
            'Emergency landing interrupted.'
        )

    finally:

        node.destroy_node()

        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()