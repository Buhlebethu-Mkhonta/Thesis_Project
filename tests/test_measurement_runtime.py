"""Static checks for the final experiment measurement path."""

import ast
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]

DETECTOR_PATH = (
    REPOSITORY_ROOT
    / "simulations"
    / "flight"
    / "yolo_detector.py"
)

LAUNCHER_PATH = (
    REPOSITORY_ROOT
    / "simulations"
    / "launch"
    / "launch_experiment.sh"
)


def _detector_tree():
    """Parse the YOLO detector source into a Python syntax tree."""

    return ast.parse(
        DETECTOR_PATH.read_text(
            encoding="utf-8"
        )
    )


def test_annotated_publisher_is_always_created():
    """Annotated image publisher must always exist."""

    tree = _detector_tree()

    detector = next(
        node
        for node in tree.body
        if isinstance(
            node,
            ast.ClassDef,
        )
    )

    initializer = next(
        node
        for node in detector.body
        if isinstance(
            node,
            ast.FunctionDef,
        )
        and node.name == "__init__"
    )

    publisher = next(
        node
        for node in initializer.body
        if isinstance(
            node,
            ast.Assign,
        )
        and ast.unparse(
            node.targets[0]
        )
        == "self.annotated_image_pub"
    )

    assert ast.unparse(
        publisher.value
    ) == (
        "self.create_publisher("
        "Image, "
        "'/thesis/yolo/annotated_image', "
        "10)"
    )


def _render_guard():
    """Return the subscriber guard surrounding result.plot()."""

    tree = _detector_tree()

    parents = {
        child: parent
        for parent in ast.walk(tree)
        for child in ast.iter_child_nodes(
            parent
        )
    }

    plots = [
        node
        for node in ast.walk(tree)
        if isinstance(
            node,
            ast.Call,
        )
        and isinstance(
            node.func,
            ast.Attribute,
        )
        and node.func.attr == "plot"
    ]

    assert len(plots) == 1

    ancestor = parents[
        plots[0]
    ]

    while (
        not isinstance(
            ancestor,
            ast.If,
        )
        and ancestor is not tree
    ):
        ancestor = parents[
            ancestor
        ]

    assert isinstance(
        ancestor,
        ast.If,
    )

    assert ast.unparse(
        ancestor.test
    ) == (
        "self.annotated_image_pub."
        "get_subscription_count() > 0"
    )

    assert plots[0] in list(
        ast.walk(
            ancestor.body[0]
        )
    )

    assert not ancestor.orelse

    return ancestor


def test_annotated_rendering_is_guarded_and_follows_persisted_measurements():
    """Rendering must occur only after experiment measurements are saved."""

    guard = _render_guard()

    tree = _detector_tree()

    for node in ast.walk(tree):

        if (
            isinstance(
                node,
                ast.Call,
            )
            and ast.unparse(
                node.func
            )
            in (
                "cv2.imwrite",
                "self.predictions_writer.writerow",
                "self.predictions_file.flush",
                "self.timing_writer.writerow",
                "self.timing_file.flush",
            )
        ):
            assert (
                node.lineno
                < guard.lineno
            )

    guarded_calls = {
        ast.unparse(
            node.func
        )
        for node in ast.walk(
            guard
        )
        if isinstance(
            node,
            ast.Call,
        )
    }

    assert {
        "result.plot",
        "self.bridge.cv2_to_imgmsg",
        "self.annotated_image_pub.publish",
    } <= guarded_calls


@pytest.mark.parametrize(
    "subscriber_count",
    [
        0,
        1,
        2,
    ],
)
def test_rendering_conversion_and_publication_follow_subscriber_count(
    subscriber_count,
):
    """Preview rendering runs only when an annotated-image subscriber exists."""

    guard = _render_guard()

    code = compile(
        ast.Module(
            body=[
                guard
            ],
            type_ignores=[],
        ),
        str(
            DETECTOR_PATH
        ),
        "exec",
    )

    publisher = Mock()
    bridge = Mock()
    result = Mock()

    msg = SimpleNamespace(
        header=object()
    )

    publisher.get_subscription_count.return_value = (
        subscriber_count
    )

    node = SimpleNamespace(
        annotated_image_pub=publisher,
        bridge=bridge,
    )

    for count in (
        subscriber_count,
        0,
    ):

        publisher.reset_mock()
        bridge.reset_mock()
        result.reset_mock()

        publisher.get_subscription_count.return_value = (
            count
        )

        exec(
            code,
            {
                "self": node,
                "result": result,
                "msg": msg,
            },
        )

        if count:

            result.plot.assert_called_once_with()

            bridge.cv2_to_imgmsg.assert_called_once_with(
                result.plot.return_value,
                encoding="bgr8",
            )

            assert (
                bridge.cv2_to_imgmsg.return_value.header
                is msg.header
            )

            publisher.publish.assert_called_once_with(
                bridge.cv2_to_imgmsg.return_value
            )

        else:

            result.plot.assert_not_called()

            bridge.cv2_to_imgmsg.assert_not_called()

            publisher.publish.assert_not_called()


def test_rendering_failure_is_logged():
    """Preview rendering errors must not corrupt experiment measurements."""

    guard = _render_guard()

    code = compile(
        ast.Module(
            body=[
                guard
            ],
            type_ignores=[],
        ),
        str(
            DETECTOR_PATH
        ),
        "exec",
    )

    node = Mock()

    node.annotated_image_pub.get_subscription_count.return_value = 1

    result = Mock()

    result.plot.side_effect = RuntimeError(
        "render failed"
    )

    exec(
        code,
        {
            "self": node,
            "result": result,
            "msg": Mock(),
        },
    )

    node.get_logger.return_value.error.assert_called_once_with(
        "Failed to publish annotated image: render failed"
    )

    node.bridge.cv2_to_imgmsg.assert_not_called()

    node.annotated_image_pub.publish.assert_not_called()


def test_launcher_starts_qgc_unconditionally_before_experiment():
    """QGC starts outside control blocks and before YOLO/emergency control."""

    lines = LAUNCHER_PATH.read_text(
        encoding="utf-8"
    ).splitlines()

    qgc_calls = [
        index
        for index, line in enumerate(
            lines
        )
        if "launch_qgc.sh" in line
    ]

    assert len(
        qgc_calls
    ) == 1

    qgc = qgc_calls[
        0
    ]

    depth = 0

    for line in lines[
        :qgc
    ]:

        line = line.strip()

        if (
            line.startswith(
                (
                    "if ",
                    "until ",
                    "while ",
                    "for ",
                    "case ",
                )
            )
            or line.endswith(
                "() {"
            )
        ):
            depth += 1

        if line in (
            "fi",
            "done",
            "esac",
            "}",
        ):
            depth -= 1

    assert depth == 0

    yolo = next(
        index
        for index, line in enumerate(
            lines
        )
        if (
            "-m simulations.flight.yolo_detector"
            in line
        )
    )

    emergency = next(
        index
        for index, line in enumerate(
            lines
        )
        if (
            "-m simulations.flight.emergency_landing"
            in line
        )
    )

    assert (
        qgc
        < lines.index(
            "sleep 5",
            qgc,
        )
        < yolo
        < emergency
    )


def test_launcher_leaves_foxglove_for_manual_use():
    """The experiment launcher never starts the optional Foxglove bridge."""

    source = LAUNCHER_PATH.read_text(
        encoding="utf-8"
    )

    assert (
        "launch_foxglove.sh"
        not in source
    )

    assert (
        "foxglove_bridge"
        not in source
    )

    assert (
        '--title="Foxglove'
        not in source
    )

    assert (
        LAUNCHER_PATH.parent
        / "launch_foxglove.sh"
    ).is_file()


def test_visualization_has_no_monitoring_environment_dependency():
    """Measurement path must not depend on monitoring environment variables."""

    for path in (
        DETECTOR_PATH,
        LAUNCHER_PATH,
    ):

        source = path.read_text(
            encoding="utf-8"
        )

        assert (
            "THESIS_MONITORING"
            not in source
        )

        assert (
            "visualization_enabled"
            not in source
        )


def test_foxglove_launcher_only_starts_manual_bridge():
    """Manual Foxglove launcher must not start the YOLO detector."""

    source = (
        LAUNCHER_PATH.parent
        / "launch_foxglove.sh"
    ).read_text(
        encoding="utf-8"
    )

    assert (
        "ros2 launch foxglove_bridge "
        "foxglove_bridge_launch.xml"
        in source
    )

    assert (
        "yolo_detector"
        not in source
    )

    assert (
        "yolo_camera_test"
        not in source
    )

    tree = _detector_tree()

    camera_subscriptions = [
        node
        for node in ast.walk(
            tree
        )
        if isinstance(
            node,
            ast.Call,
        )
        and ast.unparse(
            node.func
        )
        == "self.create_subscription"
        and ast.unparse(
            node.args[0]
        )
        == "Image"
    ]

    assert len(
        camera_subscriptions
    ) == 1


def test_launcher_readiness_does_not_require_annotated_images():
    """Default startup waits on an always-present scalar monitoring topic."""

    source = LAUNCHER_PATH.read_text(
        encoding="utf-8"
    )

    assert (
        'grep -q "^/thesis/yolo/inference_time_ms$"'
        in source
    )

    assert (
        'grep -q "^/thesis/yolo/annotated_image$"'
        not in source
    )


def test_inference_throughput_name_matches_unchanged_calculation():
    """Persisted and published name describes reciprocal prediction time."""

    source = DETECTOR_PATH.read_text(
        encoding="utf-8"
    )

    assert (
        '"inference_throughput_fps"'
        in source
    )

    assert (
        '"/thesis/yolo/inference_throughput_fps"'
        in source
    )

    assert (
        "1.0 / inference_time"
        in source
    )

    assert (
        '"fps"'
        not in source
    )

    assert (
        '"/thesis/yolo/fps"'
        not in source
    )


def test_predict_explicitly_receives_frozen_detector_settings():
    """
    Warm-up and measured YOLO prediction must use the same
    frozen detector settings.
    """

    from simulations.flight.detector_config import DetectorConfig

    config = DetectorConfig()

    assert (
        config.confidence_threshold,
        config.image_size,
        config.device,
        config.inference_backend,
    ) == (
        0.25,
        640,
        "cpu",
        "ultralytics_pytorch",
    )

    tree = _detector_tree()

    calls = [
        node
        for node in ast.walk(
            tree
        )
        if isinstance(
            node,
            ast.Call,
        )
        and ast.unparse(
            node.func
        )
        == "self.model.predict"
    ]

    # There are exactly two valid prediction paths:
    #
    # 1. fixed warm-up image
    # 2. real experimental camera frame

    assert len(
        calls
    ) == 2

    sources = {
        ast.unparse(
            next(
                keyword.value
                for keyword in call.keywords
                if keyword.arg == "source"
            )
        )
        for call in calls
    }

    assert sources == {
        "warmup_frame",
        "frame",
    }

    namespace = {
        "self": SimpleNamespace(
            detector_config=config
        )
    }

    expected_settings = [
        (
            "conf",
            0.25,
        ),
        (
            "imgsz",
            640,
        ),
        (
            "device",
            "cpu",
        ),
    ]

    for call in calls:

        keywords = {
            keyword.arg: keyword.value
            for keyword in call.keywords
        }

        for key, expected in expected_settings:

            assert (
                key
                in keywords
            )

            value = eval(
                compile(
                    ast.Expression(
                        keywords[
                            key
                        ]
                    ),
                    str(
                        DETECTOR_PATH
                    ),
                    "eval",
                ),
                namespace,
            )

            assert (
                value
                == expected
            )

    assert any(
        isinstance(
            node,
            ast.Assign,
        )
        and ast.unparse(
            node
        )
        == (
            "self.detector_config = DetectorConfig()"
        )
        for node in ast.walk(
            tree
        )
    )


def test_yolo_startup_has_bounded_timeout():
    """YOLO startup must fail cleanly instead of waiting forever."""

    source = LAUNCHER_PATH.read_text(
        encoding="utf-8"
    )

    assert (
        "YOLO_STARTUP_TIMEOUT_SECONDS=60"
        in source
    )

    # Ensure the timeout variable is actually used
    # in a comparison during startup.

    assert (
        '"$YOLO_WAIT_SECONDS" -ge'
        in source
    )

    assert (
        '"$YOLO_STARTUP_TIMEOUT_SECONDS"'
        in source
    )

    # Confirm failure of the YOLO output readiness
    # produces an explicit launcher error.

    assert (
        "YOLO output topics were not available within"
        in source
    )

    assert (
        "The detector did not complete startup."
        in source
    )


def test_component_tabs_are_not_kept_alive_by_exec_bash():
    """
    Component terminal tabs must be allowed to close naturally
    when their process terminates.
    """

    source = LAUNCHER_PATH.read_text(
        encoding="utf-8"
    )

    assert (
        "exec bash"
        not in source
    )
    