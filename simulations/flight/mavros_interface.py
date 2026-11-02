"""Send vehicle arming and mode requests through MAVROS services."""

# ============================================================
# Imports
# ============================================================
import math

import rclpy
from mavros_msgs.srv import CommandBool, ParamPull, SetMode
from rcl_interfaces.msg import Parameter, ParameterType, ParameterValue
from rcl_interfaces.srv import GetParameters, SetParameters


# ============================================================
# Send flight commands and verify PX4 parameters
# ============================================================
class MavrosInterface:
    """Wrap the MAVROS service clients used by the flight experiment."""

    # ============================================================
    # Create MAVROS command and parameter clients
    # ============================================================
    def __init__(self, node):
        """Create MAVROS clients on the supplied ROS node.

        Args:
            node: The ROS node used to create clients and process responses.
        """
        self.node = node

        # Arming service used to arm the drone before takeoff
        # and disarm after landing.
        self.arming_client = node.create_client(CommandBool, "/mavros/cmd/arming")

        # Flight mode service used to change the flight mode of the drone.
        # Examples include AUTO.TAKEOFF and AUTO.LAND.
        self.set_mode_client = node.create_client(SetMode, "/mavros/set_mode")

        # These clients refresh, read, and change the PX4 takeoff parameter.
        self.param_pull_client = node.create_client(ParamPull, "/mavros/param/pull")
        self.param_get_client = node.create_client(GetParameters, "/mavros/param/get_parameters")
        self.param_set_client = node.create_client(SetParameters, "/mavros/param/set_parameters")

    # ============================================================
    # Bound service discovery and response waits; abort on every failure
    # ============================================================
    def _parameter_call(self, client, request, service, timeout=10.0):
        """Bound service discovery and response waits; abort on every failure."""
        if not client.wait_for_service(timeout_sec=5.0):
            raise RuntimeError(f"{service} service unavailable")
        # The request returns a future immediately. Spinning processes ROS
        # events until its response arrives or the time limit is reached.
        future = client.call_async(request)
        rclpy.spin_until_future_complete(self.node, future, timeout_sec=timeout)
        # Cancel an unfinished request so a timeout cannot be treated as a
        # successful parameter confirmation.
        if not future.done():
            future.cancel()
            raise RuntimeError(f"{service} response timed out")
        response = future.result()
        if response is None:
            raise RuntimeError(f"{service} returned no response")
        return response

    # ============================================================
    # Refresh the MAVROS parameter cache from the connected PX4 vehicle
    # ============================================================
    def _refresh_parameters(self):
        """Refresh the MAVROS parameter cache from the connected PX4 vehicle."""
        # GetParameters reads MAVROS's cache. Force a vehicle pull so a cached
        # value from an earlier run cannot masquerade as PX4 confirmation.
        request = ParamPull.Request()
        request.force_pull = True
        response = self._parameter_call(self.param_pull_client, request, "PX4 parameter pull", timeout=45.0)
        if not response.success or response.param_received == 0:
            raise RuntimeError("PX4 parameter pull failed or returned no parameters")

    # ============================================================
    # Read and validate MIS_TAKEOFF_ALT in metres from the refreshed cache
    # ============================================================
    def _read_takeoff_altitude(self):
        """Read and validate MIS_TAKEOFF_ALT in metres from the refreshed cache."""
        request = GetParameters.Request()
        # Read the PX4 parameter that controls automatic takeoff height; the
        # Python flight target alone does not change the flight controller.
        request.names = ["MIS_TAKEOFF_ALT"]
        response = self._parameter_call(self.param_get_client, request, "MIS_TAKEOFF_ALT read")
        if len(response.values) != 1:
            raise RuntimeError("MIS_TAKEOFF_ALT read returned no unique value")
        value = response.values[0]
        # Only a floating-point parameter value is accepted as an altitude.
        # Missing or differently typed results must not permit arming.
        if value.type != ParameterType.PARAMETER_DOUBLE:
            raise RuntimeError("MIS_TAKEOFF_ALT is missing or is not a floating-point parameter")
        altitude = value.double_value
        if not math.isfinite(altitude):
            raise RuntimeError("MIS_TAKEOFF_ALT is not finite")
        return altitude

    # ============================================================
    # Return actual PX4 altitude or raise; callers must not arm on failure
    # ============================================================
    def confirm_takeoff_altitude(self, target_altitude):
        """Return actual PX4 altitude or raise; callers must not arm on failure."""
        # Read freshly pulled PX4 values before comparing them with the requested
        # height. Cached values alone are insufficient for confirmation.
        target_altitude = float(target_altitude)
        if not math.isfinite(target_altitude) or target_altitude <= 0:
            raise ValueError("Target takeoff altitude must be positive and finite")
        self._refresh_parameters()
        current = self._read_takeoff_altitude()
        if not math.isclose(current, target_altitude, rel_tol=0, abs_tol=1e-3):
            self.node.get_logger().info(f"Setting PX4 MIS_TAKEOFF_ALT from {current:.3f} to {target_altitude:.3f} m")
            request = SetParameters.Request()
            request.parameters = [
                Parameter(
                    name="MIS_TAKEOFF_ALT",
                    value=ParameterValue(type=ParameterType.PARAMETER_DOUBLE, double_value=target_altitude),
                )
            ]
            response = self._parameter_call(self.param_set_client, request, "MIS_TAKEOFF_ALT set")
            # A completed service response may still reject the parameter update;
            # check the result before attempting to confirm the new value.
            if len(response.results) != 1 or not response.results[0].successful:
                reason = response.results[0].reason if response.results else "no result"
                raise RuntimeError(f"PX4 rejected MIS_TAKEOFF_ALT: {reason}")
            self._refresh_parameters()
            current = self._read_takeoff_altitude()
        if not math.isclose(current, target_altitude, rel_tol=0, abs_tol=1e-3):
            raise RuntimeError(f"PX4 MIS_TAKEOFF_ALT mismatch: requested {target_altitude}, read back {current}")
        self.node.get_logger().info(f"Confirmed PX4 MIS_TAKEOFF_ALT = {current:.3f} m")
        return current

    # ============================================================
    # Request arming or disarming
    # ============================================================
    def arm(self):
        """Ask PX4 to arm; return whether MAVROS accepted the command."""
        return self._set_armed(True)

    def disarm(self):
        """Ask PX4 to disarm; return whether MAVROS accepted the command."""
        return self._set_armed(False)

    # ============================================================
    # Send the shared arming-service request with the requested state
    # ============================================================
    def _set_armed(self, armed):
        """Send the shared arming-service request with the requested state."""
        command = "ARM" if armed else "DISARM"
        if not self.arming_client.wait_for_service(timeout_sec=2.0):
            self.node.get_logger().error("Arming service is not available")
            return False

        request = CommandBool.Request()
        request.value = armed
        self.node.get_logger().info(f"Sending {command} command")

        # Process ROS events while waiting for the asynchronous service response.
        future = self.arming_client.call_async(request)
        rclpy.spin_until_future_complete(self.node, future)
        if not future.done():
            self.node.get_logger().error("No response received from arming service")
            return False

        response = future.result()
        if response.success:
            self.node.get_logger().info(f"{command} command accepted")
            return True

        self.node.get_logger().error(f"{command} command rejected. Result: {response.result}")
        return False

    # ============================================================
    # Set the PX4 flight mode through MAVROS
    # ============================================================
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
            self.node.get_logger().error("Set mode service is not available")
            return False

        # Creating the service request.
        request = SetMode.Request()

        # Base mode is set to 0 because we are using
        # a custom PX4 mode string.
        request.base_mode = 0

        # Set the requested PX4 flight mode.
        request.custom_mode = mode

        self.node.get_logger().info(f"Sending mode change request: {mode}")

        # Sending the request asynchronously.
        future = self.set_mode_client.call_async(request)

        # Wait for the service to respond to the request.
        rclpy.spin_until_future_complete(self.node, future)

        # Check that ROS 2 received a response.
        if not future.done():
            self.node.get_logger().error("No response received from set mode service")
            return False

        # Get the response from MAVROS.
        response = future.result()

        # Check whether MAVROS successfully sent the mode request.
        if response.mode_sent:
            self.node.get_logger().info(f"Mode change request accepted: {mode}")
            return True

        self.node.get_logger().error(f"Mode change request rejected: {mode}")
        return False

    # ============================================================
    # Request the AUTO.TAKEOFF mode from PX4
    # ============================================================
    def takeoff(self):
        """
        Request the AUTO.TAKEOFF mode from PX4

        Returns:
            True - If mode request as been accepted
            False - If request rejected
        """

        return self.set_mode("AUTO.TAKEOFF")
