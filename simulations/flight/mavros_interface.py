"""Send vehicle arming and mode requests through MAVROS services."""

import rclpy
from mavros_msgs.srv import CommandBool, SetMode


class MavrosInterface:
    """Wrap the MAVROS service clients used by the flight experiment."""

    def __init__(self, node):
        """
        node:
            The ROS node that will be used to create service clients for MAVROS.
        """
        self.node = node

        # Arming service used to arm the drone before takeoff
        # and disarm after landing.
        self.arming_client = node.create_client(CommandBool,'/mavros/cmd/arming')

        # Flight mode service used to change the flight mode of the drone.
        # Examples include AUTO.TAKEOFF and AUTO.LAND.
        self.set_mode_client = node.create_client(SetMode,'/mavros/set_mode')


    def arm(self):
        """
        Arms the drone using the MAVROS arming service,
        sending the command to PX4.

        Returns:
            True  - If the command was accepted by MAVROS.
            False - If the command was rejected or the service failed.
        """

        # Checking if the arming service is available first.
        if not self.arming_client.wait_for_service(timeout_sec=2.0):
            self.node.get_logger().error('Arming service is not available')
            return False

        # Creating the service request.
        # True means ARM the drone.
        request = CommandBool.Request()
        request.value = True

        self.node.get_logger().info('Sending ARM command')

        # Sending the request asynchronously.
        future = self.arming_client.call_async(request)

        # Wait for the service to respond to the request.
        rclpy.spin_until_future_complete(self.node,future)

        # Check that ROS 2 received a response.
        if not future.done():
            self.node.get_logger().error('No response received from arming service')
            return False

        # Get the response from MAVROS.
        response = future.result()

        # Check whether MAVROS accepted the command.
        if response.success:
            self.node.get_logger().info('ARM command accepted')
            return True

        self.node.get_logger().error(f'ARM command rejected. Result: {response.result}')
        return False


    def disarm(self):
        """
        Disarms the drone using the MAVROS arming service,
        sending the command to PX4.

        Returns:
            True  - If the command was accepted by MAVROS.
            False - If the command was rejected or the service failed.
        """

        # Checking if the arming service is available first.
        if not self.arming_client.wait_for_service(timeout_sec=2.0):
            self.node.get_logger().error('Arming service is not available')
            return False

        # Creating the service request.
        # False means DISARM the drone.
        request = CommandBool.Request()
        request.value = False

        self.node.get_logger().info('Sending DISARM command')

        # Sending the request asynchronously.
        future = self.arming_client.call_async(request)

        # Wait for the service to respond to the request.
        rclpy.spin_until_future_complete(self.node,future)

        # Check that ROS 2 received a response.
        if not future.done():
            self.node.get_logger().error('No response received from arming service')
            return False

        # Get the response from MAVROS.
        response = future.result()

        # Check whether MAVROS accepted the command.
        if response.success:
            self.node.get_logger().info('DISARM command accepted')
            return True

        self.node.get_logger().error(f'DISARM command rejected. Result: {response.result}')
        return False


    def set_mode(self, mode):
        """
        Sets the flight mode of the drone using the MAVROS
        set_mode service, sending the command to PX4.

        Example flight modes:
            - "AUTO.TAKEOFF"
            - "AUTO.LAND"
            - "AUTO.LOITER"

        Returns:
            True  - If the mode request was successfully sent.
            False - If the request failed.
        """

        # Checking if the set_mode service is available first.
        if not self.set_mode_client.wait_for_service(timeout_sec=2.0):
            self.node.get_logger().error('Set mode service is not available')
            return False

        # Creating the service request.
        request = SetMode.Request()

        # Base mode is set to 0 because we are using
        # a custom PX4 mode string.
        request.base_mode = 0

        # Set the requested PX4 flight mode.
        request.custom_mode = mode

        self.node.get_logger().info(f'Sending mode change request: {mode}')

        # Sending the request asynchronously.
        future = self.set_mode_client.call_async(request)

        # Wait for the service to respond to the request.
        rclpy.spin_until_future_complete(self.node, future)

        # Check that ROS 2 received a response.
        if not future.done():
            self.node.get_logger().error('No response received from set mode service')
            return False

        # Get the response from MAVROS.
        response = future.result()

        # Check whether MAVROS successfully sent the mode request.
        if response.mode_sent:
            self.node.get_logger().info(f'Mode change request accepted: {mode}')
            return True

        self.node.get_logger().error(f'Mode change request rejected: {mode}')
        return False


    def takeoff(self):
        """
        Request the AUTO.TAKEOFF mode from PX4

        Returns:
            True - If mode request as been accepted
            False - If request rejected
        """

        return self.set_mode('AUTO.TAKEOFF')
