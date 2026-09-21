"""Static checks for automatic Gazebo pose recording."""

# ============================================================
# Imports
# ============================================================
from pathlib import Path


# ============================================================
# Shared test values
# ============================================================
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
LAUNCHER_PATH = REPOSITORY_ROOT / "simulations/launch/launch_experiment.sh"


# ============================================================
# Test: The launcher must wait for the exact source topic without hanging
# ============================================================
def test_launcher_waits_for_dynamic_pose_with_finite_timeout():
    """The launcher must wait for the exact source topic without hanging."""

    # Inspect launcher source for the pose-topic wait and its timeout
    # without starting the simulation stack.
    source = LAUNCHER_PATH.read_text(encoding="utf-8")

    assert 'GAZEBO_POSE_TOPIC="/world/$WORLD/dynamic_pose/info"' in source
    assert "GAZEBO_POSE_TIMEOUT_SECONDS=60" in source
    assert "until gz topic -l" in source
    assert 'grep -q "^$GAZEBO_POSE_TOPIC$"' in source
    assert "exit 1" in source


# ============================================================
# Test: The validated logger must write the canonical run telemetry path
# ============================================================
def test_launcher_starts_and_tracks_gazebo_pose_logger():
    """The validated logger must write the canonical run telemetry path."""

    # Check the source wiring that connects pose recording to the run
    # telemetry file and captures the recorder's process ID.
    source = LAUNCHER_PATH.read_text(encoding="utf-8")

    assert "uv run python -m simulations.flight.gazebo_pose_logger" in source
    assert '"$WORLD"' in source
    assert '"$RUN_DIR/telemetry/gazebo_pose.csv" &' in source
    assert "GAZEBO_POSE_LOGGER_PID=$!" in source


# ============================================================
# Test: Normal completion and signals must run tracked-PID cleanup
# ============================================================
def test_launcher_cleanup_terminates_only_the_tracked_logger():
    """Normal completion and signals must run tracked-PID cleanup."""

    # Check that cleanup targets the saved recorder process and is registered
    # for the launcher's exit and interrupt paths.
    source = LAUNCHER_PATH.read_text(encoding="utf-8")

    assert "cleanup_pose_logger()" in source
    assert 'kill -TERM "$GAZEBO_POSE_LOGGER_PID"' in source
    assert 'wait "$GAZEBO_POSE_LOGGER_PID"' in source
    assert "trap cleanup_pose_logger EXIT" in source
    assert "trap handle_launcher_interrupt INT TERM" in source
    assert "pkill" not in source
    assert "killall" not in source
