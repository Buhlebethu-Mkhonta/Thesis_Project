#=====================================
#Send vehicle arming and mode requests through MAVROS services
#=====================================
"""Send vehicle arming and mode requests through MAVROS services."""

#=====================================
#Imports
#=====================================
import math

import rclpy
from mavros_msgs.srv import CommandBool, ParamPull, SetMode
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue
from rcl_interfaces.srv import GetParameters, SetParameters


#=====================================
#Wrap the MAVROS service clients used by the flight experiment
#=====================================
class MavrosInterface:
    """Wrap the MAVROS service clients used by the flight experiment."""

    #=====================================
    #Create MAVROS service clients
    #=====================================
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

        # These clients refresh, read, and change the PX4 takeoff parameter.
        self.param_pull_client = node.create_client(ParamPull, '/mavros/param/pull')
        self.param_get_client = node.create_client(GetParameters, '/mavros/param/get_parameters')
        self.param_set_client = node.create_client(SetParameters, '/mavros/param/set_parameters')

    #=====================================
    #Call a parameter service with a time limit
    #=====================================
    def _parameter_call(self, client, request, service, timeout=10.0):
        """Bound service discovery and response waits; abort on every failure."""
        if not client.wait_for_service(timeout_sec=5.0):
            raise RuntimeError(f'{service} service unavailable')
        # The request returns a future immediately. Spinning processes ROS
        # events until its response arrives or the time limit is reached.
        future = client.call_async(request)
        rclpy.spin_until_future_complete(self.node, future, timeout_sec=timeout)
        # Cancel an unfinished request so a timeout cannot be treated as a
        # successful parameter confirmation.
        if not future.done():
            future.cancel()
            raise RuntimeError(f'{service} response timed out')
        response = future.result()
        if response is None:
            raise RuntimeError(f'{service} returned no response')
        return response

    #=====================================
    #Refresh cached parameters from PX4
    #=====================================
    def _refresh_parameters(self):
        # GetParameters reads MAVROS's cache. Force a vehicle pull so a cached
        # value from an earlier run cannot masquerade as PX4 confirmation.
        request = ParamPull.Request()
        request.force_pull = True
        response = self._parameter_call(
            self.param_pull_client, request, 'PX4 parameter pull', timeout=45.0
        )
        if not response.success or response.param_received == 0:
            raise RuntimeError('PX4 parameter pull failed or returned no parameters')

    #=====================================
    #Read the PX4 takeoff height in metres
    #=====================================
    def _read_takeoff_altitude(self):
        request = GetParameters.Request()
        # Read the PX4 parameter that controls automatic takeoff height; the
        # Python flight target alone does not change the flight controller.
        request.names = ['MIS_TAKEOFF_ALT']
        response = self._parameter_call(
            self.param_get_client, request, 'MIS_TAKEOFF_ALT read'
        )
        if len(response.values) != 1:
            raise RuntimeError('MIS_TAKEOFF_ALT read returned no unique value')
        value = response.values[0]
        # Only a floating-point parameter value is accepted as an altitude.
        # Missing or differently typed results must not permit arming.
        if value.type != ParameterType.PARAMETER_DOUBLE:
            raise RuntimeError('MIS_TAKEOFF_ALT is missing or is not a floating-point parameter')
        altitude = value.double_value
        if not math.isfinite(altitude):
            raise RuntimeError('MIS_TAKEOFF_ALT is not finite')
        return altitude

    #=====================================
    #Set and verify the PX4 takeoff height
    #=====================================
    def confirm_takeoff_altitude(self, target_altitude):
        """Return actual PX4 altitude or raise; callers must not arm on failure."""
        # Read freshly pulled PX4 values before comparing them with the requested
        # height. Cached values alone are insufficient for confirmation.
        target_altitude = float(target_altitude)
        if not math.isfinite(target_altitude) or target_altitude <= 0:
            raise ValueError('Target takeoff altitude must be positive and finite')
        self._refresh_parameters()
        current = self._read_takeoff_altitude()
        if not math.isclose(current, target_altitude, rel_tol=0, abs_tol=1e-3):
            self.node.get_logger().info(
                f'Setting PX4 MIS_TAKEOFF_ALT from {current:.3f} to {target_altitude:.3f} m'
            )
            request = SetParameters.Request()
            request.parameters = [Parameter(
                name='MIS_TAKEOFF_ALT',
                value=ParameterValue(
                    type=ParameterType.PARAMETER_DOUBLE, double_value=target_altitude
                ),
            )]
            response = self._parameter_call(
                self.param_set_client, request, 'MIS_TAKEOFF_ALT set'
            )
            # A completed service response may still reject the parameter update;
            # check the result before attempting to confirm the new value.
            if len(response.results) != 1 or not response.results[0].successful:
                reason = response.results[0].reason if response.results else 'no result'
                raise RuntimeError(f'PX4 rejected MIS_TAKEOFF_ALT: {reason}')
            self._refresh_parameters()
            current = self._read_takeoff_altitude()
        if not math.isclose(current, target_altitude, rel_tol=0, abs_tol=1e-3):
            raise RuntimeError(
                f'PX4 MIS_TAKEOFF_ALT mismatch: requested {target_altitude}, read back {current}'
            )
        self.node.get_logger().info(f'Confirmed PX4 MIS_TAKEOFF_ALT = {current:.3f} m')
        return current


    #=====================================
    #Ask PX4 to arm the drone
    #=====================================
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


    #=====================================
    #Ask PX4 to disarm the drone
    #=====================================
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


    #=====================================
    #Ask PX4 to change flight mode
    #=====================================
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


    #=====================================
    #Request automatic takeoff
    #=====================================
    def takeoff(self):
        """
        Request the AUTO.TAKEOFF mode from PX4

        Returns:
            True - If mode request as been accepted
            False - If request rejected
        """

        return self.set_mode('AUTO.TAKEOFF')
