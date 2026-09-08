"""Regression tests for the MAVROS experiment launcher."""

import ast
import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]

MAVROS_LAUNCHER = (
    PROJECT_ROOT
    / "simulations"
    / "launch"
    / "launch_mavros.sh"
)


def _read_mavros_launcher() -> str:
    """Return the MAVROS launcher source text."""

    assert MAVROS_LAUNCHER.exists(), (
        f"MAVROS launcher not found: {MAVROS_LAUNCHER}"
    )

    return MAVROS_LAUNCHER.read_text(
        encoding="utf-8"
    )


def _extract_plugin_allowlist(text: str) -> list[str]:
    """Extract the MAVROS plugin allowlist from the shell launcher."""

    match = re.search(
        r'plugin_allowlist:="(\[[^"]+\])"',
        text,
    )

    assert match is not None, (
        "MAVROS launcher must define an explicit "
        "plugin_allowlist."
    )

    value = ast.literal_eval(
        match.group(1)
    )

    assert isinstance(value, list), (
        "MAVROS plugin_allowlist must evaluate to a list."
    )

    assert all(
        isinstance(plugin, str)
        for plugin in value
    ), (
        "Every MAVROS plugin allowlist entry must be a string."
    )

    return value


def test_mavros_launcher_enables_parameter_plugin():
    """The PX4 parameter plugin is required for takeoff-altitude verification."""

    text = _read_mavros_launcher()

    plugins = _extract_plugin_allowlist(
        text
    )

    assert "param" in plugins, (
        "MAVROS 'param' plugin is required because "
        "Phase 3C verifies and, when necessary, sets "
        "PX4 MIS_TAKEOFF_ALT before arming."
    )


def test_mavros_launcher_keeps_required_experiment_plugins():
    """Core plugins required by the validated flight stack remain enabled."""

    text = _read_mavros_launcher()

    plugins = set(
        _extract_plugin_allowlist(text)
    )

    required_plugins = {
        "sys_status",
        "local_position",
        "global_position",
        "imu",
        "altitude",
        "vfr_hud",
        "command",
        "param",
    }

    missing = (
        required_plugins
        - plugins
    )

    assert not missing, (
        "MAVROS launcher is missing required "
        f"experiment plugins: {sorted(missing)}"
    )