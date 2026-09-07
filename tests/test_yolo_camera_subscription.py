"""Static checks for camera wiring without starting ROS or loading YOLO."""

import ast
from pathlib import Path

import pytest


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def detector_tree():
    path = REPOSITORY_ROOT / "simulations/flight/yolo_detector.py"
    return ast.parse(path.read_text(encoding="utf-8"))


def test_detector_constructs_exact_gazebo_camera_topic(detector_tree):
    assignments = [
        node for node in ast.walk(detector_tree)
        if isinstance(node, ast.Assign)
        and any(ast.unparse(target) == "self.camera_topic" for target in node.targets)
    ]
    assert len(assignments) == 1
    expression = compile(ast.Expression(assignments[0].value), "<camera-topic>", "eval")

    for world in ("nominal_low_clear_seed_9001", "low_light_high_blocked_seed_1002"):
        topic = eval(expression, {"__builtins__": {}, "world": world})
        assert topic == (
            f"/world/{world}/model/x500_mono_cam_down_0/"
            "link/camera_link/sensor/camera/image"
        )


def test_detector_has_one_image_subscription_with_latest_frame_qos(detector_tree):
    subscriptions = [
        node for node in ast.walk(detector_tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "create_subscription"
    ]
    # The only inputs are the image and the unchanged experiment trigger.
    assert sorted(ast.unparse(call.args[0]) for call in subscriptions) == ["Bool", "Image"]
    image_subscription = next(call for call in subscriptions if ast.unparse(call.args[0]) == "Image")
    assert [ast.unparse(arg) for arg in image_subscription.args] == [
        "Image", "self.camera_topic", "self.image_callback", "camera_qos",
    ]

    qos_assignments = [
        node for node in ast.walk(detector_tree)
        if isinstance(node, ast.Assign)
        and any(isinstance(target, ast.Name) and target.id == "camera_qos" for target in node.targets)
    ]
    assert len(qos_assignments) == 1
    qos = qos_assignments[0].value
    assert isinstance(qos, ast.Call)
    assert ast.unparse(qos.func) == "QoSProfile"
    assert not qos.args
    assert {keyword.arg: ast.unparse(keyword.value) for keyword in qos.keywords} == {
        "reliability": "ReliabilityPolicy.BEST_EFFORT",
        "durability": "DurabilityPolicy.VOLATILE",
        "history": "HistoryPolicy.KEEP_LAST",
        "depth": "1",
    }
    qos_imports = {
        alias.name for node in ast.walk(detector_tree)
        if isinstance(node, ast.ImportFrom) and node.module == "rclpy.qos"
        for alias in node.names
    }
    assert {"QoSProfile", "ReliabilityPolicy", "DurabilityPolicy", "HistoryPolicy"} <= qos_imports


def test_production_code_has_no_obsolete_camera_wrapper_import():
    assert not (REPOSITORY_ROOT / "simulations/flight/camera_interface.py").exists()
    for package in ("simulations", "ground_truth", "experimental_pipeline"):
        for path in (REPOSITORY_ROOT / package).rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, (ast.Import, ast.ImportFrom)):
                    names = [alias.name for alias in node.names]
                    if isinstance(node, ast.ImportFrom):
                        names.append(node.module or "")
                    assert all(
                        name.split(".")[-1] not in {"camera_interface", "CameraInterface"}
                        for name in names
                    ), str(path)
