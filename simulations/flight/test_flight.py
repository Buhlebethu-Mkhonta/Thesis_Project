"""
test_flight.py

End-to-end flight validation program for Phase 2.2.

Validates the MAVROS flight-control path:

    ROS 2 -> MAVROS -> PX4 SITL -> Gazebo

Sequence: connect -> arm -> takeoff -> reach altitude ->
stable hover -> land -> confirm landed -> confirm disarm.

Does NOT implement the thesis emergency-landing logic;
this only validates the underlying flight-control stack.
"""

import time

import rclpy
from rclpy.node import Node

from vehicle_state import VehicleState
from mavros_interface import MavrosInterface


# ---------------------------------------------------------
# Test configuration
# ---------------------------------------------------------

TARGET_ALTITUDE = 10.0          # metres
ALTITUDE_TOLERANCE = 0.20       # metres of allowed drift
MAX_VERTICAL_VELOCITY = 0.10    # m/s considered "still"
STABLE_HOVER_DURATION = 3.0     # seconds required to pass hover check
TAKEOFF_TIMEOUT = 30.0          # seconds
LANDING_TIMEOUT = 30.0          # seconds
STATUS_LOG_INTERVAL = 5.0       # seconds between terminal status prints


class FlightTest(Node):

    def __init__ (self):
        super().__init__('flight_test')
        self.vehicle = VehicleState(self)      # connection/altitude/velocity/landed state
        self.mavros = MavrosInterface(self)    # arm() / disarm() / set_mode()
        self.get_logger().info('Flight test initialised.')

    # -----------------------------------------------------
    # Shared helper: spin ROS until a condition is true or
    # we time out, printing a status line every
    # STATUS_LOG_INTERVAL seconds instead of every loop tick.
    # -----------------------------------------------------
    def _wait_until(self, condition, timeout, status, success_msg, timeout_msg):
        """
        condition:   zero-arg function returning True when done
        timeout:     seconds to wait before giving up
        status:      zero-arg function returning a string to log periodically
        """
        start = time.monotonic()
        last_log = 0.0

        while time.monotonic() - start < timeout:
            rclpy.spin_once(self, timeout_sec=0.1)

            now = time.monotonic()
            if now - last_log >= STATUS_LOG_INTERVAL:
                self.get_logger().info(status())
                last_log = now

            if condition():
                self.get_logger().info(success_msg)
                return True

        self.get_logger().error(timeout_msg)
        return False

    def _status_line(self, extra=''):
        v = self.vehicle
        return (f'Altitude: {v.altitude:.2f} m | '
                f'Vertical velocity: {v.velocity.z:.2f} m/s{extra}')

    # -----------------------------------------------------
    # Individual test stages
    # -----------------------------------------------------
    def wait_for_connection(self):
        self.get_logger().info('Waiting for MAVROS/PX4 connection...')
        return self._wait_until(
            condition=lambda: self.vehicle.is_connected,
            timeout=10.0,
            status=lambda: 'Still waiting for MAVROS/PX4 connection...',
            success_msg='MAVROS/PX4 connection established.',
            timeout_msg='MAVROS/PX4 connection timeout.',
        )

    def wait_for_altitude(self):
        self.get_logger().info(f'Waiting for target altitude: {TARGET_ALTITUDE:.1f} m')
        return self._wait_until(
            condition=lambda: abs(self.vehicle.altitude - TARGET_ALTITUDE) <= ALTITUDE_TOLERANCE,
            timeout=TAKEOFF_TIMEOUT,
            status=self._status_line,
            success_msg='Target altitude reached.',
            timeout_msg='Takeoff timeout: target altitude was not reached.',
        )

    def wait_for_landing(self):
        self.get_logger().info('Waiting for landing...')
        return self._wait_until(
            condition=lambda: self.vehicle.is_landed,
            timeout=LANDING_TIMEOUT,
            status=lambda: self._status_line(f' | Landed: {self.vehicle.is_landed}'),
            success_msg='Landing detected.',
            timeout_msg='Landing timeout: landed state was not detected.',
        )

    def check_stable_hover(self):
        """
        Passes once altitude and vertical velocity both stay
        within tolerance continuously for STABLE_HOVER_DURATION.
        Any violation restarts the timer.
        """
        self.get_logger().info('Checking hover stability...')
        stability_start = time.monotonic()
        last_log = 0.0

        while time.monotonic() - stability_start < STABLE_HOVER_DURATION:
            rclpy.spin_once(self, timeout_sec=0.1)

            now = time.monotonic()
            if now - last_log >= STATUS_LOG_INTERVAL:
                self.get_logger().info(f'Hover check | {self._status_line()}')
                last_log = now

            altitude_stable = abs(self.vehicle.altitude - TARGET_ALTITUDE) <= ALTITUDE_TOLERANCE
            velocity_stable = abs(self.vehicle.velocity.z) <= MAX_VERTICAL_VELOCITY

            if not (altitude_stable and velocity_stable):
                self.get_logger().warn('Hover stability lost. Restarting stability timer.')
                stability_start = time.monotonic()

        self.get_logger().info('Stable hover confirmed.')
        return True

    def confirm_disarmed(self):
        """Gives PX4 a few seconds to auto-disarm, then forces it if needed."""
        self.get_logger().info('Checking vehicle disarm state...')

        if self._wait_until(
            condition=lambda: not self.vehicle.is_armed,
            timeout=5.0,
            status=lambda: 'Waiting for auto-disarm...',
            success_msg='Vehicle is disarmed.',
            timeout_msg='Vehicle is still armed. Sending disarm command.',
        ):
            return True

        return self.mavros.disarm()

    # -----------------------------------------------------
    # Full sequence
    # -----------------------------------------------------
    def run_test(self):
        steps = [
            ('Connection check', self.wait_for_connection),
            ('Arming', lambda: self.mavros.arm()),
            ('AUTO.TAKEOFF', lambda: self.mavros.set_mode('AUTO.TAKEOFF')),
            ('Reach target altitude', self.wait_for_altitude),
            ('Stable hover', self.check_stable_hover),
            ('AUTO.LAND', lambda: self.mavros.set_mode('AUTO.LAND')),
            ('Landing', self.wait_for_landing),
            ('Disarm confirmation', self.confirm_disarmed),
        ]

        for name, step in steps:
            self.get_logger().info(f'--- {name} ---')
            if not step():
                self.get_logger().error(f'FAILED at step: {name}')
                return False

        self.get_logger().info('========================================')
        self.get_logger().info('FLIGHT TEST PASSED')
        self.get_logger().info('Takeoff -> Stable Hover -> Landing verified.')
        self.get_logger().info('========================================')
        return True


def main():
    rclpy.init()
    node = FlightTest()

    try:
        success = node.run_test()
        if success:
            node.get_logger().info('Phase 2.2 flight-control validation PASSED.')
        else:
            node.get_logger().error('Phase 2.2 flight-control validation FAILED.')

    except KeyboardInterrupt:
        node.get_logger().info('Flight test interrupted.')

    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()