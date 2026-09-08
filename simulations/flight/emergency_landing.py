#=====================================
#Run the ROS 2 takeoff-to-emergency-landing experiment sequence
#=====================================
"""Run the ROS 2 takeoff-to-emergency-landing experiment sequence."""

#=====================================
#Imports
#=====================================
import sys
from pathlib import Path
import time

import rclpy
from rclpy.node import Node
from std_msgs.msg import Bool

from .config import FlightConfig
from .vehicle_state import VehicleState
from .mavros_interface import MavrosInterface
from .logger import FlightLogs
from experimental_pipeline.run_metadata import record_confirmed_takeoff_altitude


#=====================================
#Coordinate PX4 connection, takeoff, landing, and disarming steps
#=====================================
class EmergencyLanding(Node):
    """Coordinate PX4 connection, takeoff, landing, and disarming steps."""

    #=====================================
    #Initialize the ROS node and its vehicle and MAVROS interfaces
    #=====================================
    def __init__(self, run_directory=None):
        """Initialize the ROS node and its vehicle and MAVROS interfaces."""

        super().__init__('emergency_landing')

        # Load flight parameters from the central configuration.
        self.config = FlightConfig()

        # Interfaces to the simulated vehicle and PX4.
        self.vehicle = VehicleState(self)
        self.mavros = MavrosInterface(self)

        self.run_directory = (
            Path(run_directory)
            if run_directory is not None
            else None
        )

        self.flight_logs = None

        if self.run_directory is not None:

            telemetry_directory = (
                self.run_directory / "telemetry"
            )

            telemetry_directory.mkdir(
                parents=True,
                exist_ok=True
            )

            self.flight_logs = FlightLogs(
                telemetry_directory / "flight.csv"
            )

        # Experiment recording trigger.
        self.recording_pub = self.create_publisher(
            Bool,
            '/thesis/experiment/record_active',
            10
        )

        self.get_logger().info(
            'Emergency landing experiment initialized.'
        )

    #=====================================
    #Wait helper
    #=====================================

    def wait_until(
        self,
        condition,
        timeout,
        timeout_message
    ):
        """Process ROS events until condition succeeds or time expires."""

        # Use elapsed real time for the timeout so a paused simulator cannot
        # make this connection or state wait run forever.
        start = time.monotonic()

        while (
            time.monotonic() - start
            < timeout
        ):

            rclpy.spin_once(
                self,
                timeout_sec=0.1
            )

            if condition():
                return True

        self.get_logger().error(
            timeout_message
        )

        return False

    #=====================================
    #PX4/MAVROS connection
    #=====================================

    def wait_for_connection(self):
        """Wait for MAVROS to report an active PX4 connection."""

        self.get_logger().info(
            'Waiting for MAVROS/PX4 connection...'
        )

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

    #=====================================
    #Takeoff
    #=====================================
    def takeoff(self):
        """Arm, request automatic takeoff, and wait for target altitude."""

        self.get_logger().info(
            f'Taking off to '
            f'{self.config.target_altitude:.1f} m...'
        )

        # A successful parameter readback and metadata update are prerequisites
        # for arming. A service error or mismatch ends the experiment here.
        try:
            confirmed_altitude = self.mavros.confirm_takeoff_altitude(
                self.config.target_altitude
            )
            if self.run_directory is not None:
                record_confirmed_takeoff_altitude(
                    self.run_directory, confirmed_altitude
                )
        except Exception as exc:
            self.get_logger().error(f'Takeoff altitude confirmation failed: {exc}')
            return False

        #=====================================
        #Arm vehicle
        #=====================================

        if not self.mavros.arm():

            self.get_logger().error(
                'Failed to arm vehicle.'
            )

            return False


    #=====================================
    #Request PX4 automatic takeoff
    #=====================================

        if not self.mavros.set_mode(
            'AUTO.TAKEOFF'
        ):

            self.get_logger().error(
                'Failed to enter AUTO.TAKEOFF.'
            )

            return False


    #=====================================
    #Monitor altitude progress
    #=====================================

        start = time.monotonic()
        last_report = start

        while (
            time.monotonic() - start
            < self.config.takeoff_timeout
        ):

            rclpy.spin_once(
                self,
                timeout_sec=0.1
            )

            altitude = self.vehicle.altitude

            now = time.monotonic()


            # Report progress every two seconds.
            if now-last_report >= 2.0:

                self.get_logger().info(
                    f'Takeoff progress: '
                    f'altitude={altitude:.2f} m | '
                    f'mode={self.vehicle.mode}'
                )

                last_report = now


            # Target altitude reached.
            # Compare measured altitude with the requested height using the allowed
            # error band, rather than expecting an exact match.
            if abs(
                altitude
                - self.config.target_altitude
            ) <= self.config.altitude_tolerance:

                self.get_logger().info(
                    f'Target altitude reached: '
                    f'{altitude:.2f} m'
                )

                return True


        self.get_logger().error(
            f'Takeoff timeout: '
            f'target={self.config.target_altitude:.2f} m, '
            f'final_altitude={self.vehicle.altitude:.2f} m, '
            f'mode={self.vehicle.mode}'
        )

        return False
    
    #=====================================
    #Stabilisation / hover
    #=====================================

    def stabilize(self):
        """Keep processing ROS events during the hover period."""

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

    #=====================================
    #Experiment recording trigger
    #=====================================

    def set_record_active(
        self,
        active: bool
    ):
        """Tell experiment recorders whether the evaluation window is active."""

        msg = Bool()

        msg.data = active

        self.recording_pub.publish(
            msg
        )

        state = (
            'STARTED'
            if active
            else 'STOPPED'
        )

        self.get_logger().info(
            f'Experiment recording {state}.'
        )

    #=====================================
    #Emergency trigger
    #=====================================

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

        # Save a telemetry sample immediately before the
        # evaluation window opens. This provides a starting
        # pose for post-run frame/telemetry interpolation.
        if self.flight_logs is not None:
            self.flight_logs.record(
                self.vehicle,
                force=True
            )

        # Start detector recording before requesting landing
        # so the beginning of the descent is captured.
        self.set_record_active(
            True
        )

        success = self.mavros.set_mode(
            'AUTO.LAND'
        )

        if not success:
            self.set_record_active(
                False
            )

        return success

    #=====================================
    #Landing
    #=====================================

    def wait_for_landing(self):
        """Wait for MAVROS to report that the vehicle has landed."""

        self.get_logger().info(
            'Waiting for vehicle to land...'
        )

        start = time.monotonic()

        success = False

        # Track the evaluation window separately from landing. Detector work
        # ends at the minimum evaluation height while landing continues.
        evaluation_active = True

        while (
            time.monotonic() - start
            < self.config.landing_timeout
        ):

            rclpy.spin_once(
                self,
                timeout_sec=0.1
            )

            # Keep telemetry running all the way to touchdown.
            if self.flight_logs is not None:

                self.flight_logs.record(
                    self.vehicle
                )

            # Stop detector evaluation once the drone
            # reaches the minimum evaluation altitude.
            if (
                evaluation_active
                and self.vehicle.altitude
                <= self.config.evaluation_min_altitude
            ):

                self.get_logger().info(
                    f'Minimum evaluation altitude reached: '
                    f'{self.vehicle.altitude:.2f} m'
                )

                self.set_record_active(
                    False
                )

                evaluation_active = False

            # Continue monitoring the vehicle until
            # actual landing is detected.
            # Use MAVROS's landed state to finish the landing stage; a low height
            # alone does not confirm touchdown.
            if self.vehicle.is_landed:

                success = True

                break

        if success:

            self.get_logger().info(
                'Landing detected.'
            )

            if self.flight_logs is not None:

                self.flight_logs.record(
                    self.vehicle,
                    force=True
                )

        else:

            self.get_logger().error(
                'Landing timeout: landed state was not detected.'
            )

        # Safety fallback:
        # ensure recording is stopped if the vehicle
        # never crossed the configured altitude threshold.
        # Close the recording window on every exit from this wait, including
        # a landing timeout before the minimum height was reached.
        if evaluation_active:

            self.set_record_active(
                False
            )

        return success

    #=====================================
    #Disarm
    #=====================================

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

    #=====================================
    #Complete emergency landing experiment
    #=====================================

    def run(self):
        """Run each experiment stage in order and stop on the first failure."""

        # Store the stages as callables in execution order. Each returns a
        # success flag, allowing the loop to stop at the first failed stage.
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


#=====================================
#Main
#=====================================

def main():
    """Initialize ROS 2, execute the experiment, and clean up the node."""

    if len(sys.argv) not in (
        1,
        2
    ):

        print(
            "Usage: "
            "python -m simulations.flight.emergency_landing "
            "[<run_directory>]"
        )

        return

    run_directory = (
        sys.argv[1]
        if len(sys.argv) == 2
        else None
    )

    rclpy.init()

    node = EmergencyLanding(
        run_directory=run_directory
    )

    success = False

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

        if node.flight_logs is not None:

            node.flight_logs.close()

        # Release ROS resources after normal completion, interruption, or failure.
        node.destroy_node()

        if rclpy.ok():

            rclpy.shutdown()


    if not success:
        raise SystemExit(1)


#=====================================
#Start the program when run directly
#=====================================
if __name__ == '__main__':
    main()