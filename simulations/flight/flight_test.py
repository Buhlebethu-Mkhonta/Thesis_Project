
import time
from pathlib import Path

import rclpy
from rclpy.node import Node

from config import FlightConfig
from mavros_interface import MavrosInterface
from vehicle_state import VehicleState
from logger import FlightLogs


class FlightTest(Node):
    """
       Initializes a ROS2 node to test the flight of a drone using MAVROS and PX4.
    """ 
    def __init__(self):
        super().__init__('flight_test')

        self.config = FlightConfig()
        self.mavros = MavrosInterface(self)
        self.vehicle_state = VehicleState(self)

        #Create directory for the flight logs if it doesn't exist
        log_dir = Path.home() /'Thesis-Project' /'simulations' / 'data'/'flight_logs'
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = (log_dir / 'takeoff_test_log.csv')
        self.logger = FlightLogs(log_file)

    # connect to PX4 and wait for connection
    def wait_for_connection(self):
        """
        Waits for MAVROS to establish a connection with the PX4.
        """

        self.get_logger().info("Waiting to connect to PX4...")

        #Processing the incoming ROS messages
        while not self.vehicle.connected:
            rclpy.spin_once(self, timeout_sec=0.1)

        self.get_logger().info("Connected to PX4.")

    # Takeoff 
    def takeoff(self):
        """
        Requests AUTO.TAKEOFF flight mode from PX4 and waits for the drone to reach the target altitude.
        """
        self.get_logger().info("Requesting AUTO.TAKEOFF...")

        #PX4 enters AUTO.TAKEOFF mode and waits for the service to respond
        mode_future = self.mavros.set_mode("AUTO.TAKEOFF")
        rclpy.spin_until_future_complete(self, mode_future)

        mode_response = mode_future.result()

        if not mode_response.mode_sent:
            self.get_logger().error("Connection rejected by PX4")
            return False

        self.get_logger().info("AUTO.TAKEOFF accepted. Waiting for takeoff...")

        # Arming the drone before takeoff
        self.logger.get_logger().info("Arming drone")
        arm_future = self.mavros.arm()
        rclpy.spin_until_future_complete(self, arm_future)
        arm_response = arm_future.result()

        if not arm_response.success:
            self.get_logger().error("Arming rejected by PX4")
            return False

        self.logger.get_logger().info("Drone armed. Waiting for takeoff...")
        return True


    #Altitude
    def wait_for_altitude(self):
        """
        Waits until the drone reaches the target altitude
        """
        target_altitude = self.config.target_altitude
        tolerance = self.config.altitude_tolerance
        minimum_altitude = target_altitude - tolerance

        start_time = time.time()

        while True:
            rclpy.spin_once(self, timeout_sec=0.05)

            #record the current state of the drone to the CSV file
            self.logger.record(self.vehicle_state)

            #Read the current altitude of the drone
            altitude = self.vehicle_state.altitude

            self.get_logger().info(f"current altitude: {altitude:.2f} m", throttle_duration=1.0)

            #check if the target altitude has been reached
            if altitude >= minimum_altitude:
                self.get_logger().info(f'Target altitude has been reached:' f'{altitude:.2f} m')

            #Takeoff timeout
            if(time.time() - start_time > self.config.takeoff_timeout):
                self.get_logger().error('Takeoff has timed out')
                return False

    #Altitude Stabilization
    def stabilize(self):
        duration = self.config.stabilization_time
        self.get_logger().info(f'Stabilized for {duration:1f} seconds')

        start_time = time.time()

        while time.time() - start_time < duration:
            rclpy.spin_once(self,timeout_sec = 0.05)
            self.logger.record(self.vehicle)

        self.get_logger().info(
            'Drone altitude has stabilized'
        )

    # EXperiment sequence
    def run(self):
        self.get_logger().info('=========================')
        self.get_logger().info('Phase 2.2-A')
        self.get_logger().info('AUTOMATED TAKEOFF TEST')

        self.get_logger().info('=========================')

        # 1. Connect
        self.wait_for_connection()

        # Takeoff
        if not self.takeoff():
            return False

        #REach the target altitude
        if not self.wait_for_altitude():
            return False

        #Stabilize
        self.stabilize

        #Experiment has completed
        self.get_logger().info('===================')
        self.get_logger().info('PHase 2.2-A Complete')
        self.get_logger().info(f'Final altitude:' f'{self.vehicle.altitude:,2f} m')
        self.get_logger().info('Drone is still airborne')
        self.get_logger().info('===============================')

def main ():
    #start ROS 2
    rclpy.init()

    #Create flight test node
    node = FlightTest()

    try:
        node.run()

    except KeyboardInterrupt:
        node.get_logger().warn('Experiment has been stooped by user')

    finally:
        node.logger.close()
        node.destroy_node()
        rclpy.shutdown()

if __name__ == '__main__':
    main()



