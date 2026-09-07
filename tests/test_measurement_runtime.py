"""Static checks for the final experiment measurement path."""

import ast
from pathlib import Path


REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
DETECTOR_PATH = REPOSITORY_ROOT / "simulations/flight/yolo_detector.py"
LAUNCHER_PATH = REPOSITORY_ROOT / "simulations/launch/launch_experiment.sh"


def _detector_tree():
    return ast.parse(DETECTOR_PATH.read_text(encoding="utf-8"))


def test_annotated_rendering_is_disabled_by_default_and_guarded():
    """Measurement mode cannot call result.plot without explicit monitoring."""

    tree = _detector_tree()
    detector = next(
        node for node in tree.body
        if isinstance(node,ast.ClassDef) and node.name == "YOLOCameraTest"
    )
    initializer = next(
        node for node in detector.body
        if isinstance(node,ast.FunctionDef) and node.name == "__init__"
    )
    visualization_argument = next(
        argument for argument in initializer.args.args
        if argument.arg == "visualization_enabled"
    )
    argument_index = initializer.args.args.index(visualization_argument)
    default_index = argument_index - (
        len(initializer.args.args) - len(initializer.args.defaults)
    )
    assert ast.literal_eval(initializer.args.defaults[default_index]) is False

    parents = {
        child: parent
        for parent in ast.walk(tree)
        for child in ast.iter_child_nodes(parent)
    }
    plot_calls = [
        node for node in ast.walk(tree)
        if isinstance(node,ast.Call)
        and isinstance(node.func,ast.Attribute)
        and node.func.attr == "plot"
    ]
    assert len(plot_calls) == 1

    ancestor = parents[plot_calls[0]]
    while ancestor is not tree and not isinstance(ancestor,ast.If):
        ancestor = parents[ancestor]
    assert isinstance(ancestor,ast.If)
    assert ast.unparse(ancestor.test) == "self.visualization_enabled"


def test_launcher_defaults_monitoring_off_and_guards_debug_processes():
    """QGC and Foxglove are reachable only through explicit monitoring mode."""

    lines = LAUNCHER_PATH.read_text(encoding="utf-8").splitlines()
    assert 'MONITORING_ENABLED="${THESIS_MONITORING:-0}"' in lines

    guard = lines.index('if [ "$MONITORING_ENABLED" = "1" ]; then')
    qgc = next(
        index for index,line in enumerate(lines)
        if "launch_qgc.sh" in line and not line.startswith("echo")
    )
    foxglove = next(
        index for index,line in enumerate(lines)
        if "launch_foxglove.sh" in line and not line.startswith("echo")
    )
    branch_end = lines.index("else",foxglove)

    assert guard < qgc < foxglove < branch_end
    assert "THESIS_MONITORING='$MONITORING_ENABLED' \\" in lines


def test_launcher_readiness_does_not_require_annotated_images():
    """Default startup waits on an always-present scalar monitoring topic."""

    source = LAUNCHER_PATH.read_text(encoding="utf-8")
    assert 'grep -q "^/thesis/yolo/inference_time_ms$"' in source
    assert 'grep -q "^/thesis/yolo/annotated_image$"' not in source


def test_inference_throughput_name_matches_unchanged_calculation():
    """The persisted and published name describes reciprocal predict time."""

    source = DETECTOR_PATH.read_text(encoding="utf-8")
    assert '"inference_throughput_fps"' in source
    assert '"/thesis/yolo/inference_throughput_fps"' in source
    assert "1.0 / inference_time" in source
    assert '"fps"' not in source
    assert '"/thesis/yolo/fps"' not in source
