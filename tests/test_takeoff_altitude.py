"""Test the pre-arm PX4 handshake without ROS services or a running vehicle."""

# ============================================================
# Imports
# ============================================================
import ast
import math
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
import time

import pytest

from simulations.flight.config import FlightConfig


# ============================================================
# Shared test values
# ============================================================
ROOT = Path(__file__).resolve().parents[1]


# ============================================================
# Build a MAVROS interface with fake ROS services
# ============================================================
@pytest.fixture
def interface():
    # Compile only the interface class with fake ROS types and service
    # clients, allowing the real handshake logic to run without ROS imports.
    tree = ast.parse((ROOT / "simulations/flight/mavros_interface.py").read_text())
    cls = next(node for node in tree.body if isinstance(node, ast.ClassDef))
    request_type = SimpleNamespace(Request=SimpleNamespace)
    ros = SimpleNamespace(spin_until_future_complete=Mock())
    scope = dict(
        math=math,
        rclpy=ros,
        CommandBool=request_type,
        SetMode=request_type,
        ParamPull=request_type,
        GetParameters=request_type,
        SetParameters=request_type,
        Parameter=SimpleNamespace,
        ParameterValue=SimpleNamespace,
        ParameterType=SimpleNamespace(PARAMETER_DOUBLE=3),
    )
    exec(compile(ast.Module(body=[cls], type_ignores=[]), str(ROOT), "exec"), scope)
    node = Mock()
    clients = {}

    # --- Provide a fake service client for the test ---
    def create_client(service_type, name):
        client = Mock()
        client.wait_for_service.return_value = True
        clients[name] = client
        return client

    node.create_client.side_effect = create_client
    obj = scope["MavrosInterface"](node)
    obj.param_pull_client.call_async.return_value = future(SimpleNamespace(success=True, param_received=100))
    obj.param_get_client.call_async.return_value = future(readback(20.0))
    obj.param_set_client.call_async.return_value = future(
        SimpleNamespace(results=[SimpleNamespace(successful=True, reason="")])
    )
    return obj, ros


# ============================================================
# Create a completed fake service response
# ============================================================
def future(response):
    # Model a completed asynchronous request whose result is controlled
    # by the calling test.
    result = Mock()
    result.done.return_value = True
    result.result.return_value = response
    return result


# ============================================================
# Build a fake PX4 altitude response
# ============================================================
def readback(value, type_=3):
    # Match the response shape read by the interface, including the parameter
    # type and floating-point value.
    return SimpleNamespace(values=[SimpleNamespace(type=type_, double_value=value)])


# ============================================================
# Test: Arm and disarm share transport logic but must send opposite Boolean values
# ============================================================
@pytest.mark.parametrize("armed", [True, False])
@pytest.mark.parametrize("outcome", ["accepted", "rejected", "unavailable", "unfinished"])
def test_arming_commands_preserve_requested_state_and_service_failures(interface, armed, outcome):
    """Arm and disarm share transport logic but must send opposite Boolean values."""
    obj, ros = interface
    client = obj.arming_client
    client.wait_for_service.return_value = outcome != "unavailable"
    response = future(SimpleNamespace(success=outcome == "accepted", result=1))
    response.done.return_value = outcome != "unfinished"
    client.call_async.return_value = response

    if armed:
        accepted = obj.arm()
    else:
        accepted = obj.disarm()

    assert accepted is (outcome == "accepted")
    if outcome == "unavailable":
        client.call_async.assert_not_called()
        ros.spin_until_future_complete.assert_not_called()
    else:
        assert client.call_async.call_args.args[0].value is armed
        ros.spin_until_future_complete.assert_called_once_with(obj.node, response)
    if outcome == "unfinished":
        response.result.assert_not_called()


# ============================================================
# Test: matching altitude is pulled and confirmed without setting
# ============================================================
def test_matching_altitude_is_pulled_and_confirmed_without_setting(interface):
    # The default fake PX4 value already matches; the interface should read
    # it freshly but avoid sending an unnecessary parameter update.
    obj, _ = interface
    assert obj.confirm_takeoff_altitude(20.0) == 20.0
    request = obj.param_pull_client.call_async.call_args.args[0]
    assert request.force_pull is True
    assert obj.param_get_client.call_async.call_args.args[0].names == ["MIS_TAKEOFF_ALT"]
    obj.param_set_client.call_async.assert_not_called()
    obj.node.get_logger.return_value.info.assert_called_with("Confirmed PX4 MIS_TAKEOFF_ALT = 20.000 m")


# ============================================================
# Test: mismatching altitude is set then freshly confirmed
# ============================================================
def test_mismatching_altitude_is_set_then_freshly_confirmed(interface):
    # Return a low height on the first read and the target on the next.
    # The shared mock records the required pull/get/set/pull/get sequence.
    obj, ros = interface
    order = Mock()
    order.attach_mock(obj.param_pull_client.call_async, "pull")
    order.attach_mock(obj.param_get_client.call_async, "get")
    order.attach_mock(obj.param_set_client.call_async, "set")
    obj.param_get_client.call_async.side_effect = [future(readback(3.0)), future(readback(20.0))]
    assert obj.confirm_takeoff_altitude(20.0) == 20.0
    assert [call[0] for call in order.mock_calls if call[0] in ("pull", "get", "set")] == [
        "pull",
        "get",
        "set",
        "pull",
        "get",
    ]
    parameter = obj.param_set_client.call_async.call_args.args[0].parameters[0]
    assert parameter.name == "MIS_TAKEOFF_ALT"
    assert parameter.value.type == 3
    assert parameter.value.double_value == 20.0
    assert all(call.kwargs["timeout_sec"] <= 45.0 for call in ros.spin_until_future_complete.call_args_list)


# ============================================================
# Test: parameter failure never returns confirmation
# ============================================================
@pytest.mark.parametrize(
    "failure",
    [
        "unavailable",
        "timeout",
        "pull_failed",
        "pull_empty",
        "get_empty",
        "missing_parameter",
        "nan",
        "set_rejected",
        "readback_mismatch",
        "exception",
        "confirmation_pull_failed",
        "none_response",
    ],
)
def test_parameter_failure_never_returns_confirmation(interface, failure):
    # Each case breaks one service response or wait condition and requires
    # an exception instead of a successful altitude confirmation.
    obj, _ = interface
    if failure == "unavailable":
        obj.param_pull_client.wait_for_service.return_value = False
    elif failure == "timeout":
        obj.param_pull_client.call_async.return_value.done.return_value = False
    elif failure == "pull_failed":
        obj.param_pull_client.call_async.return_value = future(SimpleNamespace(success=False, param_received=0))
    elif failure == "pull_empty":
        obj.param_pull_client.call_async.return_value = future(SimpleNamespace(success=True, param_received=0))
    elif failure == "get_empty":
        obj.param_get_client.call_async.return_value = future(SimpleNamespace(values=[]))
    elif failure == "missing_parameter":
        obj.param_get_client.call_async.return_value = future(readback(0, type_=0))
    elif failure == "nan":
        obj.param_get_client.call_async.return_value = future(readback(float("nan")))
    elif failure in ("set_rejected", "readback_mismatch", "confirmation_pull_failed"):
        obj.param_get_client.call_async.return_value = future(readback(3.0))
        if failure == "set_rejected":
            obj.param_set_client.call_async.return_value = future(
                SimpleNamespace(results=[SimpleNamespace(successful=False, reason="rejected")])
            )
        elif failure == "confirmation_pull_failed":
            obj.param_pull_client.call_async.side_effect = [
                future(SimpleNamespace(success=True, param_received=100)),
                future(SimpleNamespace(success=False, param_received=0)),
            ]
    elif failure == "exception":
        obj.param_pull_client.call_async.side_effect = RuntimeError("transport error")
    elif failure == "none_response":
        obj.param_pull_client.call_async.return_value = future(None)
    with pytest.raises(RuntimeError):
        obj.confirm_takeoff_altitude(20.0)
    if failure == "timeout":
        obj.param_pull_client.call_async.return_value.cancel.assert_called_once()


# ============================================================
# Extract the takeoff code for ordering checks
# ============================================================
def _takeoff_function(record_confirmation):
    # Extract the real takeoff method and substitute a mock metadata writer
    # so tests can observe the order of actions before arming.
    tree = ast.parse((ROOT / "simulations/flight/emergency_landing.py").read_text())
    method = next(node for node in ast.walk(tree) if isinstance(node, ast.FunctionDef) and node.name == "takeoff")
    scope = dict(
        time=time, rclpy=SimpleNamespace(spin_once=Mock()), record_confirmed_takeoff_altitude=record_confirmation
    )
    exec(compile(ast.Module(body=[method], type_ignores=[]), str(ROOT), "exec"), scope)
    return scope["takeoff"]


# ============================================================
# Test: takeoff must confirm and record before arming
# ============================================================
@pytest.mark.parametrize("failure", ["parameter", "metadata", None])
def test_takeoff_must_confirm_and_record_before_arming(failure, tmp_path):
    # Track confirmation, metadata saving, and arming on one mock so the
    # test can check their order and verify early exits on either failure.
    save = Mock()
    takeoff = _takeoff_function(save)
    node = Mock()
    node.config = FlightConfig()
    node.run_directory = tmp_path
    node.vehicle.altitude = 20.0
    node.mavros.confirm_takeoff_altitude.return_value = 20.0
    order = Mock()
    order.attach_mock(node.mavros.confirm_takeoff_altitude, "confirm")
    order.attach_mock(save, "save")
    order.attach_mock(node.mavros.arm, "arm")
    if failure == "parameter":
        node.mavros.confirm_takeoff_altitude.side_effect = RuntimeError("mismatch")
    elif failure == "metadata":
        save.side_effect = OSError("cannot save metadata")
    assert takeoff(node) is (failure is None)
    node.mavros.confirm_takeoff_altitude.assert_called_once_with(20.0)
    if failure:
        node.mavros.arm.assert_not_called()
        node.mavros.set_mode.assert_not_called()
    else:
        assert [call[0] for call in order.mock_calls] == ["confirm", "save", "arm"]
        save.assert_called_once_with(tmp_path, 20.0)
        node.mavros.set_mode.assert_called_once_with("AUTO.TAKEOFF")
