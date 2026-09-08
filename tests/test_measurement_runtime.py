#=====================================
#Static checks for the final experiment measurement path
#=====================================
"""Static checks for the final experiment measurement path."""

#=====================================
#Imports
#=====================================
import ast
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


#=====================================
#Shared test values
#=====================================
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
DETECTOR_PATH = REPOSITORY_ROOT / "simulations/flight/yolo_detector.py"
LAUNCHER_PATH = REPOSITORY_ROOT / "simulations/launch/launch_experiment.sh"


#=====================================
#Parse the detector source for inspection
#=====================================
def _detector_tree():
    # Parse source into Python syntax nodes so checks can inspect structure
    # without importing the ROS detector or loading model weights.
    return ast.parse(DETECTOR_PATH.read_text(encoding="utf-8"))


#=====================================
#Test: annotated publisher is always created
#=====================================
def test_annotated_publisher_is_always_created():
    # Find the publisher assignment directly in the constructor body so
    # it cannot be hidden inside a conditional branch.
    tree = _detector_tree()
    detector = next(node for node in tree.body if isinstance(node,ast.ClassDef))
    initializer = next(node for node in detector.body if isinstance(node,ast.FunctionDef) and node.name == "__init__")
    publisher = next(
        node for node in initializer.body
        if isinstance(node,ast.Assign)
        and ast.unparse(node.targets[0]) == "self.annotated_image_pub"
    )
    assert ast.unparse(publisher.value) == "self.create_publisher(Image, '/thesis/yolo/annotated_image', 10)"


#=====================================
#Find the condition that controls image rendering
#=====================================
def _render_guard():
    # Build child-to-parent links, then walk upward from plotting to find
    # the condition that controls whether rendering runs.
    tree = _detector_tree()
    parents = {child: parent for parent in ast.walk(tree) for child in ast.iter_child_nodes(parent)}
    plots = [node for node in ast.walk(tree) if isinstance(node,ast.Call) and isinstance(node.func,ast.Attribute) and node.func.attr == "plot"]
    assert len(plots) == 1
    ancestor = parents[plots[0]]
    while not isinstance(ancestor,ast.If) and ancestor is not tree:
        ancestor = parents[ancestor]
    assert isinstance(ancestor,ast.If)
    assert ast.unparse(ancestor.test) == "self.annotated_image_pub.get_subscription_count() > 0"
    assert plots[0] in list(ast.walk(ancestor.body[0]))
    assert not ancestor.orelse
    return ancestor


#=====================================
#Test: annotated rendering is guarded and follows persisted measurements
#=====================================
def test_annotated_rendering_is_guarded_and_follows_persisted_measurements():
    # Use source order to check that saving measurements precedes optional
    # drawing, then inspect the calls contained in the rendering condition.
    guard = _render_guard()
    tree = _detector_tree()
    for node in ast.walk(tree):
        if isinstance(node,ast.Call) and ast.unparse(node.func) in (
            "cv2.imwrite", "self.predictions_writer.writerow",
            "self.predictions_file.flush", "self.timing_writer.writerow",
            "self.timing_file.flush",
        ):
            assert node.lineno < guard.lineno
    guarded_calls = {ast.unparse(node.func) for node in ast.walk(guard) if isinstance(node,ast.Call)}
    assert {"result.plot", "self.bridge.cv2_to_imgmsg", "self.annotated_image_pub.publish"} <= guarded_calls


#=====================================
#Test: rendering conversion and publication follow subscriber count
#=====================================
@pytest.mark.parametrize("subscriber_count", [0, 1, 2])
def test_rendering_conversion_and_publication_follow_subscriber_count(subscriber_count):
    # Execute only the rendering block with mocks. Recheck with zero
    # subscribers to ensure work stops after a viewer disconnects.
    guard = _render_guard()
    code = compile(ast.Module(body=[guard], type_ignores=[]), str(DETECTOR_PATH), "exec")
    publisher = Mock()
    bridge = Mock()
    result = Mock()
    msg = SimpleNamespace(header=object())
    publisher.get_subscription_count.return_value = subscriber_count
    node = SimpleNamespace(annotated_image_pub=publisher, bridge=bridge)
    # Exercise a subscriber disconnect as well as initial subscription state.
    for count in (subscriber_count, 0):
        publisher.reset_mock()
        bridge.reset_mock()
        result.reset_mock()
        publisher.get_subscription_count.return_value = count
        exec(code, {"self": node, "result": result, "msg": msg})
        if count:
            result.plot.assert_called_once_with()
            bridge.cv2_to_imgmsg.assert_called_once_with(result.plot.return_value, encoding="bgr8")
            assert bridge.cv2_to_imgmsg.return_value.header is msg.header
            publisher.publish.assert_called_once_with(bridge.cv2_to_imgmsg.return_value)
        else:
            result.plot.assert_not_called()
            bridge.cv2_to_imgmsg.assert_not_called()
            publisher.publish.assert_not_called()


#=====================================
#Test: rendering failure is logged
#=====================================
def test_rendering_failure_is_logged():
    # Make plotting raise an error and check that it is logged without
    # attempting to convert or publish a missing rendered image.
    guard = _render_guard()
    code = compile(ast.Module(body=[guard], type_ignores=[]), str(DETECTOR_PATH), "exec")
    node = Mock()
    node.annotated_image_pub.get_subscription_count.return_value = 1
    result = Mock()
    result.plot.side_effect = RuntimeError("render failed")
    exec(code, {"self": node, "result": result, "msg": Mock()})
    node.get_logger.return_value.error.assert_called_once_with("Failed to publish annotated image: render failed")
    node.bridge.cv2_to_imgmsg.assert_not_called()
    node.annotated_image_pub.publish.assert_not_called()


#=====================================
#Test: QGC starts outside control blocks and gets its five-second startup period
#=====================================
def test_launcher_starts_qgc_unconditionally_before_experiment():
    """QGC starts outside control blocks and gets its five-second startup period."""

    # Count shell control-block depth at the application launch, then check
    # that its startup pause comes before the detector and flight controller.
    lines = LAUNCHER_PATH.read_text(encoding="utf-8").splitlines()
    qgc_calls = [index for index,line in enumerate(lines) if "launch_qgc.sh" in line]
    assert len(qgc_calls) == 1
    qgc = qgc_calls[0]
    depth = 0
    for line in lines[:qgc]:
        line = line.strip()
        if line.startswith(("if ", "until ", "while ", "for ", "case ")) or line.endswith("() {"):
            depth += 1
        if line in ("fi", "done", "esac", "}"):
            depth -= 1
    assert depth == 0
    yolo = next(index for index,line in enumerate(lines) if "-m simulations.flight.yolo_detector" in line)
    emergency = next(index for index,line in enumerate(lines) if "-m simulations.flight.emergency_landing" in line)
    assert qgc < lines.index("sleep 5",qgc) < yolo < emergency


#=====================================
#Test: The experiment launcher never starts the optional Foxglove bridge
#=====================================
def test_launcher_leaves_foxglove_for_manual_use():
    """The experiment launcher never starts the optional Foxglove bridge."""

    # Read source only: the experiment launcher should not invoke the
    # optional monitoring bridge, although its separate launcher exists.
    source = LAUNCHER_PATH.read_text(encoding="utf-8")
    assert "launch_foxglove.sh" not in source
    assert "foxglove_bridge" not in source
    assert '--title="Foxglove' not in source
    assert (LAUNCHER_PATH.parent / "launch_foxglove.sh").is_file()


#=====================================
#Test: visualization has no monitoring environment dependency
#=====================================
def test_visualization_has_no_monitoring_environment_dependency():
    # Inspect both launch and detector source for obsolete switches that
    # could make preview behavior depend on hidden environment state.
    for path in (DETECTOR_PATH, LAUNCHER_PATH):
        source = path.read_text(encoding="utf-8")
        assert "THESIS_MONITORING" not in source
        assert "visualization_enabled" not in source


#=====================================
#Test: foxglove launcher only starts manual bridge
#=====================================
def test_foxglove_launcher_only_starts_manual_bridge():
    # Check the separate bridge command, then inspect the detector syntax
    # to confirm the camera subscription is still owned by one node.
    source = (LAUNCHER_PATH.parent / "launch_foxglove.sh").read_text(encoding="utf-8")
    assert "ros2 launch foxglove_bridge foxglove_bridge_launch.xml" in source
    assert "yolo_detector" not in source
    assert "yolo_camera_test" not in source
    tree = _detector_tree()
    camera_subscriptions = [
        node for node in ast.walk(tree)
        if isinstance(node,ast.Call)
        and ast.unparse(node.func) == "self.create_subscription"
        and ast.unparse(node.args[0]) == "Image"
    ]
    assert len(camera_subscriptions) == 1


#=====================================
#Test: Default startup waits on an always-present scalar monitoring topic
#=====================================
def test_launcher_readiness_does_not_require_annotated_images():
    """Default startup waits on an always-present scalar monitoring topic."""

    # Readiness relies on a scalar result topic that exists without a
    # preview subscriber; rendered images are optional.
    source = LAUNCHER_PATH.read_text(encoding="utf-8")
    assert 'grep -q "^/thesis/yolo/inference_time_ms$"' in source
    assert 'grep -q "^/thesis/yolo/annotated_image$"' not in source


#=====================================
#Test: The persisted and published name describes reciprocal predict time
#=====================================
def test_inference_throughput_name_matches_unchanged_calculation():
    """The persisted and published name describes reciprocal predict time."""

    # Compare the output name with the reciprocal-time expression so the
    # measurement is labeled consistently in CSV and ROS topics.
    source = DETECTOR_PATH.read_text(encoding="utf-8")
    assert '"inference_throughput_fps"' in source
    assert '"/thesis/yolo/inference_throughput_fps"' in source
    assert "1.0 / inference_time" in source
    assert '"fps"' not in source
    assert '"/thesis/yolo/fps"' not in source


#=====================================
#Test: predict explicitly receives frozen detector settings
#=====================================
def test_predict_explicitly_receives_frozen_detector_settings():
    # Find the predict call and evaluate its keyword expressions against
    # the shared configuration to check the values actually supplied.
    from simulations.flight.detector_config import DetectorConfig
    config = DetectorConfig()
    assert (config.confidence_threshold, config.image_size, config.device,
            config.inference_backend) == (0.25, 640, 'cpu', 'ultralytics_pytorch')
    tree = _detector_tree()
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)
             and ast.unparse(node.func) == 'self.model.predict']
    assert len(calls) == 1
    keywords = {keyword.arg: keyword.value for keyword in calls[0].keywords}
    namespace = {'self': SimpleNamespace(detector_config=config)}
    for key, expected in [('conf', 0.25), ('imgsz', 640), ('device', 'cpu')]:
        value = eval(compile(ast.Expression(keywords[key]), str(DETECTOR_PATH), 'eval'), namespace)
        assert value == expected
    assert any(isinstance(node, ast.Assign)
               and ast.unparse(node) == 'self.detector_config = DetectorConfig()'
               for node in ast.walk(tree))
