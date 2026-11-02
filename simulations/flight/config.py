"""Central configuration values for the emergency-landing flight sequence."""

# ============================================================
# Imports
# ============================================================
from dataclasses import dataclass


# ============================================================
# Flight sequence settings
# ============================================================
@dataclass
class FlightConfig:
    """Collect target, timeout, stabilization, and logging flight settings."""

    # ============================================================
    # Target altitude and tolerance
    # ============================================================
    # Height the drone should reach, in metres.
    target_altitude: float = 20

    # How close the drone must be to the target height, in metres.
    altitude_tolerance: float = 0.5

    # ============================================================
    # Hover duration and flight timeouts
    # ============================================================
    # Hover duration at the target height, in seconds.
    stabilization_time: float = 5.0

    # Longest time allowed for takeoff, in seconds.
    takeoff_timeout: float = 60.0

    # Longest time allowed for landing, in seconds.
    landing_timeout: float = 60.0

    # ============================================================
    # Telemetry setting and detector evaluation limit
    # ============================================================
    # Legacy interval in seconds; current logging is driven by pose timestamps.
    log_interval: float = 0.05

    # Lowest altitude used for detector evaluation, in metres.
    evaluation_min_altitude: float = 5.0
